# Respuestas originales

Esta carpeta guarda la **respuesta original íntegra** de cada ejecución, tal como la copió el propietario desde ChatGPT. Ahora está vacía: el Benchmark no se ha ejecutado.

## Convención

- Ruta: `data/responses/{round_id}/{run_id}.md`, p. ej. `data/responses/R01/R01-G2-003-01.md`.
- Un archivo por ejecución, creado a partir de `_response_capture_template.md`. La cabecera declara `run_id`, `round_id` y `prompt_id` sin corchetes; el validador comprueba que coinciden con la fila.
- La respuesta se pega **sin modificar** entre `<!-- BENCHMARK:RESPUESTA:INICIO -->` y `<!-- BENCHMARK:RESPUESTA:FIN -->`: sin corregir erratas, sin reformatear, sin recortar. Cada marcador aparece una sola vez.
- `run_log.csv` enlaza el archivo con dos hashes que calcula `tools/record_row.py`:
  - `response_sha256`: bytes del archivo completo. Si el archivo cambia, el validador da error.
  - `response_body_sha256`: solo la respuesta, normalizada (sin BOM, saltos de línea LF, sin líneas en blanco en los extremos). No depende de la cabecera ni de Windows/Linux, y sirve para detectar la misma respuesta registrada dos veces.
- `response_text` de la fila es una copia de la respuesta normalizada; el validador comprueba que coincide.
- Los archivos no se editan ni se borran después de registrarlos. Si el propietario corrige la captura, se crea un archivo nuevo (`{run_id}_v2.md`, `_v3.md`...), el anterior se conserva, y la fila se actualiza con `tools/record_row.py --change-type response_correction`; la versión anterior de la fila queda en `data/extraction_history.csv`.
- No guardar datos personales ni información confidencial. Si una respuesta los contuviera, avisar antes de guardarla.

Calcular a mano el hash del archivo (comprobación): `python -c "import hashlib,sys;print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" data/responses/R01/R01-G2-003-01.md`
