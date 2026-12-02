#!/usr/bin/env python3
"""Cálculo de métricas del AI Visibility Benchmark (solo lectura: no escribe ningún archivo).

Uso:
    python -B tools/compute_metrics.py --round R01 [--root .] [--preview]

Lee las definiciones de config/scoring.yaml (base_eligibility, metrics con sus filtros,
numeradores, denominadores y desgloses, segmentations, partial_reasons): no hay fórmulas
duplicadas en el código. Imprime en Markdown, por la salida estándar, n/N, porcentaje,
exclusiones por motivo y segmentaciones.

Puerta de calidad (scoring.yaml → reporting.gate): si el validador da errores o hay filas de
la ronda con qc_status bloqueante, no calcula (código 2). --preview calcula igualmente y marca
toda la salida como NO PUBLICABLE.
"""
import sys

sys.dont_write_bytecode = True

import argparse  # noqa: E402
import os  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import validate_benchmark as vg  # noqa: E402


def pct(n, d):
    return "N/A" if d == 0 else f"{n}/{d} ({100 * n / d:.1f} %)".replace(".", ",")


def value_class(row, field, col):
    """Valor tal como lo usan numerator_values/denominator_values ('<lista>' en multi_value)."""
    value = row.get(field, "")
    if col["type"] == "multi_value" and vg.is_list_value(value):
        return "<lista>"
    return value


def base_exclusion(row, conditions):
    """Primera condición de base_eligibility que la fila no cumple (o None)."""
    for c in conditions:
        if "in" in c and row.get(c["field"]) not in c["in"]:
            return f"{c['field']}={row.get(c['field'])}"
        if "not_in" in c and row.get(c["field"]) in c["not_in"]:
            return f"{c['field']}={row.get(c['field'])}"
    return None


def compute_metric(rows, metric, by_name):
    col = by_name[metric["field"]]
    filt = metric.get("filter")
    scope = [r for r in rows if not filt or vg.eval_cond(filt, r)]
    num = den = 0
    excluded = {}
    den_rows = []
    for r in scope:
        v = value_class(r, metric["field"], col)
        if v in metric["denominator_values"]:
            den += 1
            den_rows.append(r)
            if v in metric["numerator_values"]:
                num += 1
        else:
            excluded[v] = excluded.get(v, 0) + 1
    out = {"n": num, "N": den, "excluded": excluded, "filtered_out": len(rows) - len(scope), "breakdown": {}}
    for bname, b in (metric.get("breakdown") or {}).items():
        out["breakdown"][b.get("label", bname)] = sum(1 for r in den_rows if vg.eval_cond(b["match"], r))
    return out


def fmt_excluded(res):
    parts = [f"{k}: {v}" for k, v in sorted(res["excluded"].items())]
    if res["filtered_out"]:
        parts.append(f"fuera del filtro: {res['filtered_out']}")
    return ", ".join(parts) or "ninguna"


