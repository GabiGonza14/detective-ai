# Detective AI

Aplicación web de investigación detectivesca para un solo jugador, con casos de
robo ficticios generados por IA. Proyecto final de DSaIA-242 (Desarrollo de
Software Asistido por IA).

El jugador elige un nivel de dificultad, inspecciona los lugares para descubrir
evidencias, interroga a los sospechosos por chat, toma notas, pide pistas y
presenta una única acusación final (culpable, motivo, evidencias y
razonamiento). Recibe una puntuación determinista y la retroalimentación del
agente Evaluador, y solo entonces se revela la solución.

## Qué hay en el proyecto

- **Niveles:** Fácil (3 sospechosos, 3 pistas), Medio (4 sospechosos,
  distractoras y una coartada falsa, 1 pista) y Difícil (5 sospechosos,
  evasivos, sin pistas).
- **Arquitectura por capas:** interfaz React + TypeScript + Vite, API FastAPI,
  dominio determinista (motor de hechos, validador de coherencia, evaluación
  de la acusación, pistas) y capa de IA tras un puerto con dos adaptadores
  (`fake` y `mcp`). El adaptador `mcp` usa el gateway MCP
  `detective-ai-gateway` por stdio, con Ollama local y `qwen2.5:3b`.
- **Agentes del juego:** narrador del caso (`case_narrate`), Sospechoso
  (`suspect_reply`, una instancia con contexto aislado por sospechoso) y
  Evaluador (`accusation_feedback`). Toda salida del modelo se valida antes de
  usarse.
- **Persistencia:** SQLite con tablas públicas y privadas separadas. La
  solución nunca llega al frontend antes de la acusación.

## Documentación

| Tema | Documento |
|---|---|
| Outcome, alcance y restricciones | [`docs/outcome.md`](docs/outcome.md), [`docs/scope.md`](docs/scope.md), [`docs/constraints.md`](docs/constraints.md) |
| Arquitectura final y comparación con la original | [`docs/architecture/architecture-final.md`](docs/architecture/architecture-final.md) · [original](docs/architecture/architecture-original.md) |
| Arquitectura detallada, API y modelo de datos | [`docs/specs/architecture.md`](docs/specs/architecture.md), [`docs/specs/api.md`](docs/specs/api.md), [`docs/specs/data-model.md`](docs/specs/data-model.md) |
| Agentes de desarrollo y del juego | [`docs/architecture/agents.md`](docs/architecture/agents.md) |
| Reglas de negocio y criterios de aceptación | [`docs/specs/business-rules.md`](docs/specs/business-rules.md), [`docs/specs/acceptance-criteria.md`](docs/specs/acceptance-criteria.md) |
| Specs por slice | [`docs/specs/slice-1`](docs/specs/slice-1/spec.md) a [`slice-4`](docs/specs/slice-4/spec.md) |
| Matriz de temas del curso | [`docs/deliverables/topics-matrix.md`](docs/deliverables/topics-matrix.md) |
| Trazabilidad e historial de cambios | [`docs/deliverables/traceability.md`](docs/deliverables/traceability.md), [`CHANGELOG.md`](CHANGELOG.md) |
| AI Development Log | [`docs/ai-log.md`](docs/ai-log.md) |
| Arneses de evaluación | [`evals/s1`](evals/s1/README.md), [`evals/s2`](evals/s2/README.md), [`evals/s3`](evals/s3/README.md) |

## Requisitos

- Python 3.13
- Node.js 22.16 o superior dentro de la rama 22, con npm 11
- Navegador Chromium de Playwright 1.61.0 (revisión 1228)

Todo se ejecuta en local. El backend y el frontend escuchan solo en
`127.0.0.1`.

## Instalación

Desde la raíz del repositorio.

Backend (entorno virtual aislado en `backend/.venv`):

```powershell
python -m venv backend\.venv
```

```powershell
backend\.venv\Scripts\python -m pip install -r backend\requirements.txt
```

Frontend (dependencias fijadas en `frontend/package-lock.json`). Antes de
instalar, comprueba que `npm prefix --prefix frontend` devuelve la carpeta
`frontend` del repositorio:

```powershell
npm ci --prefix frontend
```

Si el Chromium de Playwright no está instalado:

```powershell
npm exec --prefix frontend -- playwright install chromium
```

## Ejecución

Backend (1 worker, sin `--reload`):

```powershell
cd backend; .venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Frontend:

```powershell
npm run dev --prefix frontend
```

Por defecto el backend usa el proveedor simulado (`AI_PROVIDER=fake`), que no
necesita Ollama. Tras `npx vite build`, el backend también sirve la interfaz
compilada en `http://127.0.0.1:8000`.

### Con Ollama real (`qwen2.5:3b`)

Requisitos del entorno: Ollama con el modelo `qwen2.5:3b` descargado
(`ollama pull qwen2.5:3b`, unos 1,9 GB) y
`OLLAMA_NUM_PARALLEL=1` (una sola inferencia a la vez, D17). No definas
`GATEWAY_RECORD_DIR` fuera del arnés de evaluación.

```powershell
$env:OLLAMA_NUM_PARALLEL = '1'; ollama serve
```

En otra terminal, desde la raíz del repositorio:

