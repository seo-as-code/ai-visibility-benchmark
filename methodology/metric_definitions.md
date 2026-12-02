# Definiciones de métricas (v1)

> *English: [metric_definitions.en.md](metric_definitions.en.md).*

La fuente operativa es `config/scoring.yaml`; este documento la explica. Los valores permitidos de cada campo están en `config/data_dictionary.yaml`.

## Reglas generales

- **Unidad:** una fila de `run_log.csv` (una ejecución). Con una ejecución por prompt, ejecución = prompt.
- **Filtro base de elegibilidad:** ronda analizada, `execution_status = completed`, `run_validity ∈ {valid, partial}`, `qc_status = passed`, `result_class ∉ {invalid_run, not_assessed, needs_review}` y `primary_run = yes` (solo la primera ejecución válida de cada prompt). Las ejecuciones fallidas o incompletas se informan aparte y **nunca** cuentan como pérdida de visibilidad.
- **Puerta de calidad:** no se calculan ni publican métricas de una ronda mientras queden filas en `qc_status` `pending`, `needs_human_review` o `failed`, o el validador dé errores.
- **Cálculo:** `python -B tools/compute_metrics.py --round R01` lee `config/scoring.yaml` (filtro base, filtros, numeradores, denominadores, desgloses y segmentaciones) y no escribe nada. Con la puerta sin superar no calcula; `--preview` calcula para revisión interna y marca la salida como NO PUBLICABLE.
- Mostrar siempre **`n/N` y porcentaje** (formato `n/N (xx,x %)`).
- `unclear`, `not_assessed`, `unable_to_verify` y `N/A` **no son `no`**: se excluyen del denominador y se informa cuántas filas se excluyeron y por qué.
- Sin denominador elegible → `N/A`.
- No comparar porcentajes con denominadores distintos sin advertirlo; avisar si `N < 5`.
- Las variantes EN/ES no son prompts independientes salvo que se ejecuten y registren como tales.
- **Sin GEO score compuesto en v1.**
- No usar "Share of Voice" sin definir la unidad. En v1 se mide presencia por prompt.
- Las métricas de visibilidad **no equivalen** a tráfico, leads, contratación, ingresos ni ROI.
- Mención ≠ citación ≠ recomendación ≠ posición. Una cita a `client-a.example` no implica recomendación favorable.

## Significado de los valores de ausencia

| Valor | Significado | ¿Entra en el denominador? |
|---|---|---|
| `no` | evaluado; el fenómeno no está | sí |
| `N/A` | no aplica / no hay valor que registrar | no (salvo en listas, donde `N/A` = "ninguno", ver métricas 6, 7 y 8c) |
| `unclear` | hay evidencia pero no concluye | no |
| `not_assessed` | no evaluado | no |
| `unable_to_verify` | se intentó verificar externamente y no fue posible | no (recuento aparte) |

## Métricas base

| # | Métrica | Numerador | Denominador | Exclusiones |
|---|---|---|---|---|
| 1 | Mention Rate | `mentioned_brand = yes` | `mentioned_brand ∈ {yes, no}` | `unclear`, `not_assessed` |
| 2 | Citation Rate | `cited_brand_domain = yes` | `cited_brand_domain ∈ {yes, no}` | `unclear`, `not_assessed` |
| 3 | Citación sin mención (observación) | `brand_citation_without_mention = yes` | `brand_citation_without_mention ∈ {yes, no}` | `unclear`, `not_assessed` |
| 4 | Recommendation Rate | `recommendation_eligible = yes` y `brand_recommended = yes` | `recommendation_eligible = yes` y `brand_recommended ∈ {yes, no}` | prompts no elegibles (`N/A`); `unclear`, `not_assessed` |
| 5 | Target URL Coverage | `target_url_cited = yes` | `target_url_status_at_run = validated` y `target_url_cited ∈ {yes, no}` | sin URL validada en la ejecución (`N/A`); `unclear`, `not_assessed` |
| 6 | Competitor Presence Rate | `competitors_mentioned` con al menos un competidor comercial | `competitors_mentioned` = lista o `N/A` | `not_assessed`, `unclear` |
| 7 | Competitor Recommendation Rate | `competitors_recommended` con al menos uno (prompts elegibles) | lista o `N/A` (prompts elegibles) | `not_assessed`, `unclear`; no elegibles |
| 8 | Official Source Rate | `official_source_present = yes` | `official_source_present ∈ {yes, no}` | `unclear`, `not_assessed` |
| 8b | Official Source Rate con fuentes | `official_source_present = yes` | ídem, solo filas con al menos una URL citada | sin URLs; `unclear`, `not_assessed` |
| 9 | Claim Accuracy Issue Rate | `claim_accuracy ∈ {partially_correct, incorrect_verified}` | `claim_accuracy ∈ {correct_verified, partially_correct, incorrect_verified}` | `unable_to_verify`, `not_assessed`, `N/A` |
| 8c | Respuestas con fuentes visibles | `cited_urls` con al menos una URL | `cited_urls` = lista o `N/A` | `not_assessed` |

Notas:

