# Baseline GEO — Client A — Ronda `[round_id]`

> Plantilla. Sustituir los campos entre corchetes con la salida de `python -B tools/compute_metrics.py --round [round_id]` (sin `--preview`). No incluir cifras no calculadas.

## 1. Objetivo y alcance
- Objetivo: `[...]`
- Producto/journey: `[product_scope.name]`
- Mercado / locale: `[market]` / `[locale]`
- Fuera de alcance: tráfico, leads, contratación, ingresos, ROI (sin GA4/GSC ni datos internos).

## 2. Fecha y configuración
- Fechas de ejecución: `[desde – hasta]`
- Motor: ChatGPT Go — Configuración: `[engine_configuration]`
- Modo: manual, un chat temporal nuevo por prompt; extracción y control de calidad por Claude Code
- Versión de metodología / catálogo: `[methodology_version]` / `[catalog_version]`

## 3. Volumen
| Prompts planificados | Ejecutados | Válidos (`valid`+`partial`) | `invalid_run` (fallidas/incompletas/inválidas) | `qc_status = passed` | Re-ejecuciones | Válidas que no cuentan (`primary_run = no`) |
|---|---|---|---|---|---|---|
| `[ ]` | `[ ]` | `[ ]` | `[ ]` | `[ ]` | `[ ]` | `[ ]` |

Distribución de `result_class` (todas las filas): `[visibility_win n/N · partial n/N · citation_only n/N · visibility_loss n/N · unclear n/N · not_assessed n/N · needs_review n/N · invalid_run n/N]`

## 4. Método y limitaciones
- `[Resumen del protocolo y desviaciones registradas]`
- Las respuestas son observaciones puntuales; no representan a todos los usuarios ni motores.
- Afirmaciones sin verificar contra la fuente normativa (`data/claims_matrix.csv` con `usable_as_accuracy_criterion = no`): `unable_to_verify`, no se usan como criterio de exactitud.
- Comparativas y recomendaciones exploratorias: sin conclusiones de liderazgo ni de cuota de mercado; Share of Voice (M7) exploratorio, no es tráfico ni cuota real.
- `[Otras limitaciones]`

## 5. Métricas base
| Métrica | n/N | % | Excluidas (motivo) |
|---|---|---|---|
| Mention Rate | `[ ]` | `[ ]` | `[ ]` |
| Citation Rate (client-a.example) | `[ ]` | `[ ]` | `[ ]` |
| Citación de client-a.example sin mención | `[ ]` | `[ ]` | `[ ]` |
| Recommendation Rate | `[ ]` | `[ ]` | `[ ]` |
| Target URL Coverage | `[ ]` | `[ ]` | `[ ]` |
| Competitor Presence Rate | `[ ]` | `[ ]` | `[ ]` |
| Competitor Recommendation Rate | `[ ]` | `[ ]` | `[ ]` |
| Respuestas con fuentes visibles | `[ ]` | `[ ]` | `[ ]` |
| Official Source Rate (desglose Client A / competidor / regulador) | `[ ]` | `[ ]` | `[ ]` |
| Official Source Rate, solo respuestas con fuentes | `[ ]` | `[ ]` | `[ ]` |
| Claim Accuracy Issue Rate (parcial / completo; `unable_to_verify` aparte) | `[ ]` | `[ ]` | `[ ]` |

Motivos de `partial`: `[sin cita n/N · sin recomendación pedida n/N · ambos n/N]`. Búsqueda web en la ronda: `[on / off / not_verified]`.

## 6. Resultados por intención
| Intención | Mention n/N | Citation n/N | Recommendation n/N |
|---|---|---|---|
| `[intent]` | `[ ]` | `[ ]` | `[ ]` |

## 7. Resultados por pilar GEO
| Pilar | Mention n/N | Citation n/N | Recommendation n/N |
|---|---|---|---|
| `[pillar]` | `[ ]` | `[ ]` | `[ ]` |

## 8. Branded vs non-branded
| Métrica | Branded n/N | Non-branded n/N | Diferencia (pp) | Aviso de muestra |
|---|---|---|---|---|
| `[ ]` | `[ ]` | `[ ]` | `[ ]` | `[N<5?]` |

## 9. Dominios y URLs más citados
| Dominio / URL | Nº de ejecuciones en que aparece | Tipo de fuente |
|---|---|---|
| `[ ]` | `[ ]` | `[ ]` |

## 10. Competidores
| Entidad | Mencionada (n/N) | Recomendada (n/N) |
|---|---|---|
| `[ ]` | `[ ]` | `[ ]` |

## 11. Incidencias de exactitud y vigencia
| run_id | Afirmación | Estado de validación | validation_id |
|---|---|---|---|
| `[ ]` | `[ ]` | `[ ]` | `[ ]` |

## 12. Patrones observados
- Observación: `[ ]` — Evidencia: `[run_ids]`

## 13. Hipótesis pendientes
| Hipótesis | Área | Confianza | Validación necesaria |
|---|---|---|---|
| `[Hipótesis: ...]` | `[H-xxx]` | `[ ]` | `[ ]` |

## 14. Siguientes pasos
- `[ ]`
