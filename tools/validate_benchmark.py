#!/usr/bin/env python3
"""Validador local del AI Visibility Benchmark (solo lectura: no modifica ningún archivo).

Uso (desde la carpeta del proyecto o indicando su ruta):
    python -B tools/validate_benchmark.py [ruta_proyecto] [--self-test]
    python -B tools/validate_benchmark.py [ruta_proyecto] --history RUN_ID

Comprueba:
  - sintaxis de todos los YAML y ausencia de booleanos implícitos en valores de campos (A1);
  - cabeceras, delimitador y codificación de los CSV contra data_dictionary.yaml;
  - coherencia diccionario <-> scoring.yaml (clases, valores de métricas, desgloses, motivos de partial);
  - estado del proyecto (ready_to_run, producto pendiente, alias de project.yaml, B1);
  - prompts aprobados: formato de id y justificación de recommendation_eligible (R6);
  - cada fila de run_log.csv: valores permitidos, reglas entre campos, campos derivados,
    result_class recalculado, formatos de id y coherencia run_id/round_id/prompt_id/response_file (C4),
    hashes del archivo y del cuerpo, response_text (C5), fuentes oficiales y URL objetivo (C5),
    qc_status frente a review_flags (C5), explicación de 'unclear' (C2);
  - entre filas: duplicados (C4) y regla de primary_run (C4);
  - data/extraction_history.csv: cadena de hashes, versiones y coincidencia con la fila vigente (C3);
  - engine_configuration (P1): claves y valores de engine_configuration_keys, run_started_at frente a run_date,
    búsqueda forzada sin búsqueda observada y, con la configuración congelada, diferencias sin protocol_deviation;
  - source_types = brand_group_other ⇔ dominio de brand.group_domains (P2);
  - data/quality_review.csv (P3/M6): cabecera, valores, claves únicas, run_id evaluable, cita literal de la
    respuesta y afirmaciones LCnn no usables como criterio (legal_claims_matrix.csv);
  - --self-test: recorre en memoria todas las combinaciones de los campos de visibilidad
    y verifica que result_class asigna exactamente una clase a cada una (A2) y que cada fila
    partial tiene exactamente un motivo (R5); prueba filas sintéticas en memoria.
  - --history RUN_ID: muestra las versiones de una fila y los campos que cambiaron en cada una.

Las pruebas de regresión con archivos están en tests/test_benchmark.py y se ejecutan en
carpetas temporales (python -B -m unittest discover -s tests).

Requiere PyYAML (yaml.safe_load). Código de salida 0 = sin errores.
"""
import sys

sys.dont_write_bytecode = True  # importado por otras herramientas: no crear __pycache__

import csv  # noqa: E402
import hashlib  # noqa: E402
import io  # noqa: E402
import itertools  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
from datetime import date  # noqa: E402
from urllib.parse import urlsplit  # noqa: E402

import yaml  # noqa: E402

RESERVED_LIST_TOKENS = {"N/A", "not_assessed", "unclear"}
SEP = " | "
GENESIS = "GENESIS"
HISTORY_FIELD_SEP = "\x1f"
REFERENCE_ID = r"^(?:(?:OS|LC|CR|SC)[0-9]{2}|V-R[0-9]{2}-[0-9]{4})$"   # P3: reference_ids de quality_review.csv
DUPLICATE_REVIEWED = "duplicado_revisado:"
YAML_FILES = ["project.yaml", "config/taxonomy.yaml", "config/scoring.yaml",
              "config/data_dictionary.yaml", "prompts/prompts.yaml"]


class Report:
    def __init__(self):
        self.errors, self.warnings, self.ok = [], [], []

    def err(self, msg):
        self.errors.append(msg)

    def warn(self, msg):
        self.warnings.append(msg)

    def good(self, msg):
        self.ok.append(msg)


# --------------------------------------------------------------------------- utilidades

def load_yaml(path, rep):
    try:
        with open(path, encoding="utf-8") as fh:
            data = yaml.safe_load(fh)
        rep.good(f"YAML válido: {path}")
        return data
    except Exception as exc:  # noqa: BLE001
        rep.err(f"YAML inválido: {path}: {exc}")
        return None


def load_config(root, rep):
    """Carga los YAML del proyecto. Devuelve None si alguno no es válido."""
    ymls = {rel: load_yaml(os.path.join(root, rel), rep) for rel in YAML_FILES}
    if any(v is None for v in ymls.values()):
        return None
    return {
        "root": root,
        "project": ymls["project.yaml"],
        "taxonomy": ymls["config/taxonomy.yaml"],
        "scoring": ymls["config/scoring.yaml"],
        "dictionary": ymls["config/data_dictionary.yaml"],
        "prompts": ymls["prompts/prompts.yaml"],
    }


def find_implicit_bools(node, path, rep, file_label):
    """A1: ningún valor permitido de un campo puede haberse convertido en bool."""
    if isinstance(node, dict):
        for key, val in node.items():
            if key in ("allowed_values", "allowed_tokens", "item_allowed_values",
                       "in", "not_in", "numerator_values", "denominator_values", "contains"):
                for item in val if isinstance(val, list) else [val]:
                    if isinstance(item, bool) or item is None:
                        rep.err(f"A1 {file_label}: valor no-cadena {item!r} en {path}.{key}")
            if isinstance(key, bool):
                rep.err(f"A1 {file_label}: clave convertida en booleano en {path}")
            find_implicit_bools(val, f"{path}.{key}", rep, file_label)
    elif isinstance(node, list):
        for i, item in enumerate(node):
            find_implicit_bools(item, f"{path}[{i}]", rep, file_label)


def split_multi(value):
    return [v.strip() for v in value.split("|")] if value else []


def is_list_value(value):
    return value not in RESERVED_LIST_TOKENS and value != "" and len(split_multi(value)) > 0


def is_integer(value):
    return bool(re.fullmatch(r"[1-9][0-9]*", value or ""))


def eval_cond(cond, row):
    if "any" in cond:
        return any(eval_cond(c, row) for c in cond["any"])
    if "all" in cond:
        return all(eval_cond(c, row) for c in cond["all"])
    if "consistency_violation" in cond:
        return bool(row.get("__violations__")) == cond["consistency_violation"]
    value = row.get(cond["field"], "")
    if "in" in cond:
        return value in cond["in"]
    if "not_in" in cond:
        return value not in cond["not_in"]
    if "is_list" in cond:
        return is_list_value(value) == cond["is_list"]
    if "is_integer" in cond:
        return is_integer(value) == cond["is_integer"]
    if "is_url" in cond:
        return bool(re.match(r"https?://", value)) == cond["is_url"]
    if "contains" in cond:
        return is_list_value(value) and cond["contains"] in split_multi(value)
    raise ValueError(f"condición desconocida: {cond}")


def derive_citation_without_mention(row):
    m, c = row.get("mentioned_brand"), row.get("cited_brand_domain")
    if "not_assessed" in (m, c):
        return "not_assessed"
    if "unclear" in (m, c):
        return "unclear"
    return "yes" if (m == "no" and c == "yes") else "no"


def check_cross_rules(row, rules):
    violations = []
    for rule in rules:
        if eval_cond(rule["if"], row) and not eval_cond(rule["then"], row):
            violations.append(rule["id"])
    return violations


def classify(row, criteria):
    for rule in sorted(criteria["rules"], key=lambda r: r["order"]):
        if eval_cond(rule["match"], row):
            return rule["class"]
    return None


def partial_reasons_for(row, scoring):
    """R5: motivos (de scoring.yaml → partial_reasons) que cumple una fila partial."""
    return [r["reason"] for r in scoring.get("partial_reasons", []) if eval_cond(r["match"], row)]


def domain_of(url):
    m = re.match(r"https?://([^/?#]+)", url)
    host = (m.group(1) if m else url).lower()
    return host[4:] if host.startswith("www.") else host


def belongs(domain, owned):
    return any(domain == d or domain.endswith("." + d) for d in owned)


def normalize_url(url, tracking_params):
    """R1: normalización de data_dictionary.yaml → url_normalization (solo para comparar)."""
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    if parts.port:
        host = f"{host}:{parts.port}"
    kept = []
    for pair in parts.query.split("&") if parts.query else []:
        name = pair.split("=", 1)[0]
        tracking = any(name.startswith(t[:-1]) if t.endswith("*") else name == t
                       for t in tracking_params)
        if not tracking:
            kept.append(pair)
    path = parts.path.rstrip("/")
    query = "&".join(kept)
    return f"{host}{path}" + (f"?{query}" if query else "")


def normalize_body(text):
    """C4: quitar BOM, unificar saltos de línea y eliminar líneas en blanco en los extremos."""
    text = text.lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines)


