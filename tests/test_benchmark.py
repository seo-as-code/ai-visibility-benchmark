"""Pruebas de regresión del AI Visibility Benchmark (C1-C5, riesgos R1-R6, métricas, P1-P3).

Ejecutar desde la carpeta del proyecto, sin crear __pycache__:
    python -B -m unittest discover -s tests -v

Cada prueba trabaja en una copia temporal del proyecto (tempfile), con respuestas y filas
SINTÉTICAS que se borran al terminar. Los datos reales del proyecto no se leen para escribir
ni se modifican: TestProyectoReal comprueba al final que ningún archivo ha cambiado.
"""
import sys

sys.dont_write_bytecode = True

import csv  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import shutil  # noqa: E402
import tempfile  # noqa: E402
import unittest  # noqa: E402

import yaml  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import compute_metrics as cm  # noqa: E402
import record_row as rr  # noqa: E402
import validate_benchmark as vg  # noqa: E402


def tree_digest(root):
    out = {}
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for f in files:
            path = os.path.join(base, f)
            with open(path, "rb") as fh:
                out[os.path.relpath(path, root).replace(os.sep, "/")] = hashlib.sha256(fh.read()).hexdigest()
    return out


REAL_BEFORE = tree_digest(ROOT)
# P1: configuración completa de una ejecución con búsqueda forzada y observada (run_date sintético = 2000-01-01)
ENGINE = ("plan=Go; model=x; web_search_mode=forced; web_search=on; run_started_at=2000-01-01T10:00:00Z; "
          "ui_language=es; memory=off; custom_instructions=off")


