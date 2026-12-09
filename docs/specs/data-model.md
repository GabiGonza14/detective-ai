# Modelo de datos — Detective AI (Slices 1 y 2)

- **Estado:** documentación viva. S1: T17 (Issue #24), 07/12/2026. S2:
  S2-T16 (Issue #26), 08/12/2026. Coincide tabla a tabla y columna a columna
  con `backend/app/infra/schema.sql` (`PRAGMA user_version = 1`) y
  `backend/app/infra/schema_v2.sql` (`PRAGMA user_version = 2`). No cambia el
  esquema.
- **Fuentes:** `schema.sql`, `schema_v2.sql`, `backend/app/infra/schema_sql.py`,
  `backend/app/infra/sqlite_repository.py`, `backend/app/domain/models.py`,
  `backend/app/domain/interrogation.py`, plan de S1 §4 y §8 y plan de S2 §2.1
  y §5.

## 1. Visión general

- Motor: SQLite, un archivo local (`DETECTIVE_DB_PATH`; por defecto
  `backend/var/detective.sqlite3`).
- **Scripts de migración:** `schema.sql` (v1, S1, sin modificar en S2) y
  `schema_v2.sql` (v2, S2, aditivo). Son la referencia versionada; el código
  ejecuta sus copias exactas `SCHEMA_V1_SQL` y `SCHEMA_V2_SQL` de
  `schema_sql.py` (no lee archivos en tiempo de ejecución), y
  `tests/architecture/test_schema_sql.py` garantiza que son idénticas.
- **Migración** al construir `SqliteCaseRepository` (`_migrate`), según
  `PRAGMA user_version`:

  | Versión encontrada | Acción |
  |---|---|
  | 0 (base nueva) | `schema.sql` y después `schema_v2.sql` |
  | 1 (base de S1) | `schema_v2.sql`; las partidas existentes se conservan y pasan a ser interrogables |
  | 2 | Nada |
  | Mayor que 2 | `UnsupportedSchemaVersion`: el backend no arranca |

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
  clave foránea) se propaga como `sqlite3.IntegrityError`.
- **Sin `ON DELETE CASCADE`** en ninguna clave foránea.
- **Hechos canónicos de solo escritura:** las tablas de hechos tienen
  triggers que abortan `UPDATE` y `DELETE` (§4). `interrogation_turns` es
  append-only con sus propios triggers. `location_inspections` es progreso
  mutable y no tiene triggers.
- **Lecturas privadas:** el repositorio tiene **una sola** lectura privada,
  `load_interrogation_dossier(game_id)` (S2-D-1; §5.1). Ningún otro método
  lee `case_solution`, `suspect_private` ni `evidence_private`.

### Clases de dato

| Clase | Significado |
|---|---|
| **Pública** | Se sirve en la API desde el inicio de la partida |
| **Pública condicionada** | Se sirve solo después de inspeccionar su lugar |
| **Conversación** | Mensajes del jugador y respuestas aprobadas; se sirven en la API solo en la conversación de su sospechoso y su partida |
| **Interna** | No es secreta pero no se expone en la API (metadatos) |
| **Privada** | Solución o contexto privado; nunca se expone en la API |
| **Progreso** | Estado mutable de la partida |

## 2. Diagrama entidad-relación

```mermaid
erDiagram
    games ||--|| case_public : "game_id"
    games ||--o{ locations : "game_id"
    games ||--o{ suspects_public : "game_id"
    games ||--o{ evidence_public : "game_id"
    games ||--|| case_solution : "game_id"
    locations ||--o{ evidence_public : "(game_id, location_id)"
    suspects_public ||--|| case_solution : "(game_id, culprit_suspect_id)"
    suspects_public ||--|| suspect_private : "(game_id, suspect_id)"
    evidence_public ||--|| evidence_private : "(game_id, evidence_id)"
    suspects_public ||--o{ evidence_private : "(game_id, subject_suspect_id)"
    locations ||--o{ location_inspections : "(game_id, location_id)"
    suspects_public ||--o{ interrogation_turns : "(game_id, suspect_id)"
```

## 3. Tablas

### 3.1 `games` — cabecera de la partida

| Columna | Tipo y restricciones | Clase | Contenido |
|---|---|---|---|
| `id` | `TEXT PRIMARY KEY` | Pública | UUID v4 de la partida (`game_id`) |
| `level` | `TEXT NOT NULL` | Interna | Nivel (`easy`) |
| `origin` | `TEXT NOT NULL CHECK (origin IN ('llm', 'template'))` | Pública | Origen de la narrativa (`CaseFileDto.origin`) |
| `created_at` | `TEXT NOT NULL` | Interna | Fecha ISO 8601 en UTC |
| `engine_version` | `TEXT NOT NULL` | Interna | Versión del motor (hoy `facts-engine-2`) |
| `catalog_version` | `TEXT NOT NULL` | Interna | Versión del catálogo (hoy `easy-v2`) |
| `model_id` | `TEXT` (admite `NULL`) | Interna | `fake` con `AI_PROVIDER=fake`; si no, `OLLAMA_MODEL` (también cuando se usó el fallback por plantillas) |
| `attempts` | `INTEGER NOT NULL` | Interna | Número de llamadas al escritor narrativo (LLM) en la generación (AC-36) |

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

### 3.4 `suspects_public` — parte pública de los sospechosos (3 por partida)

| Columna | Tipo y restricciones | Clase | Contenido |
|---|---|---|---|
| `id` | `TEXT PRIMARY KEY` | Pública | UUID v4 del sospechoso |
| `game_id` | `TEXT NOT NULL REFERENCES games (id)` | Pública | Partida |
| `name` | `TEXT NOT NULL` | Pública | Nombre (motor) |
| `role` | `TEXT NOT NULL` | Pública | Papel (motor) |
| `text` | `TEXT NOT NULL` | Pública | Descripción pública aprobada |
| `display_order` | `INTEGER NOT NULL` | Interna | Orden público (0..2; slots `P1`..`P3`) |

Restricción: `UNIQUE (game_id, id)`.

### 3.5 `evidence_public` — texto público de las evidencias (5 por partida, 2/1/1/1)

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
| `culprit_suspect_id` | `TEXT NOT NULL` | Privada | UUID del culpable |
| `method_id` | `TEXT NOT NULL` | Privada | Método (id de catálogo) |
| `method_text` | `TEXT NOT NULL` | Privada | Texto del método |
| `motive_id` | `TEXT NOT NULL` | Privada | Motivo (id de catálogo) |
| `motive_text` | `TEXT NOT NULL` | Privada | Texto del motivo |
| `timeline_json` | `TEXT NOT NULL` | Privada | `Timeline` serializada: eventos `seq`, `minute`, `kind` (`arrive`, `leave`, `stay`, `theft`, `discovery`), `actor_key`, `location_key`. Contiene la **hora real del robo** |

Restricción: `FOREIGN KEY (game_id, culprit_suspect_id) REFERENCES
suspects_public (game_id, id)`. La semilla narrativa no se persiste. El
dossier de S2 lee **solo** `culprit_suspect_id`; ningún método lee `seed`,
`method_*`, `motive_*` ni `timeline_json`.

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

### 3.8 `evidence_private` — datos privados de cada evidencia (**privada**)

| Columna | Tipo y restricciones | Clase | Contenido |
|---|---|---|---|
| `evidence_id` | `TEXT PRIMARY KEY` | Privada | UUID de la evidencia |
| `game_id` | `TEXT NOT NULL` | Privada | Partida |
| `kind` | `TEXT NOT NULL` | Privada | `presence`, `method_trace`, `motive` o `alibi_proof` |
| `stance` | `TEXT NOT NULL` | Privada | `incriminating` o `exculpatory` |
| `subject_suspect_id` | `TEXT NOT NULL` | Privada | UUID del sospechoso al que se refiere |
| `fact_json` | `TEXT NOT NULL` | Privada | `EvidenceFact` completo serializado |

Restricciones: `FOREIGN KEY (game_id, evidence_id) REFERENCES
evidence_public (game_id, id)`; `FOREIGN KEY (game_id, subject_suspect_id)
REFERENCES suspects_public (game_id, id)`. El dossier de S2 extrae **solo**
`json_extract(fact_json, '$.location_key')` para asociar cada lugar público a
su clave canónica.

### 3.9 `location_inspections` — progreso (**mutable**)

| Columna | Tipo y restricciones | Clase | Contenido |
|---|---|---|---|
| `game_id` | `TEXT NOT NULL` | Progreso | Partida |
| `location_id` | `TEXT NOT NULL` | Progreso | Lugar inspeccionado |
| `inspected_at` | `TEXT NOT NULL` | Progreso (interna) | Fecha ISO 8601 en UTC de la primera inspección |

Restricciones: `PRIMARY KEY (game_id, location_id)`; `FOREIGN KEY (game_id,
location_id) REFERENCES locations (game_id, id)`. La inserción es `INSERT OR
IGNORE` (idempotente, AC-27). El orden de las evidencias descubiertas sigue el
`rowid` de esta tabla (orden de inspección).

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

### Nota sobre los JSON privados

`timeline_json`, `declared_alibi_json`, `whereabouts_json`,
`authorized_facts_json` y `fact_json` son volcados Pydantic de los modelos de
dominio y contienen las **claves canónicas internas** del motor
(`location_key`, `actor_key`, `subject_key`), no los UUID públicos.

- S1 solo los escribe.
- S2 lee `declared_alibi_json`, `whereabouts_json` y `authorized_facts_json`
  (dossier) y solo la ruta `$.location_key` de `fact_json`.
- `timeline_json` no lo lee ningún método.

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

Observaciones:

- Los triggers de S1 aplican la inmutabilidad de los hechos (D5); los de S2,
  que los turnos guardados no se editan ni se borran (S2-R-21).
- `games` solo protege las columnas canónicas actuales con `UPDATE OF`, para
  que futuras columnas de estado (p. ej. de la acusación) sean mutables. No
  tiene trigger de `DELETE`: el borrado de una partida con hechos queda
  bloqueado por las claves foráneas de las tablas hijas (sin cascada), no por
  un trigger.
- `location_inspections` no tiene triggers: es progreso de la partida.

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