def extract_body(text, markers):
    """Devuelve (cuerpo, error). El cuerpo está entre las líneas de los marcadores."""
    lines = text.lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    starts = [i for i, ln in enumerate(lines) if ln.strip() == markers["start_marker"]]
    ends = [i for i, ln in enumerate(lines) if ln.strip() == markers["end_marker"]]
    if len(starts) != 1 or len(ends) != 1:
        return None, (f"marcadores de respuesta: se esperaba uno de inicio y uno de fin "
                      f"(hay {len(starts)} y {len(ends)})")
    if ends[0] < starts[0]:
        return None, "el marcador de fin está antes que el de inicio"
    return "\n".join(lines[starts[0] + 1:ends[0]]), None


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def parse_header_fields(text):
    """Valores de la tabla de cabecera de un response_file (| campo | valor |)."""
    fields = {}
    for line in text.replace("\r\n", "\n").split("\n"):
        m = re.match(r"^\|\s*(run_id|round_id|prompt_id|prompt_version)\s*\|\s*(.*?)\s*\|\s*$", line)
        if m and m.group(1) not in fields:
            fields[m.group(1)] = m.group(2).strip("` ")
    return fields


def parse_engine_config(value):
    out = {}
    for part in (value or "").split(";"):
        if "=" in part:
            key, val = part.split("=", 1)
            out[key.strip()] = val.strip()
    return out


def read_response_file(root, rel, markers):
    """Lee un response_file y devuelve dict con sha, cuerpo normalizado y cabecera, o error."""
    path = os.path.join(root, rel)
    if not os.path.isfile(path):
        return {"error": f"response_file no existe: {rel}"}
    with open(path, "rb") as fh:
        raw = fh.read()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        return {"error": f"response_file no es UTF-8: {rel} ({exc})"}
    body, error = extract_body(text, markers)
    info = {"sha256": hashlib.sha256(raw).hexdigest(), "header": parse_header_fields(text)}
    if error:
        info["body_error"] = f"{rel}: {error}"
    else:
        info["body"] = normalize_body(body)
        info["body_sha256"] = sha256_text(info["body"])
    return info


def snapshot_json(row, names, excludes):
    return json.dumps({n: row[n] for n in names if n not in excludes},
                      ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def history_entry_hash(values):
    return sha256_text(HISTORY_FIELD_SEP.join(values))


def read_csv(path, rep):
    if not os.path.isfile(path):
        rep.err(f"{path}: no existe")
        return None, None
    with open(path, "rb") as fh:
        raw = fh.read()
    if raw.startswith(b"\xef\xbb\xbf"):
        rep.err(f"{path}: tiene BOM UTF-8 (formato canónico: UTF-8 sin BOM)")
        raw = raw[3:]
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        rep.err(f"{path}: no es UTF-8 válido ({exc})")
        return None, None
    first = text.splitlines()[0] if text else ""
    if ";" in first and "," not in first:
        rep.err(f"{path}: la cabecera usa ';' (probable exportación de Excel); el delimitador canónico es ','")
        return None, None
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=",")
    rows = list(reader)
    return (rows[0] if rows else []), rows[1:]


def validate_value(col, value, rep, where, formats):
    ctype = col["type"]
    name = col["name"]
    if value == "":
        rep.err(f"{where}: {name} vacío (no se admiten celdas vacías)")
        return
    tokens = col.get("allowed_tokens", [])
    if ctype == "enum":
        if value not in col["allowed_values"]:
            rep.err(f"{where}: {name}={value!r} no está en {col['allowed_values']}")
    elif ctype == "integer":
        if not re.fullmatch(r"[0-9]+", value):
            rep.err(f"{where}: {name}={value!r} no es entero")
    elif ctype == "integer_or_token":
        if value not in tokens and not is_integer(value):
            rep.err(f"{where}: {name}={value!r} no es entero positivo ni {tokens}")
    elif ctype == "date":
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            rep.err(f"{where}: {name}={value!r} no es YYYY-MM-DD")
    elif ctype == "date_or_token":
        if value not in tokens and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            rep.err(f"{where}: {name}={value!r} no es fecha ni {tokens}")
    elif ctype == "datetime_utc":
        if not re.fullmatch(formats["datetime_utc"], value):
            rep.err(f"{where}: {name}={value!r} no es YYYY-MM-DDTHH:MM:SSZ")
    elif ctype == "url_or_token":
        if value not in tokens and not re.match(r"https?://", value):
            rep.err(f"{where}: {name}={value!r} no es URL ni {tokens}")
    elif ctype == "multi_value":
        if value not in tokens:
            items = split_multi(value)
            if any(i == "" or i in RESERVED_LIST_TOKENS for i in items):
                rep.err(f"{where}: {name} mezcla tokens reservados o elementos vacíos: {value!r}")
            if "item_allowed_values" in col:
                bad = [i for i in items if i not in col["item_allowed_values"]]
                if bad:
                    rep.err(f"{where}: {name} con valores no permitidos {bad}")
    # string, string_or_token: cualquier texto no vacío


# --------------------------------------------------------------------------- filas

