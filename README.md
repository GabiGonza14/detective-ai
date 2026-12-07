# Detective AI

Aplicación web de investigación detectivesca para un solo jugador, con casos de
robo ficticios generados por IA. Proyecto final de DSaIA-242.

Documentación: `docs/outcome.md`, `docs/scope.md`, `docs/constraints.md` y
`docs/specs/`.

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

Requisitos del entorno: Ollama con el modelo `qwen2.5:3b` ya descargado y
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

Limitación conocida: en el equipo de referencia (7,69 GB de RAM), la
evaluación oficial exige 3,6 GB disponibles antes de cargar el modelo, y las
pruebas exploratorias, 2,7 GB. Con un navegador abierto no se alcanzó ni
siquiera esta última, así que la evaluación oficial (NFR-6) y la prueba con
navegador quedaron sin ejecutar. Ver `docs/specs/architecture.md`.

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
