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

## 0. Verificación contra el código (`main` tras el PR #41)

| Supuesto de la spec | Código real | Consecuencia |
|---|---|---|
| Persistencia inmediata y reapertura por URL (R-14 de S1) | Sí: `save_new_case`, `inspect_location`, `append_turn`, `save_accusation`; `App.tsx` recarga por `/games/{id}` | RF10 = lista + notas + pistas restaurables; sin almacenamiento nuevo |
| Partidas antiguas = fácil | `games.level` = `'easy'` en todas; sin `CHECK` sobre `level` ni sobre `evidence_private.stance` | S4-R-12 sin migración de datos |
| `V-f` = 3 sospechosos | `coherence.py`: `EXPECTED_SUSPECTS = 3`, `level == EASY`, todos cooperativos, todas `direct` | Generalizar por nivel |
| `V-h` = 5 evidencias | `EXPECTED_EVIDENCE = 5`; 3 incriminatorias (presence, method_trace, motive) del culpable; 1 exculpatoria por inocente | Generalizar; añadir distractoras |
| `V-i` = 2/1/1/1 | `_is_location_distribution_ok`: escena 2, lugar del motivo solo `motive`, resto 1 exculpatoria | Reescribir por nivel (1–2 por lugar) |
| `suspects ≤ 3` | `contracts/accusation.MAX_SUSPECTS = 3`, `contracts/suspect.MAX_OTHERS = 2` | Subir a 5 y 4 |
| — (no citado en la spec) | `models.py`: `Level` solo `EASY`; `CanonicalCase.suspects: tuple[Suspect, Suspect, Suspect]`; `EvidenceFact.directness: Literal["direct"]`; `Stance` binario | Cambios de modelo (B3/B4) |
| — | `facts_engine.py`: `range(3)`, `rng.sample(..., 3)`, `generate` rechaza todo lo que no es `EASY` | Rama nueva para Medio/Difícil |
| — | `easy_v1.SECRET_TEMPLATES` tiene 4 (Difícil necesita 5) | Tupla nueva solo para Difícil |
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
| Dominio | `models.py`, `facts_engine.py`, `catalogs/easy_v1.py`, `coherence.py` | B3, B4 | Niveles Medio y Difícil (§4) | Cambiar la salida de Fácil |
| Dominio | `interrogation.py`, `reply_validator.py` | B3; B4 pospuesto | Regla del paradero (S4-D-9); S-4 con horas de sus hechos autorizados (B4, pospuesto) | Ampliar el contexto autorizado |
| Compartido | `contracts/suspect.py`, `contracts/accusation.py` | B3 | `MAX_OTHERS = 4`, `MAX_SUSPECTS = 5` | — |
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

### 5.1 Modelo y catálogo (S4-D-7, S4-D-8)

- `CanonicalCase.suspects: tuple[Suspect, ...]` (el número lo valida `V-f` por nivel).
- `Stance.NEUTRAL`, `EvidenceKind.DISTRACTOR`. Sin cambio de esquema (columnas `TEXT` sin `CHECK`).
- Catálogo: **solo tuplas nuevas** (`DISTRACTOR_TEMPLATES`, ≥ 4 plantillas sin horas, sin palabras
  clave de métodos o motivos, sin términos de autoría). Las tuplas existentes no cambian: Fácil sigue
  produciendo los mismos hechos por semilla.

### 5.2 Motor (`facts_engine.py`)

- `generate(level, seed)`: Fácil → código actual **sin cambios**. Medio/Difícil → `_generate_level(rules, rng)`
  que reutiliza los helpers con `n = rules.suspects`. `ENGINE_VERSION = "facts-engine-3"` (la salida de
  Fácil es idéntica; lo fija una prueba de regresión sobre las semillas de S1).
- Medio: 4 sospechosos; lugares escena / motivo / A / B; los 3 inocentes reparten su paradero real
  entre motivo, A y B. Evidencias 2/2/2/2: escena = presencia + rastro; motivo = móvil + exculpatoria;
  A y B = exculpatoria + distractora. 2 distractoras con sujeto cualquiera de los sospechosos.