def validate_rows(rows, header, cfg, rep, check_files=True):
    """Valida las filas de run_log.csv (por fila y entre filas). Devuelve las filas como dict."""
    dictionary, scoring, project = cfg["dictionary"], cfg["scoring"], cfg["project"]
    root = cfg["root"]
    cols = dictionary["run_log_columns"]
    formats = dictionary["id_formats"]
    markers = dictionary["response_body"]
    tracking = dictionary["url_normalization"]["tracking_params"]
    owned = project["brand"]["owned_domains"]
    group = project["brand"].get("group_domains") or []
    official_types = set(cfg["taxonomy"]["source_types"]["groups"]["official"])
    parsed = []
    seen = set()
    for n, values in enumerate(rows, start=2):
        where = f"run_log.csv línea {n}"
        if len(values) != len(header):
            rep.err(f"{where}: {len(values)} celdas, se esperaban {len(header)}")
            continue
        row = dict(zip(header, values))
        row["__line__"] = n
        parsed.append(row)
        if row["run_id"] in seen:
            rep.err(f"{where}: run_id duplicado {row['run_id']}")
        seen.add(row["run_id"])
        for col in cols:
            validate_value(col, row[col["name"]], rep, where, formats)

        # --- C4: formatos y coherencia de identificadores ---
        if not re.fullmatch(formats["round_id"], row["round_id"]):
            rep.err(f"{where}: round_id={row['round_id']!r} no cumple {formats['round_id']}")
        if not re.fullmatch(formats["prompt_id"], row["prompt_id"]):
            rep.err(f"{where}: prompt_id={row['prompt_id']!r} no cumple {formats['prompt_id']}")
        m = re.fullmatch(formats["run_id"], row["run_id"])
        if not m:
            rep.err(f"{where}: run_id={row['run_id']!r} no cumple el formato R{{ronda}}-{{prompt_id}}-{{nn}}")
        else:
            row["__run_number__"] = int(m.group("run_number"))
            if m.group("round_id") != row["round_id"] or m.group("prompt_id") != row["prompt_id"]:
                rep.err(f"{where}: run_id {row['run_id']} no coincide con round_id={row['round_id']} "
                        f"y prompt_id={row['prompt_id']}")
        if row["record_version"].isdigit() and int(row["record_version"]) < 1:
            rep.err(f"{where}: record_version debe ser ≥ 1")
        if row["response_file"] != "N/A":
            mf = re.fullmatch(formats["response_file"], row["response_file"])
            if not mf:
                rep.err(f"{where}: response_file={row['response_file']!r} no sigue "
                        "data/responses/{round_id}/{run_id}[_vN].md")
            elif mf.group("round_id") != row["round_id"] or mf.group("run_id") != row["run_id"]:
                rep.err(f"{where}: response_file {row['response_file']} no corresponde a "
                        f"{row['round_id']}/{row['run_id']}")
        elif row["response_text"] != "N/A":
            rep.err(f"{where}: response_text debe ser N/A si no hay response_file")
        for fld in ("response_sha256", "response_body_sha256"):
            if row[fld] != "N/A" and not re.fullmatch(formats["sha256"], row[fld]):
                rep.err(f"{where}: {fld} no es un SHA-256 hex en minúsculas")

        # --- reglas entre campos ---
        violations = check_cross_rules(row, dictionary["cross_field_rules"])
        for v in violations:
            rep.err(f"{where}: incumple {v}")
        row["__violations__"] = violations
        if row["brand_citation_without_mention"] != derive_citation_without_mention(row):
            rep.err(f"{where}: brand_citation_without_mention no coincide con su derivación")

        # --- citas, fuentes y URL objetivo ---
        urls = split_multi(row["cited_urls"]) if is_list_value(row["cited_urls"]) else []
        if urls:
            for fld in ("cited_domains", "source_types"):
                if is_list_value(row[fld]) and len(split_multi(row[fld])) != len(urls):
                    rep.err(f"{where}: {fld} no tiene un elemento por URL")
            if is_list_value(row["brand_url_cited"]):
                missing = [u for u in split_multi(row["brand_url_cited"]) if u not in urls]
                if missing:
                    rep.err(f"{where}: brand_url_cited no está en cited_urls: {missing}")
            if row["cited_brand_domain"] in ("yes", "no"):
                has = any(belongs(domain_of(u), owned) for u in urls)
                if has != (row["cited_brand_domain"] == "yes"):
                    rep.err(f"{where}: cited_brand_domain no coincide con cited_urls/owned_domains")
            types = split_multi(row["source_types"]) if is_list_value(row["source_types"]) else []
            if len(types) == len(urls):
                for u, t in zip(urls, types):
                    if belongs(domain_of(u), owned) != (t == "official_brand"):
                        rep.err(f"{where}: source_type {t!r} incoherente con la URL {u} "
                                "(official_brand ⇔ dominio propio de Client A)")
                    if belongs(domain_of(u), group) != (t == "brand_group_other"):
                        rep.err(f"{where}: source_type {t!r} incoherente con la URL {u} "
                                "(brand_group_other ⇔ dominio de brand.group_domains, P2)")
            if types:
                has_official = any(t in official_types for t in types)
                osp = row["official_source_present"]
                if has_official and osp != "yes":
                    rep.err(f"{where}: official_source_present={osp} pero source_types contiene una fuente oficial")
                if not has_official and osp == "yes":
                    rep.err(f"{where}: official_source_present=yes sin ninguna fuente oficial en source_types")
        if row["target_url_status_at_run"] == "validated" and row["target_url_cited"] in ("yes", "no", "unclear") \
                and re.match(r"https?://", row["target_url_at_run"]):
            target = normalize_url(row["target_url_at_run"], tracking)
            match = any(normalize_url(u, tracking) == target for u in urls)
            if match and row["target_url_cited"] != "yes":
                rep.err(f"{where}: target_url_cited={row['target_url_cited']} pero la URL objetivo está en "
                        "cited_urls (tras normalizar)")
            if not match and row["target_url_cited"] == "yes":
                rep.err(f"{where}: target_url_cited=yes pero ninguna URL de cited_urls coincide con la URL objetivo")

        if is_list_value(row["competitors_recommended"]):
            extra = set(split_multi(row["competitors_recommended"])) - set(
                split_multi(row["competitors_mentioned"]) if is_list_value(row["competitors_mentioned"]) else [])
            if extra:
                rep.err(f"{where}: recomendados que no están en competitors_mentioned: {sorted(extra)}")

        # --- C2: unclear explicado ---
        unclear_fields = [c["name"] for c in cols if row.get(c["name"]) == "unclear"]
        if unclear_fields and row["notes"] == "N/A" and row["review_flags"] == "none":
            rep.err(f"{where}: {', '.join(unclear_fields)} = unclear sin explicación en notes ni review_flags")

        # --- clasificación y QC (C5) ---
        expected = classify(row, scoring["result_class_criteria"])
        if expected is None:
            rep.err(f"{where}: ninguna regla de result_class se cumple")
        elif row["result_class"] != expected:
            rep.err(f"{where}: result_class={row['result_class']} pero las reglas dan {expected}")
        if row["result_class"] == "needs_review" and row["qc_status"] == "passed":
            rep.err(f"{where}: needs_review no puede tener qc_status=passed")
        if row["qc_status"] == "passed" and row["review_flags"] != "none":
            rep.err(f"{where}: qc_status=passed con review_flags abiertos ({row['review_flags']})")
        check_engine_configuration(row, cfg, rep, where)

        # --- archivos: hashes, cuerpo, response_text y cabecera ---
        if check_files and row["response_file"] != "N/A":
            info = read_response_file(root, row["response_file"], markers)
            if "error" in info:
                rep.err(f"{where}: {info['error']}")
                continue
            if info["sha256"] != row["response_sha256"]:
                rep.err(f"{where}: response_sha256 no coincide con {row['response_file']}")
            if "body_error" in info:
                rep.err(f"{where}: {info['body_error']}")
            else:
                if info["body_sha256"] != row["response_body_sha256"]:
                    rep.err(f"{where}: response_body_sha256 no coincide con el cuerpo de {row['response_file']}")
                if normalize_body(row["response_text"]) != info["body"]:
                    rep.err(f"{where}: response_text no coincide con la respuesta original de {row['response_file']}")
            for key in ("run_id", "round_id", "prompt_id"):
                declared = info["header"].get(key)
                if declared is None:
                    rep.warn(f"{where}: la cabecera de {row['response_file']} no declara {key}")
                elif declared != row[key]:
                    rep.err(f"{where}: {row['response_file']} declara {key}={declared!r} y la fila {row[key]!r}")

    check_duplicates(parsed, rep)
    check_primary_runs(parsed, rep)
    return parsed


def check_engine_configuration(row, cfg, rep, where):
    """P1: claves de engine_configuration (data_dictionary.yaml → engine_configuration_keys)."""
    spec = cfg["dictionary"]["engine_configuration_keys"]
    formats = cfg["dictionary"]["id_formats"]
    conf = parse_engine_config(row["engine_configuration"])
    missing = [k for k in spec["required"] if k not in conf]
    if missing:
        rep.err(f"{where}: engine_configuration sin las claves {missing} (P1)")
    unknown = [k for k in conf if k not in spec["required"] + spec["optional"]]
    if unknown:
        rep.err(f"{where}: engine_configuration con claves desconocidas {unknown}")
    for key, val in conf.items():
        rule = spec["values"].get(key) or {}
        if val == "":
            rep.err(f"{where}: engine_configuration {key} vacío")
        elif "allowed_values" in rule and val not in rule["allowed_values"]:
            rep.err(f"{where}: engine_configuration {key}={val!r} no está en {rule['allowed_values']}")
        elif rule.get("format") == "datetime_utc" and not re.fullmatch(formats["datetime_utc"], val):
            rep.err(f"{where}: engine_configuration {key}={val!r} no es YYYY-MM-DDTHH:MM:SSZ")
    started = conf.get("run_started_at", "")
    if re.fullmatch(formats["datetime_utc"], started) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", row["run_date"]):
        if (date.fromisoformat(row["run_date"]) - date.fromisoformat(started[:10])).days not in (0, 1):
            rep.err(f"{where}: run_started_at={started} no corresponde a run_date={row['run_date']} "
                    "(la fecha UTC es run_date o el día anterior)")
    deviation = row["protocol_deviation"] != "none"
    if conf.get("web_search_mode") == "forced" and conf.get("web_search") != "on" and not deviation:
        rep.err(f"{where}: búsqueda forzada (web_search_mode=forced) sin búsqueda observada "
                f"(web_search={conf.get('web_search')}) y protocol_deviation=none")
    engine = cfg["project"].get("engine") or {}
    if engine.get("configuration_frozen") and engine.get("frozen_configuration"):
        frozen = parse_engine_config(engine["frozen_configuration"])
        diff = sorted(k for k, v in frozen.items() if k not in spec["per_run_keys"] and conf.get(k) != v)
        if diff and not deviation:
            rep.err(f"{where}: engine_configuration difiere de la configuración congelada en {diff} "
                    "y protocol_deviation=none")


def check_duplicates(rows, rep):
    """C4: duplicados por archivo, hash de archivo y hash de cuerpo. Nunca elimina filas."""
    for field in ("response_file", "response_sha256"):
        groups = {}
        for r in rows:
            if r.get(field, "N/A") != "N/A":
                groups.setdefault(r[field], []).append(r["run_id"])
        for value, ids in groups.items():
            if len(ids) > 1:
                rep.err(f"C4 duplicado: {field} compartido por {', '.join(ids)}")
    by_body = {}
    for r in rows:
        if r.get("response_body_sha256", "N/A") != "N/A":
            by_body.setdefault(r["response_body_sha256"], []).append(r)
    for group in by_body.values():
        for a, b in itertools.combinations(group, 2):
            reviewed = (f"{DUPLICATE_REVIEWED}{b['run_id']}" in a["notes"]
                        or f"{DUPLICATE_REVIEWED}{a['run_id']}" in b["notes"])
            if a["round_id"] != b["round_id"]:
                rep.warn(f"C4 respuesta idéntica en rondas distintas: {a['run_id']} y {b['run_id']}")
                continue
            kind = ("mismo prompt: posible doble registro" if a["prompt_id"] == b["prompt_id"]
                    else "prompts distintos: posible respuesta pegada en el prompt equivocado")
            msg = f"C4 respuesta idéntica en {a['run_id']} y {b['run_id']} ({kind})"
            if reviewed:
                rep.warn(msg + f"; marcada {DUPLICATE_REVIEWED}")
            else:
                rep.err(msg + f". Revisar; si es legítima, anotar '{DUPLICATE_REVIEWED}<run_id>' en notes")


