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
backend\.venv\Scripts\python -m pip install -r backend\requirements.lock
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
