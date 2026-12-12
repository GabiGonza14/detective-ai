# Plan técnico — Spec 004 Slice 4: cuaderno, continuar e historial, niveles y pistas

- **Spec:** [`spec.md`](spec.md) (**APROBADA con alcance reducido**, 10/12/2026; Q-1..Q-8 resueltas).
- **Issue:** #42 · **Rama:** `docs/slice-4-spec`
- **Autor:** architect (propuesta) · **Aprobación:** director
- **Fecha:** 10/12/2026
- **Tareas:** [`tasks.md`](tasks.md)

> **Estado:** APROBADO con alcance reducido (10/12/2026) por el director (Q-1..Q-8 con la
> recomendación de la spec y S4-D-1..S4-D-12), con alcance reducido:
> **B1 y B2 obligatorios**, implementados juntos en un solo Issue, rama y PR tras
> el merge de esta documentación; **B3 (Medio) condicionado al tiempo**; **B4
> (Difícil) POSPUESTO** (§6 queda como diseño de referencia, fuera de este slice).
> Pistas deterministas 3/1/0 sin penalización. **RF12 no queda completo** y el
> agente Pistas **no** se implementa con IA (es un componente determinista).
> Convención: `S4-D-n` (decisiones), `S4-T-n` (tareas), `V-n` (reglas del
> validador de coherencia). Los IDs de S1..S3 se citan tal cual.
>
> **Nota (10/12/2026, Issue #48, rama `feat/slice-4-medium-level`):** B3 se inicia. §5 se
> revisa contra `main` (61adff3) con las 8 decisiones del director sobre B3 y la spec actualizada
> por el PO (S4-R-33, S4-BR-10 confirmada, S4-BR-12, AC-15..17, AC-38). Cambios: S4-D-10 pasa a
> `MAX_OTHERS = 3` / `MAX_SUSPECTS = 4` (corrección aprobada por el director); recuento de
> sospechosos validado en el modelo por nivel; catálogo de Medio en módulo nuevo; diseño concreto
> del inocente mentiroso (V-fa) y de las distractoras (V-dis); textos de catálogo en §5.7; lista
> de ediciones de pruebas corregida en §5.6.

## 0. Verificación contra el código (`main` tras el PR #41)

| Supuesto de la spec | Código real | Consecuencia |
|---|---|---|
| Persistencia inmediata y reapertura por URL (R-14 de S1) | Sí: `save_new_case`, `inspect_location`, `append_turn`, `save_accusation`; `App.tsx` recarga por `/games/{id}` | RF10 = lista + notas + pistas restaurables; sin almacenamiento nuevo |
| Partidas antiguas = fácil | `games.level` = `'easy'` en todas; sin `CHECK` sobre `level` ni sobre `evidence_private.stance` | S4-R-12 sin migración de datos |
| `V-f` = 3 sospechosos | `coherence.py`: `EXPECTED_SUSPECTS = 3`, `level == EASY`, todos cooperativos, todas `direct` | Generalizar por nivel |
| `V-h` = 5 evidencias | `EXPECTED_EVIDENCE = 5`; 3 incriminatorias (presence, method_trace, motive) del culpable; 1 exculpatoria por inocente | Generalizar; añadir distractoras |
| `V-i` = 2/1/1/1 | `_is_location_distribution_ok`: escena 2, lugar del motivo solo `motive`, resto 1 exculpatoria | Reescribir por nivel (1–2 por lugar) |
| `suspects ≤ 3` | `contracts/accusation.MAX_SUSPECTS = 3`, `contracts/suspect.MAX_OTHERS = 2` | Subir a 4 y 3 (solo Medio; corrección del 10/12/2026, Issue #48, S4-D-10) |
| — (no citado en la spec) | `models.py`: `Level` solo `EASY`; `CanonicalCase.suspects: tuple[Suspect, Suspect, Suspect]`; `EvidenceFact.directness: Literal["direct"]`; `Stance` binario | Cambios de modelo (B3/B4) |
| — | `facts_engine.py`: `range(3)`, `rng.sample(..., 3)`, `generate` rechaza todo lo que no es `EASY` | Rama nueva para Medio/Difícil |
| — | `easy_v1.SECRET_TEMPLATES` tiene 4 (Medio usa 4 de 8, S4-BR-12) | Tupla nueva en `catalogs/medium_v1.py` (§5.1); `easy_v1.py` intacto |
| — | `suspect_reply.v3.md` línea 2: «Responde de buena fe, con actitud cooperativa.» | Evasivos exigen prompt nuevo (B4) |
| — | `SuspectReplyValidator` S-4: solo horas de su coartada y del hallazgo | Testimonios con hora exigen ampliar S-4 (B4) |
| — | `build_suspect_context`: envía el paradero real si el sospechoso no es el culpable | Inocente con coartada falsa recibiría su paradero real (S4-D-9) |
| Narrativa, interfaz | `NarrativeValidator`, `case_narrate.v3`, `AccusationForm`, `InterrogationPanel` iteran sobre la lista de sospechosos | Sin cambios previstos (se confirma en S4-T0) |
| Lista, notas, pistas | No existen `GET /api/games`, tablas ni rutas; ninguna prueba fija 404 en esas rutas (búsqueda en `backend/tests`) | Todo nuevo |
| Cronología del Evaluador | `MAX_TIMELINE_LINES = 8`; eventos = 3 del culpable + 1 por inocente + hallazgo = 6/7/8 | Cabe sin cambios |

## 1. Componentes por capa

| Capa | Componente (nuevo o modificado) | Bloque | Responsabilidad | NO hace |
|---|---|---|---|---|
| Interfaz | `GameList.tsx` (nuevo) en `HomeView` | B1 | Lista de investigaciones, estado vacío, abrir por URL | Mostrar resultado de abiertas |
| Interfaz | `NotesPanel.tsx` (nuevo) en `CaseFileView` | B1 | Listar, añadir, editar, borrar; contador 500; solo lectura si `closed` | Enviar notas a otra ruta |
| Interfaz | `HintPanel.tsx` (nuevo) en `CaseFileView` | B2 | Botón, contador, pistas usadas; oculto si el límite es 0 | Calcular pistas |
| Interfaz | `LevelSelector.tsx`, `CaseFileView.tsx`, `ResultView.tsx`, `App.tsx`, `api.ts` | B1, B2 | Descripción de niveles, nivel visible, nº de pistas usadas, cliente | — |
| API | `routes.py`, `dto.py`, `errors.py` | B1–B4 | Rutas de §5, DTO `extra="forbid"`, códigos nuevos | Leer el repositorio |
| Dominio | `domain/levels.py` (nuevo) | B1 | `LEVEL_RULES`: tabla única de parámetros y límite de pistas por nivel | — |
| Dominio | `domain/notes.py`, `note_service.py` (nuevos) | B1 | `validate_note` (reutiliza `normalize_player_text`), `NoteService` | Usar IA, gate o lecturas privadas |
| Dominio | `domain/hints.py`, `hint_service.py` (nuevos) | B2 | `select_hint` puro sobre el progreso público; `HintService` | Leer solución, dossier o base de evaluación |
| Dominio | `game_service.py` | B1 | `list_games()` sin gate | — |
| Dominio | `models.py`, `facts_engine.py`, `catalogs/medium_v1.py` (nuevo; `easy_v1.py` intacto, 10/12/2026, Issue #48), `coherence.py` | B3, B4 | Niveles Medio y Difícil (§5) | Cambiar la salida de Fácil |
| Dominio | `interrogation.py`, `reply_validator.py` | B3; B4 pospuesto | Regla del paradero (S4-D-9); S-4 con horas de sus hechos autorizados (B4, pospuesto) | Ampliar el contexto autorizado |
| Compartido | `contracts/suspect.py`, `contracts/accusation.py` | B3 | `MAX_OTHERS = 3`, `MAX_SUSPECTS = 4` (corrección del 10/12/2026, Issue #48) | — |
| Frontera MCP | `gateway/prompts/suspect_reply.v4.md` | B4 (**POSPUESTO**) | Regla de evasivas por `cooperative` | — |
| Persistencia | `schema_v4.sql`, `schema_sql.py`, `sqlite_repository.py`, `ports.py` | B1, B2 | Tablas `game_notes` y `game_hints`, triggers, lecturas públicas nuevas | Leer tablas privadas en lecturas nuevas |

**Regla de dependencias (AST, se amplía `test_imports.py`):** `notes.py`, `note_service.py`, `hints.py`
y `hint_service.py` no importan `api`, `ai`, `agents`, `infra`, `gateway` ni `contracts.*` de IA, y
no nombran `load_interrogation_dossier`, `load_evaluation_basis`, `AiProvider` ni el gate. El SQL de
`list_games`, `list_notes` y `list_hints` no contiene `case_solution`, `suspect_private` ni
`evidence_private` (S4-NFR-1).

## 2. Decisiones de la spec (resueltas el 10/12/2026) y coste de las alternativas descartadas

Todas las Q se resolvieron con la recomendación (columna «Supuesto»); Q-7 con el alcance
reducido del encabezado. La columna «alternativa» queda como referencia.

| Q | Supuesto del plan (aprobado) | Alternativa descartada | Coste incremental |
|---|---|---|---|
| Q-1 | CRUD, 500 caracteres, 50 por partida, solo lectura al cerrar | Otros valores: constantes de `notes.py` y `CHECK`/trigger de `schema_v4`. Decidir **antes** de B1: después exige otra migración | ~0 antes de B1 |
| Q-2 | Guardado automático, lista completa, sin borrado | Borrar partidas exige romper triggers de inmutabilidad y FK sin cascada (nueva migración) | Alto; fuera de plazo |
| Q-3 | Tabla §6 de la spec | Más lugares: contratos de narrativa (`L1..L4`), `MAX_LOCATIONS`, interfaz. Otras cifras de evidencias: solo `LEVEL_RULES`, motor y validador | De bajo (cifras) a alto (lugares) |
| Q-4 | 3 / 1 / 0 | 3 / 2 / 1: solo `LEVEL_RULES.hint_limit` y pruebas tabuladas; Difícil con 1 es cambio de alcance (PO) | ~0 técnico |
| Q-5 | **A:** pista determinista con textos fijos | **B:** herramienta MCP `hint_text` + `contracts/hint.py` + prompt `hint_text.v1.md` + puerto `HintWriter` y agente + `HintValidator` (léxico: sin palabras clave de métodos y motivos, sin horas, sin nombres o lugares ajenos, sin postura de evidencias) + política sobre `RetryCore` + **respaldo** = texto determinista de A + gate durante la pista (rompe S4-NFR-4) + Fake + arnés de evals con autorización | **+1,5–2 días**; reutiliza el patrón de `accusation_feedback`. A sigue siendo necesario como respaldo |
| Q-6 | Sin penalización | Penalizar cambia `scoring.py`, `SCORING_VERSION` y el `CHECK` de suma de `accusations` (tabla inmutable: reconstrucción en SQLite) | Alto; contradice P-1 de S3 |
| Q-7 | B1+B2 obligatorios; B3 condicionado; B4 pospuesto | Medio y Difícil completos: §9 muestra que no cabe en el plazo | — |
| Q-8 | Coartada del culpable no centrada en Medio y Difícil | Centrada: se repite S2-DEF-1; borrar la regla `V-q8` | Negativo (menos trabajo) |

## 3. Diseño B1 — notas, lista y continuar (RF07, RF10, RF11)

### 3.1 Persistencia: `schema_v4.sql` (+ `SCHEMA_V4_SQL`), S4-D-2

```sql
BEGIN;
CREATE TABLE game_notes (
    id TEXT PRIMARY KEY,                                  -- UUID v4
    game_id TEXT NOT NULL REFERENCES games (id),
    text TEXT NOT NULL CHECK (length(text) BETWEEN 1 AND 500),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE (game_id, id)
);
CREATE TABLE game_hints (
    game_id TEXT NOT NULL REFERENCES games (id),
    hint_index INTEGER NOT NULL CHECK (hint_index BETWEEN 0 AND 2), -- tope absoluto 3 (Q-4)
    hint_key TEXT NOT NULL,                               -- p. ej. 'inspect:<uuid>', 'reason:2'
    text TEXT NOT NULL CHECK (length(text) BETWEEN 1 AND 300),
    created_at TEXT NOT NULL,
    PRIMARY KEY (game_id, hint_index),
    UNIQUE (game_id, hint_key)
);
-- notes_limit: BEFORE INSERT ON game_notes WHEN (SELECT COUNT(*) …) >= 50 → 'note limit reached'
-- notes_protect: BEFORE UPDATE OF id, game_id, created_at ON game_notes → 'note identity is immutable'
-- notes_closed_insert / _update / _delete: WHEN EXISTS (SELECT 1 FROM accusations
--   WHERE game_id = NEW/OLD.game_id) → RAISE(ABORT, 'game is closed')
-- hints_no_update / hints_no_delete → 'hint is immutable'
-- hints_closed: BEFORE INSERT ON game_hints WHEN EXISTS (… accusations …) → 'game is closed'
PRAGMA user_version = 4;
COMMIT;
```

- Una sola migración con las dos tablas (S4-D-2); `game_hints` queda vacía hasta B2.
- `_migrate`: v0 → v1..v4; v1 → v2..v4; v2 → v3 + v4; v3 → v4; > 4 → error de arranque. Las
  pruebas de `user_version` pasan a 4 (cambio de prueba que aprueba el director, como en S3).
- Mensaje `game is closed` → `GameClosed` (mismo `_is_closed_abort`); `note limit reached` →
  `NoteLimitReached`.
- Orden de las notas y del historial de pistas: `rowid` (orden de creación), como inspecciones.

### 3.2 Dominio

- `notes.py`: `MAX_NOTE_CHARS = 500`, `MAX_NOTES = 50`; `validate_note(raw)` = `normalize_player_text(raw, 500)`
  → `InvalidNote` (sin texto). Excepciones `NoteNotFound`, `NoteLimitReached`.
- `NoteService` (sin gate, sin IA): orden de comprobaciones = cuerpo (422) → `validate_note` (422
  `INVALID_NOTE`) → partida (404) → nota de la partida (404 `NOTE_NOT_FOUND`, en editar y borrar) →
  cerrada (409 `GAME_CLOSED`) → límite (409 `NOTE_LIMIT_REACHED`) → escritura de una sentencia. Los
  triggers garantizan cierre y límite ante carreras. Logs: `game_id`, operación y código; nunca texto.
- `GameService.list_games()`: lectura en hilo, sin gate (S4-R-11).

### 3.3 Lecturas nuevas del repositorio

- `list_games()`: `games` (`id`, `level`, `created_at`) + `case_public.title` + `LEFT JOIN accusations`
  (`culprit_correct`, `score`) + `COUNT(game_hints)`. Orden `created_at DESC, rowid DESC`. No toca
  tablas privadas.
- `get_public_case` añade `level` (aditivo).
- `list_notes`, `add_note`, `update_note`, `delete_note` (por `game_id` **y** `id`).

### 3.4 API (S4-D-3, S4-D-4)

| Método y ruta | Éxito | Errores |
|---|---|---|
| `GET /api/games` | 200 `list[GameSummaryDto]` | — |
| `GET /api/games/{game_id}/notes` | 200 `NotesDto` | 404 `GAME_NOT_FOUND` |
| `POST /api/games/{game_id}/notes` | 201 `NoteDto` | 422 `INVALID_REQUEST`, 422 `INVALID_NOTE`, 404, 409 `GAME_CLOSED`, 409 `NOTE_LIMIT_REACHED` |
| `PUT /api/games/{game_id}/notes/{note_id}` | 200 `NoteDto` | 422, 404 `GAME_NOT_FOUND`, 404 `NOTE_NOT_FOUND`, 409 `GAME_CLOSED` |
| `DELETE /api/games/{game_id}/notes/{note_id}` | 204 | 404, 409 `GAME_CLOSED` |

- `GameSummaryDto{game_id, title, level, created_at, closed, verdict: str|null, score: int|null, hints_used: int}`;
  `verdict` y `score` son `null` si está abierta (S4-R-8).
- `NoteRequest{text: str (≤ 4.000; el dominio aplica 500)}`; `NoteDto{id, text, created_at, updated_at}`;
  `NotesDto{notes, limit: 50}`.
- `CaseFileDto` + `level` (aditivo).
- **Cambio de clasificación (aprobado, S4-AC-37):** `games.level` y `games.created_at` pasan de
  «Interna» a «Pública» (api.md §4). No son datos de la solución.
- **Niveles (S4-R-19, S4-AC-15, S4-AC-21):** `GET /api/levels` y `LevelDto` **no cambian** (sin
  `description`). `LEVELS` se deriva de `levels.py` (§4.1) con el mismo contenido de hoy:
  `available = level ∈ IMPLEMENTED_LEVELS`. Contrato de S1 sin cambios: valor que no es `Level` →
  422 `INVALID_LEVEL`; nivel válido fuera de `IMPLEMENTED_LEVELS` → 422 `LEVEL_NOT_AVAILABLE`.
  `GameService.create_game` repite la comprobación (defensa en profundidad) antes de tomar el gate.
- **Ediciones de pruebas existentes en B1+B2** (derivadas de cambios aprobados; ninguna más):

  | Prueba | Edición | Cambio aprobado del que deriva |
  |---|---|---|
  | `test_api.py:65-75` (`GAME_KEYS`) y `:308` | Añadir `level` al conjunto exacto de claves del expediente | `level` y `created_at` públicos (S4-D-4, S4-AC-37) |
  | Pruebas de `user_version` (`test_repository.py`, `test_interrogation_repository.py`, `test_accusation_repository.py`) | 3 → 4 | Migración `schema_v4` (S4-D-2) |

  `test_api.py:47-49,213,711` (`GET /api/levels`, `LEVEL_NOT_AVAILABLE`, `INVALID_LEVEL`) quedan
  intactas. S4-T0 confirma la lista exacta; cualquier otra edición necesita aprobación aparte.
- Mensajes fijos: `INVALID_NOTE` «Escribe una nota de 1 a 500 caracteres, sin caracteres especiales
  de control.»; `NOTE_LIMIT_REACHED` «Has alcanzado el máximo de 50 notas en esta investigación.»;
  `NOTE_NOT_FOUND` «No se encontró la nota.». Se mantiene 404 `NOT_FOUND` para métodos no definidos.

### 3.5 Interfaz

- `LevelSelector`: muestra la descripción de cada nivel desde una **constante del frontend**
  (`LEVEL_DESCRIPTIONS`, textos de §5.5); los no implementados (`available=false`) aparecen como
  «Próximamente» y deshabilitados (hoy Medio y Difícil; con B3, solo Difícil).
- `HomeView`: `GameList` sobre `LevelSelector`; vacío → «Todavía no tienes investigaciones. Elige un
  nivel para empezar.». Cada fila: título, nivel, fecha local, estado y, si está cerrada, veredicto,
  puntuación y pistas usadas; clic → `/games/{id}`.
- `GameView` carga también `GET …/notes` (y en B2 `GET …/hints`).
- `NotesPanel`: `textarea maxLength=500` con contador; edición en línea; borrar con confirmación;
  carga y bloqueo; error → mensaje del backend y el texto se conserva; cerrada → solo lectura.
- Sin dependencias ni router nuevos.

## 4. Diseño B2 — pistas deterministas (RF14, Q-5 = A)

### 4.1 `levels.py` (S4-D-6; se crea en B1)

`Level` gana `MEDIUM` y `HARD`. `LEVEL_RULES: Mapping[Level, LevelRules]` (frozen) con: sospechosos,
evidencias, distractoras, indirectas mínimas, evasivos mínimos, coartadas falsas de inocentes,
testimonios y `hint_limit` (3 / 1 / 0, S4-BR-11). `IMPLEMENTED_LEVELS = frozenset({Level.EASY})`;
B3 añade `MEDIUM` si se entrega; `HARD` no se añade en este slice. Es la única fuente para motor,
validador, pistas, `LEVELS` y la creación (§3.4): un nivel válido fuera de `IMPLEMENTED_LEVELS` →
422 `LEVEL_NOT_AVAILABLE` (contrato de S1) y «Próximamente» en el selector; un valor que no es
`Level` → 422 `INVALID_LEVEL`. El límite 0 de Difícil se verifica en B2 sobre la
tabla y con partidas de prueba de nivel fijado (S4-AC-24b), sin que Difícil sea creable.

### 4.2 `select_hint(progress, used_keys) -> Hint | None` (puro)

`HintProgress` contiene solo datos públicos: lugares por `display_order` con `inspected`, sospechosos
por `display_order` con nº de turnos guardados. Prioridad fija:

1. Primer lugar sin inspeccionar cuya clave no se usó: `inspect:<location_id>` → «Aún no has
   inspeccionado {lugar}. Revísalo: puede aportar evidencias.»
2. Primer sospechoso con 0 turnos cuya clave no se usó: `interrogate:<suspect_id>` → «Todavía no has
   interrogado a {nombre}. Pregúntale dónde estaba y qué vio.»
3. Primer texto de razonamiento no usado (`reason:1..3`), **pendientes de revisión del director
   antes de S4-T4**:
   1. «Compara la coartada que declara cada sospechoso con los lugares y las horas de las evidencias.»
   2. «Busca contradicciones: si una evidencia sitúa a alguien en un lugar distinto del que declara, pregúntale por ello.»
   3. «Antes de acusar, repasa tus notas y comprueba que tu conclusión explica todas las evidencias que has encontrado.»
      (sustituye al texto sobre el «oficio», que orientaba hacia el rastro del método).
4. Nada → `None` (409 `NO_USEFUL_HINT`, sin consumir cupo).

«Interrogado» = al menos un turno guardado (precisión del architect, ver §11). Todos los textos
fijos de este apartado (lugar, sospechoso, razonamiento y `NO_USEFUL_HINT`) están **pendientes de
revisión del director antes de S4-T4** (riesgo §14 de la spec).

### 4.3 `HintService.request(game_id)` (S4-D-5)

Sin gate ni IA. Un `asyncio.Lock` propio del servicio serializa las solicitudes (un solo proceso
Uvicorn, D13); la base es la segunda barrera (PK `hint_index`, `UNIQUE hint_key`, `CHECK` 0..2, trigger
de cierre). Orden: partida (404) → cerrada (409 `GAME_CLOSED`) → `used >= LEVEL_RULES[level].hint_limit`
(409 `HINT_LIMIT_REACHED`, también con límite 0) → `select_hint` con `get_public_case` + `list_turns`
por sospechoso + `list_hints` → `None` (409 `NO_USEFUL_HINT`) → `append_hint(index = used)`. Una
violación de PK/UNIQUE → `HINT_LIMIT_REACHED` (inalcanzable con el lock).

### 4.4 API e interfaz

| Método y ruta | Éxito | Errores |
|---|---|---|
| `GET /api/games/{game_id}/hints` | 200 `HintsDto{hints: [{index, text}], limit, remaining}` | 404 |
| `POST /api/games/{game_id}/hints` | 201 `HintCreatedDto{index, text, remaining}` | 404, 409 `GAME_CLOSED`, 409 `HINT_LIMIT_REACHED`, 409 `NO_USEFUL_HINT` |

Mensajes: `HINT_LIMIT_REACHED` «No quedan pistas en esta investigación.»; `NO_USEFUL_HINT` «Ahora
no hay ninguna pista nueva. Repasa tus notas y las evidencias.». `HintPanel`: botón «Pedir pista (N
restantes)», lista de pistas; con `limit = 0` muestra «Este nivel no tiene pistas» sin botón; cerrada
→ solo lista. `ResultView` muestra «Pistas usadas: N» con el estado cargado (sin tocar
`AccusationResultDto` de S3).

## 5. Diseño B3 — nivel Medio (RF12; CONDICIONADO al tiempo)

Se implementa solo si B1+B2 están integrados con margen; si no está en verde el 12/12, Medio sigue
«Próximamente» (fuera de `IMPLEMENTED_LEVELS`) y §5 queda como diseño de referencia.

### 5.1 Modelo y catálogo (S4-D-7, S4-D-8; revisado el 10/12/2026, Issue #48)

- `CanonicalCase.suspects: tuple[Suspect, ...]`. **Corrección (10/12/2026, Issue #48):** el número
  no puede quedar solo en `V-f`, porque `test_models.py:571-582` y `MODEL_REJECTED`
  (`f_two_suspects`, `f_four_suspects`) de `test_coherence.py` exigen que un caso Fácil con 2 o 4
  sospechosos falle **al construirse**. `_check_integrity` comprueba
  `len(suspects) == LEVEL_RULES[level].suspects`, con import diferido de `app.domain.levels` dentro
  del método (`levels` importa `models`: evita el ciclo). Esas pruebas no se editan.
- `Stance.NEUTRAL`, `EvidenceKind.DISTRACTOR`; `directness` sigue `Literal["direct"]` (Difícil
  pospuesto). Sin cambio de esquema (columnas `TEXT` sin `CHECK`).
- **Catálogo (S4-BR-12, mecanismo decidido el 10/12/2026, Issue #48):**
  - `catalogs/easy_v1.py` **no se modifica**: ni tuplas ni `CATALOG_VERSION = "easy-v2"`.
    - Alargar `SECRET_TEMPLATES` cambiaría `rng.sample(SECRET_TEMPLATES, 3)` y, con ello, los
      hechos de Fácil por semilla.
    - Añadir tuplas a ese módulo cambiaría el contenido de `easy-v2` sin cambiar su versión, que se
      guarda por partida.
  - Módulo nuevo `catalogs/medium_v1.py` con `CATALOG_VERSION = "medium-v1"`,
    `DISTRACTOR_TEMPLATES` (5) y `EXTRA_SECRET_TEMPLATES` (4); textos en §5.7. Todo lo demás
    (escenarios, nombres, métodos, motivos, plantillas de evidencia y coartada) se reutiliza de
    `easy_v1` por import, así que `lexicon`, `coherence`, los validadores y `case_writer` siguen
    leyendo `easy_v1` sin cambios.
  - `CaseFactsEngine(*, catalog, medium_catalog=medium_v1)`: argumento nuevo con valor por
    defecto, de modo que las construcciones existentes no cambian.
  - Fácil guarda `catalog_version = "easy-v2"` y los mismos hechos.
  - Medio guarda `"medium-v1"` y sortea 4 secretos de
    `easy_v1.SECRET_TEMPLATES + medium_v1.EXTRA_SECRET_TEMPLATES` (8).
  - Si algún código compara `catalog_version` con `"easy-v2"` al leer: **no verificado**; se
    confirma en S4-T0′.

### 5.2 Motor (`facts_engine.py`)

- `generate(level, seed)`:
  - Fácil → código actual **sin cambios** de lógica ni de secuencia de `rng`.
  - Medio → `_generate_medium(rng)` (rama nueva; reutiliza helpers parametrizados por `n` sin
    alterar la ruta de Fácil).
  - Difícil → `ValueError` (pospuesto).
  - **Decisión definitiva del director (10/12/2026, Issue #48):** Fácil conserva
    `ENGINE_VERSION = "facts-engine-2"` y su catálogo `easy-v2`; solo Medio guarda
    `"facts-engine-3"` (constante nueva `MEDIUM_ENGINE_VERSION`) y `"medium-v1"`. Los hechos de
    Fácil son idénticos; lo fija la regresión de S4-T0′: hash de las 1.000 semillas **incluyendo
    `engine_version` y `catalog_version`**.
- **Medio: lugares y sospechosos.**
  - 4 sospechosos y lugares escena / motivo / A / B.
  - Los 3 inocentes reparten su paradero real entre motivo, A y B, uno por lugar.
  - Cada uno tiene `cover = (arrive − U(5,30), leave + U(5,30))` y un evento STAY, como en Fácil.
- **Medio: evidencias 2/2/2/2.**
  - Escena = presencia + rastro.
  - Motivo = móvil + exculpatoria del inocente cuyo paradero es ese lugar.
  - A y B = exculpatoria + distractora.
- **Distractoras (S4-D-8).**
  - Plantillas `rng.sample(DISTRACTOR_TEMPLATES, 2)`: distintas, así que `(template_id, subject)` y
    el texto son únicos (V-c).
  - Una distractora en A y otra en B.
  - Sujeto: `rng.choice` entre los 4 sospechosos.
  - `minute = None`, `interval = None`, `stance = NEUTRAL`, `kind = DISTRACTOR` y
    `mentions = (nombre,)`.
  - Marcadores solo `{suspect}` y `{place}`.
- **Inocente con coartada falsa (S4-R-33, S4-D-9): exactamente 1.**
  - Elección: `rng.choice` entre los 3 inocentes en orden de clave, tras repartir los paraderos.
  - Lugar declarado: `rng.choice(sorted(lugares − {escena, su lugar real}))`. Nunca es la escena
    (R-33 b) y puede ser el del motivo (R-33 d).
  - Intervalo declarado = su `cover`, es decir, el intervalo exacto de su exculpatoria (R-33 a).
    - Contiene la ventana `[arrive, leave]`, así que ningún extremo coincide con la hora del robo.
    - No añade información que la exculpatoria pública no dé ya (R-33 c).
    - Tiene la misma distribución que la coartada de un inocente honesto: por su forma no lo delata.
  - El draw lleva `alibi_place`, que por defecto es `place` (Fácil no cambia).
    - Usan el lugar declarado: `declared_alibi.location_key`, el texto de la coartada y
      `authorized_facts[1]` («Declara haber estado en {lugar declarado} entre …»).
    - `whereabouts = ((lugar real, cover),)` se guarda, porque lo leen V-fa y la revelación, pero
      no se envía (§5.4).
  - La exculpatoria, en su lugar real y con el mismo intervalo, contradice la coartada y a la vez
    lo descarta.
- Secretos: `rng.sample(SECRET_TEMPLATES + EXTRA_SECRET_TEMPLATES, 4)`.
- **Q-8 / S4-R-32:** coartada del culpable `[theft − a, theft + b]` con `a ∈ [20, 60]` y `b ∈ [10, 60]`
  (cubre la presencia en `[arrive, leave]`, necesaria para `V-k`) y `|a − b| ≥ 30`, con el signo de
  `b − a` sorteado: el punto medio queda a ≥ 15 min de la hora del robo (un paso de la rejilla de
  15 min, de modo que redondear no la recupera), por delante o por detrás.

### 5.3 Validador de coherencia (`coherence.py`)

`V-f`, `V-h` y `V-i` leen `LEVEL_RULES[case.level]`; para Fácil, mismos códigos y mensajes (las
pruebas de `test_coherence.py` no se editan). Reglas nuevas, solo fuera de Fácil:

| Regla | Comprueba |
|---|---|
| V-f (Medio) | 4 claves distintas (`LEVEL_RULES`), culpable entre ellas, **todos cooperativos** (`min_evasive = 0`; el prompt v3 es cooperativo) y todas `direct` |
| V-h (Medio) | 8 evidencias; incriminatorias = exactamente presencia, rastro y móvil del culpable; 1 exculpatoria por inocente; `rules.distractors` (2) con `stance = neutral`, todas `kind = distractor`; ninguna otra postura |
| V-i′ | 4 lugares; escena = {presencia, rastro}; motivo = {móvil, exculpatoria}; A y B = {exculpatoria, distractora} |
| V-dis | Nº de distractoras; `stance = neutral`; `minute` e `interval` nulos; `template_id` ∈ `medium_v1.DISTRACTOR_TEMPLATES`; texto sin `HOUR_RES`, sin palabras clave de **todos** los métodos y motivos del catálogo (`lexicon.keywords_re`), sin `AUTHORSHIP_RE` ni verbo de autoría cerca de un nombre, sin `EVIDENCE_TERMS_RE` |
| V-fa | Mentirosos = inocentes cuyo lugar declarado ∉ lugares de su `whereabouts`. Medio: **exactamente** `min_innocent_false_alibis` (1; AC-17). Del mentiroso: (a) intervalo declarado == intervalo de su exculpatoria; (b) lugar declarado ≠ escena; (c) inicio y fin ≠ hora del robo; (d) la exculpatoria está en un lugar ≠ declarado. Inocentes honestos: lugar declarado == paradero e intervalo == su exculpatoria |
| V-q8 | S4-R-32: `|punto medio − hora del robo| ≥ 15` min y ni el inicio ni el fin de la coartada del culpable coinciden con la hora del robo |

`V-ded` ya es genérica (cada inocente descartado; incriminatorias solo del culpable; rol exclusivo).

**Única solución (S4-AC-38; 10/12/2026, Issue #48).** Las reglas se combinan así:

- `V-ded`: el mentiroso, como todo inocente, tiene una exculpatoria **fuera de la escena** que
  cubre `[arrive, leave]`; ninguna incriminatoria lo tiene por sujeto; el rol del rastro es
  exclusivo del culpable.
- `V-fa (b)`: nunca declara estar en la escena.
- `V-dis`: las distractoras no llevan hora ni lo sitúan en la ventana.
- `V-k`: solo la presencia incriminatoria del culpable contradice una coartada dentro de la
  escena.

Su mentira solo la contradice la evidencia que a la vez lo descarta: no hay segunda solución
plausible.

La cubren:

1. `test_coherence_levels.py` con casos negativos construidos:
   - mentiroso que declara la escena → V-fa;
   - 0 o 2 mentirosos → V-fa;
   - intervalo declarado ≠ exculpatoria → V-fa;
   - exculpatoria del mentiroso en la escena o sin cubrir la ventana → V-ded;
   - incriminatoria con el mentiroso por sujeto → V-h/V-ded;
   - distractora con hora, palabra clave o autoría → V-dis.
2. `test_facts_engine_medium.py`, 1.000 semillas, con una aserción **independiente del
   validador**: los sospechosos con presencia incriminatoria en la escena dentro de la ventana y
   coartada contradicha son exactamente `{culpable}`. También comprueba las condiciones (a)–(d)
   de V-fa, y que `punto medio − hora del robo` del mentiroso toma ambos signos y ≥ 3 valores
   (R-33 c: no se deduce restando una constante).

**Verificación de S4-R-32 (S4-AC-35), en S4-T10 y S4-T11:**

1. Unitarias de `V-q8` con casos construidos: coartada centrada → rechazo con `V-q8`; desplazada
   7 min → rechazo; inicio o fin igual a la hora del robo → rechazo; desplazada 15 min → aceptada.
2. Un caso Medio con coartada centrada no se persiste (falla como R-21, sin llamar a la IA).
3. 1.000 semillas de Medio: `V-q8` aprobada en todas, desplazamiento ≥ 15 min, y el desplazamiento
   toma ambos signos y al menos 3 valores distintos (no se deduce la hora restando una constante).
4. Fácil: `V-q8` no se aplica y el hash de hechos de S4-T0′ no cambia (S2-DEF-1 sigue documentado).

### 5.4 Interrogatorio y evaluación

- **Contratos (S4-D-10, corrección aprobada por el director el 10/12/2026, Issue #48):**
  - `MAX_OTHERS = 3`: `others` excluye al sospechoso actual, así que en Medio son 3.
  - `MAX_SUSPECTS = 4`.
  - Difícil está pospuesto: no se sube a 4/5.
  - Sin cambios: `MAX_LOCATIONS = 4` y `MAX_TIMELINE_LINES = 8` (Medio usa 3 + 3 + 1 = 7).
    Tampoco cambia `MAX_CITED_EVIDENCE = 5`: el jugador cita hasta 5 de 8 y
    `accusation_evidence.position` admite 0..4.
- **Presupuesto de contexto (estimado; medido por el orquestador con `worst_case_request` de
  `test_gateway_suspect_reply.py`):**
  - Con 2 `others`: prompt de 8.144 / 11.088 caracteres (`CONTEXT_BUDGET_CHARS`) y request de
    7.445 / 16.384 bytes.
  - Un `other` del peor caso (nombre 20, rol 30) añade < 100 caracteres, así que cabe.
  - La prueba de presupuesto con 3 `others` se actualiza en S4-T12 (Red/Green).
  - Los secretos nuevos (§5.7) miden ≤ 76 caracteres: no superan el peor caso de 80 del fixture.
- **`build_suspect_context` (S4-BR-10, confirmada por el director el 10/12/2026):**
  - El paradero real se envía solo si el sospechoso no es el culpable **y** el lugar de todos sus
    `whereabouts` coincide con el de su coartada declarada.
  - En Fácil todos los inocentes lo cumplen, así que el contexto es exactamente el de **D-2 de S2**
    (S4-AC-36).
  - El mentiroso de Medio recibe `whereabouts = None`, igual que el culpable: la forma del contexto
    no lo distingue. Recibe su coartada declarada, su secreto y sus hechos autorizados.
- **S2-R-4.** Medio tiene 0 evasivos y el prompt `suspect_reply.v3` no cambia (spec §6, nota de
  Medio).
- **S2-R-8 y S2-AC-6 (consulta del PO; 10/12/2026, Issue #48): no exigen cambio de código.**
  - S-6 (`reply_validator._Checks`) solo lee `declared_alibi`, nunca `whereabouts`:
    `other_places` = todos los lugares del caso salvo el declarado.
  - Para el mentiroso, una respuesta con su lugar y horas declarados se acepta (es la «coartada
    declarada» de S2-AC-6). Una con su lugar real u otro, citando horas de la coartada o con un
    verbo de presencia o movimiento en primera persona, falla por S-6.
  - Lo único que cambia es «en un inocente es verdadera» (S2-R-5), ya cubierto por S4-BR-10.
  - S2-R-8 se mantiene: la coartada declarada es un hecho canónico (`declared_alibi`) y el
    validador es léxico (S2-NFR-7).
  - Sin el cambio de texto de §5.2 (código actual), la primera respuesta del Fake, que repite el
    texto de la coartada, mencionaría el lugar real y S-6 la rechazaría siempre. S4-T12 lo prueba.
- **Validadores con 4 sospechosos.** `SuspectReplyValidator`, `FeedbackValidator` y
  `build_evaluator_input` ya iteran sobre los sospechosos.
  - Se prueban con 4 y el texto por defecto del Fake.
  - S-10 no salta: `FAKE_FOLLOW_UP_REPLY` tiene 6 palabras, menos de 8.
  - Riesgo residual sin medir: el modelo real podría inventar otro lugar «verdadero» y caer en
    S-6 (sin evals, S4-NFR-6).

### 5.5 API e interfaz

B3 solo añade `Level.MEDIUM` a `IMPLEMENTED_LEVELS` (§4.1); el selector con descripciones ya llega
en B1. Descripciones (constante `LEVEL_DESCRIPTIONS` del frontend, §3.5): Fácil «Tres sospechosos cooperativos, evidencias
directas y hasta 3 pistas.»; Medio «Cuatro sospechosos, evidencias distractoras, coartadas falsas y
1 pista.»; Difícil «Cinco sospechosos, evidencias indirectas, testimonios contradictorios,
sospechosos evasivos y sin pistas.».

### 5.6 Ediciones de pruebas existentes que exigiría B3

**Lista corregida (10/12/2026, Issue #48), con líneas de `main` 61adff3.**

- El director autoriza estas ediciones **solo donde cambia el comportamiento esperado**.
- No se elimina cobertura ni se debilita ningún validador: cada caso «falla con N» se sustituye por
  «falla con N + 1» y nunca se borra; cada `medium` retirado de una prueba de «no disponible» se
  cubre con una prueba nueva de Medio disponible (S4-T13).

| Prueba | Edición | Motivo | Tarea |
|---|---|---|---|
| `be/tests/unit/test_models.py:93-96` | Añadir `neutral` a `Stance` y `distractor` a `EvidenceKind`; **se mantiene la igualdad exacta** (detectado en el Red de S4-T9, 10/12/2026) | Valores aprobados en §5.1 | T9 |
| `be/tests/unit/test_suspect_context.py:409-419` | El intercambio sintético del culpable en un caso Fácil convierte al antiguo culpable en un no culpable con coartada falsa: por S4-BR-10 tampoco recibe paradero. La aserción pasa a «no culpable **y** coartada = paradero» y se añade que un caso Fácil real tiene exactamente una coartada falsa (la del culpable). Sin pérdida de cobertura (detectado en el Green de S4-T12, 10/12/2026) | S4-BR-10 | T12 |
| `be/tests/unit/test_gateway_accusation_feedback.py:558` | La mutación inválida de sospechosos pasa de 4 a 5 (detectado en la regresión de S4-T13, 11/12/2026) | S4-D-10 (4) | T12 |
| `test_facts_engine.py:225` | Quitar `"medium"` del parámetro; se mantienen `"hard"`, `""` y `None` | Medio implementado | T11 |
| `be/tests/unit/test_suspect_contract.py:350-356` | 3 `others` válidos; **4** → `ValidationError` (renombrar a `…_at_most_three_…`) | S4-D-10 (3) | T12 |
| `be/tests/unit/test_gateway_suspect_reply.py:770` | Mutación con 4 `others` (base de 2 + 2) → inválida sin HTTP | S4-D-10 | T12 |
| `test_gateway_suspect_reply.py:191`, `:243-249` | Peor caso con `range(3)` `others` (docstring «others 3»); la prueba de presupuesto (`:988`) debe seguir en verde | S4-D-10; §5.4 | T12 |
| `be/tests/unit/test_accusation_contract.py:376-383` | 4 sospechosos válidos; **5** → `ValidationError` (renombrar a `…_four_suspects_…`) | S4-D-10 (4) | T12 |
| `be/tests/unit/test_levels.py:115-118` | `IMPLEMENTED_LEVELS == {EASY, MEDIUM}` (renombrar a `…_in_b3`) | `MEDIUM` implementado | T13 |
| `test_levels.py:121-123` | Parámetro solo `[Level.HARD]` | Ídem | T13 |
| `be/tests/integration/test_api.py:48` | `medium` con `available: True` | Ídem | T13 |
| `test_api.py:231` | Parámetro solo `["hard"]` | Ídem | T13 |
| `be/tests/integration/test_api_levels.py:21`, `:42` | Igual que `test_api.py:48` y `:231` | Ídem | T13 |
| `test_api_levels.py:86` | Bucle `("hard", "x")`: la prueba trata de que no se cree Difícil | Ídem | T13 |
| `be/tests/integration/test_api_no_private_data.py:234` y `test_api_no_private_data_s4.py:67` | `"medium"` → `"hard"` (sigue el escaneo del 422); se **añade** un escaneo de una partida Medio creada (expediente, interrogatorio y acusación sin solución antes del cierre) | Ídem; no se pierde cobertura | T13 |
| `fe/e2e/slice1.spec.ts:158-160` | Medio habilitado; «Próximamente» ×1 (solo Difícil) | S4-AC-15 (con B3) | T13 |
| `fe/e2e/slice4.spec.ts:358-372` | Fácil y Medio disponibles con descripción; Difícil «Próximamente» y deshabilitado | S4-AC-15 (con B3) | T13 |

**No se editan:**

- `test_models.py:571-582` y `test_coherence.py`, gracias al recuento por nivel en el modelo
  (§5.1).
- `test_hint_service.py`.
- Las pruebas de contexto y del MCP de S2: usan casos Fácil.
- Vitest (`fe/tests/LevelSelector.test.tsx`, `App.flow.test.tsx`, `helpers.ts`): trabajan con
  datos simulados de la API. `LevelSelector.test.tsx:87-92` ya cubre «Medio disponible». Se
  confirma en Red (S4-T13).
- **Contradicción con specs aprobadas: ninguna.**
  - El E2E de S1 fijaba el selector de S1. S4-AC-15 (versión B3), aprobada por el director el
    10/12/2026, lo sustituye.
  - S2-R-5 y D-2 cambian solo en Medio, con nota en `slice-2/spec.md` (S4-BR-10).

### 5.7 Textos de catálogo para revisión del director (10/12/2026, Issue #48)

**Aprobados por el director (10/12/2026, Issue #48)**: las 5 distractoras tal como se proponen y
los 4 secretos de la tabla final (sustituyen a la propuesta inicial). Van en
`catalogs/medium_v1.py` (§5.1). `test_facts_engine.py:217` (`facts-engine-2`) **no se edita**.

**Comprobación manual hecha por el architect.** La automática la repite V-dis en S4-T10 sobre los
textos renderizados.

- Sin dígitos: ni `HOUR_RES` ni `INTERNAL_ID_RE`.
- Sin prefijos de ninguna palabra clave de `easy_v1.METHODS` y `MOTIVES`, que se buscan con
  `keywords_re` desde el inicio de palabra. Ninguno contiene cerradur-, ganzú-, llave duplicada,
  copia de llave, alarm-, código de mantenimiento, ventana de servicio, marco desencajado, carrito
  de limpieza, escondido, réplica, sustituy-, deud-, apuest-, herenci-, testament-, despid-,
  indemniz-, chantaj-, amenaz-, revent-, comprador-, venganz-, humillaci-, tratamiento médico ni
  familiar enfermo.
- Sin `AUTHORSHIP_RE` (culpable, ladrón, autor/responsable del robo, confes-, fue quien) ni verbos
  `robar` / `llevarse` / `sustra-`.
- Sin `EVIDENCE_TERMS_RE` ni `INTERNAL_WORD_RE`.
- Sin verbos de presencia (estuvo, llegó, vio, entró, permaneció, pasó por, se encontraba) ni
  términos exculpatorios (durante todo, de forma continua, confirma, intervalo).
- Sin `{role}` ni nombres de lugares del catálogo.

**Distractoras (`DISTRACTOR_TEMPLATES`; marcadores `{place}` = lugar con artículo y `{suspect}`):**

| id | Texto |
|---|---|
| `distractor_notice` | En {place} cuelga un aviso firmado por {suspect} que pide mantener el orden. |
| `distractor_shift_roster` | En {place} hay un cuadrante de turnos de la próxima semana con el nombre de {suspect}. |
| `distractor_birthday_card` | En {place} hay una tarjeta de felicitación para {suspect}, firmada por varios colegas. |
| `distractor_poetry_book` | En {place} hay un libro de poesía con una dedicatoria dirigida a {suspect}. |
| `distractor_plant` | En {place} hay una planta con una etiqueta que indica que la cuida {suspect}. |

**Secretos nuevos (`EXTRA_SECRET_TEMPLATES`).** Mismo estilo que `easy_v1.py:643-660`: tercera
persona, sin género gramatical del sujeto y ≤ 76 caracteres. Pueden justificar mentir sobre el
paradero sin aludir al robo.

| id | Texto |
|---|---|
| `secret_undeclared_absence` | Cobró horas extra que nunca trabajó y teme que lo descubran. |
| `secret_false_reference` | Falsificó una referencia en su currículum para conseguir su puesto. |
| `secret_private_business` | Tiene un negocio particular que no ha declarado a sus superiores. |
| `secret_fake_certificate` | Presentó un certificado de formación falso y teme que se descubra. |

Nota (10/12/2026, Issue #48): la primera propuesta (`secret_left_post`, `secret_smoking_break` y
otras) se descartó porque implicaba moverse de sitio (choque con S-6). El director propuso
`secret_gambling_debt` («deuda de apuestas»), que el orquestador rechazó en la verificación por
coincidir con el motivo del catálogo (palabras clave `deuda`, `apuestas`); el director aprobó
`secret_undeclared_absence` en su lugar. Ningún secreto contiene palabras clave de métodos o
motivos, horas ni verbos de desplazamiento (lo comprueba una prueba en S4-T9).

## 6. Diseño B4 — nivel Difícil (RF12) — **POSPUESTO**

> Fuera de este slice por decisión del director (10/12/2026; spec §12.1). Se conserva como diseño de
> referencia; no se implementa, `HARD` no entra en `IMPLEMENTED_LEVELS` y Difícil se rechaza con
> `LEVEL_NOT_AVAILABLE` (contrato de S1). Los cambios de S-4 y el prompt `suspect_reply.v4` quedan sin hacer.

- `directness: Literal["direct", "indirect"]`: indirecta = identifica a su sujeto solo por el oficio.
  El rastro del método ya lo hace (incriminatoria indirecta) y se añade una exculpatoria por oficio
  (plantillas nuevas) → ≥ 2 indirectas, ≥ 1 incriminatoria. El rol exclusivo (`V-ded`) mantiene la
  deducción única.
- 5 sospechosos; evidencias 2/2/2/1 (7); ≥ 2 evasivos (`cooperative = false`); ≥ 2 inocentes con
  coartada falsa; `EXTRA_SECRET_TEMPLATES` (≥ 1) para el 5.º secreto.
- **Testimonio contradictorio:** modelo `Testimony{witness_key, subject_key, location_key, minute}` en
  `CanonicalCase.testimonies` (por defecto vacío; Fácil no cambia). Se renderiza como hecho autorizado
  del testigo («Vi a {X} en {lugar} hacia las {HH:MM}.»); el sujeto es un inocente con coartada falsa;
  la hora está en su paradero real, no es la del robo y no coincide con las horas de la coartada del
  testigo. Regla `V-t`: el testimonio coincide con el paradero real del sujeto y contradice su
  coartada declarada.
- **S-4 (cambio de una regla de S2; pospuesto con B4):** horas permitidas += horas de **sus**
  hechos autorizados.
- **Prompt `suspect_reply.v4`** (S4-D-11, aprobada y pospuesta): v3 + regla «Si
  `cooperative` es false, responde con evasivas breves, sin inventar hechos ni cambiar tu coartada».
  Mismo prompt para todos los niveles; v3 se conserva por trazabilidad. Riesgo: la conducta de Fácil
  puede variar sin medición (sin evals hasta autorización).
- `V-f`, `V-ind`, `V-ev`, `V-t` por `LEVEL_RULES`; al reanudar B4, `HARD` entra en `IMPLEMENTED_LEVELS`.

## 7. Decisiones

| ID | Decisión | Alternativas | Trade-off | Estado |
|---|---|---|---|---|
| S4-D-1 | **B1+B2 obligatorios** (un solo Issue, rama y PR); **B3 condicionado** al tiempo; **B4 pospuesto** (Q-7) | Todo; solo B1+B2 | Valor de demo con riesgo acotado; RF12 queda incompleto (spec §12.1) | Aprobada (10/12/2026) |
| S4-D-2 | Una migración `schema_v4` con notas y pistas, triggers de cierre como S3 | v4 (notas) + v5 (pistas) | Una sola actualización de `user_version`; B1+B2 van juntos, así que no queda tabla sin uso | Aprobada (10/12/2026) |
| S4-D-3 | Notas con UUID, `PUT`/`DELETE`, límite 50 por trigger | Notas append-only | Cumple R-1; introduce los primeros `PUT`/`DELETE` de la API | Aprobada (10/12/2026) |
| S4-D-4 | `GET /api/games` con lectura pública nueva, sin gate; `level` y `created_at` públicos | Lista en el cliente (localStorage) | Fuente única en la base; reclasifica 2 metadatos | Aprobada (10/12/2026) |
| S4-D-5 | Pistas deterministas (§4.2), lock del servicio + restricciones de la base; `NO_USEFUL_HINT` como 409 | IA (Q-5 B, §2); 200 con `hint: null` | Sin filtración ni latencia; textos repetitivos | Aprobada (10/12/2026) |
| S4-D-6 | `levels.py` como tabla única de parámetros e `IMPLEMENTED_LEVELS`; no implementado → `LEVEL_NOT_AVAILABLE` y no válido → `INVALID_LEVEL` (contrato de S1 sin cambios) | Constantes repartidas | Un cambio de Q-3/Q-4 o de alcance se hace en un archivo; `GET /api/levels` y sus pruebas (`test_api.py:47-49,213,711`) intactos en B1+B2 | Aprobada (10/12/2026) |
| S4-D-7 | Fácil intacto (regresión por semilla); solo tuplas de catálogo nuevas; `facts-engine-3` | Reescribir el motor genérico | Protege S1–S3; algo de duplicación en el motor | Aprobada (10/12/2026); aplica a B3. Precisión (10/12/2026, Issue #48): tuplas nuevas en `catalogs/medium_v1.py` (`"medium-v1"`); `easy_v1.py` y `"easy-v2"` intactos (§5.1). Decisión definitiva: Fácil conserva `facts-engine-2`; solo Medio guarda `facts-engine-3` (§5.2) |
| S4-D-8 | Distractoras `neutral`/`distractor`, sujeto cualquiera, sin horas | Sujeto ficticio (rompe FK y `NOT NULL`) | Sin cambio de esquema | Aprobada (10/12/2026); aplica a B3 |
| S4-D-9 | Inocente mentiroso sin paradero real en su contexto (S4-BR-10) | Enviar paradero real | Menos contexto y menos contradicciones del modelo; cambia D-2 y S2-R-5 de S2 solo en Medio | Aprobada (10/12/2026); aplica a B3; cambios de D-2 y S2-R-5 **confirmados por el director** (10/12/2026, Issue #48; S4-BR-10) |
| S4-D-10 | `MAX_OTHERS = 3`, `MAX_SUSPECTS = 4` (`others` excluye al sospechoso actual) | 4/5 (preparado para Difícil); por nivel | Solo lo que Medio necesita; Difícil pospuesto; request + < 100 caracteres (§5.4) | Aprobada (10/12/2026); aplica a B3. **Corrección aprobada por el director (10/12/2026)**: antes 4/5 |
| S4-D-11 | B4: indirecta = por oficio; testimonio estructurado; S-4 ampliada; prompt v4 | Testimonio como evidencia | Cumple «declaración de un sospechoso»; toca S2 y un prompt | Aprobada (10/12/2026); **POSPUESTA** con B4 |
| S4-D-12 | Interfaz dentro de `HomeView`/`CaseFileView`, sin dependencias | Rutas nuevas | Menos cambios de router | Aprobada (10/12/2026) |

## 8. Estrategia de pruebas (Red → Green; `AI_PROVIDER=fake`; sin evals)

| Nivel | Qué | TDD obligatorio |
|---|---|---|
| Unitarias de dominio | `validate_note` (vacía, espacios, 501, `Cc`, `Cs`, bidi); `select_hint`: prioridad, no repetición, «sin pista útil», mismo progreso con 2 soluciones distintas → mismo tipo y objetivo (AC-25); escaneo de textos fijos y generados con palabras clave del catálogo, `HOUR_RES` y léxico de postura/autoría (AC-26); `LEVEL_RULES` 3/1/0 | Límite y no filtración de pistas |
| Unitarias de niveles (B1) | `IMPLEMENTED_LEVELS` = {Fácil}; `LEVELS` deriva `available`; Medio y Difícil → `LEVEL_NOT_AVAILABLE`, valor desconocido → `INVALID_LEVEL` (AC-21; `test_api.py:47-49,213,711` intactas) | Reglas de cada nivel |
| Unitarias del motor y validador (B3) | Medio, 1.000 semillas: parámetros de §6 y validador aprobado (AC-16); misma semilla y nivel → mismos hechos (AC-18); `V-q8` según §5.3 (AC-35); Fácil idéntico a la línea base de S4-T0′ (hash sin `engine_version`, con `catalog_version = "easy-v2"`); V-fa/V-dis y única solución (AC-38, §5.3); casos negativos por regla (AC-17); `test_coherence.py` sin editar; ediciones de §5.6 con aprobación | Reglas de cada nivel |
| Unitarias de servicios | `NoteService`/`HintService`: orden de errores, 0 escrituras ante error, cerrada → `GameClosed`, sin llamadas al Fake ni gate; `caplog` sin textos; dos solicitudes concurrentes con 1 restante → 1 (AC-30) | Cuaderno con partida cerrada |
| Unitarias de contexto (B3) | `build_suspect_context` con 4 sospechosos: ni solución ni privados de otros; inocente mentiroso sin paradero; Fácil = D-2 de S2 (AC-36) | Aislamiento del contexto |
| Integración del repositorio | Migración v0..v3 → v4 con datos; triggers de cierre (insert/update/delete de notas, insert de pistas), límite 50, inmutabilidad de pistas; SQL sin tablas privadas | Inmutabilidad |
| Integración de API | Rutas y códigos; lista sin resultado de abiertas y sin privados (AC-8); lista con gate tomado (AC-13); base de S3 → lista y apertura (AC-14); escaneo de solución en todas las respuestas nuevas; misma puntuación con y sin pistas (AC-31); AST | — |
| Gateway (B4, **POSPUESTO**) | `suspect_reply.v4`: pin SHA-256, reserva del prompt; v1..v3 intactos | — |
| Vitest y E2E (Playwright, Fake) | `GameList`, `NotesPanel`, `HintPanel` (límite 0), `LevelSelector`; recarga y apertura desde lista; conservación del texto ante error; DOM y red sin solución antes del cierre | — |
| Evals | **No se ejecutan** (S4-NFR-6; AC-34a «no ejecutado» si se entrega B3; AC-34b pospuesto) | — |

## 9. Riesgos y plazo (demo 14/12/2026)

| Bloque | Esfuerzo estimado | Riesgo |
|---|---|---|
| B1+B2 (obligatorios, un PR) | 2–2,5 días | Bajo: patrón de S3 (migración, triggers, DTO) |
| B3 Medio (condicionado) | 1,5–2 días | Alto: modelo, motor, validador, contexto; 1.000 semillas |
| B4 Difícil | — | **POSPUESTO** (estimación previa: 1,5–2 días) |

Punto de corte: si B3 no está en verde el 12/12, se abandona en este slice y Medio sigue
«Próximamente», con `LEVEL_RULES` y pistas ya parametrizadas.

| Riesgo | Mitigación |
|---|---|
| Cambiar Fácil al tocar motor o catálogo | Ruta de Fácil intacta; `easy_v1.py` sin tocar; regresión por semilla (S4-T0′) |
| Falsos positivos de S-n/F-n con 4–5 sospechosos | Pruebas con 1.000 semillas y el texto del Fake |
| Narrativa más larga (5 sospechosos × 300 caracteres) con `num_predict` 1.500 | Sin medir; se registra como pendiente (S4-NFR-4) |
| Latencia y RAM de Medio/Difícil con `qwen2.5:3b` | No se declara viable sin medición |
| Pistas poco útiles o que orienten demasiado | Textos fijos revisados por el director |
| Carrera en el límite de notas o pistas | Trigger, PK/UNIQUE y lock |

## 10. Documentación viva

`architecture.md`, `data-model.md` (v4) y `api.md` se actualizan tras integrar B1+B2 y, si se
entrega, B3 (S4-T19), como S3-T16. Deben declarar que RF12 está incompleto y que el agente Pistas es
determinista (sin IA).

## 11. Discrepancias y ambigüedades (estado al 10/12/2026)

| # | Discrepancia | Estado |
|---|---|---|
| 1 | Supuestos del código no citados en la spec (modelo con 3 sospechosos, `directness` solo `direct`, `Stance` binario, 4 secretos, `MAX_OTHERS = 2`, prompt v3 «cooperativa», S-4 sin horas de testimonios) | **Resuelta** para B3 (§5, S4-D-7..10); **pospuesta** para B4 (secretos, `directness`, prompt, S-4) |
| 2 | Exponer `games.level` y `games.created_at` (api.md §4) | **Resuelta**: aprobado (S4-D-4, S4-AC-37) |
| 3 | AC-15/19/22/24 sin B4 | **Resuelta**: el PO reescribió AC-15 y dividió AC-19, AC-24 y AC-34; AC-19b, AC-22, AC-24c y AC-34b **pospuestos** |
| 4 | Qué sabe un inocente que miente (S4-R-18) | **Resuelta**: S4-BR-10 y S4-AC-36 (B3, condicionado) |
| 5 | Testimonio contradictorio: ampliar S-4 y prompt v4 | **Pospuesta** con B4 (spec §12.1) |
| 6 | «Sospechoso sin interrogar» | **Resuelta** en el plan: 0 turnos guardados (§4.2), aprobado con S4-D-5 |
| 7 | Forma HTTP de «sin pista útil» | **Resuelta**: 409 `NO_USEFUL_HINT` (S4-D-5) |
| 8 | Código de la nota 51.ª | **Resuelta**: 409 `NOTE_LIMIT_REACHED` con mensaje de validación (S4-D-3) |
| 9 | Q-1 antes de B1 | **Resuelta**: Q-1 aprobada con 500 caracteres y 50 notas |
| 10 | S4-R-19 (no implementado → `INVALID_LEVEL`) frente a `LEVEL_NOT_AVAILABLE` de S1 | **Resuelta** (corrección del director): se reutiliza `LEVEL_NOT_AVAILABLE` para niveles válidos no implementados e `INVALID_LEVEL` solo para valores que no son un nivel; contrato de niveles y `test_api.py:47-49,213,711` sin cambios en B1+B2 (§3.4, §4.1); el PO ajusta S4-R-19 |
| 11 | Ediciones de pruebas existentes (revisión del 10/12/2026) | **Resuelta**: B1+B2 editan solo `GAME_KEYS` (`test_api.py:65-75,308`) y `user_version` (§3.4); B3 exige las de §5.6, **pendientes de aprobación antes de B3** |
| 12 | La regla del paradero es D-2 de S2 (no S2-D-1) y Medio altera también S2-R-5 | **Corregida** en §5.4; ambos cambios **a confirmar por el director antes de B3** |
| 13 | Textos fijos de las pistas | **Pendiente** de revisión del director antes de S4-T4; el nº 3 se reformuló (§4.2) |
| 14 | (10/12/2026, Issue #48) `tuple[Suspect, ...]` rompía `test_models.py:571-582` y `MODEL_REJECTED` de `test_coherence.py` | **Resuelta**: recuento por nivel en `_check_integrity` (§5.1); esas pruebas no se editan |
| 15 | (10/12/2026, Issue #48) Texto de la coartada y `authorized_facts[1]` del inocente usan su lugar real | **Resuelta**: `alibi_place` en el draw (§5.2); sin ello S-6 rechazaría siempre la 1.ª respuesta del Fake |
| 16 | (10/12/2026, Issue #48) §5.6 omitía pruebas que fijan Medio no disponible y los contratos | **Resuelta**: lista corregida en §5.6 |
| 17 | (10/12/2026, Issue #48) Textos de distractoras y secretos | **Pendiente** de revisión del director antes de S4-T9 (§5.7) |