- **Coartada falsa de inocente (≥ 1, S4-D-9):** declara un lugar distinto de su paradero real en un
  intervalo que solapa la ventana del robo; su exculpatoria (en el lugar real, cubre la ventana) la
  contradice y a la vez lo descarta.
- **Q-8 / S4-R-32:** coartada del culpable `[theft − a, theft + b]` con `a ∈ [20, 60]` y `b ∈ [10, 60]`
  (cubre la presencia en `[arrive, leave]`, necesaria para `V-k`) y `|a − b| ≥ 30`, con el signo de
  `b − a` sorteado: el punto medio queda a ≥ 15 min de la hora del robo (un paso de la rejilla de
  15 min, de modo que redondear no la recupera), por delante o por detrás.

### 5.3 Validador de coherencia (`coherence.py`)

`V-f`, `V-h` y `V-i` leen `LEVEL_RULES[case.level]`; para Fácil, mismos códigos y mensajes (las
pruebas de `test_coherence.py` no se editan). Reglas nuevas, solo fuera de Fácil:

| Regla | Comprueba |
|---|---|
| V-i′ | 1–2 evidencias por lugar; escena = presencia + rastro; total por nivel |
| V-dis | Nº de distractoras; `stance = neutral`; sin horas, palabras clave de métodos o motivos, ni autoría |
| V-fa | Nº de inocentes con coartada falsa; cada una contradicha por una evidencia de su sujeto en otro lugar dentro del intervalo declarado |
| V-q8 | S4-R-32: `|punto medio − hora del robo| ≥ 15` min y ni el inicio ni el fin de la coartada del culpable coinciden con la hora del robo |

`V-ded` ya es genérica (cada inocente descartado; incriminatorias solo del culpable; rol exclusivo).

**Verificación de S4-R-32 (S4-AC-35), en S4-T10 y S4-T11:**

1. Unitarias de `V-q8` con casos construidos: coartada centrada → rechazo con `V-q8`; desplazada
   7 min → rechazo; inicio o fin igual a la hora del robo → rechazo; desplazada 15 min → aceptada.
2. Un caso Medio con coartada centrada no se persiste (falla como R-21, sin llamar a la IA).
3. 1.000 semillas de Medio: `V-q8` aprobada en todas, desplazamiento ≥ 15 min, y el desplazamiento
   toma ambos signos y al menos 3 valores distintos (no se deduce la hora restando una constante).
4. Fácil: `V-q8` no se aplica y el hash de hechos de S4-T0 no cambia (S2-DEF-1 sigue documentado).

### 5.4 Interrogatorio y evaluación

- Contratos: `MAX_OTHERS = 4`, `MAX_SUSPECTS = 5` (de una vez; sirven a B3 y B4).
- `build_suspect_context` (S4-BR-10): el paradero real se envía solo si no es el culpable **y**
  coincide con su coartada declarada. En Fácil todos los inocentes cumplen la condición, así que el
  contexto es exactamente el de **D-2 de S2** (`slice-2/spec.md:341`; S4-AC-36 lo comprueba); un
  inocente mentiroso de Medio recibe solo su coartada declarada y su secreto (el contexto se reduce,
  nunca se amplía; S4-R-18). **A confirmar por el director antes de B3:** (a) el cambio de D-2 de S2
  en Medio; (b) el cambio de **S2-R-5** en Medio («en un inocente es verdadera»): un inocente con
  coartada falsa responde con una coartada declarada que no es verdadera.
- `SuspectReplyValidator`, `FeedbackValidator` y `build_evaluator_input` ya iteran sobre los
  sospechosos; se prueban con 4 (falsos positivos con el texto por defecto del Fake).

### 5.5 API e interfaz

B3 solo añade `Level.MEDIUM` a `IMPLEMENTED_LEVELS` (§4.1); el selector con descripciones ya llega
en B1. Descripciones (constante `LEVEL_DESCRIPTIONS` del frontend, §3.5): Fácil «Tres sospechosos cooperativos, evidencias
directas y hasta 3 pistas.»; Medio «Cuatro sospechosos, evidencias distractoras, coartadas falsas y
1 pista.»; Difícil «Cinco sospechosos, evidencias indirectas, testimonios contradictorios,
sospechosos evasivos y sin pistas.».

