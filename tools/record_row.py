#!/usr/bin/env python3
"""Registro de filas del AI Visibility Benchmark con historial append-only (C3).

Es la única vía prevista para crear o cambiar filas de data/run_log.csv. Por cada fila:
  1. calcula desde response_file los campos mecánicos: response_sha256, response_body_sha256
     y response_text (no se escriben a mano);
  2. asigna record_version (1 al crear, +1 en cada cambio) y record_updated_at (UTC);
  3. valida el run_log y el historial resultantes completos con tools/validate_benchmark.py;
  4. solo si no hay errores, reescribe run_log.csv (la fila vigente) y AÑADE una entrada a
     data/extraction_history.csv con la fila completa (sin response_text) y la cadena de hashes.
Nunca toca los archivos de data/responses/ ni borra filas o entradas.

Uso:
    python -B tools/record_row.py --row fila.json --change-type created --reason "Captura R01" [--root .] [--dry-run]

fila.json: un objeto con todas las columnas de run_log salvo las calculadas, o una lista de
objetos para cambios que deben aplicarse juntos (p. ej. invalidar una ejecución y pasar
primary_run a la siguiente). Cada objeto puede llevar "_change_type" y "_reason" propios.
Código de salida 0 = escrito (o válido en --dry-run); 1 = rechazado, no se ha escrito nada.
"""
import sys

sys.dont_write_bytecode = True

import argparse  # noqa: E402
import csv  # noqa: E402
import io  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
from datetime import datetime, timezone  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import validate_benchmark as vg  # noqa: E402

COMPUTED = ("response_sha256", "response_body_sha256", "response_text", "record_version", "record_updated_at")
META = ("_change_type", "_reason")


def csv_line(values):
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerow(values)
    return buf.getvalue()


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def record_rows(root, items, change_type=None, reason=None, now=None, dry_run=False):
    """Aplica una o varias filas. Devuelve (Report, entradas de historial nuevas)."""
    rep = vg.Report()
    cfg = vg.load_config(root, rep)
    if cfg is None:
        return rep, []
    dictionary = cfg["dictionary"]
    names = [c["name"] for c in dictionary["run_log_columns"]]
    hist_cols = [c["name"] for c in dictionary["extraction_history_columns"]]
    excludes = set(dictionary["extraction_history"]["snapshot_excludes"])
    run_path = os.path.join(root, "data/run_log.csv")
    hist_path = os.path.join(root, dictionary["extraction_history"]["file"])
    header, rows = vg.read_csv(run_path, rep)
    hist_header, hist_rows = vg.read_csv(hist_path, rep)
    if rep.errors:
        return rep, []
    if header != names or hist_header != hist_cols:
        rep.err("run_log.csv o extraction_history.csv no tienen la cabecera del diccionario")
        return rep, []
    current = [dict(zip(header, r)) for r in rows]
    index = {r["run_id"]: i for i, r in enumerate(current)}
    now = now or utc_now()
    last_time = hist_rows[-1][hist_cols.index("recorded_at")] if hist_rows else ""
    if now < last_time:
        rep.err(f"recorded_at {now} es anterior a la última entrada del historial ({last_time})")
        return rep, []
    prev_hash = hist_rows[-1][-1] if hist_rows else vg.GENESIS
    seq = len(hist_rows)
    new_entries = []

    for item in items:
        item = dict(item)
        ctype = item.pop("_change_type", None) or change_type
        why = item.pop("_reason", None) or reason
        run_id = item.get("run_id", "?")
        if not ctype or not why:
            rep.err(f"{run_id}: faltan change_type y reason")
            continue
        manual = [k for k in COMPUTED if k in item]
        if manual:
            rep.err(f"{run_id}: {manual} los calcula la herramienta; quitarlos de la fila")
            continue
        unknown = sorted(set(item) - set(names))
        missing = sorted(set(names) - set(COMPUTED) - set(item))
        if unknown or missing:
            rep.err(f"{run_id}: columnas desconocidas {unknown} / ausentes {missing}")
            continue
        row = {k: str(v) for k, v in item.items()}
        if row["response_file"] == "N/A":
            row.update(response_sha256="N/A", response_body_sha256="N/A", response_text="N/A")
        else:
            info = vg.read_response_file(root, row["response_file"], dictionary["response_body"])
            if "error" in info or "body_error" in info:
                rep.err(f"{run_id}: {info.get('error') or info.get('body_error')}")
                continue
            row.update(response_sha256=info["sha256"], response_body_sha256=info["body_sha256"],
                       response_text=info["body"])
        if run_id in index:
            old = current[index[run_id]]
            if ctype == "created":
                rep.err(f"{run_id}: ya existe; usar otro change_type")
                continue
            row["record_version"] = str(int(old["record_version"]) + 1)
            diff = sorted(k for k in names if k not in excludes | {"record_version", "record_updated_at"}
                          and row[k] != old[k])
            if not diff:
                rep.err(f"{run_id}: sin cambios respecto a la versión vigente")
                continue
            if "response_file" in diff and ctype != "response_correction":
                rep.err(f"{run_id}: cambiar response_file exige change_type=response_correction")
                continue
            changed = vg.SEP.join(diff)
        else:
            if ctype != "created":
                rep.err(f"{run_id}: fila nueva: change_type debe ser created")
                continue
            row["record_version"] = "1"
            changed = "all"
        row["record_updated_at"] = now
        if run_id in index:
            current[index[run_id]] = row
        else:
            index[run_id] = len(current)
            current.append(row)
        seq += 1
        values = [str(seq), run_id, row["record_version"], now, ctype, why, changed,
                  vg.snapshot_json(row, names, excludes), prev_hash]
        entry_hash = vg.history_entry_hash(values)
        values.append(entry_hash)
        prev_hash = entry_hash
        new_entries.append(values)
    if rep.errors:
        return rep, []

    # Validación completa del resultado en memoria antes de escribir nada.
    check = vg.Report()
    run_rows = vg.validate_rows([[r[n] for n in names] for r in current], names, cfg, check)
    vg.validate_history(hist_cols, hist_rows + new_entries, run_rows, cfg, check)
    rep.warnings.extend(check.warnings)
    if check.errors:
        rep.errors.extend(check.errors)
        return rep, []
    if dry_run:
        rep.good(f"dry-run: {len(new_entries)} versión(es) válidas; no se ha escrito nada")
        return rep, new_entries

    tmp = run_path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as fh:
        fh.write(csv_line(names))
        for r in current:
            fh.write(csv_line([r[n] for n in names]))
    os.replace(tmp, run_path)
    with open(hist_path, "a", encoding="utf-8", newline="") as fh:
        for values in new_entries:
            fh.write(csv_line(values))
    for values in new_entries:
        rep.good(f"{values[1]} v{values[2]} ({values[4]}) registrada")
    return rep, new_entries


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    ap.add_argument("--row", required=True, help="JSON con un objeto o una lista de objetos")
    ap.add_argument("--change-type")
    ap.add_argument("--reason")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    with open(args.row, encoding="utf-8") as fh:
        data = json.load(fh)
    items = data if isinstance(data, list) else [data]
    rep, _ = record_rows(os.path.abspath(args.root), items, args.change_type, args.reason,
                         dry_run=args.dry_run)
    return vg.finish(rep)


if __name__ == "__main__":
    # UTF-8 output on every platform (Windows consoles and CI runners default to cp1252).
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