def check_primary_runs(rows, rep):
    """C4: solo la primera ejecución válida de cada prompt y ronda cuenta (primary_run = yes)."""
    groups = {}
    for r in rows:
        groups.setdefault((r["round_id"], r["prompt_id"]), []).append(r)
    for (round_id, prompt_id), group in groups.items():
        candidates = [r for r in group if r["execution_status"] == "completed"
                      and r["run_validity"] in ("valid", "partial") and "__run_number__" in r]
        expected = min(candidates, key=lambda r: r["__run_number__"])["run_id"] if candidates else None
        for r in group:
            want = "yes" if r["run_id"] == expected else "no"
            if r["primary_run"] in ("yes", "no") and r["primary_run"] != want:
                rep.err(f"run_log.csv línea {r['__line__']}: primary_run={r['primary_run']} pero la regla da "
                        f"{want} (primera ejecución válida de {prompt_id} en {round_id}: {expected or 'ninguna'})")
        if len(candidates) > 1:
            rep.warn(f"{round_id} {prompt_id}: {len(candidates)} ejecuciones válidas; solo cuenta {expected} "
                     "(el resto se informa como variabilidad)")


# --------------------------------------------------------------------------- historial (C3)

def validate_history(hist_header, hist_rows, run_rows, cfg, rep):
    dictionary = cfg["dictionary"]
    hist_cols = [c["name"] for c in dictionary["extraction_history_columns"]]
    names = [c["name"] for c in dictionary["run_log_columns"]]
    excludes = set(dictionary["extraction_history"]["snapshot_excludes"])
    change_types = next(c for c in dictionary["extraction_history_columns"]
                        if c["name"] == "change_type")["allowed_values"]
    formats = dictionary["id_formats"]
    if hist_header != hist_cols:
        rep.err("extraction_history.csv: cabecera distinta del diccionario")
        return
    prev_hash = GENESIS
    by_run = {}
    last_time = ""
    for i, values in enumerate(hist_rows, start=1):
        where = f"extraction_history.csv línea {i + 1}"
        if len(values) != len(hist_cols):
            rep.err(f"{where}: {len(values)} celdas, se esperaban {len(hist_cols)}")
            prev_hash = None
            continue
        e = dict(zip(hist_cols, values))
        if e["history_seq"] != str(i):
            rep.err(f"{where}: history_seq={e['history_seq']} (se esperaba {i}; entradas borradas o reordenadas)")
        if prev_hash is not None and e["prev_entry_sha256"] != prev_hash:
            rep.err(f"{where}: prev_entry_sha256 no enlaza con la entrada anterior (historial alterado)")
        if history_entry_hash(values[:-1]) != e["entry_sha256"]:
            rep.err(f"{where}: entry_sha256 no coincide con el contenido (entrada editada)")
        prev_hash = e["entry_sha256"]
        if e["change_type"] not in change_types:
            rep.err(f"{where}: change_type={e['change_type']!r} no permitido")
        if not re.fullmatch(formats["datetime_utc"], e["recorded_at"]):
            rep.err(f"{where}: recorded_at no es YYYY-MM-DDTHH:MM:SSZ")
        elif e["recorded_at"] < last_time:
            rep.err(f"{where}: recorded_at anterior a la entrada previa (el historial solo se añade al final)")
        else:
            last_time = e["recorded_at"]
        try:
            snap = json.loads(e["row_snapshot_json"])
        except json.JSONDecodeError:
            rep.err(f"{where}: row_snapshot_json no es JSON válido")
            continue
        if set(snap) != set(names) - excludes:
            rep.err(f"{where}: row_snapshot_json no tiene exactamente las columnas de run_log (sin {sorted(excludes)})")
            continue
        if snap["run_id"] != e["run_id"] or snap["record_version"] != e["record_version"]:
            rep.err(f"{where}: el snapshot no corresponde a run_id/record_version de la entrada")
        versions = by_run.setdefault(e["run_id"], [])
        expected_version = len(versions) + 1
        if e["record_version"] != str(expected_version):
            rep.err(f"{where}: {e['run_id']} record_version={e['record_version']} (se esperaba {expected_version})")
        if expected_version == 1:
            if e["change_type"] != "created" or e["changed_fields"] != "all":
                rep.err(f"{where}: la versión 1 debe ser change_type=created y changed_fields=all")
        else:
            if e["change_type"] == "created":
                rep.err(f"{where}: change_type=created solo en la versión 1")
            prev = versions[-1]
            diff = sorted(k for k in snap if k not in ("record_version", "record_updated_at")
                          and snap[k] != prev.get(k))
            if set(split_multi(e["changed_fields"])) != set(diff):
                rep.err(f"{where}: changed_fields={e['changed_fields']!r} no coincide con los cambios reales {diff}")
        versions.append(snap)
    current = {r["run_id"]: r for r in run_rows}
    for run_id, versions in by_run.items():
        if run_id not in current:
            rep.err(f"extraction_history.csv: {run_id} tiene historial pero no está en run_log.csv (fila eliminada)")
    for run_id, row in current.items():
        versions = by_run.get(run_id)
        if not versions:
            rep.err(f"run_log.csv: {run_id} sin entradas en extraction_history.csv")
            continue
        last = versions[-1]
        if last["record_version"] != row["record_version"]:
            rep.err(f"run_log.csv: {run_id} record_version={row['record_version']} y el historial llega a "
                    f"{last['record_version']}")
        elif any(last[k] != row[k] for k in last):
            rep.err(f"run_log.csv: {run_id} difiere de su última versión en el historial "
                    "(¿fila editada sin registrar la versión?)")


def history_versions(cfg, run_id, rep):
    """Devuelve [(entrada, snapshot)] de un run_id, en orden (para --history y reconstrucción)."""
    header, rows = read_csv(os.path.join(cfg["root"], cfg["dictionary"]["extraction_history"]["file"]), rep)
    out = []
    for values in rows or []:
        e = dict(zip(header, values))
        if e.get("run_id") == run_id:
            out.append((e, json.loads(e["row_snapshot_json"])))
    return out


# --------------------------------------------------------------------------- configuración

