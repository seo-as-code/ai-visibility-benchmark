# Marco de diagnóstico GEO/SEO

> *English: [diagnostic_framework.en.md](diagnostic_framework.en.md).*

## Separación obligatoria

Cada hallazgo se documenta en cinco capas:

1. **Observación:** qué ocurrió en la respuesta y qué se registró (`observation_summary` y campos clasificados).
2. **Evidencia:** prompt, respuesta original (`response_file` + `response_sha256`), cita literal (`evidence_notes`), URL citada, dominio, fecha u otra prueba observable (`run_id`).
3. **Hipótesis:** explicación posible, explícitamente **no confirmada**.
4. **Validación necesaria:** qué revisar para confirmarla o descartarla.
5. **Recomendación:** acción propuesta solo si la evidencia la respalda.

Una respuesta de ChatGPT nunca basta para etiquetar una causa como confirmada. La ausencia de mención no demuestra un problema técnico SEO. No se afirma causalidad entre un cambio de contenido y una respuesta del modelo.

## Flujo de análisis

1. Describir el patrón observado (solo filas con `qc_status = passed`).
2. Identificar los prompts afectados y sus denominadores (`n/N`).
3. Revisar la respuesta íntegra y las fuentes citadas.
4. Identificar la página de Client A que debería responder a la intención, si puede validarse.
5. Revisar la página pública y su adecuación a la intención; no asumir un problema técnico sin comprobarlo.
6. Comparar con las fuentes/URLs de competidores que el modelo utilizó.
7. Asignar hipótesis de causa y confianza (`low`, `medium`, `high`) con justificación.
8. Definir las comprobaciones necesarias para validarla.
9. Proponer acción solo si la evidencia la justifica.
10. Asignar prioridad según impacto potencial, esfuerzo, riesgo y dependencias.
11. Definir el KPI observable en el siguiente Benchmark.
12. Registrar limitaciones por falta de GSC, GA4 y datos de negocio.

## Áreas de hipótesis (categorías de investigación, no diagnósticos automáticos)

| Código | Área | Pregunta de investigación |
|---|---|---|
| `H-ENT` | Entidad | ¿Se identifica a Client A de forma inequívoca? |
| `H-COV` | Cobertura de contenido | ¿Existe contenido público que responda a la necesidad? |
| `H-MAP` | Correspondencia intención-URL | ¿Hay una URL clara para esa intención? |
| `H-EXT` | Extractabilidad | ¿La información es concreta, estructurada y citable? |
| `H-EVI` | Evidencia externa | ¿Qué fuentes de terceros respaldan a Client A o a competidores? |
| `H-CON` | Consenso | ¿Coinciden descripción y condiciones entre fuentes? |
| `H-FRE` | Frescura | ¿La información disponible está vigente y fechada? |
| `H-RET` | Recuperación | ¿El motor parece no acceder a la página (sin confirmarlo)? |
| `H-ENG` | Limitación del motor | ¿El comportamiento es propio del motor o de la configuración? |

## Confianza de la hipótesis

- `low`: un solo caso o evidencia indirecta.
- `medium`: patrón en varios prompts con evidencia observable coherente.
- `high`: patrón repetido + comprobación independiente de la página/fuente que lo respalda.

## Prioridad

- `P0`: riesgo de exactitud de las afirmaciones, error material o problema crítico de confianza **confirmado**.
- `P1`: oportunidad de alto impacto potencial con evidencia suficiente y acción viable.
- `P2`: mejora secundaria o hipótesis que requiere validación adicional.
- `pending_validation`: evidencia o contexto insuficientes para priorizar.

## Uso de `result_class` en el diagnóstico

| Clase | Lectura para el diagnóstico |
|---|---|
| `visibility_win` | Client A mencionado y citado (y recomendado si se pedía). |
| `partial` | Client A mencionado, pero sin cita de client-a.example o sin recomendación cuando se pedía. Leer por motivo (`scoring.yaml → partial_reasons`): `missing_citation` → revisar `H-MAP`, `H-EXT`; `missing_recommendation` → revisar `H-EVI` y consenso; `missing_citation_and_recommendation` → ambos. |
| `citation_only` | client-a.example citado sin que el texto nombre a Client A. Observación independiente: la página se recupera pero la entidad no se atribuye. Revisar `H-ENT`. |
| `visibility_loss` | Ejecución válida y evaluada sin mención ni cita. Revisar `H-COV`, `H-MAP`, `H-EVI`, `H-RET`. No demuestra un problema técnico. |
| `unclear` | Evidencia ambigua: no se usa para hipótesis hasta resolverla. |
| `not_assessed` | No evaluado: no se infiere nada. |
| `needs_review` | Combinación contradictoria: corregir la extracción antes de analizar. |
| `invalid_run` | Ejecución fallida, incompleta o inválida: se informa como incidencia del protocolo, **nunca** como pérdida de visibilidad. |

Reglas completas y orden de aplicación: `config/scoring.yaml → result_class_criteria` y `methodology/metric_definitions.md`.
