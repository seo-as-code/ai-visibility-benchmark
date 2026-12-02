# AI Visibility Benchmark

**Una metodología reproducible y basada en evidencia para medir cómo aparece una marca en las respuestas de los motores
de IA (ChatGPT y similares): si la mencionan, la citan, la recomiendan y si lo que dicen de ella es exacto.**

> **Estado: metodología y herramientas completas y probadas; se muestran con un ejemplo sintético.** La marca
> (`Client A`, `client-a.example`), sus competidores y el catálogo de prompts son ficticios. No se publica ningún dato
> de medición real.
>
> *Read in English: [README.en.md](README.en.md).*

---

## Por qué existe este proyecto

La "visibilidad en IA" o GEO (generative engine optimization) suele presentarse con puntuaciones vagas: un porcentaje
que nadie puede reproducir, un "share of voice" sin unidad o una captura de una respuesta presentada como tendencia. Las
respuestas de los motores son estocásticas, dependen de la configuración (modelo, búsqueda web, memoria) y cambian con el
tiempo, así que una medición seria necesita la misma disciplina que cualquier experimento.

Este proyecto es esa disciplina convertida en un sistema que funciona:

- **Un protocolo**, no un dashboard: cómo se diseñan los prompts, cómo se ejecutan, qué cuenta como ejecución válida y
  qué no.
- **Las respuestas originales se conservan como evidencia**, con hash, y nunca se editan. Cada cifra se puede trazar
  hasta la respuesta exacta de la que sale.
- **Cada métrica declara su numerador, su denominador y sus exclusiones.** "No evaluado", "dudoso" y "no aplica" nunca
  se cuentan en silencio como "no".
- **Mención ≠ cita ≠ recomendación ≠ exactitud.** Se miden por separado, porque una marca puede aparecer sin que se cite,
  citarse sin que se recomiende o recomendarse con información errónea.
- **Sin afirmaciones causales.** Una respuesta de IA es una observación; las hipótesis sobre por qué ocurrió se etiquetan
  como tales y exigen validación.

## Qué mide

| Métrica | Pregunta |
|---|---|
| Mention Rate | ¿En cuántas respuestas válidas se nombra a la marca? |
| Citation Rate | ¿En cuántas se cita su propio dominio como fuente? |
| Recommendation Rate | Cuando el usuario pide una recomendación, ¿con qué frecuencia se recomienda a la marca? |
| Target URL Coverage | ¿Se cita la página de la marca que debería responder a esa intención? |
| Competitor Presence / Recommendation Rate | ¿Con qué frecuencia aparecen o se recomiendan los competidores declarados? |
| Official Source Rate (+ respuestas con fuentes visibles) | ¿La respuesta se apoya en fuentes oficiales? |
| Claim Accuracy Issue Rate | De las afirmaciones comprobadas contra fuentes vigentes, ¿cuántas son erróneas o parcialmente erróneas? |
| Calidad Q1–Q9 | ¿La respuesta es buena para el usuario (canal correcto, pasos seguros, cifras vigentes, fuentes, completitud)? |

Además, cada resultado se clasifica en una de ocho clases deterministas (`visibility_win`, `partial`, `citation_only`,
`visibility_loss`, `unclear`, `not_assessed`, `needs_review`, `invalid_run`) y se segmenta por intención, pilar GEO
(entidad, extractabilidad, evidencia, consenso) y prompts con o sin marca. Detalle:
[`methodology/metric_definitions.md`](methodology/metric_definitions.md).

## Cómo funciona

```mermaid
flowchart LR
    A["Decisiones D1–D6<br/>alcance · prompts · configuración del motor<br/>competidores · URLs objetivo · dominios"] --> B["Catálogo de prompts versionado<br/>(aprobado y congelado por ronda)"]
    B --> C["Ejecución manual<br/>un chat temporal nuevo por prompt<br/>configuración del motor congelada"]
    C --> D["Respuesta original guardada<br/>sin modificar + sha256"]
    D --> E["Extracción<br/>diccionario de 60 columnas<br/>historial append-only"]
    E --> F["Validador<br/>reglas entre campos · duplicados<br/>ejecución primaria · puerta de calidad"]
    F --> G["Métricas<br/>n/N con exclusiones explícitas"]
    F --> H["Verificación de afirmaciones<br/>contra fuentes vigentes"]
    F --> I["Revisión de calidad Q1–Q9"]
    G --> J["Diagnóstico<br/>observación → evidencia → hipótesis<br/>→ validación → recomendación"]
    H --> J
    I --> J
```

1. **Decidir antes de medir** ([`config/decisions.yaml`](config/decisions.yaml)): alcance, diseño de prompts,
   configuración exacta del motor, competidores de referencia, URLs objetivo y dominios propios. No se ejecuta nada
   hasta que están aprobadas.
2. **Diseñar los prompts** con intención, modo de marca, pilar GEO, hipótesis y criterio de éxito explícitos
   ([`prompts/`](prompts)).
3. **Ejecutar a mano** según [`methodology/execution_protocol.md`](methodology/execution_protocol.md): un chat temporal
   nuevo por prompt, texto exacto, sin regenerar y con la configuración registrada en cada ejecución. Solo cuenta la
   **primera ejecución válida** de cada prompt, así que nadie puede quedarse con la respuesta que más le guste.
