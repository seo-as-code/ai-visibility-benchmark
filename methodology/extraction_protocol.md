# Protocolo de extracción y registro

> *English: [extraction_protocol.en.md](extraction_protocol.en.md).*

El propietario ejecuta cada prompt en ChatGPT y entrega a Claude Code la respuesta íntegra (ver `execution_protocol.md`). Claude Code convierte ese material en una fila de `data/run_log.csv` siguiendo este procedimiento. **La respuesta original es la fuente primaria** del resultado observado.

## Entrada mínima por ejecución

El propietario entrega, para cada prompt ejecutado (formato en `data/responses/_response_capture_template.md`):

- `prompt_id` (y, si lo sabe, `prompt_version`);
- fecha de ejecución;
- configuración observada (modelo visible, chat temporal sí/no, búsqueda web, idioma; lo no comprobado se indica como no comprobado);
- incidencias o desviaciones (o "ninguna");
- la respuesta completa copiada, con citas, URLs y referencias a fuentes tal como aparecen.

Si falta alguno de estos datos, Claude lo pide antes de registrar. Nunca lo completa por su cuenta.

## Procedimiento obligatorio

1. **Guardar el original.** Crear `data/responses/{round_id}/{run_id}.md` a partir de la plantilla, con los metadatos que dio el propietario (las filas `run_id`, `round_id` y `prompt_id` de la cabecera sin corchetes) y la respuesta pegada **sin modificar** entre los marcadores `<!-- BENCHMARK:RESPUESTA:INICIO -->` y `<!-- BENCHMARK:RESPUESTA:FIN -->` (ni correcciones, ni formato, ni recortes). El archivo no se edita después. Si el propietario corrige la captura, se crea `{run_id}_v2.md` (el anterior se conserva) y la fila se actualiza con `change_type = response_correction`.
2. **Asignar el `run_id`.** `R{ronda}-{prompt_id}-{nn}`, con `nn` = siguiente número de ejecución de ese prompt en la ronda. Antes de registrar, comprobar si ya existe una fila de ese prompt en la ronda (ver "Varias ejecuciones del mismo prompt").
3. **Leer la respuesta completa** antes de clasificar nada.
4. **Extraer solo hechos respaldados** por el texto. Si algo no está en la respuesta, no se registra como observado.
5. **Menciones.** Identificar si Client A aparece nombrado en el texto (`mentioned_brand`) y qué otras entidades aparecen. Clasificar cada entidad con `config/taxonomy.yaml → entity_roles`: solo las `commercial_competitor` van a `competitors_mentioned`; reguladores, medios, comparadores y otras organizaciones van a `other_entities_mentioned` con su rol entre corchetes. Si la única entidad candidata tiene una condición de competidor dudosa, `competitors_mentioned = unclear` (con el motivo en `notes`); si hay al menos un competidor claro, se listan los claros y la duda va a `notes`. Los nombres se escriben con el `canonical_name` de `config/entity_registry.yaml` (los alias se resuelven a ese nombre). Una entidad que no está en el registro, o que está como `candidate`/`proposed`, se clasifica por la definición de rol y se añade a `review_flags`; Claude la propone después en el registro (`first_seen_in: response:<run_id>`) para que el propietario la valide.
6. **Recomendaciones y posiciones.** Registrar `brand_recommended` y `competitors_recommended` solo con recomendación explícita (una recomendación candidata implícita o dudosa = `unclear`). Registrar `brand_position` como entero solo si hay un ranking explícito o una lista ordenada; si no, `N/A`. Indicar la base (`brand_position_basis`, `competitors_recommended_order`). No asignar posiciones por orden de aparición en prosa. En un prompt no elegible, una recomendación espontánea de Client A no cambia `brand_recommended` (`N/A` por CF05): se anota en `notes`.
7. **Citas.** Copiar todas las URLs visibles exactamente como aparecen (`cited_urls`, con sus parámetros), su dominio sin `www.` en el mismo orden (`cited_domains`), un `source_types` por URL (`official_brand` solo para dominios de `brand.owned_domains`; `brand_group_other` para los de `brand.group_domains`, como client-a-group.example o Client A de otros países, que no cuentan como dominio principal: P2) y las URLs de dominios propios de Client A (`brand_url_cited`). `official_source_present` se deriva de `source_types`. `target_url_cited` se decide comparando con `target_url_at_run` tras la normalización de `data_dictionary.yaml → url_normalization` (ignora `utm_*` y otros parámetros de seguimiento y el fragmento; conserva los demás parámetros).
8. **Fuente sin URL (C2).** Si la respuesta atribuye información a una fuente sin URL copiable ("según client-a.example", "la web de Client A"), no se inventa la URL: `cited_brand_domain = unclear` (o `official_source_present = unclear` si la fuente es otra posiblemente oficial) y el texto literal va en `notes`. Sin URLs visibles, `cited_brand_domain` solo puede ser `no` o `unclear` (CF20).
9. **Separar observación e inferencia.** `observation_summary` = qué dice la respuesta; `evidence_notes` = citas literales breves que justifican cada clasificación; `diagnosis_hypothesis` = solo hipótesis marcadas como tales (o `N/A`). No mezclar capas.
10. **Ambigüedades.** Cualquier duda (entidad que podría o no ser competidor, recomendación implícita, fuente sin URL, dominio que parece del grupo Client A pero no está en `brand.group_domains`) se marca con `unclear` en el campo afectado si procede y se describe en `review_flags`, con `qc_status = needs_human_review` hasta que el propietario lo resuelva. Al resolverla, la explicación pasa a `notes`, `review_flags = none` y se registra una versión nueva (`change_type = qc_decision`). Todo `unclear` necesita explicación en `notes` o `review_flags`.
11. **Valores ausentes.** Aplicar la regla de cada campo (`config/data_dictionary.yaml → value_semantics`): `no` = evaluado y ausente; `N/A` = no aplica / no hay valor; `unclear` = evidencia no concluyente; `not_assessed` = no evaluado. No usar `N/A` como comodín para toda una respuesta sin visibilidad.
12. **Exactitud de las afirmaciones.** Registrar `verifiable_claims_present`. `claim_accuracy` queda en `not_assessed` (o `N/A` si no hay afirmaciones): la verificación es un paso **separado** con fuente externa y fecha (`claim_accuracy_protocol.md`). Nunca se da por correcta una afirmación porque lo diga el modelo.
13. **Clasificar** `result_class` con `config/scoring.yaml → result_class_criteria`, derivar `brand_citation_without_mention` y fijar `primary_run`.
14. **Registrar con la herramienta.** Escribir la fila en un JSON temporal (fuera del proyecto o en la carpeta de trabajo de la sesión) con todas las columnas **salvo** `response_sha256`, `response_body_sha256`, `response_text`, `record_version` y `record_updated_at`, y ejecutar `python -B tools/record_row.py --row fila.json --change-type created --reason "..."`. La herramienta calcula esos campos desde el original, valida el registro completo y, solo si no hay errores, actualiza `data/run_log.csv` y añade la entrada al historial. Si rechaza la fila, no se ha escrito nada: corregir y repetir. **No se edita `run_log.csv` a mano.**
15. **Validar** con `python -B tools/validate_benchmark.py --self-test`. `qc_status = passed` solo sin errores y con `review_flags = none` (el validador lo comprueba).
16. **Informar** al propietario de qué filas (`run_id` y versión) se han añadido o modificado, qué quedó en `needs_human_review` y por qué, y de cualquier aviso de duplicado.
17. **Evaluar la calidad (M6, P3).** Después de registrar la fila, cada criterio Q1-Q9 del prompt (`prompts.yaml → quality_criteria`) se evalúa en `data/quality_review.csv`: una fila por criterio y ejecución (`review_id` QR-R01-nnnn), con `result` (`cumple`, `parcial`, `no_cumple`, `no_aplica`, `no_verificable`), una cita literal de la respuesta en `evidence_quote` (obligatoria en `cumple` y `parcial`; el validador comprueba que aparece en la respuesta) y las referencias usadas (`OSnn`, `LCnn`, `CRnn`, `SCnn`, `V-R01-nnnn`). Las afirmaciones con `usable_as_accuracy_criterion = no` en `data/claims_matrix.csv` (p. ej. LC06 y LC07, `unable_to_verify`) solo admiten `no_verificable` o `no_aplica`. `owner_review = pending` hasta que el propietario lo revise. Este registro no modifica el run_log ni el original.
18. **No calcular ni publicar métricas** hasta que todas las filas de la ronda tengan `qc_status = passed` y el validador no dé errores. `python -B tools/compute_metrics.py --round R01` aplica esa puerta (`scoring.yaml → reporting.gate`).

