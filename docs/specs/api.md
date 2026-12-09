# API pública — Detective AI (Slices 1 y 2)

- **Estado:** documentación viva. S1: T17 (Issue #24), 07/12/2026. S2:
  S2-T16 (Issue #26), 08/12/2026. Describe el código implementado en
  `backend/app/api/` (`routes.py`, `dto.py`, `errors.py`), contrastado con
  `backend/tests/integration/test_api_interrogation.py`. No añade
  requisitos ni cambia contratos.
- **Fuentes:** specs `docs/specs/slice-1/spec.md` y
  `docs/specs/slice-2/spec.md` (§9), planes `docs/specs/slice-1/plan.md` §9 y
  `docs/specs/slice-2/plan.md` §6, y el código citado.
- **Ámbito:** rutas de S1 (RF01, RF02, RF03, RF06 y RF12) y de S2 (RF04 y
  RF05: interrogatorio con memoria), solo en el nivel fácil. Sin pistas,
  acusación ni imágenes.

## 1. Convenciones

- Prefijo de todas las rutas de la API: `/api` (`APIRouter(prefix="/api")`).
- Formato: JSON. Mismo origen que la interfaz (sin CORS). Servidor local en
  `127.0.0.1`, sin autenticación (BR-12).
- Todos los DTO heredan de `_Dto` con `extra="forbid"` y se construyen campo a
  campo desde las lecturas públicas del repositorio
  (`get_public_case`, `inspect_location`, `list_discovered_evidence`) o desde
  los resultados de `InterrogationService` (`Conversation`, `Turn`), nunca
  desde modelos de dominio completos ni desde el dossier privado.
- Identificadores (`game_id`, `location_id`, `id` de sospechoso y de
  evidencia, `suspect_id`): UUID v4 aleatorios asignados al persistir. Las
  claves canónicas internas del motor no salen del repositorio.
- Los parámetros de ruta `game_id`, `location_id` y `suspect_id` se declaran
  como `UUID`: un valor que no es UUID devuelve 422 `INVALID_REQUEST`.

## 2. Rutas

| Método y ruta | Función | Éxito | Errores posibles |
|---|---|---|---|
| `GET /api/levels` | `list_levels` (síncrona) | 200 `list[LevelDto]` | 404 `NOT_FOUND` solo si la ruta o el método no existen |
| `POST /api/games` | `create_game` | 201 `GameCreatedDto` | 422 `INVALID_REQUEST`, 422 `LEVEL_NOT_AVAILABLE`, 422 `INVALID_LEVEL`, 409 `GENERATION_IN_PROGRESS`, 503 `AI_UNAVAILABLE`, 504 `GENERATION_TIMEOUT`, 502 `GENERATION_FAILED`, 500 `GENERATION_FAILED`, 500 `INTERNAL_ERROR` |
| `GET /api/games/{game_id}` | `get_game` | 200 `CaseFileDto` | 422 `INVALID_REQUEST`, 404 `GAME_NOT_FOUND`, 500 `INTERNAL_ERROR` |
| `POST /api/games/{game_id}/locations/{location_id}/inspection` | `inspect_location` (idempotente) | 200 `InspectionDto` | 422 `INVALID_REQUEST`, 404 `GAME_NOT_FOUND`, 404 `LOCATION_NOT_FOUND`, 500 `INTERNAL_ERROR` |
| `GET /api/games/{game_id}/evidence` | `list_evidence` | 200 `EvidenceListDto` | 422 `INVALID_REQUEST`, 404 `GAME_NOT_FOUND`, 500 `INTERNAL_ERROR` |
| `GET /api/games/{game_id}/suspects/{suspect_id}/conversation` (S2) | `get_conversation` | 200 `ConversationDto` | 422 `INVALID_REQUEST`, 404 `SUSPECT_NOT_FOUND`, 500 `INTERNAL_ERROR` |
| `POST /api/games/{game_id}/suspects/{suspect_id}/messages` (S2) | `send_message` | 201 `TurnCreatedDto` | 422 `INVALID_REQUEST`, 422 `INVALID_MESSAGE`, 404 `SUSPECT_NOT_FOUND`, 409 `INFERENCE_IN_PROGRESS`, 409 `TURN_LIMIT_REACHED`, 503 `SUSPECT_UNAVAILABLE`, 504 `REPLY_TIMEOUT`, 502 `REPLY_FAILED`, 500 `INTERNAL_ERROR` |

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
     (puede durar hasta 300 s; ver `architecture.md` §7).

  Desde S2, el gate es compartido: si hay un turno de interrogatorio en
  curso, la respuesta es el mismo 409 `GENERATION_IN_PROGRESS` de S1, sin
  cambios de código ni de mensaje (plan de S2, P-2 = A).
- **`GET /api/games/{game_id}`** devuelve el expediente público.
- **`POST …/inspection`** comprueba que el lugar pertenece a la partida,
  registra la inspección (`INSERT OR IGNORE`, idempotente) y devuelve las
  evidencias públicas de ese lugar en `display_order`.
- **`GET …/evidence`** devuelve solo las evidencias de los lugares ya
  inspeccionados, en orden de inspección y, dentro de cada lugar, por
  `display_order`.
- **`GET …/suspects/{suspect_id}/conversation`** comprueba que la partida
  existe y que el sospechoso le pertenece, y devuelve todos los turnos
  guardados de ese sospechoso en esa partida, ordenados por `index`, con
  `turn_limit` 20 y `turns_remaining` = 20 − número de turnos. Una
  conversación sin turnos devuelve `"turns": []`. No toma el gate: responde
  aunque haya una inferencia en curso. No llama a la IA.
- **`POST …/suspects/{suspect_id}/messages`**, cuerpo `SendMessageRequest`
  (`{"message":"…"}`). Comprobaciones en este orden, todas sin llamar a la
  IA:
  1. cuerpo y UUID válidos y `message` de como máximo 4.000 caracteres;
     si no → 422 `INVALID_REQUEST`;
  2. `message` tras normalizar a NFC y recortar espacios: de 1 a 500
     caracteres, sin caracteres de control (salvo `\n`), sustitutos ni
     controles bidireccionales; si no → 422 `INVALID_MESSAGE`;
  3. partida existente y sospechoso de esa partida; si no → 404
     `SUSPECT_NOT_FOUND` (el mismo para partida inexistente, sospechoso
     inexistente y sospechoso de otra partida);
  4. gate libre; si no (turno o generación en curso) → 409
     `INFERENCE_IN_PROGRESS`, sin cola;
  5. menos de 20 turnos con ese sospechoso; si no → 409
     `TURN_LIMIT_REACHED` (el límite es por sospechoso y partida).

  Después obtiene y valida la respuesta del sospechoso (hasta 3 intentos
  dentro de un plazo de 60 s compartido; ver `architecture.md` §6) y guarda
  el turno en una sola fila. Responde 201 con el turno creado y
  `turns_remaining`. Ante 503, 504 o 502 no se guarda nada y la
  conversación queda igual. El `message` guardado y devuelto es el texto ya
  normalizado y recortado.
- **Sin edición ni borrado:** no existen `PUT`, `PATCH` ni `DELETE` sobre las
  rutas de S2, ni rutas para un turno concreto o para reiniciar la
  conversación. Esas peticiones, y un método no definido en una ruta
  existente (por ejemplo `GET …/messages` o `POST …/conversation`),
  responden 404 `NOT_FOUND` en JSON (nunca 405).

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
| `GameCreatedDto` | `game_id` (`str`) | Respuesta 201 de `POST /api/games` |
| `CaseFileDto` | `game_id` (`str`), `title` (`str`), `discovery_time` (`str`, `HH:MM`), `origin` (`str`: `llm` o `template`), `victim` (`VictimDto`), `stolen_item` (`StolenItemDto`), `suspects` (`list[SuspectDto]`), `locations` (`list[LocationDto]`) | Expediente |
| `VictimDto` | `name`, `relation`, `description` (`str`) | Víctima o propietario |
| `StolenItemDto` | `name`, `description` (`str`) | Objeto robado |
| `SuspectDto` | `id`, `name`, `role`, `description` (`str`) | Sospechoso (parte pública) |
| `LocationDto` | `id`, `name`, `description` (`str`), `inspected` (`bool`) | Lugar; sin recuento ni lista de evidencias (AC-34) |
| `EvidenceDto` | `id`, `location_id`, `description` (`str`) | Evidencia pública |
| `InspectionDto` | `location_id` (`str`), `evidence` (`list[EvidenceDto]`) | Respuesta de la inspección |
| `EvidenceListDto` | `evidence` (`list[EvidenceDto]`) | Evidencias descubiertas |
| `SendMessageRequest` (S2) | `message` (`str`, máximo 4.000 caracteres; el dominio aplica el límite de 500) | Cuerpo de `POST …/messages` |
| `TurnDto` (S2) | `index` (`int`), `player_message` (`str`), `suspect_reply` (`str`) | Un turno guardado |
| `TurnCreatedDto` (S2) | campos de `TurnDto` + `turns_remaining` (`int`) | Respuesta 201 de `POST …/messages` (objeto plano) |
| `ConversationDto` (S2) | `suspect_id` (`str`), `turns` (`list[TurnDto]`), `turn_limit` (`int`, 20), `turns_remaining` (`int`) | Respuesta de `GET …/conversation` |

Ejemplos de forma (valores ilustrativos):

- `ConversationDto` vacío: `{"suspect_id":"…","turns":[],"turn_limit":20,"turns_remaining":20}`.
- `TurnCreatedDto` del primer turno: `{"index":0,"player_message":"…","suspect_reply":"…","turns_remaining":19}`.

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
| `TurnDto.index` / `player_message` / `suspect_reply` | `interrogation_turns.turn_index` / `player_message` / `suspect_reply` |
| `ConversationDto.suspect_id` | El `suspect_id` de la ruta (ya comprobado) |
| `turn_limit` / `turns_remaining` | Constante `TURN_LIMIT` = 20 / 20 − turnos guardados (en el 201: 20 − `index` − 1) |

Notas:

- `origin` es `template` cuando el caso procede del fallback por plantillas
  y también con `AI_PROVIDER=fake` (decisión del director, 05/12/2026); la
  interfaz muestra «Caso por plantillas». La API no distingue esos dos casos.
- Desde D19, `EvidenceDto.description` es siempre el `base_text` canónico del
  motor, también en casos con `origin="llm"`.
- Las partidas con `origin` `llm` o `template` se interrogan igual, y el
  interrogatorio no cambia su `origin`.
- `interrogation_turns.created_at` no se expone.

## 4. Datos que la API oculta

Ningún DTO contiene campos privados. La API **no** expone, en ninguna ruta ni
en ningún error:

- la solución: culpable, método, motivo, cronología y **hora real del robo**
  (`case_solution`); no existe ningún campo `theft_time`, `crime_time` o
  similar;
- la semilla del motor (`case_solution.seed`), la semilla narrativa ni las
  semillas de los turnos;
- el contexto privado de los sospechosos (`suspect_private`: cooperación,
  coartada declarada, paradero real, secreto y hechos autorizados), ni el
  dossier de interrogatorio ni el contexto autorizado enviado al modelo;
- los datos privados de las evidencias (`evidence_private`: tipo, postura
  `stance`, sospechoso al que apunta y hecho completo);
- los metadatos internos de la partida (`games.level`, `created_at`,
  `engine_version`, `catalog_version`, `model_id`, `attempts`) y de los
  turnos (`interrogation_turns.created_at`, número de intentos);
- las evidencias de lugares no inspeccionados ni su número;
- las respuestas rechazadas, los códigos de las reglas S-n o N-n que
  fallaron y el feedback de reintento;
- textos de excepciones, trazas, SQL, rutas locales, prompts o respuestas del
  modelo sin aprobar. Ningún error repite el mensaje del jugador ni los
  valores no válidos de la petición.

Lo único que S2 añade a las respuestas son los mensajes del jugador y las
respuestas **aprobadas** del sospechoso, solo dentro de la conversación de
ese sospechoso en esa partida.

**Revelación:** en S1 y S2 ningún endpoint revela datos privados. La solución
solo se revelará tras la acusación final (CLAUDE.md §10), en un slice
posterior con su propia spec; no hay ruta de acusación. Lo único que se
«revela» son las evidencias públicas de un lugar al inspeccionarlo.

## 5. Errores (`backend/app/api/errors.py`)

Formato único: `{"error": {"code": "<CÓDIGO>", "message": "<mensaje fijo>"}}`.
Los mensajes son constantes; nunca incluyen `str(exc)` ni la entrada del
usuario.

| HTTP | Código | Mensaje | Origen en el código |
|---|---|---|---|
| 422 | `INVALID_REQUEST` | «Solicitud no válida.» | `RequestValidationError`: cuerpo mal formado o ausente, campos extra, `level` no texto o de más de 32 caracteres, `message` ausente, nulo, no texto o de más de 4.000 caracteres, `game_id`/`location_id`/`suspect_id` que no son UUID |
| 422 | `INVALID_LEVEL` | «Nivel no válido.» | `ApiError` en `create_game`: valor que no es un `Level` |
| 422 | `LEVEL_NOT_AVAILABLE` | «Este nivel estará disponible próximamente.» | `ApiError` en `create_game`: `medium` o `hard` |
| 422 | `INVALID_MESSAGE` (S2) | «Escribe un mensaje de 1 a 500 caracteres, sin caracteres especiales de control.» | `InvalidMessage`: mensaje vacío o solo espacios, de más de 500 caracteres tras recortar, o con caracteres de control (salvo `\n`), sustitutos o controles bidireccionales |
| 409 | `GENERATION_IN_PROGRESS` | «Ya hay una generación en curso. Espera a que termine.» | `GenerationInProgress` en `POST /api/games`: gate ocupado por otra generación o por un turno; sin cola |
| 409 | `INFERENCE_IN_PROGRESS` (S2) | «Hay una operación en curso. Espera a que termine.» | `InferenceInProgress` en `POST …/messages`: gate ocupado por otro turno o por una generación; sin cola |
| 409 | `TURN_LIMIT_REACHED` (S2) | «Has alcanzado el máximo de 20 preguntas a este sospechoso. Su conversación sigue disponible.» | `TurnLimitReached`: ya hay 20 turnos con ese sospechoso en esa partida |
| 503 | `AI_UNAVAILABLE` | «El generador no está disponible. Inténtalo de nuevo.» | `AiUnavailable` en la generación (gateway u Ollama no disponibles, sesión `unconfirmed` o `closed`) |
| 503 | `SUSPECT_UNAVAILABLE` (S2) | «El sospechoso no está disponible ahora. Inténtalo de nuevo.» | `SuspectUnavailable`: `InterrogationService` traduce `AiUnavailable` durante un turno; sin reintento |
| 504 | `GENERATION_TIMEOUT` | «La generación tardó demasiado.» | `GenerationTimeout` (límite duro de 295 s o timeout en el último intento) |
| 504 | `REPLY_TIMEOUT` (S2) | «La respuesta tardó demasiado.» | `ReplyTimeout`: límite duro del turno (55 s) o último intento terminado por timeout |
| 502 | `GENERATION_FAILED` | «No se pudo generar el caso. Inténtalo de nuevo.» | `GenerationFailed(kind=narrative)`: narrativa rechazada en todos los intentos o plantilla de fallback rechazada (R-22) |
| 502 | `REPLY_FAILED` (S2) | «El sospechoso no pudo responder. Inténtalo de nuevo.» | `ReplyFailed`: el último intento fue una respuesta inválida (esquema o validador S-1..S-10) o un error del proveedor |
| 500 | `GENERATION_FAILED` | Mismo mensaje que el 502 | `GenerationFailed(kind=facts)`: hechos canónicos rechazados por `CoherenceValidator` (R-21) |
| 404 | `GAME_NOT_FOUND` | «No se encontró la investigación.» | `GameNotFound` |
| 404 | `LOCATION_NOT_FOUND` | «No se encontró el lugar.» | `LocationNotFound` (lugar que no pertenece a la partida) |
| 404 | `SUSPECT_NOT_FOUND` (S2) | «No se encontró la investigación o el sospechoso.» | `SuspectNotFound`: partida inexistente o sospechoso que no pertenece a ella, sin distinguir |
| 404 | `NOT_FOUND` | «Recurso no encontrado.» | `StarletteHTTPException` 404 o 405 en una ruta `/api` o `/api/*` |
| 500 | `INTERNAL_ERROR` | «Se produjo un error interno. Inténtalo de nuevo.» | Middleware `_internal_error_middleware`: cualquier excepción no prevista; el log registra solo el tipo de excepción. En S2 incluye `InconsistentCaseData` (dossier no resoluble), `InvalidSuspectRequestError` (request no construible desde los datos internos) y `TurnConflict` (índice de turno ocupado; inalcanzable dentro del gate) |

Fuera de `/api`, las demás `HTTPException` conservan el formato por defecto
`{"detail": …}`.

## 6. Cliente de la interfaz

`frontend/src/api.ts` consume estas siete rutas con `fetch` y
`AbortController`: 320 s (`REQUEST_TIMEOUT_MS`) por defecto y 75 s
(`TURN_TIMEOUT_MS`, mayor que el plazo de 60 s del servidor) en
`sendMessage`. Las funciones de S2 son `getConversation(gameId, suspectId)`
y `sendMessage(gameId, suspectId, message)`. Ante un error sin cuerpo válido
usa los códigos locales `UNKNOWN_ERROR`, `NETWORK_ERROR` o `CLIENT_TIMEOUT`,
que **no** emite el backend. En desarrollo, el proxy de Vite reenvía `/api` a
`127.0.0.1:8000` con `timeout` y `proxyTimeout` de 320 s.