### 5.6 Ediciones de pruebas existentes que exigiría B3

**Requieren aprobación del director antes de iniciar B3** (además de las confirmaciones de §5.4):

| Prueba | Edición | Motivo |
|---|---|---|
| `test_facts_engine.py:217` | `ENGINE_VERSION` esperado → `facts-engine-3` | S4-D-7 (la salida de Fácil no cambia) |
| `test_facts_engine.py:225-228` | Medio deja de lanzar `ValueError`; se mantiene el caso de Difícil | Medio implementado |
| Pruebas que fijan `MAX_OTHERS = 2` o `MAX_SUSPECTS = 3` (contratos de S2 y S3; lista exacta en S4-T0) | Nuevos valores 4 y 5 | S4-D-10 |
| `test_api.py:47-49,213,711` (las que fijan `medium` como no disponible) | `medium` disponible; `hard` sigue como no disponible y con `LEVEL_NOT_AVAILABLE` | `MEDIUM` en `IMPLEMENTED_LEVELS` |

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
| S4-D-7 | Fácil intacto (regresión por semilla); solo tuplas de catálogo nuevas; `facts-engine-3` | Reescribir el motor genérico | Protege S1–S3; algo de duplicación en el motor | Aprobada (10/12/2026); aplica a B3 |
| S4-D-8 | Distractoras `neutral`/`distractor`, sujeto cualquiera, sin horas | Sujeto ficticio (rompe FK y `NOT NULL`) | Sin cambio de esquema | Aprobada (10/12/2026); aplica a B3 |
| S4-D-9 | Inocente mentiroso sin paradero real en su contexto (S4-BR-10) | Enviar paradero real | Menos contexto y menos contradicciones del modelo; cambia D-2 y S2-R-5 de S2 solo en Medio | Aprobada (10/12/2026); aplica a B3; cambios de D-2 y S2-R-5 **a confirmar antes de B3** (§5.4) |
| S4-D-10 | `MAX_OTHERS = 4`, `MAX_SUSPECTS = 5` | Por nivel | Simple; requests algo mayores (< 16 KB) | Aprobada (10/12/2026); aplica a B3 |
| S4-D-11 | B4: indirecta = por oficio; testimonio estructurado; S-4 ampliada; prompt v4 | Testimonio como evidencia | Cumple «declaración de un sospechoso»; toca S2 y un prompt | Aprobada (10/12/2026); **POSPUESTA** con B4 |
| S4-D-12 | Interfaz dentro de `HomeView`/`CaseFileView`, sin dependencias | Rutas nuevas | Menos cambios de router | Aprobada (10/12/2026) |

## 8. Estrategia de pruebas (Red → Green; `AI_PROVIDER=fake`; sin evals)

| Nivel | Qué | TDD obligatorio |
|---|---|---|
| Unitarias de dominio | `validate_note` (vacía, espacios, 501, `Cc`, `Cs`, bidi); `select_hint`: prioridad, no repetición, «sin pista útil», mismo progreso con 2 soluciones distintas → mismo tipo y objetivo (AC-25); escaneo de textos fijos y generados con palabras clave del catálogo, `HOUR_RES` y léxico de postura/autoría (AC-26); `LEVEL_RULES` 3/1/0 | Límite y no filtración de pistas |
| Unitarias de niveles (B1) | `IMPLEMENTED_LEVELS` = {Fácil}; `LEVELS` deriva `available`; Medio y Difícil → `LEVEL_NOT_AVAILABLE`, valor desconocido → `INVALID_LEVEL` (AC-21; `test_api.py:47-49,213,711` intactas) | Reglas de cada nivel |
| Unitarias del motor y validador (B3) | Medio, 1.000 semillas: parámetros de §6 y validador aprobado (AC-16); misma semilla y nivel → mismos hechos (AC-18); `V-q8` según §5.3 (AC-35); Fácil idéntico a la línea base de S4-T0; casos negativos por regla (AC-17); `test_coherence.py` sin editar; ediciones de §5.6 con aprobación | Reglas de cada nivel |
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
| Cambiar Fácil al tocar motor o catálogo | Ruta de Fácil intacta; regresión por semilla (S4-T0) |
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
