<!-- PLANTILLA VACÍA. No contiene resultados. Claude la copia como data/responses/{round_id}/{run_id}.md -->
# Captura de ejecución

| Campo | Valor |
|---|---|
| run_id | [asignado por Claude: R{ronda}-{prompt_id}-{nn}] |
| round_id | [ ] |
| prompt_id | [ ] |
| prompt_version | [ ] |
| Fecha de ejecución | [YYYY-MM-DD] |
| Chat temporal nuevo | [sí / no] |
| Modelo visible | [texto exacto o "no comprobado"] |
| Búsqueda web | [activada / desactivada / no comprobado] |
| Idioma de la interfaz | [ ] |
| Memoria / instrucciones personalizadas | [activadas / desactivadas / no comprobado] |
| Navegador | [normal / privado / no indicado] |
| Incidencias o desviaciones | [ninguna / descripción] |

Las filas run_id, round_id y prompt_id se escriben sin corchetes ni comillas: el validador comprueba que coinciden con la fila de `data/run_log.csv`.

## Prompt pegado

```text
[texto exacto del prompt aprobado]
```

## Respuesta original (copiada íntegra, sin modificar)

La respuesta va entre los dos marcadores, que no se modifican. Todo lo que hay entre ellos es la respuesta original; su hash normalizado es `response_body_sha256`.

<!-- BENCHMARK:RESPUESTA:INICIO -->
[pegar aquí la respuesta completa, incluidas citas, URLs y referencias a fuentes]
<!-- BENCHMARK:RESPUESTA:FIN -->