def validate_config(cfg, rep):
    project, taxonomy = cfg["project"], cfg["taxonomy"]
    scoring, dictionary, prompts = cfg["scoring"], cfg["dictionary"], cfg["prompts"]
    root = cfg["root"]
    for rel in ("config/data_dictionary.yaml", "config/scoring.yaml"):
        find_implicit_bools(dictionary if "dictionary" in rel else scoring, rel, rep, rel)

    # --- estado del proyecto ---
    if project.get("ready_to_run") is not False:
        rep.err("project.yaml: ready_to_run debe ser false")
    if project["product_scope"]["status"] != "confirmed":
        rep.good(f"producto/journey: {project['product_scope']['status']} (name={project['product_scope']['name']})")
        if project.get("ready_to_run"):
            rep.err("ready_to_run=true con producto sin confirmar")
    for key in ("planned_prompt_count", "planned_groups", "planned_prompts_per_group"):
        if project.get(key) != project["prompt_design"].get(key):
            rep.err(f"B1 project.yaml: alias {key} difiere de prompt_design.{key}")
    for key in ("ga4_available", "internal_brand_data_available"):
        if project.get(key) != project["data_sources"].get(key):
            rep.err(f"B1 project.yaml: alias {key} difiere de data_sources.{key}")
    owned, group = project["brand"]["owned_domains"], project["brand"].get("group_domains") or []
    overlap = [d for d in group if belongs(d, owned) or any(belongs(o, [d]) for o in owned)]
    if overlap:
        rep.err(f"P2 project.yaml: brand.group_domains se solapa con owned_domains: {overlap}")
    engine = project.get("engine") or {}
    spec = dictionary["engine_configuration_keys"]
    if engine.get("configuration_frozen"):
        frozen = parse_engine_config(engine.get("frozen_configuration") or "")
        needed = [k for k in spec["required"] if k not in spec["per_run_keys"] and k not in frozen]
        if needed:
            rep.err(f"P1 project.yaml: configuration_frozen=true y frozen_configuration sin {needed}")
        for key, want in (engine.get("required_configuration") or {}).items():
            if frozen.get(key) != want:
                rep.err(f"D3 project.yaml: frozen_configuration {key}={frozen.get(key)!r}; se exige {want!r}")
    else:
        rep.good("engine: configuración sin congelar (configuration_frozen=false); R01 no puede empezar (D3)")
    for key, rel in project["paths"].items():
        if not os.path.exists(os.path.join(root, rel)):
            rep.err(f"project.yaml paths.{key}: no existe {rel}")
    if prompts.get("product_scope", {}).get("status") != project["product_scope"]["status"]:
        rep.err("prompts.yaml y project.yaml discrepan en product_scope.status")
    for pr in prompts.get("prompts", []):
        if not isinstance(pr.get("recommendation_eligible"), bool):
            rep.err(f"prompts.yaml: {pr['id']}.recommendation_eligible debe ser booleano de configuración")
        if pr.get("status") == "approved":
            rep.warn(f"prompts.yaml: {pr['id']} está approved")
            if pr.get("example"):
                rep.err(f"prompts.yaml: {pr['id']} es un ejemplo y no puede estar approved")
            if not re.fullmatch(dictionary["id_formats"]["prompt_id"], str(pr["id"])):
                rep.err(f"prompts.yaml: {pr['id']} no cumple el formato de prompt_id")
            if not str(pr.get("recommendation_eligible_basis") or "").strip():
                rep.err(f"prompts.yaml: {pr['id']} aprobado sin recommendation_eligible_basis (R6)")

    # --- coherencia diccionario / scoring / taxonomía ---
    cols = dictionary["run_log_columns"]
    by_name = {c["name"]: c for c in cols}
    names = [c["name"] for c in cols]
    if len(names) != len(set(names)):
        rep.err("data_dictionary: nombres de columna duplicados")
    classes = [r["class"] for r in scoring["result_class_criteria"]["rules"]]
    if set(classes) != set(by_name["result_class"]["allowed_values"]):
        rep.err(f"result_class: scoring {sorted(classes)} ≠ diccionario {sorted(by_name['result_class']['allowed_values'])}")
    else:
        rep.good("result_class: clases de scoring.yaml = allowed_values del diccionario")
    groups = taxonomy["source_types"]["groups"]
    grouped = [t for g in groups.values() for t in g]
    if len(grouped) != len(set(grouped)):
        rep.err("taxonomy.yaml: un tipo de fuente está en más de un grupo")
    if set(by_name["source_types"]["item_allowed_values"]) != set(
            k for k in taxonomy["source_types"] if k not in ("groups", "pending_note")):
        rep.err("source_types: diccionario y taxonomy.yaml discrepan")
    if by_name["intent"]["allowed_values"] != list(taxonomy["intents"]):
        rep.err("intent: diccionario y taxonomy.yaml discrepan")
    for pattern in dictionary["id_formats"].values():
        if pattern.startswith("^"):
            try:
                re.compile(pattern)
            except re.error as exc:
                rep.err(f"id_formats: expresión inválida {pattern!r}: {exc}")

    errors_before = len(rep.errors)

    def allowed(col):
        return set(col.get("allowed_values", [])) | set(col.get("allowed_tokens", []))

    def check_values(field, values, label):
        if field not in by_name:
            rep.err(f"{label}: campo desconocido {field}")
            return
        col = by_name[field]
        for v in values:
            if v == "<lista>" and col["type"] == "multi_value":
                continue
            if v not in allowed(col):
                rep.err(f"{label}: valor {v!r} no permitido para {field}")

    def walk_conditions(cond, label):
        if "any" in cond or "all" in cond:
            for c in cond.get("any", []) + cond.get("all", []):
                walk_conditions(c, label)
        elif "field" in cond:
            check_values(cond["field"], cond.get("in", []) + cond.get("not_in", []), label)
            if "contains" in cond:
                col = by_name.get(cond["field"], {})
                if cond["contains"] not in col.get("item_allowed_values", []):
                    rep.err(f"{label}: contains {cond['contains']!r} no es un elemento permitido de {cond['field']}")

    for mname, m in scoring["metrics"].items():
        check_values(m["field"], m["numerator_values"] + m["denominator_values"], f"metric {mname}")
        if not set(m["numerator_values"]) <= set(m["denominator_values"]):
            rep.err(f"metric {mname}: numerador no contenido en denominador")
        if "filter" in m:
            walk_conditions(m["filter"], f"metric {mname} filter")
        for bname, b in (m.get("breakdown") or {}).items():
            if not isinstance(b, dict) or "match" not in b:
                rep.err(f"metric {mname}: breakdown {bname} debe tener 'match' (definición operativa)")
            else:
                walk_conditions(b["match"], f"metric {mname} breakdown {bname}")
    for c in scoring["base_eligibility"]["conditions"]:
        if "in" in c or "not_in" in c:
            walk_conditions(c, "base_eligibility")
    for r in scoring["result_class_criteria"]["rules"]:
        walk_conditions(r["match"], f"result_class {r['class']}")
    for r in scoring.get("partial_reasons", []):
        walk_conditions(r["match"], f"partial_reasons {r['reason']}")
    for sname, seg in scoring["segmentations"].items():
        metrics = seg.get("metrics")
        if isinstance(metrics, list):
            unknown = [x for x in metrics if x not in scoring["metrics"]]
            if unknown:
                rep.err(f"segmentación {sname}: métricas desconocidas {unknown}")
        if "group_by" in seg and seg["group_by"] not in by_name:
            rep.err(f"segmentación {sname}: campo desconocido {seg['group_by']}")
    for r in dictionary["cross_field_rules"]:
        walk_conditions(r["if"], r["id"])
        walk_conditions(r["then"], r["id"])
    if len(rep.errors) == errors_before:
        rep.good("métricas, desgloses, elegibilidad, result_class, partial_reasons y reglas CF solo usan "
                 "valores del diccionario")


# --------------------------------------------------------------------------- calidad Q1-Q9 (P3 / M6)

def squash(text):
    return " ".join((text or "").split())


def load_legal_claims(root, rel):
    path = os.path.join(root, rel)
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8", newline="") as fh:
        return {r["claim_id"]: r for r in csv.DictReader(fh)}


def validate_quality_review(cfg, run_rows, rep):
    """P3: data/quality_review.csv, una fila por criterio Q evaluado en una ejecución."""
    dictionary, root = cfg["dictionary"], cfg["root"]
    spec = dictionary["quality_review"]
    cols = dictionary["quality_review_columns"]
    names = [c["name"] for c in cols]
    formats = dictionary["id_formats"]
    header, rows = read_csv(os.path.join(root, spec["file"]), rep)
    if header is None:
        return
    if header != names:
        rep.err(f"{spec['file']}: cabecera distinta del diccionario")
        return
    rep.good(f"{spec['file']}: cabecera = diccionario ({len(names)} columnas), {len(rows)} filas")
    runs = {r["run_id"]: r for r in run_rows}
    prompts = {str(p["id"]): p for p in cfg["prompts"].get("prompts", [])}
    claims = load_legal_claims(root, spec["legal_claims_file"])
    seen_ids, seen_keys = set(), set()
    for n, values in enumerate(rows, start=2):
        where = f"quality_review.csv línea {n}"
        if len(values) != len(names):
            rep.err(f"{where}: {len(values)} celdas, se esperaban {len(names)}")
            continue
        q = dict(zip(names, values))
        for col in cols:
            validate_value(col, q[col["name"]], rep, where, formats)
        m = re.fullmatch(formats["quality_review_id"], q["review_id"])
        if not m:
            rep.err(f"{where}: review_id={q['review_id']!r} no cumple QR-{{round_id}}-{{nnnn}}")
        if q["review_id"] in seen_ids:
            rep.err(f"{where}: review_id duplicado {q['review_id']}")
        seen_ids.add(q["review_id"])
        key = (q["run_id"], q["criterion_id"])
        if key in seen_keys:
            rep.err(f"{where}: {q['criterion_id']} ya está evaluado para {q['run_id']} (clave run_id + criterion_id)")
        seen_keys.add(key)
        run = runs.get(q["run_id"])
        if run is None:
            rep.err(f"{where}: run_id {q['run_id']} no existe en run_log.csv")
            continue
        if m and m.group("round_id") != run["round_id"]:
            rep.err(f"{where}: review_id {q['review_id']} no es de la ronda {run['round_id']}")
        if not (run["execution_status"] == "completed" and run["run_validity"] != "invalid"
                and run["extraction_status"] == "extracted"):
            rep.err(f"{where}: {q['run_id']} no es evaluable (execution_status={run['execution_status']}, "
                    f"run_validity={run['run_validity']}, extraction_status={run['extraction_status']})")
        prompt = prompts.get(run["prompt_id"])
        if prompt is not None and q["criterion_id"] not in (prompt.get("quality_criteria") or []):
            rep.warn(f"{where}: {q['criterion_id']} no está en quality_criteria de {run['prompt_id']} (criterio fuera del diseño)")
        result = q["result"]
        if q["evidence_quote"] != "N/A":
            if squash(q["evidence_quote"]) not in squash(run["response_text"]):
                rep.err(f"{where}: evidence_quote no aparece literalmente en la respuesta de {q['run_id']}")
        elif result in ("cumple", "parcial"):
            rep.err(f"{where}: result={result} exige evidence_quote (cita literal de la respuesta)")
        elif result == "no_cumple" and q["notes"] == "N/A":
            rep.err(f"{where}: no_cumple sin evidence_quote exige explicar la ausencia en notes")
        refs = split_multi(q["reference_ids"]) if q["reference_ids"] != "N/A" else []
        bad = [r for r in refs if not re.fullmatch(REFERENCE_ID, r)]
        if bad:
            rep.err(f"{where}: reference_ids con formato no válido {bad} (OSnn, LCnn, CRnn, SCnn o V-Rnn-nnnn)")
        lcs = [r for r in refs if r.startswith("LC")]
        if lcs and claims is None:
            rep.err(f"{where}: no existe {spec['legal_claims_file']} para comprobar {lcs}")
        elif lcs:
            unknown = [r for r in lcs if r not in claims]
            if unknown:
                rep.err(f"{where}: {unknown} no existen en {spec['legal_claims_file']}")
            unusable = [r for r in lcs if r in claims and claims[r].get("usable_as_accuracy_criterion") != "si"]
            if unusable and result not in ("no_verificable", "no_aplica"):
                rep.err(f"{where}: {unusable} no se pueden usar como criterio de exactitud "
                        f"(usable_as_accuracy_criterion=no): result debe ser no_verificable, no {result}")
        if (q["owner_review"] == "pending") != (q["owner_reviewed_at"] == "N/A"):
            rep.err(f"{where}: owner_review=pending ⇔ owner_reviewed_at=N/A")