4. **Extraer y registrar** según [`methodology/extraction_protocol.md`](methodology/extraction_protocol.md): solo hechos
   respaldados por la respuesta, registrados con `tools/record_row.py`, que calcula el hash del original, valida todo el
   registro y añade cada versión a un historial encadenado y append-only.
5. **Validar y calcular**: `tools/validate_benchmark.py` comprueba todas las reglas; `tools/compute_metrics.py` se niega
   a publicar métricas mientras quede alguna fila pendiente de revisión.
6. **Verificar afirmaciones y calidad** por separado
   ([`claim_accuracy_protocol`](methodology/claim_accuracy_protocol.md), [`quality_rubric`](methodology/quality_rubric.md))
   y después **diagnosticar** con el marco de cinco capas
   ([`diagnostic_framework`](methodology/diagnostic_framework.md)).

## Qué lo hace riguroso

| Tema | Cómo se resuelve |
|---|---|
| Reproducibilidad | Configuración del motor congelada por ronda; chats temporales; texto exacto del prompt; versiones de catálogo y metodología registradas en cada fila |
| Elegir la mejor respuesta | Solo cuenta la primera ejecución válida de cada prompt (`primary_run`); las repeticiones se informan como variabilidad |
| Integridad de la evidencia | Las respuestas originales nunca se editan; hash del fichero y del cuerpo; las correcciones crean versiones nuevas; se detecta cualquier manipulación del historial o del registro |
| Denominadores honestos | `unclear`, `not_assessed`, `unable_to_verify` y `N/A` se excluyen y se cuentan, nunca se tratan como `no`; aviso cuando `N < 5` |
| Separación de capas | Observación, evidencia, hipótesis, validación y recomendación se registran por separado |
| Exactitud | Las afirmaciones se comprueban contra fuentes externas vigentes y con fecha; "no se pudo verificar" nunca es "incorrecto" |
| Puerta de calidad | No se calculan métricas mientras haya filas pendientes, marcadas para revisión o con errores de validación |
| Probado | 52 tests de regresión sobre copias temporales con datos sintéticos y un autotest del validador que recorre todas las combinaciones de clases |

## Mapa del repositorio

```text
config/          decisiones (D1–D6), registro de entidades, taxonomía, reglas de puntuación, diccionario de 60 columnas
prompts/         catálogo de ejemplo sintético + reglas de redacción y aprobación
methodology/     ejecución, extracción, métricas, exactitud, rúbrica de calidad, diagnóstico (ES + EN)
tools/           validate_benchmark.py · record_row.py · compute_metrics.py
tests/           tests de regresión (unittest), solo con datos sintéticos
data/            registro, historial, revisión de calidad y plantillas vacíos; ejemplo de matriz de afirmaciones
reports/         plantillas de baseline, brechas de citación y plan de acción
```

## Puesta en marcha

Requiere Python ≥ 3.11 y PyYAML. No hace falta cuenta, API key ni acceso a la red.

```bash
python -m pip install -r requirements.txt
python -B tools/validate_benchmark.py --self-test     # validador + autotest de todas las reglas
python -B -m unittest discover -s tests               # 52 tests de regresión (copias temporales, datos sintéticos)
python -B tools/compute_metrics.py --round R01        # métricas (ninguna todavía: el registro de ejemplo está vacío)
```

## Alcance y límites

- Mide **visibilidad observada en respuestas de IA**, no tráfico, leads, ventas ni ROI.
- La ejecución manual implica muestras pequeñas y alta variabilidad: los resultados son observaciones, no representativos
  de todos los usuarios ni motores.
- Las comparativas y recomendaciones entre marcas son exploratorias: no permiten afirmar liderazgo ni cuota de mercado.
- La metodología y el diccionario de datos están en español (los nombres y valores de los campos, en inglés); la
  metodología tiene traducción completa al inglés (`*.en.md`).

## Proyectos relacionados

- **[Agentic SEO Toolkit](https://github.com/seo-as-code/agentic-seo-toolkit)**: plataforma de auditoría SEO, GEO y de visibilidad en IA basada en evidencia; esta
  metodología es la referencia para su futuro dominio de visibilidad en IA.
- **[Glassbox AI Search](https://github.com/seo-as-code/glassbox-ai-search)** (antes «AI Search Diagnostic Lab»): laboratorio de investigación controlado sobre
  cómo recuperan y usan la evidencia los sistemas de búsqueda con IA; el lado de la caja de cristal.
- **[Caso de estudio GEO](https://github.com/seo-as-code/geo-ai-visibility-case-study)**: primera aplicación real de este protocolo (entonces llamado «GEO Gauntlet») a un
  SaaS B2B, con 51 prompts en ChatGPT.

## Autor y licencia

Diseñado y construido por **Emanuel (SEO as Code)**, con un asistente de programación con IA (Claude Code) bajo revisión
humana explícita.

Copyright © 2026. Todos los derechos reservados. Se publica para que la metodología y el código se puedan leer y evaluar;
no se concede licencia de reutilización. Ver [`LICENSE`](LICENSE).
