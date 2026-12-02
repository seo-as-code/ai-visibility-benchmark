# Protocolo de ejecución manual (ChatGPT, chat temporal)

> *English: [execution_protocol.en.md](execution_protocol.en.md).*

> El experimento **no puede marcarse `ready_to_run`** mientras `product_scope.status` sea `pending_confirmation` o no haya prompts `approved`.

## Reparto de tareas

| Quién | Qué |
|---|---|
| Propietario | Ejecuta cada prompt en ChatGPT, copia la respuesta íntegra y la entrega a Claude Code con los datos de la ejecución. No rellena el CSV. |
| Claude Code | Guarda el original, extrae y clasifica según `extraction_protocol.md`, añade la fila a `data/run_log.csv`, valida y comunica las filas añadidas o pendientes de revisión. |

## Principios

- Ejecución totalmente manual. Sin scraping, extensiones de captura automática ni APIs.
- **Un chat temporal nuevo por prompt**, texto exacto del catálogo, sin contexto adicional.
- Misma configuración de ChatGPT durante toda la ronda (decisión D3).
- Una respuesta es una observación del experimento, no una verdad. Los resultados no son representativos de todos los usuarios ni de todos los motores.

## Limitaciones del chat temporal (registrar, no ocultar)

- El chat temporal reduce la influencia del historial y de la memoria de conversaciones, pero **no garantiza respuestas idénticas** entre ejecuciones: el motor es estocástico y puede cambiar de modelo o de fuentes.
- La navegación privada o de incógnito del navegador **no desactiva por sí sola** la personalización de la cuenta (la sesión sigue iniciada). Por eso no es un requisito del protocolo; si se usa, se registra en `browser_mode`.
- La configuración relevante (modelo visible, plan, idioma, búsqueda web, memoria, instrucciones personalizadas y cualquier limitación observable) se registra en cada ejecución. **No se afirma que algo está desactivado si no se ha comprobado**: se escribe `not_verified`.

## Checklist pre-ronda (una vez por ronda)

- [ ] `config/decisions.yaml`: D1-D6 en `approved` (y el mismo estado en `project.yaml → pending_decisions`).
- [ ] `project.yaml`: `product_scope.status = confirmed`.
- [ ] `config/entity_registry.yaml`: competidores de referencia en `validated` o `rejected` para el producto de D1.
- [ ] `config/taxonomy.yaml`: `status = approved`.
- [ ] `prompts/prompts.yaml`: `catalog_status = approved`, todos los prompts de la ronda en `approved`, `catalog_version` anotada.
- [ ] URLs objetivo validadas o marcadas `pending_validation` / `not_applicable` (no se inventan).
- [ ] Configuración de ChatGPT comprobada y anotada en `engine.frozen_configuration` → `engine.configuration_frozen: true`.
- [ ] `round_id` asignado (p. ej. `R01`) y `experiment_version` = `methodology_version`.
- [ ] Copia de seguridad de `data/run_log.csv` y `data/extraction_history.csv`.
- [ ] `python -B -m unittest discover -s tests` sin fallos.

## Pasos por prompt (propietario)

1. Confirmar que el prompt está `approved` y anotar su `id` y `version`.
2. Abrir ChatGPT con la configuración acordada y **iniciar un chat temporal nuevo**. No reutilizar una conversación usada para otro prompt.
3. Pegar el **texto exacto** del prompt aprobado. No añadir contexto, no reformular, no corregir.
4. Esperar a que la respuesta termine por completo. **No regenerar** ni elegir una respuesta alternativa, ni pedir aclaraciones, aunque el resultado no guste.
5. Copiar la **respuesta completa**, incluidas citas, URLs, enlaces y referencias a fuentes (desplegar el panel de fuentes si existe y copiar lo visible).
6. Anotar `prompt_id`, fecha, configuración observada (lo no comprobado como "no comprobado") e incidencias o desviaciones (o "ninguna").
7. Entregar todo a Claude Code (puede usarse `data/responses/_response_capture_template.md` como guía).
8. Cerrar el chat temporal antes del siguiente prompt.

Si la respuesta falla, se corta o no puede copiarse completa, se entrega igualmente lo que haya con la incidencia: se registrará como `failed`/`incomplete`, nunca como pérdida de visibilidad. Una re-ejecución posterior es una fila nueva con su propio `run_id` y se justifica en `notes`; no sustituye a la anterior. En las métricas cuenta solo la **primera ejecución válida** de cada prompt en la ronda (`primary_run = yes`); las demás se informan como variabilidad (ver `extraction_protocol.md`).

## Pasos por ejecución (Claude Code)

Ver `extraction_protocol.md`. Resumen: guardar el original en `data/responses/{round_id}/{run_id}.md` (respuesta entre marcadores, sin modificar) → extraer solo hechos respaldados → clasificar con el diccionario → registrar con `tools/record_row.py`, que calcula los hashes, valida y añade la versión al historial (una corrección posterior es una versión nueva de la misma fila; la versión anterior queda en `data/extraction_history.csv` y el original nunca se sobrescribe) → informar de las filas añadidas y de las que necesitan revisión humana.

## Desviaciones del protocolo