# --------------------------------------------------------------------------- proyecto completo

def validate_project(root, self_test_flag=False):
    rep = Report()
    cfg = load_config(root, rep)
    if cfg is None:
        return rep, None, []
    validate_config(cfg, rep)
    dictionary = cfg["dictionary"]
    names = [c["name"] for c in dictionary["run_log_columns"]]

    header, rows = read_csv(os.path.join(root, "data/run_log_template.csv"), rep)
    if header is not None:
        if header == names:
            rep.good(f"run_log_template.csv: cabecera = diccionario ({len(names)} columnas)")
        else:
            rep.err("run_log_template.csv: cabecera distinta del diccionario")
        if rows:
            rep.err("run_log_template.csv: contiene filas de datos")
    run_rows = []
    header, rows = read_csv(os.path.join(root, "data/run_log.csv"), rep)
    if header is not None:
        if header == names:
            rep.good(f"run_log.csv: cabecera = diccionario ({len(names)} columnas)")
            rep.good(f"run_log.csv: {len(rows)} filas de datos")
            run_rows = validate_rows(rows, header, cfg, rep)
        else:
            rep.err("run_log.csv: cabecera distinta del diccionario; no se validan las filas")
    hist_header, hist_rows = read_csv(os.path.join(root, dictionary["extraction_history"]["file"]), rep)
    if hist_header is not None:
        if hist_header == [c["name"] for c in dictionary["extraction_history_columns"]]:
            rep.good(f"extraction_history.csv: cabecera = diccionario, {len(hist_rows)} entradas")
        validate_history(hist_header, hist_rows, run_rows, cfg, rep)
    validate_quality_review(cfg, run_rows, rep)
    sv_names = [c["name"] for c in dictionary["source_validation_columns"]]
    header, rows = read_csv(os.path.join(root, "data/source_validation_template.csv"), rep)
    if header is not None:
        if header == sv_names:
            rep.good(f"source_validation_template.csv: cabecera = diccionario ({len(sv_names)} columnas)")
        else:
            rep.err("source_validation_template.csv: cabecera distinta del diccionario")

    if self_test_flag:
        self_test(cfg, rep)
    return rep, cfg, run_rows


# --------------------------------------------------------------------------- self-test (en memoria)

SYNTHETIC_ENGINE_CONFIGURATION = ("plan=Go; model=not_recorded; web_search_mode=not_verified; web_search=not_verified; "
                                  "run_started_at=1999-12-31T23:30:00Z; ui_language=es; memory=not_verified; "
                                  "custom_instructions=not_verified")


def synthetic_base_row(names):
    """Fila coherente mínima (en memoria, nunca se escribe): ejecución válida sin visibilidad."""
    row = {n: "N/A" for n in names}
    row.update({
        "run_id": "R99-G9-999-01", "experiment_version": "0.3.0", "round_id": "R99",
        "catalog_version": "0.0.0", "prompt_id": "G9-999", "prompt_version": "1",
        "prompt_text": "texto sintético", "run_date": "2000-01-01", "engine": "ChatGPT Go",
        "engine_configuration": SYNTHETIC_ENGINE_CONFIGURATION, "chat_mode": "temporary_new_chat",
        "browser_mode": "not_recorded", "locale": "es-ES", "product_area": "test",
        "intent": "category", "geo_pillar_primary": "entity", "brand_mode": "non_branded",
        "recommendation_eligible": "no", "target_url_status_at_run": "not_applicable",
        "execution_status": "completed", "run_validity": "valid", "primary_run": "yes",
        "response_file": "data/responses/R99/R99-G9-999-01.md", "response_sha256": "0" * 64,
        "response_body_sha256": "1" * 64, "response_text": "texto sintético",
        "extraction_status": "extracted", "qc_status": "passed",
        "record_version": "1", "record_updated_at": "2000-01-01T00:00:00Z",
        "mentioned_brand": "no", "cited_brand_domain": "no", "brand_citation_without_mention": "no",
        "official_source_present": "no", "result_class": "visibility_loss",
        "verifiable_claims_present": "no", "protocol_deviation": "none", "review_flags": "none",
    })
    return row


NOT_ASSESSED_CONTENT = {
    # C1: campos de contenido no evaluados en filas fallidas, incompletas o pendientes
    "mentioned_brand": "not_assessed", "cited_brand_domain": "not_assessed",
    "brand_citation_without_mention": "not_assessed", "brand_url_cited": "not_assessed",
    "brand_position": "not_assessed", "brand_position_basis": "not_assessed",
    "competitors_mentioned": "not_assessed", "competitors_recommended": "not_assessed",
    "competitors_recommended_order": "not_assessed", "other_entities_mentioned": "not_assessed",
    "official_source_present": "not_assessed", "cited_domains": "not_assessed",
    "cited_urls": "not_assessed", "source_types": "not_assessed",
    "verifiable_claims_present": "not_assessed", "claim_accuracy": "not_assessed",
    "freshness_risk": "not_assessed",
}