- **Métrica 5 (M3, R1):** `target_url_cited` se compara tras normalizar las URLs (`data_dictionary.yaml → url_normalization`): se ignoran `utm_*` y otros parámetros de seguimiento y el fragmento, y se conservan los parámetros que pueden cambiar el contenido. El validador recalcula la coincidencia. Se usa la URL y el estado **registrados en cada fila** (`target_url_at_run`, `target_url_status_at_run`, `catalog_version`), no el estado actual de `prompts.yaml`. Así la métrica se puede recalcular en cualquier momento y, entre rondas, se sabe qué URL se esperaba para cada prompt. Si la URL objetivo de un mismo `prompt_id` cambió entre rondas, se advierte en la comparación.
- **Métricas 6 y 7 (M4):** solo cuentan entidades con rol `commercial_competitor` (`config/taxonomy.yaml → entity_roles`). Reguladores, medios, comparadores y otras organizaciones se registran en `other_entities_mentioned` y no son competidores. Mencionado ≠ recomendado.
- **Métricas 6 y 7 (R3):** `unclear` (única entidad candidata dudosa) se excluye del denominador y se cuenta aparte. La lista definitiva de competidores es la decisión pendiente D4.
- **Métricas 8, 8b y 8c (R2):** la 8 cuenta las respuestas sin ninguna fuente como `no`; por eso se lee junto a la 8c (¿muestra fuentes?) y la 8b (de las que muestran fuentes, ¿alguna es oficial?), y las tres se segmentan por `web_search` (de `engine_configuration`). `official_source_present` se deriva de `source_types` y el validador lo comprueba.
- **Métrica 8 (M4):** cuenta cualquier fuente `official_brand`, `official_competitor` o `regulator_public` y se desglosa siempre por tipo. **Una fuente oficial de un competidor nunca cuenta como fuente oficial de Client A.** La fuente oficial de Client A es solo un dominio de `brand.owned_domains` (D6). Las citas a otros dominios del grupo (`brand_group_other`, P2) no cuentan en la métrica 8 y se informan aparte en el desglose de la 8c.
- **Métrica 9:** se informan además la tasa de errores parciales (`partially_correct`), la de errores completos (`incorrect_verified`) y el recuento de `unable_to_verify`.

- **Share of Voice (M7):** métrica **exploratoria**. Solo consultas no branded; como máximo una mención por entidad y respuesta; solo Client A y los competidores aprobados (D4); siempre numerador, denominador y n/N, segmentada por intención (genérico, recomendación y comparativo por separado); las branded se informan aparte. No es tráfico, conversión ni cuota real de mercado, y con 4 prompts por segmento no permite afirmar liderazgo. `compute_metrics.py` no la calcula : se calcula a mano a partir de `mentioned_brand` y `competitors_mentioned`.
- **Calidad Q1-Q9 (M6):** se registra en `data/quality_review.csv`, separada del run_log; se informa por criterio con n/N y con los `no_verificable` aparte.

## Segmentaciones

10. **Por pilar GEO** (`geo_pillar_primary`): todas las métricas, con `n/N` por pilar.
11. **Por intención** (`intent`): todas las métricas, con `n/N` por intención.
12. **Brecha branded vs non-branded** (`brand_mode`): diferencia en puntos porcentuales de Mention, Citation y Recommendation Rate, mostrando ambos `n/N`. `competitor_named` se informa aparte.
12b. **Por búsqueda web** (`web_search` en `engine_configuration`): métricas 2, 5, 8, 8b y 8c. Con la configuración congelada (D3) debería haber un solo grupo.
13. **Distribución de `result_class`** sobre todas las filas registradas de la ronda, incluidas `invalid_run`, `not_assessed` y `needs_review`.
14. **Motivos de `partial`** (R5, `scoring.yaml → partial_reasons`, derivados de los campos): `missing_citation` (mencionado sin cita de client-a.example), `missing_recommendation` (mencionado y citado, no recomendado cuando se pedía) y `missing_citation_and_recommendation`. El self-test comprueba que cada combinación `partial` tiene exactamente un motivo.

## Clasificación `result_class`

Reglas en `config/scoring.yaml → result_class_criteria`, aplicadas en orden; la primera que se cumple decide:

| Orden | Clase | Cuándo |
|---|---|---|
| 1 | `invalid_run` | `execution_status ∈ {failed, incomplete}` o `run_validity = invalid` |
| 2 | `not_assessed` | extracción pendiente o mención/cita (o recomendación, si aplica) `not_assessed` |
| 3 | `needs_review` | la fila incumple alguna regla entre campos (`cross_field_rules`) |
| 4 | `unclear` | mención, cita o recomendación aplicable `unclear` |
| 5 | `visibility_win` | mencionado, citado y (no elegible o recomendado) |
| 6 | `partial` | mencionado sin cumplir `visibility_win` (sin cita, o sin recomendación cuando se pedía; motivo en la segmentación 14) |
| 7 | `citation_only` | `client-a.example` citado sin mención explícita de Client A |
| 8 | `visibility_loss` | ejecución válida y evaluada sin mención ni cita |

Las reglas 1-4 dejan mención y cita en `{yes, no}` y la recomendación coherente con la elegibilidad, así que 5-8 cubren todas las combinaciones restantes. `python -B tools/validate_benchmark.py --self-test` lo comprueba recorriendo todas las combinaciones.

**Intención y recomendación.** Un prompt que pide recomendación (`recommendation_eligible = yes`) en el que Client A se menciona y se cita pero no se recomienda queda en `partial` (motivo `missing_recommendation`), nunca en `visibility_win`. Un prompt informacional (`recommendation_eligible = no`) no penaliza a Client A por no ser recomendado: `brand_recommended = N/A`, y mencionado y citado es `visibility_win`; además queda fuera de los denominadores de las métricas 4 y 7. La elegibilidad se revisa prompt a prompt al aprobar el catálogo (D2) y se justifica en `prompts.yaml → recommendation_eligible_basis`. `result_class` describe visibilidad observada, no la calidad de Client A ni un problema técnico SEO demostrado.