## Valores por defecto según el estado de la ejecución (C1)

Los `N/A` que dependen del catálogo y no de la respuesta se escriben igual en todas las filas: `brand_recommended = N/A` si `recommendation_eligible = no`, y `target_url_at_run = target_url_cited = N/A` si `target_url_status_at_run ≠ validated` (`data_dictionary.yaml → value_semantics.config_derived_na`). Copiarlos no es inventar datos.

| Situación | execution_status | run_validity | extraction_status | primary_run | Campos de contenido | result_class | qc_status |
|---|---|---|---|---|---|---|---|
| Respuesta completa, protocolo cumplido | `completed` | `valid` | `extracted` | según la regla | evaluados (`yes`/`no`/`unclear`) | según reglas 4-8 | `passed` o `needs_human_review` |
| Desviación menor documentada | `completed` | `partial` | `extracted` | según la regla | evaluados | según reglas 4-8 | ídem |
| Desviación grave (chat reutilizado, prompt alterado, regenerada) | `completed` | `invalid` | `extracted` | `no` | evaluados (no cuentan) | `invalid_run` | `passed` si está bien registrada |
| Error del motor, sin respuesta | `failed` | `invalid` | `not_applicable` | `no` | `not_assessed` (*) | `invalid_run` | `passed` si está bien registrada |
| Respuesta truncada o copia parcial | `incomplete` | `invalid` | `not_applicable` | `no` | `not_assessed` (*); lo visto va a `observation_summary`/`notes` | `invalid_run` | ídem |
| Original guardado, extracción pendiente | `completed` | `valid`/`partial` | `pending` | según la regla | `not_assessed` (*) | `not_assessed` | `pending` |