def self_test(cfg, rep):
    """A2 y R5: todas las combinaciones de los campos que deciden result_class."""
    dictionary, scoring = cfg["dictionary"], cfg["scoring"]
    cols = {c["name"]: c for c in dictionary["run_log_columns"]}
    rules = dictionary["cross_field_rules"]
    criteria = scoring["result_class_criteria"]
    space = {k: cols[k]["allowed_values"] for k in (
        "execution_status", "run_validity", "extraction_status", "mentioned_brand",
        "cited_brand_domain", "recommendation_eligible", "brand_recommended")}
    base = {"chat_mode": "temporary_new_chat", "target_url_status_at_run": "not_applicable",
            "target_url_at_run": "N/A", "target_url_cited": "N/A", "brand_position": "N/A",
            "brand_position_basis": "N/A", "verifiable_claims_present": "no",
            "claim_accuracy": "N/A", "freshness_risk": "N/A", "diagnosis_hypothesis": "N/A",
            "hypothesis_confidence": "N/A", "response_file": "data/responses/R00/x.md",
            "response_sha256": "0" * 64, "response_body_sha256": "1" * 64,
            "competitors_mentioned": "N/A", "competitors_recommended": "N/A",
            "competitors_recommended_order": "N/A", "official_source_present": "no",
            "primary_run": "no", "qc_status": "pending"}
    keys = list(space)
    counts, unclassified, partial_rows = {}, 0, 0
    for combo in itertools.product(*(space[k] for k in keys)):
        row = dict(base, **dict(zip(keys, combo)))
        row["brand_url_cited"] = "https://www.client-a.example/x" if row["cited_brand_domain"] == "yes" else "N/A"
        row["cited_urls"] = "https://www.client-a.example/x" if row["cited_brand_domain"] == "yes" else (
            "https://www.regulator-a.example/y" if row["cited_brand_domain"] != "no" else "N/A")
        row["cited_domains"] = "N/A" if row["cited_urls"] == "N/A" else domain_of(row["cited_urls"])
        row["source_types"] = "N/A" if row["cited_urls"] == "N/A" else "official_brand"
        row["__violations__"] = check_cross_rules(row, rules)
        cls = classify(row, criteria)
        if cls is None:
            unclassified += 1
        counts[cls] = counts.get(cls, 0) + 1
        if row["execution_status"] != "completed" and cls != "invalid_run":
            rep.err(f"self-test: ejecución {row['execution_status']} clasificada como {cls}")
        if cls == "visibility_loss" and not (
                row["execution_status"] == "completed" and row["run_validity"] != "invalid"
                and row["mentioned_brand"] == "no" and row["cited_brand_domain"] == "no"
                and not row["__violations__"]):
            rep.err(f"self-test: visibility_loss indebido en {combo}")
        if cls == "citation_only" and derive_citation_without_mention(row) != "yes":
            rep.err(f"self-test: citation_only sin brand_citation_without_mention=yes en {combo}")
        if cls in ("visibility_win", "partial", "citation_only", "visibility_loss") and (
                "not_assessed" in (row["mentioned_brand"], row["cited_brand_domain"])
                or "unclear" in (row["mentioned_brand"], row["cited_brand_domain"])):
            rep.err(f"self-test: clase {cls} con valores no concluyentes en {combo}")
        if cls == "partial":
            partial_rows += 1
            reasons = partial_reasons_for(row, scoring)
            if len(reasons) != 1:
                rep.err(f"self-test: fila partial con {len(reasons)} motivos {reasons} en {combo}")
    total = sum(counts.values())
    if unclassified:
        rep.err(f"self-test: {unclassified}/{total} combinaciones sin clase")
    else:
        rep.good(f"self-test result_class: {total} combinaciones, todas con una clase: "
                 + ", ".join(f"{k}={v}" for k, v in sorted(counts.items(), key=lambda x: str(x[0]))))
        rep.good(f"self-test partial_reasons: {partial_rows} combinaciones partial, cada una con un motivo")
    cases = [
        ("mencionado y citado (no elegible)", dict(mentioned_brand="yes", cited_brand_domain="yes",
         recommendation_eligible="no", brand_recommended="N/A"), "visibility_win"),
        ("mencionado y citado, recomendado", dict(mentioned_brand="yes", cited_brand_domain="yes",
         recommendation_eligible="yes", brand_recommended="yes"), "visibility_win"),
        ("mencionado y citado, no recomendado", dict(mentioned_brand="yes", cited_brand_domain="yes",
         recommendation_eligible="yes", brand_recommended="no"), "partial"),
        ("mencionado sin cita", dict(mentioned_brand="yes", cited_brand_domain="no",
         recommendation_eligible="no", brand_recommended="N/A"), "partial"),
        ("citado sin mención", dict(mentioned_brand="no", cited_brand_domain="yes",
         recommendation_eligible="no", brand_recommended="N/A"), "citation_only"),
        ("ausente en menciones y citas", dict(mentioned_brand="no", cited_brand_domain="no",
         recommendation_eligible="yes", brand_recommended="no"), "visibility_loss"),
        ("ambiguo", dict(mentioned_brand="unclear", cited_brand_domain="no",
         recommendation_eligible="no", brand_recommended="N/A"), "unclear"),
        ("C2 fuente de Client A sin URL", dict(mentioned_brand="yes", cited_brand_domain="unclear",
         recommendation_eligible="no", brand_recommended="N/A"), "unclear"),
        ("ejecución fallida", dict(execution_status="failed", run_validity="invalid",
         extraction_status="not_applicable", mentioned_brand="not_assessed", cited_brand_domain="not_assessed",
         recommendation_eligible="no", brand_recommended="N/A"), "invalid_run"),
        ("respuesta incompleta", dict(execution_status="incomplete", run_validity="invalid",
         extraction_status="not_applicable", mentioned_brand="not_assessed", cited_brand_domain="not_assessed",
         recommendation_eligible="no", brand_recommended="N/A"), "invalid_run"),
        ("no evaluado", dict(extraction_status="pending", mentioned_brand="not_assessed",
         cited_brand_domain="not_assessed", recommendation_eligible="no", brand_recommended="N/A"), "not_assessed"),
        ("contradictorio: no mencionado pero recomendado", dict(mentioned_brand="no",
         cited_brand_domain="no", recommendation_eligible="yes", brand_recommended="yes"), "needs_review"),
        ("contradictorio: no elegible con recomendación", dict(mentioned_brand="yes",
         cited_brand_domain="yes", recommendation_eligible="no", brand_recommended="yes"), "needs_review"),
    ]
    for label, over, expected in cases:
        row = dict(base, execution_status="completed", run_validity="valid", extraction_status="extracted")
        row.update(over)
        row["brand_url_cited"] = "https://www.client-a.example/x" if row["cited_brand_domain"] == "yes" else "N/A"
        row["cited_urls"] = row["brand_url_cited"]
        row["cited_domains"] = "N/A" if row["cited_urls"] == "N/A" else "client-a.example"
        row["source_types"] = "N/A" if row["cited_urls"] == "N/A" else "official_brand"
        row["official_source_present"] = "yes" if row["cited_urls"] != "N/A" else "no"
        row["__violations__"] = check_cross_rules(row, rules)
        got = classify(row, criteria)
        if got == expected:
            rep.good(f"caso A2 '{label}' → {got}")
        else:
            rep.err(f"caso A2 '{label}': esperado {expected}, obtenido {got} (reglas: {row['__violations__']})")
    synthetic_row_tests(cfg, rep)


