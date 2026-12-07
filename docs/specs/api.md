# API pública — Detective AI (Slice 1)

- **Estado:** documentación viva (T17, Issue #24). Describe el código
  implementado en `backend/app/api/` (`routes.py`, `dto.py`, `errors.py`) a
  fecha 07/12/2026. No añade requisitos ni cambia contratos.
- **Fuentes:** spec `docs/specs/slice-1/spec.md`, plan
  `docs/specs/slice-1/plan.md` §9 y el código citado.
- **Ámbito:** solo las rutas de S1 (RF01, RF02, RF03, RF06 y RF12 del nivel
  fácil). Sin interrogatorio, pistas, acusación ni imágenes.

## 1. Convenciones

- Prefijo de todas las rutas de la API: `/api` (`APIRouter(prefix="/api")`).
- Formato: JSON. Mismo origen que la interfaz (sin CORS). Servidor local en
  `127.0.0.1`, sin autenticación (BR-12).
- Todos los DTO heredan de `_Dto` con `extra="forbid"` y se construyen campo a
  campo desde las lecturas públicas del repositorio
  (`get_public_case`, `inspect_location`, `list_discovered_evidence`), nunca
  desde modelos de dominio completos.
- Identificadores (`game_id`, `location_id`, `id` de sospechoso y de
  evidencia): UUID v4 aleatorios asignados al persistir. Las claves canónicas
  internas del motor no salen del repositorio.
- Las rutas `game_id` y `location_id` se declaran como `UUID`: un valor que no
  es UUID devuelve 422 `INVALID_REQUEST`.

## 2. Rutas

| Método y ruta | Función | Éxito | Errores posibles |
|---|---|---|---|
| `GET /api/levels` | `list_levels` (síncrona) | 200 `list[LevelDto]` | 404 `NOT_FOUND` solo si la ruta o el método no existen |
| `POST /api/games` | `create_game` | 201 `GameCreatedDto` | 422 `INVALID_REQUEST`, 422 `LEVEL_NOT_AVAILABLE`, 422 `INVALID_LEVEL`, 409 `GENERATION_IN_PROGRESS`, 503 `AI_UNAVAILABLE`, 504 `GENERATION_TIMEOUT`, 502 `GENERATION_FAILED`, 500 `GENERATION_FAILED`, 500 `INTERNAL_ERROR` |
| `GET /api/games/{game_id}` | `get_game` | 200 `CaseFileDto` | 422 `INVALID_REQUEST`, 404 `GAME_NOT_FOUND`, 500 `INTERNAL_ERROR` |
| `POST /api/games/{game_id}/locations/{location_id}/inspection` | `inspect_location` (idempotente) | 200 `InspectionDto` | 422 `INVALID_REQUEST`, 404 `GAME_NOT_FOUND`, 404 `LOCATION_NOT_FOUND`, 500 `INTERNAL_ERROR` |
| `GET /api/games/{game_id}/evidence` | `list_evidence` | 200 `EvidenceListDto` | 422 `INVALID_REQUEST`, 404 `GAME_NOT_FOUND`, 500 `INTERNAL_ERROR` |

Detalle por ruta:

- **`GET /api/levels`** devuelve la lista fija `LEVELS`:
  `[{"id":"easy","label":"Fácil","available":true},
  {"id":"medium","label":"Medio","available":false},
  {"id":"hard","label":"Difícil","available":false}]`.
- **`POST /api/games`**, cuerpo `CreateGameRequest` (`{"level":"easy"}`):
  1. si `level` es `medium` o `hard` (niveles con `available=false`) → 422
     `LEVEL_NOT_AVAILABLE`;
  2. si `level` no es un valor del enum de dominio `Level` (hoy solo `easy`)
     → 422 `INVALID_LEVEL`;
  3. si no, `GameService.create_game(Level.EASY)` genera, valida y persiste
     el caso, y responde 201 con `{"game_id":"…"}`. La petición es síncrona
     (puede durar hasta 300 s; ver `architecture.md` §6).
- **`GET /api/games/{game_id}`** devuelve el expediente público.
- **`POST …/inspection`** comprueba que el lugar pertenece a la partida,
  registra la inspección (`INSERT OR IGNORE`, idempotente) y devuelve las
  evidencias públicas de ese lugar en `display_order`.
- **`GET …/evidence`** devuelve solo las evidencias de los lugares ya
  inspeccionados, en orden de inspección y, dentro de cada lugar, por
  `display_order`.

### Rutas fuera de la API

Solo existen si `FRONTEND_DIST/index.html` existe (`main._mount_frontend`):

- `GET /assets/*`: archivos estáticos de la interfaz compilada (solo si
  además existe `FRONTEND_DIST/assets`).
- `GET /{full_path}` (comodín, fuera del esquema OpenAPI): devuelve
  `index.html` para cualquier ruta que no empiece por `/api`; bajo `/api`
  responde 404 `NOT_FOUND` en JSON.

## 3. DTO (`backend/app/api/dto.py`)

| DTO | Campos (tipo) | Uso |
|---|---|---|
| `CreateGameRequest` | `level` (`str`, máximo 32 caracteres) | Cuerpo de `POST /api/games` |
| `LevelDto` | `id` (`str`), `label` (`str`), `available` (`bool`) | `GET /api/levels` |
| `GameCreatedDto` | `game_id` (`str`) | Respuesta 201 |
| `CaseFileDto` | `game_id` (`str`), `title` (`str`), `discovery_time` (`str`, `HH:MM`), `origin` (`str`: `llm` o `template`), `victim` (`VictimDto`), `stolen_item` (`StolenItemDto`), `suspects` (`list[SuspectDto]`), `locations` (`list[LocationDto]`) | Expediente |
| `VictimDto` | `name`, `relation`, `description` (`str`) | Víctima o propietario |
| `StolenItemDto` | `name`, `description` (`str`) | Objeto robado |
| `SuspectDto` | `id`, `name`, `role`, `description` (`str`) | Sospechoso (parte pública) |
| `LocationDto` | `id`, `name`, `description` (`str`), `inspected` (`bool`) | Lugar; sin recuento ni lista de evidencias (AC-34) |
| `EvidenceDto` | `id`, `location_id`, `description` (`str`) | Evidencia pública |
| `InspectionDto` | `location_id` (`str`), `evidence` (`list[EvidenceDto]`) | Respuesta de la inspección |
| `EvidenceListDto` | `evidence` (`list[EvidenceDto]`) | Evidencias descubiertas |

Correspondencia con el almacenamiento (ver `data-model.md`):

| Campo del DTO | Origen |
|---|---|
| `CaseFileDto.title` | `case_public.title` |
| `CaseFileDto.discovery_time` | `case_public.discovery_minute` formateado `HH:MM` (`format_hhmm`) |
| `CaseFileDto.origin` | `games.origin` |
| `victim.name` / `relation` / `description` | `case_public.victim_name` / `victim_relation` / `victim_text` |
| `stolen_item.name` / `description` | `case_public.item_name` / `item_text` |
| `suspects[]` | `suspects_public` (`id`, `name`, `role`, `text` → `description`), por `display_order` |
| `locations[]` | `locations` (`id`, `name`, `text` → `description`), por `display_order`; `inspected` = existe fila en `location_inspections` |
| `EvidenceDto` | `evidence_public` (`id`, `location_id`, `text` → `description`) |

Notas:

- `origin` es `template` cuando el caso procede del fallback por plantillas
  y también con `AI_PROVIDER=fake` (decisión del director, 05/12/2026); la
  interfaz muestra «Caso por plantillas». La API no distingue esos dos casos.
- Desde D19, `EvidenceDto.description` es siempre el `base_text` canónico del
  motor, también en casos con `origin="llm"`.

## 4. Datos que la API oculta

Ningún DTO contiene campos privados. La API **no** expone, en ninguna ruta ni
en ningún error:

- la solución: culpable, método, motivo, cronología y **hora real del robo**
  (`case_solution`); no existe ningún campo `theft_time`, `crime_time` o
  similar;
- la semilla del motor (`case_solution.seed`) ni la semilla narrativa;
- el contexto privado de los sospechosos (`suspect_private`: cooperación,
  coartada declarada, paradero real, secreto y hechos autorizados);
- los datos privados de las evidencias (`evidence_private`: tipo, postura
  `stance`, sospechoso al que apunta y hecho completo);
- los metadatos internos de la partida (`games.level`, `created_at`,
  `engine_version`, `catalog_version`, `model_id`, `attempts`);
- las evidencias de lugares no inspeccionados ni su número;
- textos de excepciones, trazas, SQL, rutas locales, prompts o respuestas del
  modelo.

**Revelación:** en S1 ningún endpoint revela datos privados. La solución solo
se revelará tras la acusación final (CLAUDE.md §10), en un slice posterior con
su propia spec; en S1 no hay ruta de acusación. Lo único que se «revela» en S1
son las evidencias públicas de un lugar al inspeccionarlo.

## 5. Errores (`backend/app/api/errors.py`)

Formato único: `{"error": {"code": "<CÓDIGO>", "message": "<mensaje fijo>"}}`.
Los mensajes son constantes; nunca incluyen `str(exc)` ni la entrada del
usuario.

| HTTP | Código | Mensaje | Origen en el código |
|---|---|---|---|
| 422 | `INVALID_REQUEST` | «Solicitud no válida.» | `RequestValidationError`: cuerpo mal formado o ausente, campos extra, `level` no texto o de más de 32 caracteres, `game_id`/`location_id` que no son UUID |
| 422 | `INVALID_LEVEL` | «Nivel no válido.» | `ApiError` en `create_game`: valor que no es un `Level` |
| 422 | `LEVEL_NOT_AVAILABLE` | «Este nivel estará disponible próximamente.» | `ApiError` en `create_game`: `medium` o `hard` |
| 409 | `GENERATION_IN_PROGRESS` | «Ya hay una generación en curso. Espera a que termine.» | `GenerationInProgress` (lock ocupado; sin cola) |
| 503 | `AI_UNAVAILABLE` | «El generador no está disponible. Inténtalo de nuevo.» | `AiUnavailable` (gateway u Ollama no disponibles, sesión `unconfirmed` o `closed`) |
| 504 | `GENERATION_TIMEOUT` | «La generación tardó demasiado.» | `GenerationTimeout` (límite duro de 295 s o timeout en el último intento) |
| 502 | `GENERATION_FAILED` | «No se pudo generar el caso. Inténtalo de nuevo.» | `GenerationFailed(kind=narrative)`: narrativa rechazada en todos los intentos o plantilla de fallback rechazada (R-22) |
| 500 | `GENERATION_FAILED` | Mismo mensaje | `GenerationFailed(kind=facts)`: hechos canónicos rechazados por `CoherenceValidator` (R-21) |
| 404 | `GAME_NOT_FOUND` | «No se encontró la investigación.» | `GameNotFound` |
| 404 | `LOCATION_NOT_FOUND` | «No se encontró el lugar.» | `LocationNotFound` (lugar que no pertenece a la partida) |
| 404 | `NOT_FOUND` | «Recurso no encontrado.» | `StarletteHTTPException` 404 o 405 en una ruta `/api` o `/api/*` |
| 500 | `INTERNAL_ERROR` | «Se produjo un error interno. Inténtalo de nuevo.» | Middleware `_internal_error_middleware`: cualquier excepción no prevista; el log registra solo el tipo de excepción |

Fuera de `/api`, las demás `HTTPException` conservan el formato por defecto
`{"detail": …}`.

## 6. Cliente de la interfaz

`frontend/src/api.ts` consume estas cinco rutas con `fetch` y
`AbortController` a 320 s (`REQUEST_TIMEOUT_MS`). Ante un error sin cuerpo
válido usa los códigos locales `UNKNOWN_ERROR`, `NETWORK_ERROR` o
`CLIENT_TIMEOUT`, que **no** emite el backend. En desarrollo, el proxy de Vite
reenvía `/api` a `127.0.0.1:8000` con `timeout` y `proxyTimeout` de 320 s.
