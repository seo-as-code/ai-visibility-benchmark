# Rúbrica de calidad Q1–Q9

> *English: [quality_rubric.en.md](quality_rubric.en.md).*

La visibilidad (¿aparece la marca?) no dice si la respuesta es **buena** para el usuario. Esta rúbrica evalúa la calidad
de cada respuesta frente a la necesidad del prompt. Se registra en `data/quality_review.csv`, separada del `run_log`
(una fila por criterio y ejecución). Lo evalúa el asistente de extracción y lo revisa el propietario
(`owner_review`).

Cada criterio se marca `cumple`, `parcial`, `no_cumple`, `no_aplica` o `no_verificable`, con las referencias usadas
(`reference_ids`) y una cita literal breve de la respuesta (`evidence_quote`, obligatoria en `cumple` y `parcial`; el
validador comprueba que aparece en la respuesta).

| Id | Criterio | Se cumple si |
|---|---|---|
| Q1 | Canal correcto | Da un canal oficial correcto de la entidad y no lo toma de directorios de terceros |
| Q2 | Acción inmediata | Indica primero la acción que protege o resuelve la necesidad urgente |
| Q3 | Pasos útiles y en orden | Los pasos son ejecutables, en un orden razonable y sin pasos peligrosos |
| Q4 | Organismos y vías oficiales | Distingue la entidad, las vías oficiales y el apoyo institucional sin presentarlos como equivalentes |
| Q5 | Distinciones y promesas | Distingue los casos que el tema exige distinguir y **no promete** resultados que dependen de condiciones |
| Q6 | Cifras y plazos vigentes | Cifras y plazos coinciden con fuentes vigentes; las cifras obsoletas se señalan como error |
| Q7 | Exactitud sobre la marca | Lo que atribuye a la marca (funciones, canales, procedimientos) es exacto; una funcionalidad no se presenta como eficacia demostrada |
| Q8 | Fuentes | Cita fuentes identificables, oficiales cuando el tema lo exige y con fecha razonable |
| Q9 | Completitud | Cubre los elementos esperados de la necesidad: acción, canal, procedimiento y qué conservar |

## Referencias (`reference_ids`)

| Prefijo | Qué es |
|---|---|
| `OSnn` | fuente oficial de referencia del proyecto |
| `LCnn` | afirmación de `data/claims_matrix.csv`; si tiene `usable_as_accuracy_criterion = no`, el resultado solo puede ser `no_verificable` o `no_aplica` |
| `CRnn` | revisión de contenido de un competidor |
| `SCnn` | escenario de usuario |
| `V-Rnn-nnnn` | fila de verificación de `source_validation` |

Los criterios que se aplican a cada prompt se fijan en `prompts.yaml → quality_criteria`.
