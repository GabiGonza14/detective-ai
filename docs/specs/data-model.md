# Modelo de datos — Detective AI (Slices 1, 2, 3 y 4)

> **Estado final (13/12/2026, Issue #71, cierre documental).** Contrastado
> por el `architect` con `backend/app/infra/schema.sql`, `schema_v2.sql`,
> `schema_v3.sql`, `schema_v4.sql`, `backend/app/domain/models.py`,
> `levels.py`, `facts_engine.py` y los catálogos. **Coinciden** tabla a
> tabla, columna a columna, restricción a restricción y trigger a trigger
> (`user_version` 4; sin tablas nuevas desde S4). Se corrigieron solo
> discrepancias de documentación: (1) las versiones del motor, que desde
> el Issue #52 (LOG-028) son `facts-engine-5/6/7` en las partidas nuevas
> (§3.1); (2) las menciones a Difícil como no creable o a 3–4 sospechosos
> (§3.1, §3.4, §3.5, §3.7, §3.8 y §5); (3) una nota que partía la tabla de
> §3.8; (4) la cardinalidad `suspects_public`–`case_solution` del diagrama
> ER (§2). No se verificaron en esta revisión las consultas SQL de
> `sqlite_repository.py` (§5.1 a §5.3 se mantienen como estaban).

- **Estado:** documentación viva. S1: T17 (Issue #24), 07/12/2026. S2:
  S2-T16 (Issue #26), 08/12/2026. S3: S3-T16, 09/12/2026. S4: S4-T19
  (Issue #44, B1+B2), 10/12/2026. Coincide tabla a tabla y columna a
  columna con `backend/app/infra/schema.sql` (`PRAGMA user_version = 1`),
  `schema_v2.sql` (`= 2`), `schema_v3.sql` (`= 3`) y `schema_v4.sql`
  (`= 4`). No cambia el esquema. S4 B3 (Medio): S4-T19 (Issue #48),
  11/12/2026, contrastado con `schema_sql.py` y `models.py` de la rama
  `feat/slice-4-medium-level`: **sin cambio de esquema** (`user_version`
  sigue en 4); solo cambian los valores que se guardan (§3.1, §3.4, §3.5,
  §3.7 y §3.8).
- **S4 B4 (Difícil, 12/12/2026, Issue #50, S4-T19′):** rama
  `feat/slice-4-hard-level`. **Sin cambio de esquema** (`user_version`
  sigue en 4). Prevalece sobre las menciones de «`hard` no es creable» de
  §3.1 y de la tabla modelo → tabla:
  - `games.level` admite `hard` (creable); `engine_version =
    "facts-engine-4"` y `catalog_version = "hard-v1"` en Difícil. Fácil y
    Medio guardan los mismos valores que antes.
  - `EvidenceFact.directness` pasa a `Literal["direct", "indirect"]`
    (S4-D-15). `indirect` solo aparece en Difícil y vive **dentro de**
    `evidence_private.fact_json` (privada); no hay columna nueva ni
    migración. El JSON de Fácil y Medio no cambia (hashes de 1.000 semillas
    intactos).
  - Un caso Difícil persiste 5 filas de sospechoso, 4 lugares y 8
    evidencias en las mismas tablas. El acompañante de cada coartada solo
    está en el texto (S4-D-16): no hay campo ni columna.
- **Fuentes:** `schema.sql`, `schema_v2.sql`, `schema_v3.sql`,
  `schema_v4.sql`, `backend/app/domain/{notes,hints,levels}.py`, plan de S4
  §3.1 y §3.3,
  `backend/app/infra/schema_sql.py`, `backend/app/infra/sqlite_repository.py`,
  `backend/app/domain/models.py`, `backend/app/domain/interrogation.py`,
  `backend/app/domain/accusation.py`, `backend/app/domain/scoring.py`, plan
  de S1 §4 y §8, plan de S2 §2.1 y §5 y plan de S3 §5.

## 1. Visión general

- Motor: SQLite, un archivo local (`DETECTIVE_DB_PATH`; por defecto
  `backend/var/detective.sqlite3`).
- **Scripts de migración:** `schema.sql` (v1, S1, sin modificar desde
  entonces), `schema_v2.sql` (v2, S2, aditivo), `schema_v3.sql` (v3, S3,
  aditivo) y `schema_v4.sql` (v4, S4, aditivo). Son la referencia
  versionada; el código ejecuta sus copias exactas `SCHEMA_V1_SQL` a
  `SCHEMA_V4_SQL` de `schema_sql.py` (no lee archivos en tiempo de
  ejecución), y `tests/architecture/test_schema_sql.py` garantiza que son
  idénticas.
- **Migración** al construir `SqliteCaseRepository` (`_migrate`), según
  `PRAGMA user_version` (versión actual: 4):

  | Versión encontrada | Acción |
  |---|---|
  | 0 (base nueva) | `schema.sql`, `schema_v2.sql`, `schema_v3.sql` y `schema_v4.sql` |
  | 1 (base de S1) | `schema_v2.sql` a `schema_v4.sql`; las partidas existentes se conservan, abiertas |
  | 2 (base de S2) | `schema_v3.sql` y `schema_v4.sql`; las partidas y conversaciones se conservan, abiertas |
  | 3 (base de S3) | `schema_v4.sql`; partidas, conversaciones y acusaciones se conservan; las partidas antiguas tienen `level = 'easy'` y quedan sin notas ni pistas |
  | 4 | Nada |
  | Mayor que 4 | `UnsupportedSchemaVersion`: el backend no arranca |

  Cada script contiene su propio `BEGIN … COMMIT` y fija `user_version`
  dentro de la transacción; si falla a mitad, se hace `ROLLBACK` y no queda
  nada de ese script.
- **Conexiones:** una conexión corta por operación, `PRAGMA foreign_keys = ON`
  en cada una, espera por bloqueo de 5 s (`busy_timeout_s`).
- **Escritura de un caso:** `save_new_case` inserta todo el caso en una sola
  transacción `BEGIN IMMEDIATE`; ante cualquier error, `ROLLBACK` (sin caso
  parcial, AC-15).
- **Escritura de un turno:** `append_turn` inserta **una fila** (mensaje y
  respuesta juntos) en `BEGIN IMMEDIATE`. Si la clave primaria ya existe,
  lanza `TurnConflict` sin sobrescribir; cualquier otra violación (`CHECK`,
  clave foránea) se propaga como `sqlite3.IntegrityError`. Si el trigger
  `turns_closed` aborta la inserción (`game is closed`), lanza `GameClosed`.
- **Escritura de la acusación (S3):** `save_accusation` inserta la fila de
  `accusations` y las de `accusation_evidence` en una sola transacción
  `BEGIN IMMEDIATE`; ante cualquier error, `ROLLBACK` (sin acusación
  parcial, S3-R-5). Una PK de `accusations` ya ocupada lanza
  `AccusationConflict`; cualquier otra violación (`CHECK`, clave foránea,
  evidencia repetida) se propaga como `sqlite3.IntegrityError`. Desde ese
  commit la partida está cerrada.
- **Escritura de la retroalimentación (S3):** `save_feedback` inserta una
  única fila en `accusation_feedback` (una sola sentencia, sin `BEGIN`
  explícito), solo con texto aprobado por el validador.
- **Inspección de una partida cerrada:** si el trigger `inspections_closed`
  aborta el `INSERT OR IGNORE`, `inspect_location` lanza `GameClosed`.
- **Escritura de notas (S4):** `add_note`, `update_note` y `delete_note`
  ejecutan una sentencia en `BEGIN IMMEDIATE`, siempre filtrando por
  `game_id` **y** `id`. El aborto `game is closed` se traduce a
  `GameClosed` y `note limit reached` a `NoteLimitReached`; `update_note`
  devuelve `None` y `delete_note` `False` si la nota no es de esa partida.
- **Escritura de pistas (S4):** `append_hint` inserta una fila en
  `BEGIN IMMEDIATE`. Una PK o `UNIQUE` ocupados lanzan `HintSlotTaken`
  (`ports.py`); `game is closed`, `GameClosed`; cualquier otra violación se
  propaga como `sqlite3.IntegrityError`.
- **Sin `ON DELETE CASCADE`** en ninguna clave foránea.
- **Hechos canónicos de solo escritura:** las tablas de hechos tienen
  triggers que abortan `UPDATE` y `DELETE` (§4). `interrogation_turns` y las
  3 tablas de la acusación son append-only con sus propios triggers.
  `location_inspections` es progreso mutable; desde S3 solo tiene el trigger
  de cierre. En S4, `game_notes` es mutable mientras la partida está
  abierta (identidad inmutable) y `game_hints` es append-only.
- **Cierre de la partida (S3-D-3):** una partida está cerrada si y solo si
  existe su fila en `accusations`. No hay columna de estado en ninguna
  tabla.
- **Lecturas privadas:** el repositorio tiene **dos** lecturas privadas:
  `load_interrogation_dossier(game_id)` (S2-D-1; §5.1) y
  `load_evaluation_basis(game_id)` (S3-D-2; §5.2). Ningún otro método lee
  `case_solution`, `suspect_private` ni `evidence_private`; tampoco las
  lecturas nuevas de S4 (`list_games`, `list_notes`, `list_hints`; §5.3).

### Clases de dato

| Clase | Significado |
|---|---|
| **Pública** | Se sirve en la API desde el inicio de la partida |
| **Pública condicionada** | Se sirve solo después de inspeccionar su lugar |
| **Conversación** | Mensajes del jugador y respuestas aprobadas; se sirven en la API solo en la conversación de su sospechoso y su partida |
| **Interna** | No es secreta pero no se expone en la API (metadatos) |
| **Privada** | Solución o contexto privado; nunca se expone en la API |
| **Revelada al cierre** | Privada mientras la partida está abierta; tras el cierre se sirve solo en forma legible (nombres y textos, nunca identificadores ni claves) en las rutas `…/accusation` |
| **Resultado** | Acusación, evaluación y retroalimentación aprobada; se sirven solo en las rutas `…/accusation` de una partida cerrada |
| **Progreso** | Estado mutable de la partida |
| **Notas del jugador** (S4) | Texto del jugador; se sirve solo en las rutas `…/notes` de su partida; nunca se envía a la IA ni a los logs |
| **Pista** (S4) | Pista entregada; se sirve solo en las rutas `…/hints` de su partida (y su número en la lista) |

## 2. Diagrama entidad-relación

```mermaid
erDiagram
    games ||--|| case_public : "game_id"
    games ||--o{ locations : "game_id"
    games ||--o{ suspects_public : "game_id"
    games ||--o{ evidence_public : "game_id"
    games ||--|| case_solution : "game_id"
    locations ||--o{ evidence_public : "(game_id, location_id)"
    suspects_public ||--o| case_solution : "(game_id, culprit_suspect_id)"
    suspects_public ||--|| suspect_private : "(game_id, suspect_id)"
    evidence_public ||--|| evidence_private : "(game_id, evidence_id)"
    suspects_public ||--o{ evidence_private : "(game_id, subject_suspect_id)"
    locations ||--o{ location_inspections : "(game_id, location_id)"
    suspects_public ||--o{ interrogation_turns : "(game_id, suspect_id)"
    games ||--o| accusations : "game_id"
    suspects_public ||--o{ accusations : "(game_id, accused_suspect_id)"
    accusations ||--|{ accusation_evidence : "game_id"
    evidence_public ||--o{ accusation_evidence : "(game_id, evidence_id)"
    accusations ||--o| accusation_feedback : "game_id"
    games ||--o{ game_notes : "game_id"
    games ||--o{ game_hints : "game_id"
```

## 3. Tablas

### 3.1 `games` — cabecera de la partida

| Columna | Tipo y restricciones | Clase | Contenido |
|---|---|---|---|
| `id` | `TEXT PRIMARY KEY` | Pública | UUID v4 de la partida (`game_id`) |
| `level` | `TEXT NOT NULL` (sin `CHECK`) | Pública (desde S4) | Nivel: `easy`, `medium` (desde B3, 11/12/2026) o `hard` (desde B4, 12/12/2026); los tres son creables (`IMPLEMENTED_LEVELS`). `CaseFileDto.level` y `GameSummaryDto.level` |
| `origin` | `TEXT NOT NULL CHECK (origin IN ('llm', 'template'))` | Pública | Origen de la narrativa (`CaseFileDto.origin`) |
| `created_at` | `TEXT NOT NULL` | Pública (desde S4) | Fecha ISO 8601 en UTC; `GameSummaryDto.created_at` y orden de la lista |
| `engine_version` | `TEXT NOT NULL` | Interna | Versión del motor. Partidas nuevas (desde el Issue #52, 12/12/2026): `facts-engine-5` (Fácil), `facts-engine-6` (Medio) y `facts-engine-7` (Difícil). Las partidas guardadas antes conservan `facts-engine-2/3/4` (el valor es inmutable) |
| `catalog_version` | `TEXT NOT NULL` | Interna | Versión del catálogo: `easy-v2` (Fácil), `medium-v1` (Medio) y `hard-v1` (Difícil) |
| `model_id` | `TEXT` (admite `NULL`) | Interna | `fake` con `AI_PROVIDER=fake`; si no, `OLLAMA_MODEL` (también cuando se usó el fallback por plantillas) |
| `attempts` | `INTEGER NOT NULL` | Interna | Número de llamadas al escritor narrativo (LLM) en la generación (AC-36) |

**Reclasificación (S4-D-4, S4-AC-37):** `level` y `created_at` pasan de
«Interna» a «Pública». No son datos de la solución. El nivel es inmutable
(`games_protect_update`, S4-BR-2).

### 3.2 `case_public` — datos públicos del caso

| Columna | Tipo y restricciones | Clase | Contenido |
|---|---|---|---|
| `game_id` | `TEXT PRIMARY KEY REFERENCES games (id)` | Pública | Partida |
| `title` | `TEXT NOT NULL` | Pública | Título fijado por el motor |
| `discovery_minute` | `INTEGER NOT NULL CHECK (discovery_minute BETWEEN 0 AND 1439)` | Pública | Hora del hallazgo en minutos del día (`discovery_time` `HH:MM` en la API) |
| `victim_name` | `TEXT NOT NULL` | Pública | Nombre de la víctima o propietario (motor) |
| `victim_relation` | `TEXT NOT NULL` | Pública | Relación (motor) |
| `victim_text` | `TEXT NOT NULL` | Pública | Texto narrativo aprobado (LLM o plantilla) |
| `item_name` | `TEXT NOT NULL` | Pública | Nombre del objeto robado (motor) |
| `item_text` | `TEXT NOT NULL` | Pública | Texto narrativo aprobado del objeto |

No existe ninguna columna pública con la hora real del robo (AC-33).

### 3.3 `locations` — lugares (4 por partida, D6)

| Columna | Tipo y restricciones | Clase | Contenido |
|---|---|---|---|
| `id` | `TEXT PRIMARY KEY` | Pública | UUID v4 del lugar |
| `game_id` | `TEXT NOT NULL REFERENCES games (id)` | Pública | Partida |
| `name` | `TEXT NOT NULL` | Pública | Nombre (motor) |
| `text` | `TEXT NOT NULL` | Pública | Descripción pública aprobada; sin evidencias ni su número (AC-34) |
| `display_order` | `INTEGER NOT NULL` | Interna | Orden público (0..3; corresponde a los slots `L1`..`L4`) |

Restricción: `UNIQUE (game_id, id)`. Sin columna de recuento de evidencias.

### 3.4 `suspects_public` — parte pública de los sospechosos (3 por partida en Fácil, 4 en Medio, 5 en Difícil)

Nota (11/12/2026, Issue #48): en Medio, `display_order` va de 0 a 3 (slots
`P1`..`P4`). La columna no tiene `CHECK`, así que no hay cambio de esquema.

| Columna | Tipo y restricciones | Clase | Contenido |
|---|---|---|---|
| `id` | `TEXT PRIMARY KEY` | Pública | UUID v4 del sospechoso |
| `game_id` | `TEXT NOT NULL REFERENCES games (id)` | Pública | Partida |
| `name` | `TEXT NOT NULL` | Pública | Nombre (motor) |
| `role` | `TEXT NOT NULL` | Pública | Papel (motor) |
| `text` | `TEXT NOT NULL` | Pública | Descripción pública aprobada |
| `display_order` | `INTEGER NOT NULL` | Interna | Orden público (0..2 en Fácil, 0..3 en Medio, 0..4 en Difícil; slots `P1`..`P5`) |

Restricción: `UNIQUE (game_id, id)`.

### 3.5 `evidence_public` — texto público de las evidencias (5 por partida, 2/1/1/1, en Fácil; 8, 2/2/2/2, en Medio y en Difícil)

Nota (11/12/2026, Issue #48): en Medio, `display_order` va de 0 a 7, sin
`CHECK`. Las distractoras se guardan como cualquier otra evidencia; su
condición solo consta en `evidence_private` (§3.8).

| Columna | Tipo y restricciones | Clase | Contenido |
|---|---|---|---|
| `id` | `TEXT PRIMARY KEY` | Pública condicionada | UUID v4 de la evidencia |
| `game_id` | `TEXT NOT NULL REFERENCES games (id)` | Pública condicionada | Partida |
| `location_id` | `TEXT NOT NULL` | Pública condicionada | Lugar donde se encuentra |
| `text` | `TEXT NOT NULL` | Pública condicionada | Desde D19, exactamente el `base_text` canónico del motor (nunca texto del LLM) |
| `display_order` | `INTEGER NOT NULL` | Interna | Orden público E1..E5 (0..4) |

Restricciones: `UNIQUE (game_id, id)`; `FOREIGN KEY (game_id, location_id)
REFERENCES locations (game_id, id)`. Se sirve solo si existe la fila
correspondiente en `location_inspections`.

### 3.6 `case_solution` — solución canónica (**privada**)

| Columna | Tipo y restricciones | Clase | Contenido |
|---|---|---|---|
| `game_id` | `TEXT PRIMARY KEY REFERENCES games (id)` | Privada | Partida |
| `seed` | `INTEGER NOT NULL` | Privada | Semilla privada del motor (63 bits); equivale a la solución |
| `culprit_suspect_id` | `TEXT NOT NULL` | Revelada al cierre (como nombre) | UUID del culpable |
| `method_id` | `TEXT NOT NULL` | Privada | Método (id de catálogo) |
| `method_text` | `TEXT NOT NULL` | Revelada al cierre | Texto del método |
| `motive_id` | `TEXT NOT NULL` | Privada | Motivo (id de catálogo); se compara con `accusations.motive_id` |
| `motive_text` | `TEXT NOT NULL` | Revelada al cierre | Texto del motivo |
| `timeline_json` | `TEXT NOT NULL` | Revelada al cierre (como cronología legible) | `Timeline` serializada: eventos `seq`, `minute`, `kind` (`arrive`, `leave`, `stay`, `theft`, `discovery`), `actor_key`, `location_key`. Contiene la **hora real del robo** |

Restricción: `FOREIGN KEY (game_id, culprit_suspect_id) REFERENCES
suspects_public (game_id, id)`. La semilla narrativa no se persiste. El
dossier de S2 lee **solo** `culprit_suspect_id`; `load_evaluation_basis`
(S3) lee `culprit_suspect_id`, `motive_id`, `method_text`, `motive_text` y
`timeline_json`. Ningún método lee `seed` ni `method_id`.

### 3.7 `suspect_private` — contexto privado de cada sospechoso (**privada**)

| Columna | Tipo y restricciones | Clase | Contenido |
|---|---|---|---|
| `suspect_id` | `TEXT PRIMARY KEY` | Privada | UUID del sospechoso |
| `game_id` | `TEXT NOT NULL` | Privada | Partida |
| `cooperative` | `INTEGER NOT NULL CHECK (cooperative IN (0, 1))` | Privada | Si coopera |
| `declared_alibi_json` | `TEXT NOT NULL` | Privada | `AlibiClaim`: `location_key`, `interval` (`start`, `end`), `base_text` |
| `whereabouts_json` | `TEXT NOT NULL` | Privada | Paradero real: pares (`location_key`, intervalo `start`/`end`) |
| `secret` | `TEXT NOT NULL` | Privada | Secreto |
| `authorized_facts_json` | `TEXT NOT NULL` | Privada | Hechos que el sospechoso puede conocer (lista de frases) |

Restricción: `FOREIGN KEY (game_id, suspect_id) REFERENCES suspects_public
(game_id, id)`. El dossier de S2 lee todas sus columnas.

Nota (11/12/2026, Issue #48): en Medio, el inocente con coartada falsa
guarda en `declared_alibi_json` un lugar distinto del de su
`whereabouts_json` (paradero real). Su paradero real se guarda, pero
`build_suspect_context` no lo envía (S4-BR-10). Todos los sospechosos de
Medio tienen `cooperative = 1`. En Difícil (B4, 12/12/2026) hay
exactamente 2 sospechosos con `cooperative = 0` (evasivos) y 2 inocentes
con coartada falsa (`LEVEL_RULES`); el acompañante de una coartada solo
consta en el texto de `declared_alibi_json` (S4-D-16).

### 3.8 `evidence_private` — datos privados de cada evidencia (**privada**)

| Columna | Tipo y restricciones | Clase | Contenido |
|---|---|---|---|
| `evidence_id` | `TEXT PRIMARY KEY` | Privada | UUID de la evidencia |
| `game_id` | `TEXT NOT NULL` | Privada | Partida |
| `kind` | `TEXT NOT NULL` | Privada | `presence`, `method_trace`, `motive` o `alibi_proof`; en Medio y Difícil también `distractor` |
| `stance` | `TEXT NOT NULL` | Privada | `incriminating` o `exculpatory`; en Medio y Difícil también `neutral` (distractoras) |
| `subject_suspect_id` | `TEXT NOT NULL` | Privada | UUID del sospechoso al que se refiere |
| `fact_json` | `TEXT NOT NULL` | Privada | `EvidenceFact` completo serializado (incluye `directness`: `direct` o, solo en Difícil, `indirect`) |

Nota (11/12/2026, Issue #48; ampliada el 13/12/2026): `kind` y `stance`
son `TEXT NOT NULL` **sin `CHECK`** (`schema.sql`), así que `distractor` y
`neutral` no requieren migración. Una distractora no es pertinente: la
pertinencia sigue siendo `stance = 'incriminating'` con sujeto = culpable.

Restricciones: `FOREIGN KEY (game_id, evidence_id) REFERENCES
evidence_public (game_id, id)`; `FOREIGN KEY (game_id, subject_suspect_id)
REFERENCES suspects_public (game_id, id)`. El dossier de S2 extrae **solo**
`json_extract(fact_json, '$.location_key')` para asociar cada lugar público a
su clave canónica. `load_evaluation_basis` (S3) lee `stance` y
`subject_suspect_id` (para calcular la pertinencia: `incriminating` y sujeto
= culpable) y las rutas `$.location_key` y `$.subject_key` (para traducir
las claves de la cronología a nombres). Nadie lee `kind`.

### 3.9 `location_inspections` — progreso (**mutable**)

| Columna | Tipo y restricciones | Clase | Contenido |
|---|---|---|---|
| `game_id` | `TEXT NOT NULL` | Progreso | Partida |
| `location_id` | `TEXT NOT NULL` | Progreso | Lugar inspeccionado |
| `inspected_at` | `TEXT NOT NULL` | Progreso (interna) | Fecha ISO 8601 en UTC de la primera inspección |

Restricciones: `PRIMARY KEY (game_id, location_id)`; `FOREIGN KEY (game_id,
location_id) REFERENCES locations (game_id, id)`. La inserción es `INSERT OR
IGNORE` (idempotente, AC-27). El orden de las evidencias descubiertas sigue el
`rowid` de esta tabla (orden de inspección). Desde S3, el trigger
`inspections_closed` rechaza cualquier inserción en una partida cerrada,
también la reinspección con `INSERT OR IGNORE` (P-3). Una evidencia está
«descubierta» para la acusación si existe la fila de su lugar.

### 3.10 `interrogation_turns` — turnos del interrogatorio (**append-only**, S2)

Creada por `schema_v2.sql`. Un turno = una fila: el mensaje del jugador y la
respuesta aprobada del sospechoso se escriben juntos (S2-D-7).

| Columna | Tipo y restricciones | Clase | Contenido |
|---|---|---|---|
| `game_id` | `TEXT NOT NULL` | Conversación | Partida |
| `suspect_id` | `TEXT NOT NULL` | Conversación | UUID del sospechoso interrogado |
| `turn_index` | `INTEGER NOT NULL CHECK (turn_index BETWEEN 0 AND 19)` | Conversación | Posición del turno en la conversación (`TurnDto.index`); el `CHECK` aplica en la base el límite de 20 turnos |
| `player_message` | `TEXT NOT NULL CHECK (length(player_message) BETWEEN 1 AND 500)` | Conversación | Mensaje del jugador ya validado (NFC y recortado) |
| `suspect_reply` | `TEXT NOT NULL CHECK (length(suspect_reply) BETWEEN 1 AND 800)` | Conversación | Respuesta aprobada por el esquema y por `SuspectReplyValidator` (recortada) |
| `created_at` | `TEXT NOT NULL` | Interna | Fecha ISO 8601 en UTC fijada por `InterrogationService` al guardar |

Restricciones: `PRIMARY KEY (game_id, suspect_id, turn_index)`; `FOREIGN KEY
(game_id, suspect_id) REFERENCES suspects_public (game_id, id)`. La clave
foránea compuesta impide asociar un sospechoso a otra partida, y las
lecturas (`list_turns`) siempre filtran por `game_id` y `suspect_id`, en
orden de `turn_index`.

- Solo existen turnos completos y aprobados: un turno fallido no deja fila.
- Las respuestas rechazadas, los intentos, los códigos S-n y el feedback no
  se persisten.
- El LLM recibe solo los `player_message` de los últimos 6 turnos (S2-D-13);
  la API y `SuspectReplyValidator` (regla S-10) usan los turnos completos.
- Desde S3, el trigger `turns_closed` rechaza nuevos turnos en una partida
  cerrada; los guardados siguen legibles.

### 3.11 `accusations` — acusación final y su evaluación (**inmutable**, S3)

Creada por `schema_v3.sql`. Una fila por partida; su existencia es el
cierre.

| Columna | Tipo y restricciones | Clase | Contenido |
|---|---|---|---|
| `game_id` | `TEXT PRIMARY KEY REFERENCES games (id)` | Resultado | Partida (la PK impide una segunda acusación, S3-BR-1) |
| `accused_suspect_id` | `TEXT NOT NULL` | Resultado | UUID del sospechoso acusado |
| `motive_id` | `TEXT NOT NULL` | Resultado | Id de catálogo del motivo elegido (validado contra `easy_v1.MOTIVES`) |
| `reasoning` | `TEXT NOT NULL CHECK (length(reasoning) BETWEEN 1 AND 1000)` | Resultado | Razonamiento del jugador ya normalizado (NFC y recortado) |
| `culprit_correct` | `INTEGER NOT NULL CHECK (culprit_correct IN (0, 1))` | Resultado | Acierto del culpable; de él se deriva el veredicto (no se guarda) |
| `motive_correct` | `INTEGER NOT NULL CHECK (motive_correct IN (0, 1))` | Resultado | Acierto del motivo |
| `evidence_points` | `INTEGER NOT NULL CHECK (evidence_points IN (0, 10, 20, 30))` | Resultado | Puntos de las evidencias pertinentes citadas |
| `score` | `INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100)` | Resultado | Puntuación total |
| `scoring_version` | `TEXT NOT NULL` | Interna | Versión del algoritmo (hoy `s3-score-1`) |
| `created_at` | `TEXT NOT NULL` | Interna | Fecha ISO 8601 en UTC fijada por `AccusationService` |

Restricciones: `FOREIGN KEY (game_id, accused_suspect_id) REFERENCES
suspects_public (game_id, id)` (el acusado es de la partida) y
`CHECK (score = 40 * culprit_correct + 30 * motive_correct +
evidence_points)`: la base rechaza una puntuación que no sea la suma de sus
componentes.

### 3.12 `accusation_evidence` — evidencias citadas (**inmutable**, S3)

| Columna | Tipo y restricciones | Clase | Contenido |
|---|---|---|---|
| `game_id` | `TEXT NOT NULL REFERENCES accusations (game_id)` | Resultado | Partida (y acusación) |
| `evidence_id` | `TEXT NOT NULL` | Resultado | UUID de la evidencia citada |
| `position` | `INTEGER NOT NULL CHECK (position BETWEEN 0 AND 4)` | Resultado | Orden de cita (máximo 5 evidencias) |
| `pertinent` | `INTEGER NOT NULL CHECK (pertinent IN (0, 1))` | Resultado | Si la evidencia es pertinente según la evaluación |

Restricciones: `PRIMARY KEY (game_id, evidence_id)` (sin duplicados, P-2);
`UNIQUE (game_id, position)`; `FOREIGN KEY (game_id, evidence_id) REFERENCES
evidence_public (game_id, id)` (la evidencia es de la partida). Las
lecturas siguen `position`.

### 3.13 `accusation_feedback` — retroalimentación aprobada (**inmutable**, S3)

| Columna | Tipo y restricciones | Clase | Contenido |
|---|---|---|---|
| `game_id` | `TEXT PRIMARY KEY REFERENCES accusations (game_id)` | Resultado | Partida (como máximo una retroalimentación) |
| `text` | `TEXT NOT NULL CHECK (length(text) BETWEEN 1 AND 1200)` | Resultado | Texto del Evaluador aprobado por el esquema y por F-1..F-7 (recortado) |
| `prompt_version` | `TEXT NOT NULL` | Interna | Versión del prompt (hoy `accusation_feedback.v1`) |
| `created_at` | `TEXT NOT NULL` | Interna | Fecha ISO 8601 en UTC |

- Solo se guarda la retroalimentación aprobada (S3-D-8). Si la IA falla, no
  hay fila y la retroalimentación mínima se calcula en cada lectura; nunca
  se persiste.
- Los intentos, los textos rechazados, los códigos F-n y el feedback de
  reintento no se persisten.

### 3.14 `game_notes` — notas del jugador (**mutable**, S4)

Creada por `schema_v4.sql`.

| Columna | Tipo y restricciones | Clase | Contenido |
|---|---|---|---|
| `id` | `TEXT PRIMARY KEY` | Notas del jugador | UUID v4 de la nota (`NoteDto.id`) |
| `game_id` | `TEXT NOT NULL REFERENCES games (id)` | Notas del jugador | Partida |
| `text` | `TEXT NOT NULL CHECK (length(text) BETWEEN 1 AND 500)` | Notas del jugador | Texto ya validado por `validate_note` (NFC y recortado) |
| `created_at` | `TEXT NOT NULL` | Notas del jugador | Fecha ISO 8601 en UTC de la creación |
| `updated_at` | `TEXT NOT NULL` | Notas del jugador | Fecha de la última edición (igual a `created_at` al crear) |

Restricción: `UNIQUE (game_id, id)`. Orden de lectura: `rowid` (orden de
creación). Como máximo 50 por partida (trigger `notes_limit`).

### 3.15 `game_hints` — pistas usadas (**append-only**, S4)

Creada por `schema_v4.sql`.

| Columna | Tipo y restricciones | Clase | Contenido |
|---|---|---|---|
| `game_id` | `TEXT NOT NULL REFERENCES games (id)` | Pista | Partida |
| `hint_index` | `INTEGER NOT NULL CHECK (hint_index BETWEEN 0 AND 2)` | Pista | Orden de entrega (`HintDto.index`); tope absoluto de 3 por partida |
| `hint_key` | `TEXT NOT NULL` | Interna | Clave de no repetición: `inspect:<location_id>`, `interrogate:<suspect_id>` o `reason:1..3` |
| `text` | `TEXT NOT NULL CHECK (length(text) BETWEEN 1 AND 300)` | Pista | Texto fijo entregado |
| `created_at` | `TEXT NOT NULL` | Interna | Fecha ISO 8601 en UTC |

Restricciones: `PRIMARY KEY (game_id, hint_index)` y `UNIQUE (game_id,
hint_key)`. Orden de lectura: `hint_index`. El límite por nivel (3/1/0) lo
aplica `HintService` con `LEVEL_RULES`; la base solo fija el tope de 3. Las
solicitudes rechazadas (límite, «sin pista útil», partida cerrada) no dejan
fila.

### Nota sobre los JSON privados

`timeline_json`, `declared_alibi_json`, `whereabouts_json`,
`authorized_facts_json` y `fact_json` son volcados Pydantic de los modelos de
dominio y contienen las **claves canónicas internas** del motor
(`location_key`, `actor_key`, `subject_key`), no los UUID públicos.

- S1 solo los escribe.
- S2 lee `declared_alibi_json`, `whereabouts_json` y `authorized_facts_json`
  (dossier) y solo la ruta `$.location_key` de `fact_json`.
- S3 lee `timeline_json` completo y las rutas `$.location_key` y
  `$.subject_key` de `fact_json` (base de evaluación). Las claves canónicas
  se traducen a nombres públicos en el dominio y nunca salen de él.

## 4. Triggers

| Trigger | Tabla | Evento | Mensaje de `RAISE(ABORT, …)` |
|---|---|---|---|
| `games_protect_update` | `games` | `BEFORE UPDATE OF level, origin, created_at, engine_version, catalog_version, model_id, attempts` | `canonical facts are immutable` |
| `case_public_no_update` / `case_public_no_delete` | `case_public` | `BEFORE UPDATE` / `BEFORE DELETE` | `canonical facts are immutable` |
| `locations_no_update` / `locations_no_delete` | `locations` | `BEFORE UPDATE` / `BEFORE DELETE` | `canonical facts are immutable` |
| `suspects_public_no_update` / `suspects_public_no_delete` | `suspects_public` | `BEFORE UPDATE` / `BEFORE DELETE` | `canonical facts are immutable` |
| `evidence_public_no_update` / `evidence_public_no_delete` | `evidence_public` | `BEFORE UPDATE` / `BEFORE DELETE` | `canonical facts are immutable` |
| `case_solution_no_update` / `case_solution_no_delete` | `case_solution` | `BEFORE UPDATE` / `BEFORE DELETE` | `canonical facts are immutable` |
| `suspect_private_no_update` / `suspect_private_no_delete` | `suspect_private` | `BEFORE UPDATE` / `BEFORE DELETE` | `canonical facts are immutable` |
| `evidence_private_no_update` / `evidence_private_no_delete` | `evidence_private` | `BEFORE UPDATE` / `BEFORE DELETE` | `canonical facts are immutable` |
| `turns_no_update` / `turns_no_delete` (S2, `schema_v2.sql`) | `interrogation_turns` | `BEFORE UPDATE` / `BEFORE DELETE` | `interrogation turns are immutable` |
| `accusations_no_update` / `accusations_no_delete` (S3, `schema_v3.sql`) | `accusations` | `BEFORE UPDATE` / `BEFORE DELETE` | `accusation is immutable` |
| `accusation_evidence_no_update` / `accusation_evidence_no_delete` (S3) | `accusation_evidence` | `BEFORE UPDATE` / `BEFORE DELETE` | `accusation is immutable` |
| `accusation_feedback_no_update` / `accusation_feedback_no_delete` (S3) | `accusation_feedback` | `BEFORE UPDATE` / `BEFORE DELETE` | `accusation is immutable` |
| `inspections_closed` (S3) | `location_inspections` | `BEFORE INSERT … WHEN EXISTS (SELECT 1 FROM accusations WHERE game_id = NEW.game_id)` | `game is closed` |
| `turns_closed` (S3) | `interrogation_turns` | `BEFORE INSERT … WHEN EXISTS (SELECT 1 FROM accusations WHERE game_id = NEW.game_id)` | `game is closed` |
| `notes_limit` (S4, `schema_v4.sql`) | `game_notes` | `BEFORE INSERT … WHEN (SELECT COUNT(*) FROM game_notes WHERE game_id = NEW.game_id) >= 50 AND NOT EXISTS (… accusations …)` | `note limit reached` |
| `notes_protect` (S4) | `game_notes` | `BEFORE UPDATE OF id, game_id, created_at` | `note identity is immutable` |
| `notes_closed_insert` / `notes_closed_update` / `notes_closed_delete` (S4) | `game_notes` | `BEFORE INSERT` / `UPDATE` / `DELETE … WHEN EXISTS (SELECT 1 FROM accusations WHERE game_id = NEW.game_id` u `OLD.game_id)` | `game is closed` |
| `hints_no_update` / `hints_no_delete` (S4) | `game_hints` | `BEFORE UPDATE` / `BEFORE DELETE` | `hint is immutable` |
| `hints_closed` (S4) | `game_hints` | `BEFORE INSERT … WHEN EXISTS (SELECT 1 FROM accusations WHERE game_id = NEW.game_id)` | `game is closed` |

Observaciones:

- Los triggers de S1 aplican la inmutabilidad de los hechos (D5); los de S2,
  que los turnos guardados no se editan ni se borran (S2-R-21); los de S3,
  que la acusación, su evaluación y su retroalimentación no se editan, no se
  borran ni se rehacen (S3-R-6, S3-R-16).
- Los triggers de cierre de S3 hacen que la base rechace nuevas
  inspecciones (también la reinspección con `INSERT OR IGNORE`, que el
  trigger aborta igualmente; lo cubren las pruebas de S3-AC-19) y nuevos turnos de una
  partida cerrada (Q-6, P-3), aunque una petición se cuele entre la
  comprobación del servicio y la escritura. El repositorio traduce el
  mensaje `game is closed` a `GameClosed` (409 `GAME_CLOSED`).
- `games` solo protege las columnas canónicas con `UPDATE OF`. S3 no añadió
  columnas de estado (S3-D-3): el cierre es la existencia de la acusación.
  No tiene trigger de `DELETE`: el borrado de una partida con hechos queda
  bloqueado por las claves foráneas de las tablas hijas (sin cascada), no por
  un trigger.
- `location_inspections` solo tiene el trigger de cierre: mientras la
  partida está abierta, es progreso.
- **S4:** una partida cerrada conserva sus notas y pistas tal como
  estaban (S4-BR-9). `notes_limit` excluye las partidas cerradas para que
  gane `notes_closed_insert`, porque SQLite no garantiza el orden de los
  triggers: una alta en una partida cerrada con 50 notas da siempre
  `GameClosed`. `notes_protect` permite editar solo `text` y `updated_at`.

## 5. Relación con el modelo de dominio

| Dominio | Persistencia |
|---|---|
| `CanonicalCase` (título, hora del hallazgo, víctima, objeto) + `ApprovedCase.origin` (`models.py`) | `games`, `case_public` |
| `Location` + texto aprobado `NarrativeTexts.locations` | `locations` |
| `SuspectPublic` + texto aprobado `NarrativeTexts.suspects` | `suspects_public` |
| `SuspectPrivate` | `suspect_private` |
| `EvidenceFact.base_text` (vía `NarrativeTexts.evidence`, D19) | `evidence_public.text` |
| `EvidenceFact` (resto) | `evidence_private` |
| `Solution` + semilla del motor | `case_solution` |
| `Turn` (`index`, `player_message`, `suspect_reply`; `interrogation.py`) | `interrogation_turns` (`turn_index`, `player_message`, `suspect_reply`); `created_at` no forma parte de `Turn` |
| `InterrogationDossier` (`interrogation.py`) | Lectura privada de §5.1; nunca se persiste ni se serializa hacia la interfaz |
| `AccusationInput` (`accusation.py`: `suspect_id`, `motive_id`, `evidence_ids`, `reasoning`) + `Evaluation` (`scoring.py`) | `accusations` (`accused_suspect_id`, `motive_id`, `reasoning`, `culprit_correct`, `motive_correct`, `evidence_points`, `score`, `scoring_version`) y `accusation_evidence` (`evidence_ids` por `position`; `pertinent` desde `Evaluation.pertinent_ids`) |
| `SavedAccusation` (`scoring.py`) | Lectura de `get_accusation`: reconstruye `culprit_points` (40 o 0), `motive_points` (30 o 0) y el veredicto desde `culprit_correct`, y `pertinent_ids` / `not_pertinent_ids` desde `accusation_evidence.pertinent` |
| Texto de la retroalimentación aprobada | `accusation_feedback.text` (con `FEEDBACK_PROMPT_VERSION`) |
| `EvaluationBasis` (`accusation.py`) | Lectura privada de §5.2; nunca se persiste ni se serializa hacia la interfaz |
| `Level` (`models.py`: `easy`, `medium`, `hard`) | `games.level` (`easy`, `medium` o `hard`; los tres en `IMPLEMENTED_LEVELS` de `levels.py` desde el 12/12/2026) |
| `Stance.NEUTRAL`, `EvidenceKind.DISTRACTOR` (B3, 11/12/2026; también en Difícil) | `evidence_private.stance = 'neutral'` y `kind = 'distractor'` (sin `CHECK`, sin migración) |
| Nota (`dict` `id`, `text`, `created_at`, `updated_at`; texto de `validate_note`) | `game_notes` |
| `Hint` (`hints.py`: `key`, `kind`, `target_id`, `text`) | `game_hints` (`hint_key`, `text`; `hint_index` = pistas ya usadas). `kind` y `target_id` no se persisten |
| `LevelRules` / `LEVEL_RULES` (`levels.py`) | No se persiste: constantes de código |

Los modelos de dominio son inmutables en profundidad (`frozen=True`, solo
tuplas). Los textos narrativos y los hechos son tipos separados
(`NarrativeTexts` frente a `CanonicalCase`) y la fusión conserva la identidad
del objeto de hechos (AC-3).

### 5.1 Lectura del dossier (`load_interrogation_dossier`, S2-D-1)

Devuelve `None` si la partida no existe (sin fila en `case_public`).

| Campo de `InterrogationDossier` | Origen |
|---|---|
| `title`, `discovery_minute`, `victim_name`, `victim_relation`, `item_name` | `case_public` (no lee `victim_text` ni `item_text`) |
| `locations[]` (`DossierLocation`: `key`, `name`, `description`) | `locations` (`id`, `name`, `text`) por `display_order`; `key` = `json_extract(evidence_private.fact_json, '$.location_key')` de una evidencia de ese lugar (unión con `evidence_public`) |
| `suspects[]` (`DossierSuspect`) | `suspects_public` (`id`, `name`, `role`, `text`) unida a `suspect_private` (`cooperative`, `declared_alibi_json`, `whereabouts_json`, `secret`, `authorized_facts_json`), por `display_order` |
| `culprit_id` | `case_solution.culprit_suspect_id` (única columna leída de la solución) |

Si falta el culpable, un lugar no tiene clave resoluble o un sospechoso
refiere a una clave de lugar no resuelta, lanza `InconsistentCaseData`
(500 `INTERNAL_ERROR` en la API). El dossier solo se usa en el dominio para
construir el contexto autorizado de cada sospechoso y para el validador.

### 5.2 Lectura de la base de evaluación (`load_evaluation_basis`, S3-D-2)

Segunda lectura privada, separada del dossier. Devuelve `None` si la partida
no existe (sin fila en `case_public`).

| Campo de `EvaluationBasis` | Origen |
|---|---|
| `title`, `discovery_minute`, `victim_name`, `item_name` | `case_public` (no lee `victim_relation`, `victim_text` ni `item_text`) |
| `suspects[]` (`BasisSuspect`: `id`, `key`, `name`) | `suspects_public` (`id`, `name`) por `display_order`; `key` = `$.subject_key` de una evidencia cuyo `subject_suspect_id` es ese sospechoso |
| `locations[]` (`BasisLocation`: `id`, `key`, `name`) | `locations` (`id`, `name`) por `display_order`; `key` = `$.location_key` de una evidencia de ese lugar |
| `evidence[]` (`BasisEvidence`: `id`, `location_id`, `text`, `pertinent`, `discovered`) | `evidence_public` (`id`, `location_id`, `text`) unida a `evidence_private`, por `display_order`; `pertinent` = `stance = 'incriminating'` y `subject_suspect_id` = culpable; `discovered` = existe la fila de su lugar en `location_inspections` |
| `culprit_id`, `motive_id`, `method_text`, `motive_text` | `case_solution` (`culprit_suspect_id`, `motive_id`, `method_text`, `motive_text`) |
| `timeline[]` (`BasisEvent`: `minute`, `kind`, `actor_key`, `location_key`) | `case_solution.timeline_json` (`events`) |

No lee `seed`, `method_id`, `suspect_private`, `evidence_private.kind` ni el
resto de `fact_json`. Si falta la solución, o un sospechoso o un lugar no
tiene clave resoluble, lanza `InconsistentCaseData` (500).

**Cuándo se lee la solución.** Solo la llama `AccusationService` (prueba
AST):

- en `submit`, con el gate tomado y **después** de comprobar que no existe
  la acusación: el dominio valida y evalúa con ella, pero nada derivado de
  la solución sale hacia la API ni hacia el Evaluador hasta que
  `save_accusation` ha cerrado la partida;
- en `get_result`, **solo** si `get_accusation` encontró la acusación; una
  partida abierta responde 409 `GAME_NOT_CLOSED` sin leer la solución.

Con la partida abierta, ninguna lectura pública ni el dossier contienen
método, motivo ni cronología.

### 5.3 Lecturas públicas de S4

| Lectura | Tablas y columnas | Resultado |
|---|---|---|
| `get_public_case` (ampliada) | Añade `games.level` | Campo `level` del expediente |
| `list_games()` | `games` (`id`, `level`, `created_at`) + `case_public.title` + `LEFT JOIN accusations` (`culprit_correct`, `score`) + `COUNT(*)` de `game_hints` | Una fila por partida, orden `created_at DESC, rowid DESC`; `closed` = existe la acusación; `verdict` («Caso resuelto» o «Caso no resuelto») y `score` solo si está cerrada, `null` si no; `hints_used` |
| `list_notes(game_id)` | `game_notes` (`id`, `text`, `created_at`, `updated_at`) por `rowid` | Lista vacía si la partida no existe (el servicio comprueba antes la partida) |
| `list_hints(game_id)` | `game_hints` (`hint_index`, `hint_key`, `text`, `created_at`) por `hint_index` | `hint_key` y `created_at` solo los usa el dominio; la API expone `index` y `text` |

Ninguna lee `case_solution`, `suspect_private` ni `evidence_private`
(pruebas de integración de `test_notes_repository.py` y
`test_hints_repository.py`). `HintService` calcula el progreso con
`get_public_case` y `list_turns` (solo el número de turnos).