def synthetic_row_tests(cfg, rep):
    """Filas sintéticas EN MEMORIA (nunca se escriben) para probar la validación por fila."""
    names = [c["name"] for c in cfg["dictionary"]["run_log_columns"]]
    good = synthetic_base_row(names)
    failed = dict(NOT_ASSESSED_CONTENT, execution_status="failed", run_validity="invalid",
                  extraction_status="not_applicable", primary_run="no", response_file="N/A",
                  response_sha256="N/A", response_body_sha256="N/A", response_text="N/A",
                  result_class="invalid_run")
    pending = dict(NOT_ASSESSED_CONTENT, extraction_status="pending", qc_status="pending",
                   result_class="not_assessed")
    incomplete = dict(NOT_ASSESSED_CONTENT, execution_status="incomplete", run_validity="invalid",
                      extraction_status="not_applicable", primary_run="no", result_class="invalid_run")
    brand = {"cited_urls": "https://www.client-a.example/a?utm_source=chatgpt.com", "cited_domains": "client-a.example",
            "source_types": "official_brand", "cited_brand_domain": "yes", "official_source_present": "yes",
            "brand_url_cited": "https://www.client-a.example/a?utm_source=chatgpt.com",
            "brand_citation_without_mention": "yes", "result_class": "citation_only",
            "target_url_status_at_run": "validated", "target_url_at_run": "https://client-a.example/a/"}
    tests = [
        ("fila coherente", {}, []),
        ("C1 fallida canónica (elegible=no, URL no validada)", failed, []),
        ("C1 fallida canónica en prompt elegible", dict(failed, recommendation_eligible="yes",
                                                        brand_recommended="not_assessed"), []),
        ("C1 pendiente de extracción canónica", pending, []),
        ("C1 incompleta canónica", incomplete, []),
        ("C1 incompleta con lo observado en 'no'", dict(incomplete, mentioned_brand="no", cited_brand_domain="no",
                                                        brand_citation_without_mention="no"), ["CF30", "CF31"]),
        ("C1 fallida con brand_recommended not_assessed en prompt no elegible",
         dict(failed, brand_recommended="not_assessed"), ["CF05"]),
        ("C2 fuente de Client A sin URL = unclear explicado", {"cited_brand_domain": "unclear",
         "brand_citation_without_mention": "unclear", "result_class": "unclear",
         "notes": "La respuesta dice 'según client-a.example' sin enlace."}, []),
        ("C2 unclear sin explicación", {"cited_brand_domain": "unclear", "brand_citation_without_mention": "unclear",
                                        "result_class": "unclear"}, ["sin explicación"]),
        ("C2 cita yes sin URL", {"cited_brand_domain": "yes", "brand_citation_without_mention": "yes",
                                 "result_class": "citation_only"}, ["CF03", "CF20"]),
        ("celda vacía", {"notes": ""}, ["vacío"]),
        ("booleano mal escrito", {"mentioned_brand": "Yes"}, ["mentioned_brand"]),
        ("ejecución fallida marcada como pérdida", {"execution_status": "failed"}, ["CF01", "result_class"]),
        ("N/A en lugar de no", {"cited_brand_domain": "N/A"}, ["cited_brand_domain"]),
        ("posición sin mención", {"brand_position": "2", "brand_position_basis": "ordered_list"}, ["CF08"]),
        ("tipos de fuente desalineados", {"cited_urls": "https://a.es/1 | https://b.es/2",
                                         "cited_domains": "a.es | b.es", "source_types": "media"}, ["source_types"]),
        ("recomendado no mencionado", {"competitors_mentioned": "Competitor X", "competitors_recommended": "Competitor Y",
                                       "competitors_recommended_order": "appearance_order"}, ["competitors_mentioned"]),
        ("needs_review con qc passed", {"recommendation_eligible": "yes", "brand_recommended": "yes",
                                        "result_class": "needs_review"}, ["CF07", "qc_status=passed"]),
        ("C4 run_id con formato inválido", {"run_id": "TEST-0001"}, ["no cumple el formato"]),
        ("C4 run_id de otra ronda", {"run_id": "R98-G9-999-01"}, ["no coincide con round_id"]),
        ("C4 response_file de otra ejecución", {"response_file": "data/responses/R99/R99-G9-999-02.md"},
         ["no corresponde"]),
        ("C4 hash con formato inválido", {"response_sha256": "abc"}, ["SHA-256"]),
        ("C4 primary_run=no en la única ejecución válida", {"primary_run": "no"}, ["primary_run=no"]),
        ("C5 qc passed con review_flags abiertos", {"review_flags": "competidor dudoso: X"}, ["review_flags abiertos"]),
        ("C5 fuente oficial sin URLs", {"official_source_present": "yes"}, ["CF37"]),
        ("C5 fuente oficial no declarada", {"cited_urls": "https://www.regulator-a.example/a", "cited_domains": "regulator-a.example",
                                            "source_types": "regulator_public"}, ["official_source_present=no"]),
        ("C5 official_brand en dominio ajeno", {"cited_urls": "https://www.client-a-group.example/a", "cited_domains": "client-a-group.example",
                                               "source_types": "official_brand", "official_source_present": "yes"},
         ["official_brand"]),
        ("R1/C5 URL objetivo con utm citada → yes", dict(brand, target_url_cited="yes"), []),
        ("R1/C5 URL objetivo con utm marcada no", dict(brand, target_url_cited="no"), ["la URL objetivo está"]),
        ("R1 parámetro de contenido distinto → no", dict(brand, target_url_at_run="https://client-a.example/a?id=2",
                                                         target_url_cited="no"), []),
        ("C5 target yes sin la URL", {"target_url_status_at_run": "validated",
                                      "target_url_at_run": "https://www.client-a.example/x", "target_url_cited": "yes"},
         ["ninguna URL"]),
        ("R3 competidor dudoso = unclear explicado", {"competitors_mentioned": "unclear",
                                                      "notes": "Entidad X: rol dudoso"}, []),
        ("R3 'unclear' dentro de una lista", {"competitors_mentioned": "Competitor X | unclear"}, ["tokens reservados"]),
        ("R3 recomendados con mencionados dudosos", {"competitors_mentioned": "unclear", "notes": "x",
                                                     "competitors_recommended": "Competitor X",
                                                     "competitors_recommended_order": "appearance_order"},
         ["CF39"]),
        ("P1 configuración sin plan ni hora", {"engine_configuration": "model=x; web_search=on"},
         ["sin las claves", "plan", "run_started_at"]),
        ("P1 valor no permitido", {"engine_configuration": SYNTHETIC_ENGINE_CONFIGURATION.replace(
            "web_search_mode=not_verified", "web_search_mode=siempre")}, ["web_search_mode='siempre'"]),
        ("P1 clave desconocida", {"engine_configuration": SYNTHETIC_ENGINE_CONFIGURATION + "; temperatura=1"},
         ["claves desconocidas"]),
        ("P1 hora de otro día", {"engine_configuration": SYNTHETIC_ENGINE_CONFIGURATION.replace(
            "1999-12-31T23:30:00Z", "2000-01-03T10:00:00Z")}, ["no corresponde a run_date"]),
        ("P1 búsqueda forzada no observada", {"engine_configuration": SYNTHETIC_ENGINE_CONFIGURATION.replace(
            "web_search_mode=not_verified", "web_search_mode=forced")}, ["búsqueda forzada"]),
        ("P1 búsqueda forzada no observada con desviación", {"engine_configuration": SYNTHETIC_ENGINE_CONFIGURATION.replace(
            "web_search_mode=not_verified", "web_search_mode=forced"),
            "protocol_deviation": "La interfaz no mostró búsqueda"}, []),
        ("P2 client-a-group.example como brand_group_other", {"cited_urls": "https://www.client-a-group.example/es/a", "cited_domains": "client-a-group.example",
                                               "source_types": "brand_group_other"}, []),
        ("P2 client-a-group.example como unknown", {"cited_urls": "https://www.client-a-group.example/es/a", "cited_domains": "client-a-group.example",
                                      "source_types": "unknown", "official_source_present": "unclear",
                                      "notes": "x"}, ["brand_group_other ⇔"]),
        ("P2 brand_group_other en dominio ajeno", {"cited_urls": "https://www.regulator-a.example/a", "cited_domains": "regulator-a.example",
                                                  "source_types": "brand_group_other"}, ["brand_group_other ⇔"]),
    ]
    sub_cfg = dict(cfg, project={"brand": {"owned_domains": ["client-a.example"], "group_domains": ["client-a-group.example"]}})
    for label, over, expected_fragments in tests:
        sub = Report()
        row = dict(good, **over)
        validate_rows([[row[n] for n in names]], names, sub_cfg, sub, check_files=False)
        text = " ".join(sub.errors)
        if not expected_fragments and not sub.errors:
            rep.good(f"fila sintética '{label}': sin errores")
        elif expected_fragments and all(f in text for f in expected_fragments):
            rep.good(f"fila sintética '{label}': detectada ({len(sub.errors)} errores)")
        else:
            rep.err(f"fila sintética '{label}': esperado {expected_fragments or 'sin errores'}, obtenido {sub.errors}")
    # filas cruzadas: primary_run y duplicados
    two = [dict(good), dict(good, run_id="R99-G9-999-02", primary_run="no",
                            response_file="data/responses/R99/R99-G9-999-02.md",
                            response_sha256="2" * 64, response_body_sha256="3" * 64)]
    cross = [
        ("C4 dos ejecuciones válidas, cuenta la primera", two, [], 1),
        ("C4 cuenta la segunda en vez de la primera",
         [dict(two[0], primary_run="no"), dict(two[1], primary_run="yes")], ["primary_run=no", "primary_run=yes"], 0),
        ("C4 misma respuesta dos veces (mismo prompt)", [two[0], dict(two[1], response_body_sha256="1" * 64)],
         ["posible doble registro"], 0),
        ("C4 duplicado revisado → aviso", [two[0], dict(two[1], response_body_sha256="1" * 64,
                                                       notes="duplicado_revisado:R99-G9-999-01")], [], 2),
        ("C4 misma respuesta en otro prompt", [two[0], dict(two[1], run_id="R99-G9-998-01", prompt_id="G9-998",
                                                           primary_run="yes",
                                                           response_file="data/responses/R99/R99-G9-998-01.md",
                                                           response_body_sha256="1" * 64)],
         ["prompt equivocado"], 0),
        ("C4 mismo archivo en dos filas", [two[0], dict(two[1], response_sha256="0" * 64)],
         ["response_sha256 compartido"], 0),
    ]
    for label, rows, expected_fragments, min_warnings in cross:
        sub = Report()
        validate_rows([[r[n] for n in names] for r in rows], names, sub_cfg, sub, check_files=False)
        text = " ".join(sub.errors)
        ok = (all(f in text for f in expected_fragments) and sub.errors) if expected_fragments else not sub.errors
        if ok and len(sub.warnings) >= min_warnings:
            rep.good(f"filas sintéticas '{label}': {'detectado' if expected_fragments else 'correcto'}")
        else:
            rep.err(f"filas sintéticas '{label}': esperado {expected_fragments or 'sin errores'}, "
                    f"obtenido {sub.errors} / avisos {sub.warnings}")


# --------------------------------------------------------------------------- salida

def show_history(root, run_id):
    rep = Report()
    cfg = load_config(root, rep)
    if cfg is None:
        return finish(rep)
    versions = history_versions(cfg, run_id, rep)
    if not versions:
        print(f"Sin historial para {run_id}")
        return 1
    prev = None
    for entry, snap in versions:
        print(f"v{entry['record_version']}  {entry['recorded_at']}  {entry['change_type']}: {entry['reason']}")
        if prev is not None:
            for key in sorted(snap):
                if snap[key] != prev[key] and key not in ("record_version", "record_updated_at"):
                    print(f"    {key}: {prev[key]!r} → {snap[key]!r}")
        prev = snap
    print("\nPara reconstruir una versión: row_snapshot_json de esa entrada + response_text = cuerpo de su "
          "response_file (verificable con response_body_sha256).")
    return 0


def finish(rep):
    for m in rep.ok:
        print(f"[OK]    {m}")
    for m in rep.warnings:
        print(f"[AVISO] {m}")
    for m in rep.errors:
        print(f"[ERROR] {m}")
    print(f"\nResumen: {len(rep.ok)} OK, {len(rep.warnings)} avisos, {len(rep.errors)} errores")
    return 1 if rep.errors else 0


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    if "--history" in argv:
        run_id = argv[argv.index("--history") + 1]
        args = [a for a in args if a != run_id]
        root = os.path.abspath(args[0] if args else os.path.join(os.path.dirname(__file__), ".."))
        return show_history(root, run_id)
    root = os.path.abspath(args[0] if args else os.path.join(os.path.dirname(__file__), ".."))
    rep, _, _ = validate_project(root, "--self-test" in argv)
    return finish(rep)


if __name__ == "__main__":
    # UTF-8 output on every platform (Windows consoles and CI runners default to cp1252).
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