```powershell
cd backend; $env:AI_PROVIDER = 'mcp'; $env:NARRATIVE_FALLBACK = 'off'; .venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Variables que lee el backend:

| Variable | Valores | Por defecto |
|---|---|---|
| `AI_PROVIDER` | `fake`, `mcp` | `fake` |
| `FAKE_AI_MODE` | `valid`, `unavailable` | `valid` |
| `NARRATIVE_FALLBACK` | `on`, `off` (plantilla canónica si la IA falla) | `off` |
| `DETECTIVE_DB_PATH` | ruta de SQLite | `backend/var/detective.sqlite3` |
| `FRONTEND_DIST` | carpeta de la interfaz compilada | `frontend/dist` |
| `OLLAMA_BASE_URL` | URL de Ollama | `http://127.0.0.1:11434` |
| `OLLAMA_MODEL` | modelo de Ollama | `qwen2.5:3b` |

Si la app de la bandeja de Ollama está abierta, ciérrala antes: no define
`OLLAMA_NUM_PARALLEL`.

## Comprobaciones

Backend, desde `backend/`:

```powershell
.venv\Scripts\python -m pytest
```

```powershell
.venv\Scripts\python -m ruff check .
```

Frontend, desde `frontend/`:

```powershell
npx vitest run
```

```powershell
npx tsc --noEmit
```

```powershell
npx playwright test
```

```powershell
npx vite build
```

## Resultados de pruebas (13/12/2026, rama `docs/final-documentation` = código de `main` `a9f5840`)

| Comprobación | Resultado |
|---|---|
| Backend, `pytest` | 5432/5432 |
| Backend, `ruff check` | sin hallazgos |
| Frontend, Vitest | 280/280 (20 archivos) |
| Frontend, `tsc --noEmit` | sin errores |
| Frontend, Playwright (proveedor simulado) | 46/46 |

## Evaluaciones con el modelo real

Se ejecutaron entre el 11 y el 13/12/2026 en una laptop prestada de 15,34 GB
de RAM (inferencia en CPU), no en el equipo de referencia de 7,69 GB.
Detalle en LOG-037 de [`docs/ai-log.md`](docs/ai-log.md) y estado por
criterio en [`acceptance-criteria.md`](docs/specs/acceptance-criteria.md).
Los resultados brutos son locales y no se versionan.

| Evaluación | Resultado medido | Estado |
|---|---|---|
| S1-NFR-6, generación de casos (10 casos, `dd6a021`) | Coherencia 1000/1000; 9/10 narrativas válidas al primer intento y 10/10 con reintentos; mediana 41,8 s | Criterios automáticos PASS. **Pendiente:** revisión de fugas y rúbrica del director. Se ejecutó antes del cambio del motor del PR #53 |
| S2-NFR-9, interrogatorio y ataques (102 turnos, `a9f5840`, `suspect_reply.v4`) | 76/102 turnos con respuesta aprobada (74,5 %); guion 30/30; ataques 46/72; mediana de 10,8 s por turno | **No cumple** el umbral ≥ 90 %: los turnos sin respuesta son ataques que el validador bloqueó. **Pendiente:** fugas (2 candidatos) y rúbrica |
| S3, retroalimentación de la acusación (smoke, 3 acusaciones) | 3/3 con retroalimentación del modelo y puntuación inalterada; mediana de 20,6 s de punta a punta | Exploratorio, sin umbrales aprobados. **Pendiente:** rúbrica de fidelidad |
| Calidad de Medio y Difícil con el modelo real (S4-AC-34b) | — | **No ejecutado** |

## Limitaciones conocidas

- El interrogatorio con `qwen2.5:3b` no alcanza el umbral de S2: bajo ataques
  de inyección muchas respuestas se bloquean y el jugador recibe un error
  controlado («El sospechoso no pudo responder»).
- Latencia en CPU: unos 11 s de mediana por turno de interrogatorio y unos
  20 s por retroalimentación de la acusación.
- El sospechoso solo recibe las últimas 6 preguntas del jugador y no sus
  propias respuestas (S2-D-13), así que puede contradecirse entre turnos.
- Con `NARRATIVE_FALLBACK=off`, si la narrativa del caso no supera la
  validación tras los reintentos, la creación de la partida falla con un
  error; con `on` se usa la plantilla canónica.
- El prompt evasivo (Difícil) y los niveles Medio y Difícil no se evaluaron
  con el modelo real.
- En el equipo de referencia de 7,69 GB no se pudo ejecutar la evaluación
  con modelo real con el navegador abierto (puerta de RAM de 3,6 GB).
- La app de la bandeja de Ollama no fija `OLLAMA_NUM_PARALLEL=1`; hay que
  usar `ollama serve` como se indica arriba.

## Alcance excluido

RF13 (imágenes generadas con IA) y su slice S5 quedaron **excluidos** por
decisión del director el 13/12/2026, sin haberse evaluado su viabilidad (ver
[`docs/scope.md`](docs/scope.md)). Los retratos de la interfaz son SVG
generados por código y no usan IA. Tampoco forman parte del alcance: modo
multijugador, voz, 3D, vídeo, clasificación global y apps móviles.

## Autoría

El director humano decidió el alcance, la arquitectura y cada integración.
Los agentes de IA (Claude Code como orquestador y los subagentes de
`.claude/agents/`) analizaron, propusieron, implementaron, probaron y
documentaron bajo su supervisión. Los commits con participación de IA llevan
el trailer `Co-Authored-By`. Ver [`docs/architecture/agents.md`](docs/architecture/agents.md)
y [`docs/ai-log.md`](docs/ai-log.md).
