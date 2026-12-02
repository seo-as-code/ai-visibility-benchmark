# Changelog

## 0.1.0 — 2026-12-01 (public release of the methodology)

- First public version of the methodology, tooling and tests, extracted from a private measurement project and fully
  anonymized: fictional brand (`Client A`, `client-a.example`), fictional competitors and regulators, synthetic
  example prompt catalogue and decision records.
- Methodology version `0.3.1`: manual execution protocol, extraction protocol with append-only history, metric
  definitions with explicit denominators, `result_class` rules, claim-accuracy protocol, quality rubric Q1–Q9 and
  diagnostic framework.
- Tooling: `tools/validate_benchmark.py` (read-only validator with self-test), `tools/record_row.py` (the only way to
  write rows: hashes, validation and history) and `tools/compute_metrics.py` (metrics from `config/scoring.yaml`, read
  only).
- Regression tests on temporary copies with synthetic data (`tests/test_benchmark.py`).

## 0.1.0 — 2026-12-01 (publicación de la metodología)

- Primera versión pública de la metodología, las herramientas y los tests, extraída de un proyecto de medición privado
  y anonimizada por completo: marca ficticia (`Client A`, `client-a.example`), competidores y reguladores ficticios,
  catálogo de prompts y registro de decisiones de ejemplo.
- Versión de metodología `0.3.1`: protocolo de ejecución manual, protocolo de extracción con historial append-only,
  definiciones de métricas con denominadores explícitos, reglas de `result_class`, protocolo de exactitud de
  afirmaciones, rúbrica de calidad Q1–Q9 y marco de diagnóstico.
- Herramientas: `tools/validate_benchmark.py` (validador de solo lectura con autotest), `tools/record_row.py` (única
  vía para escribir filas: hashes, validación e historial) y `tools/compute_metrics.py` (métricas desde
  `config/scoring.yaml`, solo lectura).
- Tests de regresión sobre copias temporales con datos sintéticos (`tests/test_benchmark.py`).