def compute(root, round_id, preview=False):
    """Devuelve (código, líneas de salida)."""
    rep, cfg, rows = vg.validate_project(root)
    out = []
    if cfg is None:
        return 2, ["Configuración no válida:"] + rep.errors
    scoring, dictionary = cfg["scoring"], cfg["dictionary"]
    by_name = {c["name"]: c for c in dictionary["run_log_columns"]}
    threshold = scoring.get("small_sample_warning_threshold", 5)
    round_rows = [r for r in rows if r["round_id"] == round_id]
    out.append(f"# Métricas {round_id}")
    if preview:
        out.append("\n> **VISTA PREVIA — NO PUBLICABLE.** Calculada sin superar la puerta de calidad.")
    if not round_rows:
        out.append(f"\nSin filas para {round_id} en data/run_log.csv. No hay métricas que calcular.")
        return 0, out
    blocking = set(scoring["reporting"]["gate_blocking_qc_status"])
    blocked = [r["run_id"] for r in round_rows if r["qc_status"] in blocking]
    gate_problems = []
    if rep.errors:
        gate_problems.append(f"el validador da {len(rep.errors)} errores")
    if blocked:
        gate_problems.append(f"{len(blocked)} filas con qc_status bloqueante ({', '.join(blocked)})")
    if gate_problems and not preview:
        return 2, out + ["", "Puerta de calidad no superada: " + "; ".join(gate_problems) + ".",
                         "No se calculan métricas (usar --preview solo para revisión interna)."]
    if gate_problems:
        out.append("> Puerta de calidad: " + "; ".join(gate_problems) + ".")

    conditions = scoring["base_eligibility"]["conditions"]
    eligible, reasons = [], {}
    for r in round_rows:
        why = base_exclusion(r, conditions)
        if why:
            reasons[why] = reasons.get(why, 0) + 1
        else:
            eligible.append(r)
    catalogs = sorted({r["catalog_version"] for r in eligible})
    out.append(f"\nFilas de la ronda: {len(round_rows)} · elegibles (base_eligibility): {len(eligible)}")
    if reasons:
        out.append("Excluidas antes de cualquier denominador: "
                   + ", ".join(f"{k}: {v}" for k, v in sorted(reasons.items())))
    if len(catalogs) > 1:
        out.append(f"> Aviso: la ronda mezcla catalog_version {catalogs}.")

    def metric_table(subset, metric_names):
        lines = ["| Métrica | n/N (%) | Excluidas (motivo) | Desglose |", "|---|---|---|---|"]
        for name in metric_names:
            m = scoring["metrics"][name]
            res = compute_metric(subset, m, by_name)
            warn = " ⚠ N<%d" % threshold if 0 < res["N"] < threshold else ""
            bd = "; ".join(f"{k}: {pct(v, res['N'])}" for k, v in res["breakdown"].items()) or "—"
            lines.append(f"| {m['label']} | {pct(res['n'], res['N'])}{warn} | {fmt_excluded(res)} | {bd} |")
        return lines

    all_metrics = list(scoring["metrics"])
    out += ["", "## Métricas base", ""] + metric_table(eligible, all_metrics)

    for sname, seg in scoring["segmentations"].items():
        metrics = all_metrics if seg.get("metrics") == "all" else seg.get("metrics", [])
        if "group_by" in seg and sname != "result_class_distribution":
            field = seg["group_by"]
            groups = {}
            for r in eligible:
                groups.setdefault(r[field], []).append(r)
            if "compare" in seg:
                a, b = seg["compare"]
                out += ["", f"## {sname} ({a} vs {b})", "",
                        f"| Métrica | {a} | {b} | Diferencia (pp) |", "|---|---|---|---|"]
                for name in metrics:
                    m = scoring["metrics"][name]
                    ra = compute_metric(groups.get(a, []), m, by_name)
                    rb = compute_metric(groups.get(b, []), m, by_name)
                    diff = ("N/A" if not ra["N"] or not rb["N"] else
                            f"{100 * ra['n'] / ra['N'] - 100 * rb['n'] / rb['N']:+.1f}".replace(".", ","))
                    small = " ⚠ N<%d" % threshold if min(ra["N"], rb["N"]) < threshold else ""
                    out.append(f"| {m['label']} | {pct(ra['n'], ra['N'])} | {pct(rb['n'], rb['N'])} | {diff}{small} |")
            else:
                out += ["", f"## Por {field}"]
                for key in sorted(groups):
                    out += ["", f"### {field} = {key}", ""] + metric_table(groups[key], metrics)
        elif "group_by_config_key" in seg:
            spec = seg["group_by_config_key"]
            groups = {}
            for r in eligible:
                key = vg.parse_engine_config(r[spec["field"]]).get(spec["key"], "missing")
                groups.setdefault(key, []).append(r)
            out += ["", f"## Por {spec['key']} ({spec['field']})"]
            if len(groups) > 1:
                out.append(f"> Aviso: varios valores de {spec['key']} en la ronda; la configuración no fue única.")
            for key in sorted(groups):
                out += ["", f"### {spec['key']} = {key}", ""] + metric_table(groups[key], metrics)
        elif sname == "result_class_distribution":
            dist = {}
            for r in round_rows:
                dist[r["result_class"]] = dist.get(r["result_class"], 0) + 1
            out += ["", "## Distribución de result_class (todas las filas de la ronda)", "",
                    "| result_class | n/N |", "|---|---|"]
            out += [f"| {k} | {pct(v, len(round_rows))} |" for k, v in sorted(dist.items())]
        elif seg.get("group_by_rule") == "partial_reasons":
            partial = [r for r in eligible if r["result_class"] == "partial"]
            out += ["", "## Motivos de partial (filas elegibles)", "", "| Motivo | n/N |", "|---|---|"]
            for rule in scoring["partial_reasons"]:
                count = sum(1 for r in partial if vg.eval_cond(rule["match"], r))
                out.append(f"| {rule['label']} | {pct(count, len(partial))} |")

    variability = [r["run_id"] for r in round_rows if r["primary_run"] == "no"
                   and r["execution_status"] == "completed" and r["run_validity"] in ("valid", "partial")]
    out += ["", f"Ejecuciones válidas adicionales (no cuentan, variabilidad): {len(variability)}"
            + (f" ({', '.join(variability)})" if variability else "")]
    if rep.warnings:
        out += ["", "Avisos del validador:"] + [f"- {w}" for w in rep.warnings]
    return 0, out


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    ap.add_argument("--round", required=True)
    ap.add_argument("--preview", action="store_true")
    args = ap.parse_args(argv)
    code, lines = compute(os.path.abspath(args.root), args.round, args.preview)
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    # UTF-8 output on every platform (Windows consoles and CI runners default to cp1252).
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