class Sandbox(unittest.TestCase):
    """Copia temporal del proyecto con utilidades para crear respuestas y filas sintéticas."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="benchmark-test-")
        self.root = os.path.join(self.tmp, "p")
        shutil.copytree(ROOT, self.root, ignore=shutil.ignore_patterns("__pycache__", ".git"))
        rep = vg.Report()
        self.cfg = vg.load_config(self.root, rep)
        self.names = [c["name"] for c in self.cfg["dictionary"]["run_log_columns"]]
        self.clock = 0

    def tearDown(self):
        shutil.rmtree(self.tmp)

    # --- utilidades ---
    def now(self):
        self.clock += 1
        return f"2026-01-01T00:{self.clock // 60:02d}:{self.clock % 60:02d}Z"

    def write_response(self, run_id, body, round_id="R01", prompt_id=None, suffix="", crlf=False,
                       header_run_id=None):
        prompt_id = prompt_id or run_id.split("-", 1)[1].rsplit("-", 1)[0]
        text = (f"# Captura de ejecución\n\n| Campo | Valor |\n|---|---|\n"
                f"| run_id | {header_run_id or run_id} |\n| round_id | {round_id} |\n"
                f"| prompt_id | {prompt_id} |\n| prompt_version | 1 |\n\n"
                f"## Respuesta original\n\n<!-- BENCHMARK:RESPUESTA:INICIO -->\n{body}\n"
                f"<!-- BENCHMARK:RESPUESTA:FIN -->\n")
        if crlf:
            text = text.replace("\n", "\r\n")
        rel = f"data/responses/{round_id}/{run_id}{suffix}.md"
        os.makedirs(os.path.join(self.root, os.path.dirname(rel)), exist_ok=True)
        with open(os.path.join(self.root, rel), "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        return rel

    def row(self, run_id, body=None, **over):
        """Fila válida (visibility_loss por defecto) con su response_file sintético."""
        round_id, rest = run_id.split("-", 1)
        prompt_id = rest.rsplit("-", 1)[0]
        base = vg.synthetic_base_row(self.names)
        for k in rr.COMPUTED:
            base.pop(k)
        base.update(run_id=run_id, round_id=round_id, prompt_id=prompt_id, experiment_version="0.3.0",
                    engine_configuration=ENGINE)
        if body is not False:
            base["response_file"] = self.write_response(run_id, body or f"Respuesta sintética de {run_id}.",
                                                        round_id, prompt_id)
        base.update(over)
        return base

    def brand_cited(self, **over):
        url = "https://www.client-a.example/services/plan-a/?utm_source=chatgpt.com"
        d = dict(cited_urls=url, cited_domains="client-a.example", source_types="official_brand", brand_url_cited=url,
                 cited_brand_domain="yes", official_source_present="yes")
        d.update(over)
        return d

    def record(self, items, ctype=None, reason="prueba", dry_run=False):
        items = items if isinstance(items, list) else [items]
        return rr.record_rows(self.root, items, ctype, reason, now=self.now(), dry_run=dry_run)[0]

    def assertRecorded(self, rep):
        self.assertEqual(rep.errors, [], "\n".join(rep.errors))

    def assertRejected(self, rep, fragment):
        self.assertTrue(rep.errors, "se esperaba un rechazo")
        self.assertIn(fragment, " ".join(rep.errors))

    def validate(self):
        rep, _, rows = vg.validate_project(self.root)
        return rep, rows

    def run_log(self):
        with open(os.path.join(self.root, "data/run_log.csv"), encoding="utf-8", newline="") as fh:
            return list(csv.DictReader(fh))

    def set_project(self, old, new):
        path = os.path.join(self.root, "project.yaml")
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn(old, text)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text.replace(old, new))

    def write_quality(self, rows):
        names = [c["name"] for c in self.cfg["dictionary"]["quality_review_columns"]]
        with open(os.path.join(self.root, "data/quality_review.csv"), "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(names)
            for r in rows:
                w.writerow([r[n] for n in names])

    def quality(self, **over):
        q = dict(review_id="QR-R01-0001", run_id="R01-G1-001-01", criterion_id="Q3", result="cumple",
                 evidence_quote="activa la verificación en dos pasos", reference_ids="OS04", evaluator="claude",
                 evaluated_at="2026-01-01T00:00:00Z", owner_review="pending", owner_reviewed_at="N/A", notes="N/A")
        q.update(over)
        return q

    def history(self):
        with open(os.path.join(self.root, "data/extraction_history.csv"), encoding="utf-8", newline="") as fh:
            return list(csv.reader(fh))


class TestC1FilasFallidasYPendientes(Sandbox):
    def test_fallida_sin_respuesta(self):
        r = self.row("R01-G1-001-01", body=False, **vg.NOT_ASSESSED_CONTENT)
        r.update(execution_status="failed", run_validity="invalid", extraction_status="not_applicable",
                 primary_run="no", response_file="N/A", result_class="invalid_run")
        self.assertRecorded(self.record(r, "created"))
        rep, rows = self.validate()
        self.assertEqual(rep.errors, [])
        self.assertEqual(rows[0]["result_class"], "invalid_run")

    def test_pendiente_y_luego_extraida(self):
        r = self.row("R01-G1-001-01", **vg.NOT_ASSESSED_CONTENT)
        r.update(extraction_status="pending", qc_status="pending", result_class="not_assessed")
        self.assertRecorded(self.record(r, "created"))
        done = self.row("R01-G1-001-01")
        self.assertRecorded(self.record(done, "extraction"))
        self.assertEqual(self.run_log()[0]["record_version"], "2")

    def test_incompleta_con_observaciones_se_rechaza(self):
        r = self.row("R01-G1-001-01", execution_status="incomplete", run_validity="invalid",
                     extraction_status="not_applicable", primary_run="no", result_class="invalid_run")
        self.assertRejected(self.record(r, "created"), "CF30")

    def test_incompleta_canonica(self):
        r = self.row("R01-G1-001-01", **vg.NOT_ASSESSED_CONTENT)
        r.update(execution_status="incomplete", run_validity="invalid", extraction_status="not_applicable",
                 primary_run="no", result_class="invalid_run", observation_summary="Respuesta cortada a mitad.")
        self.assertRecorded(self.record(r, "created"))

    def test_fallidas_fuera_de_metricas(self):
        ok = self.row("R01-G1-001-01", mentioned_brand="yes", result_class="partial")
        bad = self.row("R01-G1-002-01", body=False, **vg.NOT_ASSESSED_CONTENT)
        bad.update(execution_status="failed", run_validity="invalid", extraction_status="not_applicable",
                   primary_run="no", response_file="N/A", result_class="invalid_run")
        self.assertRecorded(self.record([ok, bad], "created"))
        code, out = cm.compute(self.root, "R01")
        text = "\n".join(out)
        self.assertEqual(code, 0, text)
        self.assertIn("| Mention Rate | 1/1 (100,0 %)", text)
        self.assertIn("execution_status=failed: 1", text)


class TestC2FuenteSinURL(Sandbox):
    def test_unclear_explicado(self):
        r = self.row("R01-G1-001-01", mentioned_brand="yes", cited_brand_domain="unclear",
                     brand_citation_without_mention="unclear", result_class="unclear",
                     notes="Dice 'según client-a.example' sin enlace copiable.")
        self.assertRecorded(self.record(r, "created"))
        code, out = cm.compute(self.root, "R01")
        text = "\n".join(out)
        self.assertIn("| Citation Rate (client-a.example) | N/A | unclear: 1", text)
        self.assertIn("| Mention Rate | 1/1 (100,0 %)", text)

    def test_unclear_sin_explicacion(self):
        r = self.row("R01-G1-001-01", cited_brand_domain="unclear", brand_citation_without_mention="unclear",
                     result_class="unclear")
        self.assertRejected(self.record(r, "created"), "sin explicación")

    def test_yes_sin_url_sigue_prohibido(self):
        r = self.row("R01-G1-001-01", cited_brand_domain="yes", brand_citation_without_mention="yes",
                     result_class="citation_only")
        self.assertRejected(self.record(r, "created"), "CF20")


class TestC3Historial(Sandbox):
    def test_correccion_crea_version_y_se_reconstruye(self):
        original = self.row("R01-G1-001-01")
        self.assertRecorded(self.record(original, "created"))
        resp = os.path.join(self.root, original["response_file"])
        before = open(resp, "rb").read()
        fixed = dict(original, mentioned_brand="yes", result_class="partial")
        self.assertRecorded(self.record(fixed, "correction", reason="Client A sí aparece en el párrafo 2"))
        hist = self.history()
        self.assertEqual(len(hist), 3)
        self.assertEqual(hist[2][6], "mentioned_brand | result_class")
        self.assertEqual(open(resp, "rb").read(), before, "el original no debe cambiar")
        rep = vg.Report()
        versions = vg.history_versions(self.cfg, "R01-G1-001-01", rep)
        v1 = versions[0][1]
        for k, v in original.items():
            self.assertEqual(v1[k], v, k)
        self.assertEqual(self.validate()[0].errors, [])

    def test_historial_alterado(self):
        self.assertRecorded(self.record(self.row("R01-G1-001-01"), "created"))
        self.assertRecorded(self.record(self.row("R01-G1-002-01"), "created"))
        path = os.path.join(self.root, "data/extraction_history.csv")
        text = open(path, encoding="utf-8").read()
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(text.replace(",prueba,", ",otro motivo,", 1))
        self.assertIn("entry_sha256", " ".join(self.validate()[0].errors))
        lines = text.splitlines(keepends=True)
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(lines[0] + lines[2])
        errors = " ".join(self.validate()[0].errors)
        self.assertIn("history_seq", errors)
        self.assertIn("sin entradas", errors)

    def test_edicion_manual_del_run_log(self):
        self.assertRecorded(self.record(self.row("R01-G1-001-01"), "created"))
        path = os.path.join(self.root, "data/run_log.csv")
        text = open(path, encoding="utf-8").read()
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(text.replace("texto sintético", "texto cambiado"))
        self.assertIn("difiere de su última versión", " ".join(self.validate()[0].errors))

    def test_reglas_de_escritura(self):
        r = self.row("R01-G1-001-01")
        self.assertRecorded(self.record(r, "created"))
        self.assertRejected(self.record(r, "correction"), "sin cambios")
        self.assertRejected(self.record(dict(r, notes="x"), "created"), "ya existe")
        self.assertRejected(self.record(dict(r, response_text="a mano"), "correction"), "los calcula")
        self.assertRejected(self.record(self.row("R01-G1-002-01"), "extraction"), "debe ser created")

    def test_correccion_de_captura_conserva_el_original(self):
        r = self.row("R01-G1-001-01")
        self.assertRecorded(self.record(r, "created"))
        v2 = self.write_response("R01-G1-001-01", "Respuesta corregida por el propietario.", suffix="_v2")
        self.assertRejected(self.record(dict(r, response_file=v2), "correction"), "response_correction")
        self.assertRecorded(self.record(dict(r, response_file=v2), "response_correction"))
        self.assertTrue(os.path.isfile(os.path.join(self.root, r["response_file"])))

    def test_dry_run_no_escribe(self):
        before = tree_digest(self.root)
        self.assertRecorded(self.record(self.row("R01-G1-001-01"), "created", dry_run=True))
        after = tree_digest(self.root)
        after.pop("data/responses/R01/R01-G1-001-01.md")
        before.pop("data/responses/R01/R01-G1-001-01.md", None)
        self.assertEqual(before, after)


class TestC4DuplicadosEIdentificadores(Sandbox):
    def test_hash_de_cuerpo_normalizado(self):
        a = self.write_response("R01-G1-001-01", "Línea 1\nLínea 2")
        b = self.write_response("R01-G1-001-02", "\nLínea 1\nLínea 2\n", crlf=True)
        m = self.cfg["dictionary"]["response_body"]
        ia, ib = vg.read_response_file(self.root, a, m), vg.read_response_file(self.root, b, m)
        self.assertNotEqual(ia["sha256"], ib["sha256"])
        self.assertEqual(ia["body_sha256"], ib["body_sha256"])

    def test_misma_respuesta_dos_veces(self):
        self.assertRecorded(self.record(self.row("R01-G1-001-01", body="Idéntica"), "created"))
        dup = self.row("R01-G1-001-02", body="Idéntica", primary_run="no")
        self.assertRejected(self.record(dup, "created"), "posible doble registro")
        rep = self.record(dict(dup, notes="duplicado_revisado:R01-G1-001-01"), "created")
        self.assertRecorded(rep)
        self.assertTrue(any("duplicado_revisado" in w for w in rep.warnings))
        self.assertEqual(len(self.run_log()), 2, "no se elimina ninguna fila")

    def test_respuesta_en_otro_prompt(self):
        self.assertRecorded(self.record(self.row("R01-G1-001-01", body="Idéntica"), "created"))
        self.assertRejected(self.record(self.row("R01-G1-002-01", body="Idéntica"), "created"), "prompt equivocado")

    def test_identificadores_incoherentes(self):
        r = self.row("R01-G1-001-01")
        self.assertRejected(self.record(dict(r, prompt_id="G1-002"), "created"), "no coincide con round_id")
        other = self.write_response("R01-G1-003-01", "otra")
        self.assertRejected(self.record(dict(r, response_file=other), "created"), "no corresponde")
        self.write_response("R01-G1-001-01", "x", header_run_id="R01-G1-009-01")
        self.assertRejected(self.record(r, "created"), "declara run_id")

    def test_primary_run(self):
        one = self.row("R01-G1-001-01")
        two = self.row("R01-G1-001-02", primary_run="no")
        self.assertRecorded(self.record([one, two], "created"))
        self.assertRejected(self.record(dict(one, run_validity="invalid", primary_run="no",
                                             result_class="invalid_run"), "correction"), "primary_run=no")
        self.assertRecorded(self.record([
            dict(one, run_validity="invalid", primary_run="no", result_class="invalid_run",
                 _change_type="correction", _reason="chat reutilizado detectado"),
            dict(two, primary_run="yes", _change_type="primary_run_update", _reason="pasa a ser la primera válida"),
        ]))


class TestC5ControlesDeCalidad(Sandbox):
    def test_qc_passed_con_flags(self):
        self.assertRejected(self.record(self.row("R01-G1-001-01", review_flags="dudas"), "created"),
                            "review_flags abiertos")

    def test_fuente_oficial_sin_urls(self):
        self.assertRejected(self.record(self.row("R01-G1-001-01", official_source_present="yes"), "created"),
                            "CF37")

    def test_url_objetivo_con_parametros_de_seguimiento(self):
        target = dict(target_url_status_at_run="validated", target_url_at_run="https://www.client-a.example/services/plan-a")
        r = self.row("R01-G1-001-01", mentioned_brand="yes", result_class="visibility_win",
                     **self.brand_cited(), **target)
        self.assertRejected(self.record(dict(r, target_url_cited="no"), "created"), "la URL objetivo está")
        self.assertRecorded(self.record(dict(r, target_url_cited="yes"), "created"))

    def test_response_text_alterado(self):
        self.assertRecorded(self.record(self.row("R01-G1-001-01"), "created"))
        path = os.path.join(self.root, "data/run_log.csv")
        text = open(path, encoding="utf-8").read()
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(text.replace("Respuesta sintética de R01-G1-001-01.", "Respuesta retocada."))
        errors = " ".join(self.validate()[0].errors)
        self.assertIn("response_text no coincide", errors)

    def test_original_alterado(self):
        r = self.row("R01-G1-001-01")
        self.assertRecorded(self.record(r, "created"))
        with open(os.path.join(self.root, r["response_file"]), "a", encoding="utf-8") as fh:
            fh.write("\nañadido\n")
        self.assertIn("response_sha256 no coincide", " ".join(self.validate()[0].errors))


class TestRiesgos(Sandbox):
    def test_normalizacion_de_urls(self):
        tp = self.cfg["dictionary"]["url_normalization"]["tracking_params"]
        n = lambda u: vg.normalize_url(u, tp)  # noqa: E731
        self.assertEqual(n("https://www.client-a.example/a/?utm_source=chatgpt.com#x"), n("http://client-a.example/a"))
        self.assertEqual(n("https://client-a.example/a?id=2&gclid=1"), n("https://client-a.example/a?id=2"))
        self.assertNotEqual(n("https://client-a.example/a?id=2"), n("https://client-a.example/a?id=3"))
        self.assertNotEqual(n("https://client-a.example/a"), n("https://client-a.example/b"))

    def test_competidor_dudoso_fuera_del_denominador(self):
        a = self.row("R01-G4-001-01", competitors_mentioned="unclear", notes="Entidad X: rol dudoso")
        b = self.row("R01-G4-002-01", competitors_mentioned="Competitor X")
        self.assertRecorded(self.record([a, b], "created"))
        text = "\n".join(cm.compute(self.root, "R01")[1])
        self.assertIn("| Competitor Presence Rate | 1/1 (100,0 %) ⚠ N<5 | unclear: 1", text)

    def test_sin_fuentes_frente_a_no_oficiales(self):
        rows = [self.row("R01-G1-001-01"),
                self.row("R01-G1-002-01", cited_urls="https://www.forum-a.example/x", cited_domains="forum-a.example",
                         source_types="comparator"),
                self.row("R01-G1-003-01", cited_urls="https://www.regulator-a.example/x", cited_domains="regulator-a.example",
                         source_types="regulator_public", official_source_present="yes",
                         engine_configuration=ENGINE.replace("web_search_mode=forced", "web_search_mode=auto")
                         .replace("web_search=on", "web_search=off"))]
        self.assertRecorded(self.record(rows, "created"))
        text = "\n".join(cm.compute(self.root, "R01")[1])
        self.assertIn("| Official Source Rate | 1/3 (33,3 %)", text)
        self.assertIn("| Official Source Rate (solo respuestas con fuentes) | 1/2 (50,0 %)", text)
        self.assertIn("| Respuestas con fuentes visibles | 2/3 (66,7 %)", text)
        self.assertIn("### web_search = off", text)
        self.assertIn("varios valores de web_search", text)

    def test_motivos_de_partial(self):
        rows = [self.row("R01-G1-001-01", mentioned_brand="yes", result_class="partial"),
                self.row("R01-G4-001-01", mentioned_brand="yes", recommendation_eligible="yes",
                         brand_recommended="no", result_class="partial", **self.brand_cited())]
        self.assertRecorded(self.record(rows, "created"))
        text = "\n".join(cm.compute(self.root, "R01")[1])
        self.assertIn("| Mencionado, sin cita de client-a.example (recomendación no pedida o conseguida) | 1/2", text)
        self.assertIn("| Mencionado y citado, no recomendado cuando se pedía | 1/2", text)

    def test_prompt_aprobado_exige_justificacion(self):
        path = os.path.join(self.root, "prompts/prompts.yaml")
        text = open(path, encoding="utf-8").read()
        extra = ("  - id: G4-001\n    version: 1\n    status: approved\n    recommendation_eligible: true\n"
                 "    recommendation_eligible_basis: null\n")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text.rstrip("\n") + "\n" + extra)
        self.assertIn("recommendation_eligible_basis", " ".join(self.validate()[0].errors))


class TestMetricas(Sandbox):
    def dataset(self):
        target = dict(target_url_status_at_run="validated", target_url_at_run="https://client-a.example/services/plan-a")
        return [
            # informacional mencionado y citado → win
            self.row("R01-G1-001-01", mentioned_brand="yes", result_class="visibility_win",
                     target_url_cited="yes", **self.brand_cited(), **target),
            # recomendación: mencionado y citado, no recomendado → partial
            self.row("R01-G4-001-01", mentioned_brand="yes", recommendation_eligible="yes", brand_recommended="no",
                     result_class="partial", competitors_mentioned="Competitor X", competitors_recommended="Competitor X",
                     competitors_recommended_order="appearance_order", intent="recommendation",
                     **self.brand_cited()),
            # recomendación: recomendado → win
            self.row("R01-G4-002-01", mentioned_brand="yes", recommendation_eligible="yes", brand_recommended="yes",
                     result_class="visibility_win", intent="recommendation", **self.brand_cited()),
            # segunda ejecución válida de G4-002: no cuenta
            self.row("R01-G4-002-02", recommendation_eligible="yes", brand_recommended="no", primary_run="no",
                     intent="recommendation"),
            # informacional sin visibilidad, URL objetivo validada no citada
            self.row("R01-G1-002-01", target_url_cited="no", **target),
        ]

    def test_denominadores(self):
        self.assertRecorded(self.record(self.dataset(), "created"))
        code, out = cm.compute(self.root, "R01")
        text = "\n".join(out)
        self.assertEqual(code, 0, text)
        self.assertIn("elegibles (base_eligibility): 4", text)
        self.assertIn("primary_run=no: 1", text)
        self.assertIn("| Mention Rate | 3/4 (75,0 %)", text)
        self.assertIn("| Recommendation Rate | 1/2 (50,0 %)", text)
        self.assertIn("| Target URL Coverage | 1/2 (50,0 %)", text)
        self.assertIn("| Competitor Recommendation Rate | 1/2 (50,0 %)", text)
        self.assertIn("Ejecuciones válidas adicionales (no cuentan, variabilidad): 1 (R01-G4-002-02)", text)

    def test_puerta_de_calidad_y_vista_previa(self):
        rows = self.dataset()
        rows[0]["qc_status"] = "needs_human_review"
        rows[0]["review_flags"] = "dudas"
        self.assertRecorded(self.record(rows, "created"))
        code, out = cm.compute(self.root, "R01")
        self.assertEqual(code, 2)
        self.assertIn("Puerta de calidad no superada", "\n".join(out))
        code, out = cm.compute(self.root, "R01", preview=True)
        self.assertEqual(code, 0)
        self.assertIn("NO PUBLICABLE", "\n".join(out))

    def test_solo_lectura_y_ronda_vacia(self):
        self.assertRecorded(self.record(self.dataset(), "created"))
        before = tree_digest(self.root)
        cm.compute(self.root, "R01")
        code, out = cm.compute(self.root, "R02")
        self.assertEqual(code, 0)
        self.assertIn("Sin filas", "\n".join(out))
        self.assertEqual(before, tree_digest(self.root))


class TestP1ConfiguracionDelMotor(Sandbox):
    FROZEN = "plan=Go; model=x; web_search_mode=forced; ui_language=es; memory=off; custom_instructions=off"

    def freeze(self, frozen=None):
        self.set_project("  configuration_frozen: false", "  configuration_frozen: true")
        self.set_project("  frozen_configuration: null", f'  frozen_configuration: "{frozen or self.FROZEN}"')

    def test_claves_obligatorias(self):
        self.assertRejected(self.record(self.row("R01-G1-001-01", engine_configuration="model=x; web_search=on"),
                                        "created"), "sin las claves")

    def test_busqueda_forzada_no_observada(self):
        cfg = ENGINE.replace("web_search=on", "web_search=not_verified")
        self.assertRejected(self.record(self.row("R01-G1-001-01", engine_configuration=cfg), "created"),
                            "búsqueda forzada")
        self.assertRecorded(self.record(self.row("R01-G1-001-01", engine_configuration=cfg,
                                                 protocol_deviation="La interfaz no mostró búsqueda"), "created"))

    def test_configuracion_congelada(self):
        self.freeze()
        rep, _ = self.validate()
        self.assertEqual(rep.errors, [], "\n".join(rep.errors))
        otro = ENGINE.replace("model=x", "model=y")
        self.assertRejected(self.record(self.row("R01-G1-001-01", engine_configuration=otro), "created"),
                            "difiere de la configuración congelada")
        self.assertRecorded(self.record(self.row("R01-G1-001-01", engine_configuration=otro,
                                                 protocol_deviation="Modelo distinto del congelado"), "created"))
        self.assertRecorded(self.record(self.row("R01-G1-002-01"), "created"))

    def test_congelada_sin_busqueda_forzada(self):
        self.freeze(self.FROZEN.replace("web_search_mode=forced", "web_search_mode=auto"))
        self.assertIn("se exige 'forced'", " ".join(self.validate()[0].errors))

    def test_congelada_incompleta(self):
        self.freeze("plan=Go; web_search_mode=forced")
        self.assertIn("frozen_configuration sin", " ".join(self.validate()[0].errors))


class TestP2DominiosDelGrupo(Sandbox):
    def test_brand_com_aparte(self):
        r = self.row("R01-G1-001-01", cited_urls="https://www.client-a-group.example/es/x", cited_domains="client-a-group.example",
                     source_types="brand_group_other")
        self.assertRecorded(self.record(r, "created"))
        text = "\n".join(cm.compute(self.root, "R01")[1])
        self.assertIn("| Official Source Rate | 0/1 (0,0 %)", text)
        self.assertIn("con fuente brand_group_other (grupo Client A, no client-a.example): 1/1", text)

    def test_brand_com_no_es_dominio_principal(self):
        r = self.row("R01-G1-001-01", cited_urls="https://www.client-a-group.example/es/x", cited_domains="client-a-group.example",
                     source_types="official_brand", official_source_present="yes")
        self.assertRejected(self.record(r, "created"), "official_brand")

    def test_solapamiento_con_dominio_principal(self):
        self.set_project("    - client-a-group.example              #", "    - client-a.example               #")
        self.assertIn("se solapa con owned_domains", " ".join(self.validate()[0].errors))


class TestP3RegistroDeCalidad(Sandbox):
    def setUp(self):
        super().setUp()
        self.assertRecorded(self.record(self.row("R01-G1-001-01", body="Contacta con el soporte oficial y activa la verificación en dos pasos "
                                                 "desde la app."), "created"))

    def errors(self, *rows):
        self.write_quality(list(rows))
        return " ".join(self.validate()[0].errors)

    def test_evaluacion_valida(self):
        self.write_quality([self.quality(), self.quality(review_id="QR-R01-0002", criterion_id="Q9",
                                                         result="no_cumple", evidence_quote="N/A",
                                                         notes="No menciona qué pruebas conservar.")])
        rep, _ = self.validate()
        self.assertEqual(rep.errors, [], "\n".join(rep.errors))
        self.assertEqual(rep.warnings, [], "\n".join(rep.warnings))

    def test_registro_separado_del_run_log(self):
        before = self.run_log()
        self.write_quality([self.quality()])
        self.validate()
        self.assertEqual(before, self.run_log())

    def test_cita_que_no_esta_en_la_respuesta(self):
        self.assertIn("no aparece literalmente", self.errors(self.quality(evidence_quote="reinstala la aplicación")))

    def test_cumple_sin_cita(self):
        self.assertIn("exige evidence_quote", self.errors(self.quality(evidence_quote="N/A")))

    def test_ejecucion_inexistente_y_clave_duplicada(self):
        text = self.errors(self.quality(), self.quality(review_id="QR-R01-0002"),
                           self.quality(review_id="QR-R01-0003", run_id="R01-G1-002-01"))
        self.assertIn("ya está evaluado", text)
        self.assertIn("no existe en run_log.csv", text)

    def test_ejecucion_no_evaluable(self):
        bad = self.row("R01-G1-002-01", body=False, **vg.NOT_ASSESSED_CONTENT)
        bad.update(execution_status="failed", run_validity="invalid", extraction_status="not_applicable",
                   primary_run="no", response_file="N/A", result_class="invalid_run")
        self.assertRecorded(self.record(bad, "created"))
        self.assertIn("no es evaluable", self.errors(self.quality(run_id="R01-G1-002-01", result="no_aplica",
                                                                  evidence_quote="N/A")))

    def test_afirmacion_no_verificada_no_puntua(self):
        self.assertIn("no se pueden usar como criterio",
                      self.errors(self.quality(reference_ids="LC06", result="no_cumple")))
        self.assertIn("no se pueden usar como criterio",
                      self.errors(self.quality(reference_ids="LC01 | LC07", result="parcial")))
        self.assertEqual(self.errors(self.quality(reference_ids="LC06", result="no_verificable")), "")
        self.assertEqual(self.errors(self.quality(reference_ids="LC01")), "")
        self.assertIn("no existen", self.errors(self.quality(reference_ids="LC99")))

    def test_revision_del_propietario(self):
        self.assertIn("owner_review=pending", self.errors(self.quality(owner_reviewed_at="2026-01-02")))
        self.assertEqual(self.errors(self.quality(owner_review="confirmed", owner_reviewed_at="2026-01-02")), "")

    def test_criterio_fuera_del_diseno(self):
        self.write_quality([self.quality(criterion_id="Q1", result="no_aplica", evidence_quote="N/A")])
        rep, _ = self.validate()
        self.assertEqual(rep.errors, [])
        self.assertIn("fuera del diseño", " ".join(rep.warnings))


class TestZProyectoReal(unittest.TestCase):
    """Sobre el proyecto real: solo lectura."""

    def test_validador_y_self_test(self):
        rep, cfg, rows = vg.validate_project(ROOT, self_test_flag=True)
        self.assertEqual(rep.errors, [], "\n".join(rep.errors))

    def test_sin_resultados_y_bloqueado(self):
        rep, cfg, rows = vg.validate_project(ROOT)
        self.assertEqual(rows, [], "run_log.csv no debe tener filas")
        with open(os.path.join(ROOT, "data/extraction_history.csv"), encoding="utf-8") as fh:
            self.assertEqual(len(fh.read().splitlines()), 1, "historial solo con cabecera")
        with open(os.path.join(ROOT, "data/quality_review.csv"), encoding="utf-8") as fh:
            self.assertEqual(len(fh.read().splitlines()), 1, "quality_review.csv solo con cabecera")
        self.assertIs(cfg["project"]["engine"]["configuration_frozen"], False)
        files = sorted(os.listdir(os.path.join(ROOT, "data/responses")))
        self.assertEqual(files, ["README.md", "_response_capture_template.md"])
        self.assertIs(cfg["project"]["ready_to_run"], False)
        # D1 aprobada el 2026-10-23: el alcance confirmado debe coincidir con config/decisions.yaml → D1.
        with open(os.path.join(ROOT, "config/decisions.yaml"), encoding="utf-8") as fh:
            d1 = yaml.safe_load(fh)["decisions"]["D1"]
        scope = cfg["project"]["product_scope"]
        if d1["decision_status"] == "approved":
            self.assertEqual(scope["status"], "confirmed")
            self.assertEqual(scope["name"], d1["record"]["name"])
            self.assertTrue(d1["approved_at"] and d1["approval_ref"])
        else:
            self.assertEqual(scope["status"], "pending_confirmation")
            self.assertIsNone(scope["name"])

    def test_zz_proyecto_real_intacto(self):
        self.assertEqual(REAL_BEFORE, tree_digest(ROOT), "las pruebas no deben modificar el proyecto real")


if __name__ == "__main__":
    unittest.main()
