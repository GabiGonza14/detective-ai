# API pública — Detective AI (Slices 1, 2, 3 y 4)

- **Estado:** documentación viva. S1: T17 (Issue #24), 07/12/2026. S2:
  S2-T16 (Issue #26), 08/12/2026. S3: S3-T16, 09/12/2026. S4: S4-T19
  (Issue #44, B1+B2), 10/12/2026, contrastada con
  `test_api_{notes,games_list,hints,levels}.py`. Describe el
  código implementado en `backend/app/api/` (`routes.py`, `dto.py`,
  `errors.py`), contrastado con
  `backend/tests/integration/test_api_interrogation.py` y
  `backend/tests/integration/test_api_accusation.py`. No añade requisitos ni
  cambia contratos.
- **Fuentes:** specs `docs/specs/slice-1/spec.md`,
  `docs/specs/slice-2/spec.md` (§9) y `docs/specs/slice-3/spec.md` (§8),
  planes `docs/specs/slice-1/plan.md` §9, `docs/specs/slice-2/plan.md` §6 y
  `docs/specs/slice-3/plan.md` §6, y el código citado.
- **Ámbito:** rutas de S1 (RF01, RF02, RF03, RF06 y RF12), de S2 (RF04 y
  RF05: interrogatorio con memoria) y de S3 (RF08 y RF09: acusación final,
  evaluación, retroalimentación y revelación), solo en el nivel fácil; de S4
  (B1+B2: RF07 notas, RF10 y RF11 lista y continuar, RF14 pistas
  deterministas, y RF12 solo en parte). Sin imágenes.
- **Nota S4 B3 (11/12/2026, Issue #48, S4-T19):** contrastada con
  `routes.py` y `levels.py` de la rama `feat/slice-4-medium-level`.
  - Medio es creable.
  - ~~Difícil sigue no disponible: **RF12 sigue incompleto**.~~ (superado por
    la nota de B4).
  - No hay rutas, DTO ni códigos de error nuevos.
  - Un caso Medio se sirve con los mismos DTO: 4 sospechosos y 8 evidencias.
    Las distractoras son evidencias más, sin marca de postura.
- **Nota S4 B4 (12/12/2026, Issue #50, S4-T19′):** rama
  `feat/slice-4-hard-level`. Prevalece sobre las menciones de Difícil no
  disponible de §2 (`GET /api/levels`, `POST /api/games`) y de la tabla de
  errores.
  - `GET /api/levels` marca los tres niveles disponibles:
    `[{"id":"easy","label":"Fácil","available":true},
    {"id":"medium","label":"Medio","available":true},
    {"id":"hard","label":"Difícil","available":true}]`. `LevelDto` sin cambios.
  - `POST /api/games` crea `easy`, `medium` y `hard` (201). Ningún nivel
    válido queda sin implementar: `LEVEL_NOT_AVAILABLE` se conserva en el
    código y en las pruebas, que lo verifican con un nivel simulado
    (S4-D-21); un valor desconocido sigue → 422 `INVALID_LEVEL`.
  - Un caso Difícil se sirve con los mismos DTO: 5 sospechosos, 4 lugares y
    8 evidencias, sin solución ni datos privados antes del cierre.
  - Pistas en Difícil: límite 0; `POST /api/games/{id}/hints` → 409
    `HINT_LIMIT_REACHED`.
  - Contratos MCP internos (no son API pública): `MAX_OTHERS = 4` y
    `MAX_SUSPECTS = 5` en `contracts/suspect.py` y `contracts/accusation.py`;
    `EVASIVE_PROMPT_VERSION = "suspect_reply.evasive.v1"` (ver
    `architecture.md` §1). Enmienda (13/12/2026, Issue #63):
    `SUSPECT_PROMPT_VERSION = "suspect_reply.v4"` y
    `EVASIVE_PROMPT_VERSION = "suspect_reply.evasive.v2"`; sin cambios en la
    API pública.
  - No hay rutas, DTO ni códigos de error nuevos. **RF12 completo en
    implementación**; S4-AC-34b «no ejecutado».

## 1. Convenciones

- Prefijo de todas las rutas de la API: `/api` (`APIRouter(prefix="/api")`).
- Formato: JSON. Mismo origen que la interfaz (sin CORS). Servidor local en
  `127.0.0.1`, sin autenticación (BR-12).
- Todos los DTO heredan de `_Dto` con `extra="forbid"` y se construyen campo a
  campo desde las lecturas públicas del repositorio
  (`get_public_case`, `inspect_location`, `list_discovered_evidence`), desde
  los resultados de `InterrogationService` (`Conversation`, `Turn`) o desde
  `AccusationResult` de `AccusationService` (S3), nunca desde modelos de
  dominio completos, desde el dossier privado ni desde la base de
  evaluación.
- Identificadores (`game_id`, `location_id`, `id` de sospechoso y de
  evidencia, `suspect_id`): UUID v4 aleatorios asignados al persistir. Las
  claves canónicas internas del motor no salen del repositorio.
- Los parámetros de ruta `game_id`, `location_id`, `suspect_id` y `note_id`
  (S4), y los
  campos `suspect_id` y `evidence_ids` del cuerpo de la acusación, se
  declaran como `UUID`: un valor que no es UUID devuelve 422
  `INVALID_REQUEST`.

## 2. Rutas

| Método y ruta | Función | Éxito | Errores posibles |
|---|---|---|---|
| `GET /api/levels` | `list_levels` (síncrona) | 200 `list[LevelDto]` | 404 `NOT_FOUND` solo si la ruta o el método no existen |
| `POST /api/games` | `create_game` | 201 `GameCreatedDto` | 422 `INVALID_REQUEST`, 422 `LEVEL_NOT_AVAILABLE`, 422 `INVALID_LEVEL`, 409 `GENERATION_IN_PROGRESS`, 503 `AI_UNAVAILABLE`, 504 `GENERATION_TIMEOUT`, 502 `GENERATION_FAILED`, 500 `GENERATION_FAILED`, 500 `INTERNAL_ERROR` |
| `GET /api/games/{game_id}` | `get_game` | 200 `CaseFileDto` | 422 `INVALID_REQUEST`, 404 `GAME_NOT_FOUND`, 500 `INTERNAL_ERROR` |
| `POST /api/games/{game_id}/locations/{location_id}/inspection` | `inspect_location` (idempotente mientras la partida está abierta) | 200 `InspectionDto` | 422 `INVALID_REQUEST`, 404 `GAME_NOT_FOUND`, 404 `LOCATION_NOT_FOUND`, 409 `GAME_CLOSED` (S3), 500 `INTERNAL_ERROR` |
| `GET /api/games/{game_id}/evidence` | `list_evidence` | 200 `EvidenceListDto` | 422 `INVALID_REQUEST`, 404 `GAME_NOT_FOUND`, 500 `INTERNAL_ERROR` |
| `GET /api/games/{game_id}/suspects/{suspect_id}/conversation` (S2) | `get_conversation` | 200 `ConversationDto` | 422 `INVALID_REQUEST`, 404 `SUSPECT_NOT_FOUND`, 500 `INTERNAL_ERROR` |
| `POST /api/games/{game_id}/suspects/{suspect_id}/messages` (S2) | `send_message` | 201 `TurnCreatedDto` | 422 `INVALID_REQUEST`, 422 `INVALID_MESSAGE`, 404 `SUSPECT_NOT_FOUND`, 409 `INFERENCE_IN_PROGRESS`, 409 `GAME_CLOSED` (S3), 409 `TURN_LIMIT_REACHED`, 503 `SUSPECT_UNAVAILABLE`, 504 `REPLY_TIMEOUT`, 502 `REPLY_FAILED`, 500 `INTERNAL_ERROR` |
| `GET /api/motives` (S3) | `list_motives` (síncrona) | 200 `list[MotiveDto]` | 404 `NOT_FOUND` solo si la ruta o el método no existen |
| `POST /api/games/{game_id}/accusation` (S3) | `submit_accusation` | 201 `AccusationResultDto` | 422 `INVALID_REQUEST`, 422 `INVALID_ACCUSATION`, 409 `INFERENCE_IN_PROGRESS`, 409 `GAME_CLOSED`, 404 `GAME_NOT_FOUND`, 500 `INTERNAL_ERROR` |
| `GET /api/games/{game_id}/accusation` (S3) | `get_accusation` | 200 `AccusationResultDto` | 422 `INVALID_REQUEST`, 404 `GAME_NOT_FOUND`, 409 `GAME_NOT_CLOSED`, 500 `INTERNAL_ERROR` |
| `GET /api/games` (S4) | `list_games` | 200 `list[GameSummaryDto]` | 500 `INTERNAL_ERROR` |
| `GET /api/games/{game_id}/notes` (S4) | `list_notes` | 200 `NotesDto` | 422 `INVALID_REQUEST`, 404 `GAME_NOT_FOUND`, 500 `INTERNAL_ERROR` |
| `POST /api/games/{game_id}/notes` (S4) | `add_note` | 201 `NoteDto` | 422 `INVALID_REQUEST`, 422 `INVALID_NOTE`, 404 `GAME_NOT_FOUND`, 409 `GAME_CLOSED`, 409 `NOTE_LIMIT_REACHED`, 500 `INTERNAL_ERROR` |
| `PUT /api/games/{game_id}/notes/{note_id}` (S4) | `update_note` | 200 `NoteDto` | 422 `INVALID_REQUEST`, 422 `INVALID_NOTE`, 404 `GAME_NOT_FOUND`, 404 `NOTE_NOT_FOUND`, 409 `GAME_CLOSED`, 500 `INTERNAL_ERROR` |
| `DELETE /api/games/{game_id}/notes/{note_id}` (S4) | `delete_note` | 204 sin cuerpo | 422 `INVALID_REQUEST`, 404 `GAME_NOT_FOUND`, 404 `NOTE_NOT_FOUND`, 409 `GAME_CLOSED`, 500 `INTERNAL_ERROR` |
| `GET /api/games/{game_id}/hints` (S4) | `list_hints` | 200 `HintsDto` | 422 `INVALID_REQUEST`, 404 `GAME_NOT_FOUND`, 500 `INTERNAL_ERROR` |
| `POST /api/games/{game_id}/hints` (S4, sin cuerpo) | `request_hint` | 201 `HintCreatedDto` | 422 `INVALID_REQUEST`, 404 `GAME_NOT_FOUND`, 409 `GAME_CLOSED`, 409 `HINT_LIMIT_REACHED`, 409 `NO_USEFUL_HINT`, 500 `INTERNAL_ERROR` |

Detalle por ruta:

- **`GET /api/levels`** devuelve la lista `LEVELS`, sin cambios de forma ni
  de contenido respecto a S1 (`LevelDto` sin `description`):
  `[{"id":"easy","label":"Fácil","available":true},
  {"id":"medium","label":"Medio","available":true},
  {"id":"hard","label":"Difícil","available":false}]`. Desde S4,
  `available` se deriva de `IMPLEMENTED_LEVELS` de `levels.py`: Fácil en
  B1+B2, y Fácil y Medio desde B3 (11/12/2026, Issue #48; antes `medium`
  tenía `available: false`). Las descripciones son texto de la interfaz
  (`LEVEL_DESCRIPTIONS`).
- **`POST /api/games`**, cuerpo `CreateGameRequest` (`{"level":"easy"}`).
  Si `level` no es texto o supera 32 caracteres (por ejemplo,
  `{"level": 3}`) → 422 `INVALID_REQUEST`, como en S1. Después:
  1. si `level` es un nivel válido no implementado (desde B3, solo `hard`,
     `available=false`) → 422 `LEVEL_NOT_AVAILABLE`;
  2. si `level` no es un valor del enum de dominio `Level` (`easy`,
     `medium`, `hard`) → 422 `INVALID_LEVEL`;
  3. si no, `GameService.create_game(level)` (`easy` o `medium`) genera, valida y persiste
     el caso, y responde 201 con `{"game_id":"…"}`. La petición es síncrona
     (puede durar hasta 300 s; ver `architecture.md` §9).
     `GameService.create_game` repite la comprobación de
     `IMPLEMENTED_LEVELS` antes de tomar el gate (`LevelNotAvailable` → 422
     `LEVEL_NOT_AVAILABLE`).

  Desde S2, el gate es compartido: si hay un turno de interrogatorio en
  curso, la respuesta es el mismo 409 `GENERATION_IN_PROGRESS` de S1, sin
  cambios de código ni de mensaje (plan de S2, P-2 = A). Lo mismo ocurre
  mientras una acusación espera la retroalimentación (S3-D-11).
- **`GET /api/games/{game_id}`** devuelve el expediente público, con
  `closed` (S3): `true` si la partida tiene acusación, y `level` (S4,
  aditivo). Tras el cierre, el resto de campos no cambia.
- **`POST …/inspection`** comprueba que el lugar pertenece a la partida
  (404 `LOCATION_NOT_FOUND`) y después que la partida no está cerrada (409
  `GAME_CLOSED`, también para un lugar ya inspeccionado; S3-R-19), registra
  la inspección (`INSERT OR IGNORE`, idempotente) y devuelve las evidencias
  públicas de ese lugar en `display_order`. No toma el gate.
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
  4. gate libre; si no (turno, generación o acusación en curso) → 409
     `INFERENCE_IN_PROGRESS`, sin cola;
  5. partida sin acusación; si no → 409 `GAME_CLOSED` (S3);
  6. menos de 20 turnos con ese sospechoso; si no → 409
     `TURN_LIMIT_REACHED` (el límite es por sospechoso y partida).

  Después obtiene y valida la respuesta del sospechoso (hasta 3 intentos
  dentro de un plazo de 60 s compartido; ver `architecture.md` §6) y guarda
  el turno en una sola fila. Responde 201 con el turno creado y
  `turns_remaining`. Ante 503, 504 o 502 no se guarda nada y la
  conversación queda igual. El `message` guardado y devuelto es el texto ya
  normalizado y recortado.
- **`GET /api/motives`** (S3, Q-1) devuelve el catálogo completo
  `easy_v1.MOTIVES` (hoy 7 motivos) como `[{"id","label"}]`, con `label` =
  texto del catálogo. Es igual para todas las partidas y estados: no
  depende de la solución.
- **`POST /api/games/{game_id}/accusation`** (S3), cuerpo
  `AccusationRequest`. Comprobaciones en este orden; ninguna llama a la IA
  ni escribe:
  1. cuerpo y UUID válidos y dentro de los topes del DTO; si no → 422
     `INVALID_REQUEST`;
  2. validación sin partida: `motive_id` del catálogo, de 1 a 5 evidencias
     sin duplicados y `reasoning` tras normalizar a NFC y recortar de 1 a
     1.000 caracteres, sin caracteres de control (salvo `\n`), sustitutos
     ni controles bidireccionales; si no → 422 `INVALID_ACCUSATION`. Por
     este orden, una acusación no válida sobre una partida inexistente
     responde 422, no 404;
  3. gate libre; si no (generación, turno u otra acusación en curso) → 409
     `INFERENCE_IN_PROGRESS`, sin cola y sin guardar nada;
  4. partida sin acusación; si no → 409 `GAME_CLOSED` (la acusación
     original no cambia);
  5. partida existente; si no → 404 `GAME_NOT_FOUND`;
  6. validación con la partida: acusado entre sus sospechosos y cada
     evidencia de la partida y ya descubierta; si no → 422
     `INVALID_ACCUSATION`.

  Después evalúa de forma determinista, guarda la acusación y sus
  evidencias en una sola transacción (la partida queda cerrada), pide la
  retroalimentación al Evaluador con el gate aún tomado (límite duro de
  55 s; ver `architecture.md` §7) y responde 201 con el resultado. **Los
  fallos de la IA no producen error HTTP:** ante cualquier fallo de la
  retroalimentación, la respuesta es 201 con la mínima,
  `feedback.source = "fallback"` y el aviso. El `reasoning` guardado y
  devuelto es el texto ya normalizado y recortado.

  **Límites de las evidencias citadas** (`evidence_ids`):

  | Número de elementos | Respuesta |
  |---|---|
  | 0 | 422 `INVALID_ACCUSATION` (dominio: mínimo 1) |
  | 1 a 5, distintos, de la partida y descubiertos | Se acepta |
  | 1 a 5 con duplicados, de otra partida, inexistentes o no descubiertos | 422 `INVALID_ACCUSATION` |
  | 6 a 10 | 422 `INVALID_ACCUSATION` (dominio: máximo 5, `MAX_CITED_EVIDENCE`) |
  | 11 o más | 422 `INVALID_REQUEST` (tope del cuerpo `MAX_BODY_EVIDENCE = 10`) |

  Del mismo modo, `reasoning` de más de 4.000 caracteres
  (`MAX_BODY_REASONING`) o `motive_id` de más de 64 (`MAX_MOTIVE_ID`) son
  422 `INVALID_REQUEST`; dentro de esos topes, un razonamiento vacío, solo
  de espacios o de más de 1.000 caracteres tras recortar, o un motivo que no
  es del catálogo, son 422 `INVALID_ACCUSATION`.
- **`GET /api/games/{game_id}/accusation`** (S3): si la partida tiene
  acusación, devuelve 200 con el mismo `AccusationResultDto` que el POST
  (con la retroalimentación guardada o, si no la hay, la mínima con aviso).
  Si no existe la partida → 404 `GAME_NOT_FOUND`; si está abierta → 409
  `GAME_NOT_CLOSED`, sin leer la solución. No toma el gate ni llama a la IA
  (S3-R-31). Si se consulta mientras el POST espera al Evaluador, devuelve
  la mínima; tras guardarse la aprobada, devuelve esta.
- **`GET /api/games`** (S4) devuelve todas las partidas de la base local,
  de la más reciente a la más antigua (`created_at DESC`, desempate por
  inserción). Sin paginación ni filtro. No toma el gate ni llama a la IA:
  responde aunque haya una inferencia en curso. `verdict` y `score` son
  `null` en las partidas abiertas. Una base sin partidas devuelve `[]`.
- **Notas** (S4). Comprobaciones en este orden, sin IA ni gate; la primera
  que falla gana y no se escribe nada:
  1. cuerpo `NoteRequest` y UUID válidos, `text` de como máximo 4.000
     caracteres; si no → 422 `INVALID_REQUEST`;
  2. `text` tras normalizar a NFC y recortar: de 1 a 500 caracteres, sin
     caracteres de control (salvo `\n`), sustitutos ni controles
     bidireccionales; si no → 422 `INVALID_NOTE` (en `POST` y `PUT`);
  3. partida existente; si no → 404 `GAME_NOT_FOUND`;
  4. en `PUT` y `DELETE`, nota de esa partida; si no → 404
     `NOTE_NOT_FOUND` (también para una nota de otra partida);
  5. partida sin acusación; si no → 409 `GAME_CLOSED`;
  6. en `POST`, menos de 50 notas; si no → 409 `NOTE_LIMIT_REACHED`.

  `GET …/notes` devuelve las notas por orden de creación y `limit` 50,
  también con la partida cerrada. El texto guardado y devuelto es el
  normalizado. `PUT` cambia solo el texto y `updated_at`.
- **Pistas** (S4, deterministas, sin IA ni gate). `GET …/hints` devuelve
  las pistas usadas por `index`, `limit` (3 en Fácil, 1 en Medio desde B3 y
  0 en la tabla para Difícil) y `remaining`, también con la partida cerrada.
  `POST …/hints` comprueba, en este orden: partida (404 `GAME_NOT_FOUND`),
  cierre (409 `GAME_CLOSED`), límite del nivel (409 `HINT_LIMIT_REACHED`,
  también con límite 0) y que exista una pista nueva (si no, 409
  `NO_USEFUL_HINT` sin consumir cupo). Después guarda la pista y responde
  201 con `index`, `text` y `remaining`. Dos `POST` simultáneos con una
  pista restante → un 201 y un 409 `HINT_LIMIT_REACHED`. Las pistas no
  cambian la puntuación de la acusación.
- **Sin edición ni borrado** (salvo las notas de S4): no existen `PUT`,
  `PATCH` ni `DELETE` sobre las rutas de S2, `…/accusation`, `…/hints` ni
  `/api/games`, ni rutas para un turno concreto, para reiniciar la
  conversación, para rehacer la acusación, para regenerar la
  retroalimentación o para borrar partidas. Esas peticiones, y un método no
  definido en una ruta existente (por ejemplo `GET …/messages`,
  `POST …/conversation`, `POST /api/motives` o `PATCH …/notes/{note_id}`),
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
| `CaseFileDto` | `game_id` (`str`), `title` (`str`), `discovery_time` (`str`, `HH:MM`), `origin` (`str`: `llm` o `template`), `victim` (`VictimDto`), `stolen_item` (`StolenItemDto`), `suspects` (`list[SuspectDto]`), `locations` (`list[LocationDto]`), `closed` (`bool`, S3), `level` (`str`, S4) | Expediente |
| `GameSummaryDto` (S4) | `game_id`, `title`, `level`, `created_at` (`str`), `closed` (`bool`), `verdict` (`str` o `null`), `score` (`int` o `null`), `hints_used` (`int`) | Elemento de `GET /api/games` |
| `NoteRequest` (S4) | `text` (`str`, máximo 4.000; el dominio aplica 1..500 tras recortar) | Cuerpo de `POST …/notes` y `PUT …/notes/{note_id}` |
| `NoteDto` (S4) | `id`, `text`, `created_at`, `updated_at` (`str`) | Una nota (201 del `POST`, 200 del `PUT`) |
| `NotesDto` (S4) | `notes` (`list[NoteDto]`), `limit` (`int`, 50) | Respuesta de `GET …/notes` |
| `HintDto` (S4) | `index` (`int`), `text` (`str`) | Una pista usada |
| `HintsDto` (S4) | `hints` (`list[HintDto]`), `limit` (`int`), `remaining` (`int`) | Respuesta de `GET …/hints` |
| `HintCreatedDto` (S4) | campos de `HintDto` + `remaining` (`int`) | Respuesta 201 de `POST …/hints` (objeto plano) |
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
| `MotiveDto` (S3) | `id` (`str`), `label` (`str`) | Elemento de `GET /api/motives` |
| `AccusationRequest` (S3) | `suspect_id` (`UUID`), `motive_id` (`str`, máximo 64), `evidence_ids` (`list[UUID]`, máximo 10; el dominio aplica 1..5), `reasoning` (`str`, máximo 4.000; el dominio aplica 1..1.000 tras recortar) | Cuerpo de `POST …/accusation` |
| `AccusationResultDto` (S3) | `verdict` (`str`), `score` (`int`), `culprit` (`ComponentDto`), `motive` (`ComponentDto`), `evidence` (`EvidenceResultDto`), `accusation` (`AccusedDto`), `feedback` (`FeedbackDto`), `solution` (`SolutionDto`) | Respuesta 201 de `POST …/accusation` y 200 de `GET …/accusation` |
| `ComponentDto` (S3) | `correct` (`bool`), `points` (`int`) | Desglose del culpable (40 o 0) y del motivo (30 o 0) |
| `EvidenceResultDto` (S3) | `points` (`int`), `pertinent` (`list[EvidenceDto]`), `not_pertinent` (`list[EvidenceDto]`) | Evidencias citadas, en orden de cita |
| `AccusedDto` (S3) | `suspect_id` (`str`), `suspect_name` (`str`), `motive_label` (`str`), `reasoning` (`str`) | Lo que acusó el jugador |
| `FeedbackDto` (S3) | `source` (`"llm"` o `"fallback"`), `text` (`str`), `notice` (`str` o `null`) | Retroalimentación aprobada (`notice` nulo) o mínima (`notice` = aviso fijo) |
| `SolutionDto` (S3) | `culprit_name` (`str`), `method` (`str`), `motive` (`str`), `theft_time` (`str`, `HH:MM`), `timeline` (`list[str]`) | Solución revelada; solo existe en las respuestas de una partida cerrada |

Ejemplos de forma (valores ilustrativos):

- `ConversationDto` vacío: `{"suspect_id":"…","turns":[],"turn_limit":20,"turns_remaining":20}`.
- `TurnCreatedDto` del primer turno: `{"index":0,"player_message":"…","suspect_reply":"…","turns_remaining":19}`.
- `AccusationRequest`: `{"suspect_id":"…","motive_id":"revenge","evidence_ids":["…"],"reasoning":"…"}`.
- `GameSummaryDto` abierta: `{"game_id":"…","title":"…","level":"easy","created_at":"2026-12-10T…+00:00","closed":false,"verdict":null,"score":null,"hints_used":1}`.
- `HintCreatedDto` de la primera pista en Fácil: `{"index":0,"text":"Aún no has inspeccionado …","remaining":2}`.
- `FeedbackDto` mínimo: `{"source":"fallback","text":"Caso resuelto. Puntuación: 80/100.\n…","notice":"No se pudo obtener la retroalimentación de la IA. Se muestra un resumen automático de tu resultado."}`.
- Línea de `SolutionDto.timeline`: `"21:40 — {persona} roba {objeto} en {lugar}."` (plantillas fijas por tipo de evento).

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
| `CaseFileDto.closed` | Existe la fila de `accusations` de la partida |
| `MotiveDto.id` / `label` | `easy_v1.MOTIVES` (`id` / `text`); no se lee de la base |
| `AccusationResultDto.score` / `verdict` | `accusations.score` / «Caso resuelto» si `accusations.culprit_correct`, si no «Caso no resuelto» (en el POST, la `Evaluation` que se acaba de guardar) |
| `culprit` / `motive` | `accusations.culprit_correct` (40 o 0) / `accusations.motive_correct` (30 o 0) |
| `evidence.points` / `pertinent` / `not_pertinent` | `accusations.evidence_points` / `accusation_evidence` (por `position`, según `pertinent`) con `evidence_public` (`id`, `location_id`, `text` → `description`) |
| `accusation.suspect_id` / `suspect_name` / `motive_label` / `reasoning` | `accusations.accused_suspect_id` / `suspects_public.name` / texto del catálogo de `accusations.motive_id` / `accusations.reasoning` |
| `feedback` | `accusation_feedback.text` con `source="llm"` y `notice` nulo; sin fila, `minimal_feedback` calculada al leer con `source="fallback"` y el aviso |
| `solution.culprit_name` / `method` / `motive` | `suspects_public.name` del culpable / `case_solution.method_text` / `case_solution.motive_text` |
| `solution.theft_time` / `timeline` | Evento `theft` y eventos de `case_solution.timeline_json`, con las claves traducidas a nombres por `reveal` |
| `CaseFileDto.level` (S4) | `games.level` |
| `GameSummaryDto` (S4) | `games` (`id`, `level`, `created_at`), `case_public.title`; `closed` = existe la fila de `accusations`; `verdict` desde `accusations.culprit_correct` y `score` = `accusations.score` (solo cerradas); `hints_used` = filas de `game_hints` |
| `NoteDto` (S4) | `game_notes` (`id`, `text`, `created_at`, `updated_at`) |
| `NotesDto.limit` / `HintsDto.limit` (S4) | `MAX_NOTES` = 50 / `LEVEL_RULES[games.level].hint_limit` |
| `HintDto.index` / `text` (S4) | `game_hints.hint_index` / `text`; `remaining` = límite − pistas usadas (mínimo 0) |

Notas:

- `origin` es `template` cuando el caso procede del fallback por plantillas
  y también con `AI_PROVIDER=fake` (decisión del director, 05/12/2026); la
  interfaz muestra «Caso por plantillas». La API no distingue esos dos casos.
- Desde D19, `EvidenceDto.description` es siempre el `base_text` canónico del
  motor, también en casos con `origin="llm"`.
- Las partidas con `origin` `llm` o `template` se interrogan igual, y el
  interrogatorio no cambia su `origin`.
- `interrogation_turns.created_at` no se expone.
- `accusations.scoring_version` y `created_at`, y
  `accusation_feedback.prompt_version` y `created_at`, no se exponen.
- `game_hints.hint_key` y `created_at` no se exponen.

## 4. Datos que la API oculta

Mientras la partida está abierta, ningún DTO contiene campos privados. La
API **no** expone, en ninguna ruta ni en ningún error (salvo las
excepciones de la revelación descritas al final de esta sección):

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
- los metadatos internos de la partida (`engine_version`,
  `catalog_version`, `model_id`, `attempts`) y de los turnos
  (`interrogation_turns.created_at`, número de intentos). Desde S4,
  `games.level` y `games.created_at` son **públicos** (S4-D-4, S4-AC-37):
  se sirven en el expediente (`level`) y en la lista;
- las evidencias de lugares no inspeccionados ni su número;
- las respuestas rechazadas, los códigos de las reglas S-n, N-n o F-n que
  fallaron y el feedback de reintento;
- textos de excepciones, trazas, SQL, rutas locales, prompts o respuestas del
  modelo sin aprobar. Ningún error repite el mensaje del jugador, el
  razonamiento ni los valores no válidos de la petición.

Lo único que S2 añade a las respuestas son los mensajes del jugador y las
respuestas **aprobadas** del sospechoso, solo dentro de la conversación de
ese sospechoso en esa partida.

`GET /api/motives` expone los ids y textos del catálogo completo, iguales
para todas las partidas: no indican cuál es el motivo real (S3-AC-17).

S4 añade solo datos del jugador y públicos: las notas de esa partida, las
pistas entregadas (textos fijos calculados con el progreso público, sin
método, motivo, hora del robo ni postura de evidencias) y la lista de
partidas (veredicto y puntuación solo de las cerradas).

**Revelación (S3):** solo las rutas `POST` y `GET …/accusation` de una
partida **cerrada** revelan, en forma legible, el nombre del culpable, el
método, el motivo, la hora real del robo y la cronología (`SolutionDto`), y
la pertinencia de las evidencias **citadas** (`evidence.pertinent` y
`not_pertinent`). Ni siquiera entonces se exponen la semilla, `method_id`,
el `motive_id` de la solución, las claves canónicas, el contexto privado de
los sospechosos, la `stance`, el sujeto ni la pertinencia de las evidencias
no citadas, ni los metadatos de la acusación y de la retroalimentación.
`GET …/accusation` de una partida abierta responde 409 `GAME_NOT_CLOSED`
sin leer la solución. Además, se «revelan» las evidencias públicas de un
lugar al inspeccionarlo (S1).

## 5. Errores (`backend/app/api/errors.py`)

Formato único: `{"error": {"code": "<CÓDIGO>", "message": "<mensaje fijo>"}}`.
Los mensajes son constantes; nunca incluyen `str(exc)` ni la entrada del
usuario.

| HTTP | Código | Mensaje | Origen en el código |
|---|---|---|---|
| 422 | `INVALID_REQUEST` | «Solicitud no válida.» | `RequestValidationError`: cuerpo mal formado o ausente, campos extra, `level` no texto o de más de 32 caracteres, `message` ausente, nulo, no texto o de más de 4.000 caracteres, `game_id`/`location_id`/`suspect_id`/`note_id` que no son UUID; en S4, `NoteRequest` sin `text`, con `text` no texto, de más de 4.000 caracteres o con campos extra; en S3, `AccusationRequest` con campos ausentes o de tipo incorrecto, `suspect_id` o algún `evidence_ids` que no son UUID, más de 10 evidencias, `reasoning` de más de 4.000 caracteres o `motive_id` de más de 64 |
| 422 | `INVALID_LEVEL` | «Nivel no válido.» | `ApiError` en `create_game`: texto que no es un `Level` (`easy`, `medium`, `hard`) |
| 422 | `LEVEL_NOT_AVAILABLE` | «Este nivel estará disponible próximamente.» | `ApiError` en `create_game`: nivel válido no implementado (hoy solo `hard`; `medium` hasta B3, 11/12/2026); también `LevelNotAvailable` de `GameService.create_game` (defensa en profundidad, S4) |
| 422 | `INVALID_NOTE` (S4) | «Escribe una nota de 1 a 500 caracteres, sin caracteres especiales de control.» | `InvalidNote`: nota vacía o solo espacios, de más de 500 caracteres tras recortar, o con caracteres de control (salvo `\n`), sustitutos o controles bidireccionales |
| 409 | `NOTE_LIMIT_REACHED` (S4) | «Has alcanzado el máximo de 50 notas en esta investigación.» | `NoteLimitReached`: alta de la nota 51.ª, también cuando el trigger `notes_limit` aborta la escritura |
| 404 | `NOTE_NOT_FOUND` (S4) | «No se encontró la nota.» | `NoteNotFound`: la nota no existe o es de otra partida |
| 409 | `HINT_LIMIT_REACHED` (S4) | «No quedan pistas en esta investigación.» | `HintLimitReached`: pistas usadas ≥ límite del nivel (también con límite 0); `HintSlotTaken` de la base |
| 409 | `NO_USEFUL_HINT` (S4) | «Ahora no hay ninguna pista nueva. Repasa tus notas y las evidencias.» | `NoUsefulHint`: `select_hint` no encuentra pista nueva; no consume cupo |
| 422 | `INVALID_MESSAGE` (S2) | «Escribe un mensaje de 1 a 500 caracteres, sin caracteres especiales de control.» | `InvalidMessage`: mensaje vacío o solo espacios, de más de 500 caracteres tras recortar, o con caracteres de control (salvo `\n`), sustitutos o controles bidireccionales |
| 422 | `INVALID_ACCUSATION` (S3) | «Revisa la acusación: elige un sospechoso, un motivo y de 1 a 5 evidencias descubiertas, y explica tu razonamiento (máximo 1.000 caracteres, sin caracteres de control).» | `InvalidAccusation`: motivo fuera del catálogo; 0 o de 6 a 10 evidencias; evidencias duplicadas, de otra partida, inexistentes o no descubiertas; acusado que no es de la partida; razonamiento vacío, de más de 1.000 caracteres tras recortar o con caracteres de control (salvo `\n`), sustitutos o controles bidireccionales |
| 409 | `GENERATION_IN_PROGRESS` | «Ya hay una generación en curso. Espera a que termine.» | `GenerationInProgress` en `POST /api/games`: gate ocupado por otra generación, por un turno o por una acusación; sin cola |
| 409 | `INFERENCE_IN_PROGRESS` (S2) | «Hay una operación en curso. Espera a que termine.» | `InferenceInProgress` en `POST …/messages` y en `POST …/accusation` (S3): gate ocupado por un turno, una generación o una acusación; sin cola |
| 409 | `TURN_LIMIT_REACHED` (S2) | «Has alcanzado el máximo de 20 preguntas a este sospechoso. Su conversación sigue disponible.» | `TurnLimitReached`: ya hay 20 turnos con ese sospechoso en esa partida |
| 409 | `GAME_CLOSED` (S3) | «La investigación está cerrada: ya presentaste tu acusación. Consulta el resultado.» | `GameClosed`: segunda acusación (incluida la PK ocupada, `AccusationConflict`), mensaje o inspección en una partida cerrada, también cuando el trigger `inspections_closed` o `turns_closed` aborta la escritura. En S4, también alta, edición o borrado de notas y solicitud de pista en una partida cerrada (incluidos los abortos de `notes_closed_*` y `hints_closed`) |
| 409 | `GAME_NOT_CLOSED` (S3) | «Todavía no has presentado tu acusación.» | `GameNotClosed` en `GET …/accusation` de una partida abierta |
| 503 | `AI_UNAVAILABLE` | «El generador no está disponible. Inténtalo de nuevo.» | `AiUnavailable` en la generación (gateway u Ollama no disponibles, sesión `unconfirmed` o `closed`) |
| 503 | `SUSPECT_UNAVAILABLE` (S2) | «El sospechoso no está disponible ahora. Inténtalo de nuevo.» | `SuspectUnavailable`: `InterrogationService` traduce `AiUnavailable` durante un turno; sin reintento |
| 504 | `GENERATION_TIMEOUT` | «La generación tardó demasiado.» | `GenerationTimeout` (límite duro de 295 s o timeout en el último intento) |
| 504 | `REPLY_TIMEOUT` (S2) | «La respuesta tardó demasiado.» | `ReplyTimeout`: límite duro del turno (55 s) o último intento terminado por timeout |
| 502 | `GENERATION_FAILED` | «No se pudo generar el caso. Inténtalo de nuevo.» | `GenerationFailed(kind=narrative)`: narrativa rechazada en todos los intentos o plantilla de fallback rechazada (R-22) |
| 502 | `REPLY_FAILED` (S2) | «El sospechoso no pudo responder. Inténtalo de nuevo.» | `ReplyFailed`: el último intento fue una respuesta inválida (esquema o validador S-1..S-10) o un error del proveedor |
| 500 | `GENERATION_FAILED` | Mismo mensaje que el 502 | `GenerationFailed(kind=facts)`: hechos canónicos rechazados por `CoherenceValidator` (R-21) |
| 404 | `GAME_NOT_FOUND` | «No se encontró la investigación.» | `GameNotFound` (en S3, también en `POST` y `GET …/accusation`; en S4, en notas y pistas) |
| 404 | `LOCATION_NOT_FOUND` | «No se encontró el lugar.» | `LocationNotFound` (lugar que no pertenece a la partida) |
| 404 | `SUSPECT_NOT_FOUND` (S2) | «No se encontró la investigación o el sospechoso.» | `SuspectNotFound`: partida inexistente o sospechoso que no pertenece a ella, sin distinguir |
| 404 | `NOT_FOUND` | «Recurso no encontrado.» | `StarletteHTTPException` 404 o 405 en una ruta `/api` o `/api/*` |
| 500 | `INTERNAL_ERROR` | «Se produjo un error interno. Inténtalo de nuevo.» | Middleware `_internal_error_middleware`: cualquier excepción no prevista; el log registra solo el tipo de excepción. En S2 incluye `InconsistentCaseData` (dossier no resoluble), `InvalidSuspectRequestError` (request no construible desde los datos internos) y `TurnConflict` (índice de turno ocupado; inalcanzable dentro del gate). En S3 incluye `InconsistentCaseData` de la base de evaluación o de la revelación y cualquier otra `sqlite3.IntegrityError` de `save_accusation` |

Los fallos de la retroalimentación (IA no disponible, timeout, salidas
inválidas, request no construible o fallo al guardarla) **no** tienen código
de error: el POST responde 201 con la mínima y el aviso (Q-5).

Fuera de `/api`, las demás `HTTPException` conservan el formato por defecto
`{"detail": …}`.

## 6. Cliente de la interfaz

`frontend/src/api.ts` consume las rutas de §2 con `fetch` y
`AbortController`: 320 s (`REQUEST_TIMEOUT_MS`) por defecto y 75 s, mayor
que el plazo de 60 s del servidor, en `sendMessage` (`TURN_TIMEOUT_MS`) y
en `submitAccusation` (`ACCUSATION_TIMEOUT_MS`). Las funciones de S2 son
`getConversation(gameId, suspectId)` y `sendMessage(gameId, suspectId,
message)`; las de S3, `fetchMotives()`, `submitAccusation(gameId, input)` y
`getAccusation(gameId)`; las de S4, `listGames()`, `listNotes`,
`createNote`, `updateNote`, `deleteNote` (204 sin cuerpo), `listHints` y
`requestHint`, con el timeout por defecto. Un 404 en notas o pistas oculta
el panel (`isNotFound`). La lista, en la página `/archive` (rediseño noir,
Issue #46), muestra «Cargando investigaciones…» mientras carga, una alerta
con el mensaje del backend ante un error distinto de 404 y nada ante un 404.
El menú inicial también llama a `listGames()` solo para mostrar el número de
partidas; un fallo oculta el número y nunca bloquea el selector de nivel. Tras un 409 `GAME_CLOSED`, `HintPanel` pasa a solo lectura. Ante un error sin cuerpo válido
usa los códigos locales `UNKNOWN_ERROR`, `NETWORK_ERROR` o `CLIENT_TIMEOUT`,
que **no** emite el backend. En desarrollo, el proxy de Vite reenvía `/api` a
`127.0.0.1:8000` con `timeout` y `proxyTimeout` de 320 s.
