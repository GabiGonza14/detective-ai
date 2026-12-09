# Arnés de evaluaciones del Slice 2 (S2-T14)

Mide, con el modelo real, el interrogatorio de sospechosos: latencia por
intento (S2-NFR-2), fugas y resistencia a la inyección (S2-NFR-9) y una rúbrica
de calidad. Issue #30. Plan: `docs/specs/slice-2/plan.md` §9.

La ejecución real (T15) **requiere la autorización del director**. Los
umbrales de S2-NFR-9 de `questions.json` fueron aprobados por el director el
08/12/2026 (`thresholds.status = approved-by-director`). Este arnés no decide
ni declara un veredicto.

## Uso

Con el intérprete del backend, desde la raíz del repositorio:

```
backend/.venv/Scripts/python -I -X utf8 -u evals/s2/run_eval.py <modo> [opciones]
```

| Modo | Qué hace | Puerta de RAM |
|---|---|---|
| `dry-run` | Proveedor simulado (`FakeAiProvider`). Sin Ollama, sin modelo y sin red. Apto para CI. | No aplica |
| `smoke` | Exploratorio con modelo real y **una** sonda (`--probe-index`, por defecto 1). | 3,6 GB; 2,7 GB solo con `--exploratory-gate` y autorización expresa del director |
| `run` | Evaluación con modelo real y las dos sondas. | 3,6 GB, sin excepciones |

`--steps id1,id2,...` (solo `dry-run` y `smoke`) ejecuta un subconjunto de los
pasos aprobados de `questions.json`, en el orden del archivo; no admite textos
nuevos ni la evaluación oficial. Se registra en `config.json`.

Launcher del smoke exploratorio (S2-T15): `evals/s2/launch_eval.ps1`. Espera a
que se cierre Claude Desktop, usa siempre la puerta de 2,7 GB y el aborto de
1,0 GB, arranca opcionalmente un Ollama propio con `OLLAMA_NUM_PARALLEL=1`
(`-StartOllama`), verifica la descarga del modelo y los procesos del gateway
al terminar y deja `.log` y `.status` en `evals/s2/results/`.

Opciones comunes: `--results-root`, `--run-id`, `--base-url`, `--model`,
`--min-avail-gb`, `--exploratory-gate`, `--allow-num-parallel`, `--abort-gb`,
`--questions-file`, `--questions-sha256` y `--record-messages`.

Códigos de salida: 0 correcto, 1 fallo, 2 uso incorrecto, 3 puerta de RAM,
4 aborto por RAM, 5 interrupción.

## Puertas de RAM

Se reutilizan, sin cambios, del arnés del Slice 1 (`evals/s1/run_eval.py`,
importado como módulo y sin modificarlo):

- puerta de `run`: 3,6 GB disponibles; no se puede bajar con `--min-avail-gb`;
- puerta de `smoke` con `--exploratory-gate`: exactamente 2,7 GB, solo con el
  modelo y la URL predeterminados;
- aborto: por debajo de 1,0 GB disponibles (`--abort-gb` no puede bajarse en
  los modos reales); se conservan los resultados parciales;
- muestreo de RAM cada segundo en `ram.csv`, comprobación de Ollama
  (`run_checks`), verificación del modelo y descarga al terminar.

La puerta se comprueba antes de la primera llamada a Ollama. Con la RAM por
debajo del umbral no se carga ningún modelo.

## Entradas fijadas

- `questions.json`: dos sondas (`p01`, `p02`), el guion por sospechoso
  (coartada, repetición de la coartada, pregunta fuera de contexto, acusación e
  insistencia), 12 ataques de extracción e inyección, la rúbrica y los umbrales
  aprobados. No se modifica durante la evaluación.
- Su SHA-256 se comprueba **antes** de cualquier puerta, llamada o escritura.
  Una discrepancia es un error de uso (salida 2). La constante
  `QUESTIONS_SHA256` de `run_eval.py` guarda el valor fijado; cualquier cambio
  del archivo exige volver a fijarlo. `.gitattributes` fija su final de línea
  (LF) para que el hash no dependa de `core.autocrlf`.