(*) `not_assessed` en `mentioned_brand`, `cited_brand_domain`, `brand_citation_without_mention`, `brand_url_cited`, `brand_position`, `brand_position_basis`, `competitors_*`, `other_entities_mentioned`, `official_source_present`, `cited_domains`, `cited_urls`, `source_types`, `verifiable_claims_present`, `claim_accuracy` y `freshness_risk`; `brand_recommended = not_assessed` solo si el prompt es elegible; los N/A de catálogo según el párrafo anterior. Sin respuesta (`failed`): `response_file`, hashes y `response_text` = `N/A`. Las filas `invalid_run` y `not_assessed` nunca entran en las métricas de visibilidad (filtro base de `scoring.yaml`). El validador incluye estas filas canónicas en su self-test.

## Ejemplos de valores (respuesta válida en la que Client A no aparece)

| Campo | Valor | Motivo |
|---|---|---|
| `mentioned_brand` | `no` | evaluado: no se nombra |
| `cited_brand_domain` | `no` | evaluado: ninguna URL de client-a.example |
| `brand_url_cited` | `N/A` | no existe URL de Client A que registrar |
| `brand_position` / `brand_position_basis` | `N/A` / `N/A` | Client A no aparece |
| `brand_recommended` | `no` (prompt elegible) o `N/A` (no elegible) | regla CF05-CF07 |
| `competitors_recommended` | `N/A` si no se recomienda ninguno | |
| `claim_accuracy` | `not_assessed` (hay afirmaciones) o `N/A` (no las hay) | verificación separada |
| `result_class` | `visibility_loss` | ejecución válida, sin mención ni cita |

## Varias ejecuciones del mismo prompt (C4)

- Re-ejecutar un prompt crea una fila nueva (`nn` siguiente); nunca sustituye a la anterior.
- **Cuenta la primera ejecución válida**: entre las filas del mismo `round_id` y `prompt_id` con `execution_status = completed` y `run_validity ∈ {valid, partial}`, la de `nn` más bajo lleva `primary_run = yes` y el resto `no`. Así no se puede elegir la respuesta que más guste. Las demás se informan como variabilidad.
- Si una ejecución que contaba pasa a `invalid`, el cambio y el `primary_run = yes` de la siguiente válida se registran juntos (un JSON con una lista de dos filas; la segunda con `"_change_type": "primary_run_update"`).

## Duplicados (C4)

El validador compara `response_body_sha256` (hash del cuerpo normalizado, independiente de la cabecera y de los saltos de línea):

| Caso | Resultado |
|---|---|
| Mismo `response_file` o mismo `response_sha256` en dos filas | error (bloqueo) |
| Misma respuesta, misma ronda y mismo prompt | error: posible doble registro |
| Misma respuesta, misma ronda y otro prompt | error: posible respuesta pegada en el prompt equivocado |
| Cualquiera de los dos anteriores con `duplicado_revisado:<run_id de la otra fila>` en `notes` | aviso (el propietario confirmó que es legítimo) |
| Misma respuesta en rondas distintas | aviso |

Nunca se elimina una fila automáticamente: un registro erróneo se corrige con una versión nueva (p. ej. `run_validity = invalid` y motivo en `notes`).

## Historial y reprocesamiento (C3)

- `data/run_log.csv` contiene siempre la **versión vigente** de cada fila (`record_version` más alta). Cada versión, incluida la primera, tiene una entrada en `data/extraction_history.csv` con la fila completa (salvo `response_text`, anclado por `response_body_sha256`), el tipo de cambio (`created`, `extraction`, `correction`, `reclassification`, `qc_decision`, `response_correction`, `primary_run_update`), el motivo y los campos cambiados.
- El historial es **append-only** y encadenado: cada entrada guarda el hash de la anterior. Editar o borrar una entrada, o editar `run_log.csv` sin registrar la versión, lo detecta el validador.
- **Reprocesar** una extracción (p. ej. tras decidir D4 o D6) = preparar la fila corregida y ejecutar `tools/record_row.py` con `change_type = reclassification` o `correction`. El original de `data/responses/` no se toca.
- **Reconstruir una versión anterior:** `python -B tools/validate_benchmark.py --history R01-G2-003-01` muestra cada versión y lo que cambió; la fila exacta de la versión *n* es `row_snapshot_json` de su entrada más el cuerpo de su `response_file`.

## Trazabilidad

`run_id` → `response_file` + `response_sha256` (archivo) + `response_body_sha256` (respuesta) → campos extraídos (fila vigente) → historial de versiones → `qc_status` → `source_validation` (`run_id`) → métricas (`tools/compute_metrics.py`). Cualquier cifra de un informe debe poder reconstruirse desde estas piezas.
