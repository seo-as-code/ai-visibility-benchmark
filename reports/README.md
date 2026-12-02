# Informes

Esta carpeta contiene **plantillas vacías**. No hay resultados: el baseline no se ha ejecutado (`project.yaml → baseline_status: not_started`).

| Plantilla | Uso |
|---|---|
| `baseline_report_template.md` | Resumen de una ronda completa: métricas, segmentaciones, patrones e hipótesis. |
| `citation_gaps_template.md` | Ficha por prompt donde Client A no aparece o no se cita client-a.example. |
| `action_plan_template.md` | Oportunidades priorizadas derivadas del diagnóstico. |

## Cómo usarlas

1. Copiar la plantilla con un nombre que incluya la ronda, p. ej. `baseline_report_R01.md`. No editar la plantilla original.
2. Rellenar solo con datos de `data/run_log.csv` y `data/source_validation_*.csv`.
3. Toda tasa con `n/N`. Toda hipótesis marcada como tal.
4. No publicar informes que contengan datos sensibles o respuestas con información confidencial.
