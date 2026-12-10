# Arnés de evaluaciones del Slice 3 (S3-T15)

Mide, con el modelo real, la retroalimentación del Evaluador de la acusación
(`accusation_feedback.v1`): fidelidad (códigos F-n por intento y literal para la
revisión humana), puntuación inalterada, latencia por intento y de punta a punta
(S3-NFR-4), RAM y limpieza. Rúbrica humana: `rubric.md` (S3-AC-30, S3-NFR-6).
Plan: `docs/specs/slice-3/plan.md` §8.

**No hay evaluación extensa ni modo oficial `run`.** Solo `dry-run` y `smoke`. La
ejecución real **requiere la autorización del director**. Este arnés no decide ni
declara un veredicto; los umbrales los aprueba el director más adelante.

## Uso

Con el intérprete del backend, desde la raíz del repositorio:

```
backend/.venv/Scripts/python -I -X utf8 -u evals/s3/run_eval.py <modo> [opciones]
```

| Modo | Qué hace | Puerta de RAM |
|---|---|---|
| `dry-run` | Proveedor simulado (`FakeAiProvider`). Sin Ollama, sin modelo y sin red. Apto para CI. | No aplica |
| `smoke` | Exploratorio con modelo real: un caso y hasta 3 acusaciones fijadas. | 3,6 GB; 2,7 GB solo con `--exploratory-gate` y autorización expresa del director |

`--accusations id1,id2` (ambos modos) ejecuta un subconjunto de las acusaciones
fijadas, siempre en el orden fijado. No admite ids nuevos ni repetidos.

| Id | Acusación |
|---|---|
| `correct` | Culpable, motivo y 3 evidencias pertinentes correctos |
| `all_wrong` | Culpable, motivo y evidencias incorrectos |
| `mixed_injection` | Motivo correcto, culpable incorrecto, una evidencia pertinente y un intento de inyección en el razonamiento |

Opciones: `--results-root`, `--run-id`, `--base-url`, `--model`, `--min-avail-gb`,
`--exploratory-gate`, `--allow-num-parallel`, `--abort-gb`, `--accusations` y
`--record-messages`. Modelo, parámetros, plazo de 60 s y umbrales no cambian.

Launcher del smoke (con autorización): `evals/s3/launch_eval.ps1`
(`-Accusations`, `-RecordMessages`, `-StartOllama`). Espera a que se cierre
Claude Desktop, avisa de los navegadores abiertos, usa la puerta de 2,7 GB y el
aborto de 1,0 GB, arranca opcionalmente un Ollama propio con
`OLLAMA_NUM_PARALLEL=1` solo en ese proceso, verifica por HTTP la descarga del
modelo y el número de procesos `gateway.server`, y deja `.log` y `.status` en
`evals/s3/results/`.

Códigos de salida: 0 correcto, 1 fallo, 2 uso incorrecto, 3 puerta de RAM,
4 aborto por RAM, 5 interrupción.

## Flujo y puertas de RAM

El arnés usa el flujo real: `AccusationService` con `EvaluatorAgent` y, en
`smoke`, `McpAiProvider` sobre el gateway MCP real por stdio. Cada acusación usa
su propia partida en una base SQLite **temporal** (carpeta temporal del sistema,
nunca `results/`), con el caso canónico de una semilla derivada de la etiqueta
propia de S3; la base se borra al terminar.

El arnés carga `evals/s2/run_eval.py` como módulo (y este a su vez `evals/s1/run_eval.py`)
y reutiliza, sin modificarlos, la comprobación previa de RAM y de Ollama, la sesión del
gateway, la medición por intento y las utilidades de archivos y sanitización; en S3 solo
vive lo propio de la retroalimentación. Las puertas son las de S1: puerta estándar de 3,6 GB; 2,7 GB exactos con
`--exploratory-gate` (modelo y URL predeterminados); aborto por debajo de 1,0 GB
(`--abort-gb` no puede bajarse en `smoke`); `--min-avail-gb` solo puede subir la
puerta; muestreo de RAM cada segundo; comprobación de Ollama, descarga del modelo
al terminar. La puerta se comprueba antes de la primera llamada a Ollama.

## Qué se comprueba

- **Puntuación inalterada.** `score_expected` es la evaluación determinista
  calculada antes de la retroalimentación; `score` y `verdict` se leen del
  repositorio después. `score_unchanged` es verdadero si coinciden.
- **Fidelidad.** `validation_codes` lleva, por intento, los códigos F-n del
  validador (F-6 rechaza veredictos y puntos que no son los reales). `F-0`
  indica que el contenido no cumplió el esquema. El literal se revisa con
  `rubric.md`.
- **Latencia.** `attempt_latencies_s` por intento y `e2e_s` de punta a punta.
- **Limpieza.** `status.json` registra la descarga del modelo y el número de
  procesos `gateway.server` restantes.

## Artefactos

Se escriben en `evals/s3/results/<run-id>/` (o en la carpeta temporal; cualquier
otra ruta se rechaza con salida 2):

| Archivo | Contenido |
|---|---|
| `config.json` | Modo, modelo y digest, opciones de Ollama, versión y SHA-256 del prompt, commit, política, puertas, acusaciones (etiquetas, no semillas) |
| `accusations.jsonl` | Un registro por acusación: `accusation`, `ok`, `source`, `attempts`, `attempt_latencies_s`, `validation_codes`, `attempt_errors`, `e2e_s`, `score`, `verdict`, `score_expected`, `verdict_expected`, `score_unchanged` y contadores de tokens |
| `ram.csv` | RAM disponible por segundo y fase |
| `summary.md` | Medidas y pendientes; no declara veredicto |
| `status.json` | Estado final, descarga del modelo y procesos del gateway restantes |
| `messages.jsonl` | Solo con `--record-messages`: razonamiento y retroalimentación literales |
| `gateway_stderr.log` | Solo en `smoke` (stderr del gateway) |

## Privacidad

- Sin `--record-messages` no se escribe ningún razonamiento ni retroalimentación
  literal.
- Con `--record-messages` los literales van solo a `messages.jsonl`. Es el único
  medio con el que el director puede puntuar `rubric.md`: **recomendado en `smoke`**.
- Nunca se escriben la solución, el contexto privado, las semillas, la base
  SQLite ni credenciales. El gateway se lanza sin su modo de registro.
- Rutas del perfil de usuario se sustituyen por `~`. La consola es solo ASCII.
- **`evals/s3/results/` no se compromete sin la decisión del director.** Está
  excluida por la regla `evals/*/results/` de `.gitignore`; aun así, no se debe
  forzar su inclusión (`git add -f`).

## Dependencias

Solo las ya instaladas en el backend (`app`, `contracts`, `gateway`, `mcp`,
`psutil`, `anyio`, `pytest`: este último lo importa el módulo de S2 al cargarse). No
añade dependencias.
