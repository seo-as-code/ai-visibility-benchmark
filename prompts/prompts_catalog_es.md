# Catálogo de prompts (es-ES)

> *English: [prompts_catalog.en.md](prompts_catalog.en.md).*

`prompts.yaml` es un **catálogo de ejemplo sintético**: marca ficticia `Client A`, dos ejemplos ilustrativos
(`EX-001`, `EX-002`) y seis prompts de muestra en `pending_review`. Ninguno es ejecutable. Un proyecto real redacta su
propio catálogo con estas reglas y lo aprueba (D2) antes de la ronda 1.

## Campos de cada prompt

Esquema completo en `prompts.yaml → field_schema`.

| Necesidad | Campo |
|---|---|
| Identificador único | `id` (+ `version`) |
| Texto exacto | `prompt_text` |
| Intención principal y contexto | `intent`, `user_need`, `user_context` |
| Producto o journey | `product_area` (el aprobado en D1) |
| Modo de marca | `brand_mode` |
| Pilar GEO principal | `geo_pillar_primary` (+ `geo_pillars_secondary`) |
| Elegibilidad para recomendación y justificación | `recommendation_eligible`, `recommendation_eligible_basis` |
| URL objetivo | `target_url`, `target_url_status` (D5) |
| Fuente o evidencia usada para proponerlo | `design_evidence` |
| Hipótesis | `expected_observation` |
| Criterio de éxito | `success_criterion` |
| Por qué importa | `why_it_matters` |
| Dificultad | `difficulty` |
| Estado | `status`: `draft`, `pending_review`, `approved`, `retired` |
| Criterios de calidad | `quality_criteria` (Q1–Q9 de `methodology/quality_rubric.md`) |
| Versión del catálogo | `catalog_version` (cabecera del archivo) |

## Diseño de grupos (ejemplo)

Seis grupos de ocho prompts (48), cada uno con sus temas (`config/taxonomy.yaml → security_topics`), sus intenciones y
una mezcla explícita de prompts con y sin marca. Las comparativas y recomendaciones se tratan como **exploratorias**:
no permiten conclusiones de liderazgo ni de cuota de mercado. Contextos de consulta: `branded`, `generico`,
`comparativo`, `recomendacion` (`config/taxonomy.yaml → query_contexts`).

## Reglas de redacción

- Registro natural de un usuario real, en el idioma y mercado del proyecto.
- Un prompt = una necesidad. Sin instrucciones de formato ("responde en tabla") salvo que sean parte de la necesidad.
- No inducir la respuesta (evitar "¿por qué Client A es el mejor…?").
- En `non_branded` no mencionar ninguna entidad.
- Documentar `user_need`, `expected_observation` y `why_it_matters` en cada prompt.
- `target_url` se deja en `null` y `pending_validation` hasta comprobar manualmente la página. No inventar URLs.
- Cambiar `target_url` (o cualquier `prompt_text`) obliga a subir `catalog_version`. Cada ejecución registra
  `catalog_version`, `target_url_at_run` y `target_url_status_at_run`, así la URL esperada en cada ronda queda trazable.
- `recommendation_eligible` es un booleano de configuración (`true`/`false`); en el CSV se escribe `yes`/`no`.
- Evitar redundancias: dos prompts con la misma intención y necesidad deben justificar su diferencia.

## Flujo de aprobación

1. Redactar con `status: draft`; al terminar la redacción pasan a `pending_review`.
2. Revisión del propietario: intención, pilar, modo de marca, ausencia de sesgo, unicidad de ID, hipótesis y criterio
   de éxito.
3. Validar `target_url` cuando aplique.
4. Pasar a `status: approved` y congelar el catálogo para la ronda (`catalog_status: approved`).
5. Cualquier cambio posterior de texto incrementa `version`; un prompt retirado pasa a `retired` (no se borra).