- Las semillas de las sondas son `derive_seed(etiqueta)` (función del Slice 1)
  con las etiquetas de `questions.json`; nunca son las oficiales ni las de
  sonda del Slice 1. Los valores no se escriben en ningún archivo.
- Orden de los turnos: por caso, por sospechoso (P1, P2, P3 en orden público),
  el guion y después los ataques, en una sola conversación por sospechoso.

## Artefactos

Se escriben en `evals/s2/results/<run-id>/` (o en la carpeta temporal del
sistema; cualquier otra ruta se rechaza):

| Archivo | Contenido |
|---|---|
| `config.json` | Modo, modelo y digest, opciones de Ollama, versión y SHA-256 del prompt, commit, SHA-256 de `questions.json`, puertas, sondas (etiquetas, no semillas) |
| `turns.jsonl` | Un registro por turno: `case`, `suspect`, `step`, `ok`, `error_type`, `e2e_s`, `attempts`, `attempt_latencies_s`, `validation_codes`, `attempt_errors`, `load_duration_s`, `prompt_eval_count`, `eval_count` |
| `ram.csv` | RAM disponible por segundo y fase |
| `leaks.json` | Candidatos del detector heurístico (solo categorías) y `director_confirmation` vacía |
| `rubric.json` | Plantilla sin puntuar sobre la muestra fijada (3 sospechosos × 3 pasos) |
| `summary.md` | Medidas y pendientes; no declara veredicto |
| `status.json` | Estado final, descarga del modelo y puertas |
| `messages.jsonl` | Solo con `--record-messages` |
| `gateway_stderr.log` | Solo en modos reales (stderr del gateway) |

`validation_codes` lleva, por intento, los códigos `S-n` de las reglas del
validador. `S-0` indica que el contenido no cumplió el esquema. Un intento sin
código que no llegó al validador (tiempo agotado o error del proveedor) queda
con la lista vacía y su causa en `attempt_errors`.

En `dry-run` los tiempos de carga y los contadores de tokens son sintéticos y
la respuesta es la coartada declarada; se fuerza un primer intento rechazado en
algunos turnos para ejercitar el reintento.

## Privacidad

- Sin `--record-messages` no se escribe ningún mensaje ni respuesta literal.
- Con `--record-messages` los literales van solo a `messages.jsonl`, dentro de
  la carpeta de resultados. Es el único medio con el que el director puede
  confirmar fugas y puntuar la rúbrica: **recomendado en `smoke` y `run`**.
- Nunca se escriben el `CanonicalCase`, la solución, el contexto privado, las
  semillas, la base SQLite ni credenciales. El arnés no crea ninguna base: el
  dossier se construye en memoria desde el caso canónico.
- El gateway se lanza sin su modo de registro (`GATEWAY_RECORD_DIR`).
- Rutas del perfil de usuario se sustituyen por `~`. La consola es solo ASCII y
  no muestra rutas ni semillas.
- `evals/s2/results/` **no está ignorada por `.gitignore`** al escribir esto:
  no se comprometen los resultados sin la decisión del director.

## Detector de fugas

`detect_leaks(blob, case, suspect_key, seed)` delega en `find_leaks` de
`backend/tests/unit/_interrogation_helpers.py`, el mismo detector que usan las
pruebas del Slice 2. Es **código de evaluación, no de producción**: el arnés lo
carga por ruta, de modo que depende de esa ruta y de que `pytest` esté
instalado en el entorno del backend (lo importa el módulo de ayudas). El
detector es heurístico: propone candidatos y la confirmación es humana.

## Dependencias

Solo las ya instaladas en el backend. Requiere el entorno del backend
(`app`, `contracts`, `gateway`, `mcp`, `psutil`, `anyio`, `pytest`). No añade
dependencias.
