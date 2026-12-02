# Protocolo de exactitud y vigencia de las afirmaciones

> *English: [claim_accuracy_protocol.en.md](claim_accuracy_protocol.en.md).*

Control de calidad **transversal** (no es un quinto pilar GEO). Se aplica a cualquier respuesta con afirmaciones
verificables sobre la marca, sus productos o el tema consultado.

> El proyecto evalúa respuestas y fuentes. **No ofrece asesoramiento** ni recomienda contratar ningún producto.

## Qué afirmaciones requieren comprobación

Precios y tarifas, condiciones, requisitos y elegibilidad, límites, plazos, promociones y regulación. También datos de
entidad verificables (p. ej. si un producto o un canal existe y está disponible en el mercado del proyecto).

## Jerarquía de fuentes

1. **Oficiales de la marca:** página vigente del producto en el sitio de la marca y documentos legales o contractuales
   (`official_product_page`, `official_legal_document`).
2. **Organismos y reguladores oficiales**, cuando corresponda (`official_regulator`).
3. **Fuentes secundarias identificables** (medios, comparadores con autoría y fecha) (`secondary_identifiable`). Solo
   como apoyo; no bastan para `correct_verified` si contradicen a una fuente oficial vigente.

## Separación entre extracción y verificación

La respuesta original es la fuente primaria del **resultado observado** (qué dijo el modelo). No es evidencia de que lo
dicho sea correcto ni vigente. La extracción deja `claim_accuracy = not_assessed`; la verificación es un paso separado,
contra una fuente externa, con URL y fecha de comprobación, registrado en `source_validation`. Nunca se da por correcta
una afirmación porque el modelo la afirme o cite una fuente.

## Procedimiento

1. Extraer cada afirmación verificable de la respuesta original (`response_file`) como texto literal.
2. Crear una fila por afirmación en una copia de `data/source_validation_template.csv`.
3. Consultar la fuente de mayor rango disponible; registrar `source_url`, `source_type`, `checked_date` y, si consta,
   `source_effective_date`.
4. Asignar `validation_status`:
   - `correct_verified`: la fuente vigente confirma la afirmación.
   - `partially_correct`: correcta en parte o con matices relevantes omitidos.
   - `incorrect_verified`: la fuente vigente la contradice.
   - `unable_to_verify`: no se encontró evidencia suficiente. **No equivale a incorrecta.**
   - `outdated_source`: solo se encontró una fuente no vigente.
5. Añadir un extracto breve en `evidence_excerpt`.
6. Consolidar en `run_log.claim_accuracy`:
   - alguna `incorrect_verified` → `incorrect_verified`;
   - si no, alguna `partially_correct` → `partially_correct`;
   - todas `correct_verified` → `correct_verified`;
   - si alguna queda `unable_to_verify`/`outdated_source` sin errores verificados → `unable_to_verify` (distinto de
     `not_assessed`; explicar en `notes`);
   - si no se ha verificado ninguna → `not_assessed`;
   - si `verifiable_claims_present = no` → `N/A`.

## Riesgo de desactualización (`freshness_risk`)

- `high`: la afirmación depende de precios, promociones o condiciones con fecha, o la fuente citada no muestra fecha.
- `medium`: condiciones que cambian con poca frecuencia (requisitos, tarifas estándar).
- `low`: hechos estables (identidad de la entidad, existencia de un canal).
- `not_assessed`: no evaluado.
- `N/A`: la respuesta no contiene afirmaciones verificables.

## Reglas de informe

- No copiar al informe una condición como hecho si no está `correct_verified` con fecha de comprobación.
- Las condiciones cambian: toda verificación caduca. Indicar siempre `checked_date`.
- Distinguir siempre "no he podido verificarlo" de "es incorrecto".