| Desviación | Registro | Efecto |
|---|---|---|
| Chat normal en lugar de temporal | `chat_mode = standard_new_chat` + `protocol_deviation` | `run_validity = partial` (o `invalid` si hubo contexto previo relevante) |
| Chat reutilizado | `chat_mode = reused_chat` | `invalid` |
| Prompt modificado o con contexto añadido | `protocol_deviation` | `invalid` |
| Respuesta regenerada o elegida entre alternativas | `protocol_deviation` | `invalid` |
| Configuración distinta de la congelada | `engine_configuration` + `protocol_deviation` | `partial` o `invalid` según impacto (documentar) |
| Respuesta truncada / copia parcial | `execution_status = incomplete` | `invalid` |
| Error del motor | `execution_status = failed` | `invalid` |

## Checklist post-ronda

- [ ] Todas las filas pasan `python -B tools/validate_benchmark.py --self-test` sin errores (incluye historial, duplicados y `primary_run`).
- [ ] Avisos de duplicado revisados con el propietario.
- [ ] Ninguna fila queda en `qc_status = pending` o `needs_human_review` sin decisión.
- [ ] Afirmaciones verificables comprobadas (fuente y fecha) o marcadas `not_assessed` / `unable_to_verify`.
- [ ] Métricas calculadas con `python -B tools/compute_metrics.py --round R01` (lee `scoring.yaml`; muestra `n/N` y exclusiones).
- [ ] Desviaciones del protocolo y ejecuciones `invalid_run` resumidas en el informe.

## Protocolo D3 para la ronda 1 (configuración del motor)

Se aprueba como decisión D3 (`config/decisions.yaml`). No se da por hecho que una opción de la
interfaz exista: el propietario la comprueba antes de la ronda y anota lo que ve. **No se empieza la ronda hasta comprobar la
configuración real y congelarla.** Si no se puede activar o verificar la búsqueda web, se para y se comunica.

**Condiciones fijas para toda la muestra principal**

| Condición | Valor | Cómo se comprueba y se registra (claves de `engine_configuration`, P1) |
|---|---|---|
| Idioma y mercado | los del proyecto; desde el mercado del proyecto, sin VPN | `locale`; `ui_language` |
| Plan | ChatGPT Go, si sigue siendo el plan disponible al ejecutar | `plan=<texto visible>` y `engine = ChatGPT Go`. Si el plan cambia, no se ejecuta: se amplía `engine.allowed_values` y se decide de nuevo |
| Modelo | el texto exacto que muestre la interfaz; nunca uno supuesto | `model=<texto visible>`; si no se ve, `model=not_recorded` |
| Búsqueda web | **activada** expresamente en cada chat de la muestra principal | `web_search_mode=forced` (configuración); `web_search=on` solo si la interfaz muestra que buscó (fuentes o indicación de búsqueda). Si no se ve, `web_search=not_verified` y `protocol_deviation` (el validador lo exige) |
| Hora | hora de envío del prompt | `run_started_at=YYYY-MM-DDTHH:MM:SSZ` (UTC); su fecha es `run_date` o el día anterior |
| Chat | un chat temporal nuevo por prompt, cerrado antes del siguiente | `chat_mode = temporary_new_chat` |
| Memoria e instrucciones personalizadas | desactivadas y comprobadas en la configuración de la cuenta antes de la ronda | `memory=off`, `custom_instructions=off`; si no se pudo comprobar, `not_verified` |
| Otras condiciones visibles | lo que muestre la interfaz y se quiera conservar | `interface_conditions=<texto sin ';'>`; avisos o límites en `observed_limits` |
| Navegador | normal; el modo privado no es requisito | `browser_mode` |
| Ventana | todas las primarias en un máximo de 5 días laborables (M3) | `run_date`; la desviación se anota en `protocol_deviation` y en el informe |

Claves y valores admitidos: `config/data_dictionary.yaml` → `engine_configuration_keys`. Ejemplo de una fila (valores ilustrativos;
los reales los anota el propietario): `plan=Go; model=<texto visible>; web_search_mode=forced; web_search=on;
run_started_at=2026-01-05T09:15:00Z; ui_language=es; memory=off; custom_instructions=off`.

**Procedimiento antes de la ronda (una vez)**

1. Comprobar en la interfaz el plan, el modelo visible, cómo se activa la búsqueda web, y el estado de la memoria y de las instrucciones
   personalizadas. Anotar lo visto. Si la búsqueda web no se puede activar de forma explícita o no se puede verificar, **parar y
   comunicarlo**: no se sustituye por el comportamiento por defecto.
2. Escribir la cadena congelada (sin `run_started_at`, `web_search` ni `observed_limits`, que cambian en cada ejecución) en
   `project.yaml → engine.frozen_configuration` y poner `engine.configuration_frozen: true`. Lo hace o lo confirma el propietario.
   El validador exige que tenga todas las claves fijas y `web_search_mode=forced` (`engine.required_configuration`).
3. Desde ese momento, una fila cuya configuración difiera de la congelada sin `protocol_deviation` es un error de validación.

**Procedimiento por prompt**: el de "Pasos por prompt" de este documento, más activar la búsqueda web en cada chat temporal nuevo
de la misma forma y anotar la hora de envío (`run_started_at`).

**Experimentos aparte.** Un control sin búsqueda web nunca se mezcla con la muestra principal: necesitaría su propio `round_id` y una
decisión nueva. Las repeticiones de control (M1) se hacen después de obtener la primaria válida de su prompt, son filas nuevas con
`primary_run = no` y llevan `m1_control_repeat` en `notes`.

**Evaluación de calidad (M6).** Q1-Q9 se registran en `data/quality_review.csv` (una fila por criterio y ejecución), separado
del registro original. Ver `methodology/extraction_protocol.md`.
