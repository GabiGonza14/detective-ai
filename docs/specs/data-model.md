# Modelo de datos — Detective AI (Slice 1)

- **Estado:** documentación viva (T17, Issue #24). Coincide tabla a tabla y
  columna a columna con `backend/app/infra/schema.sql` (`PRAGMA
  user_version = 1`) a fecha 07/12/2026. No cambia el esquema.
- **Fuentes:** `schema.sql`, `backend/app/infra/sqlite_repository.py`,
  `backend/app/domain/models.py` y plan §4 y §8.

## 1. Visión general

- Motor: SQLite, un archivo local (`DETECTIVE_DB_PATH`; por defecto
  `backend/var/detective.sqlite3`).
- **Migración:** al construir `SqliteCaseRepository`, si `PRAGMA
  user_version` = 0 se ejecuta `schema.sql` completo en una transacción
  (`BEGIN … COMMIT`); el script fija `user_version = 1`. Un fallo no deja nada
  creado.
- **Conexiones:** una conexión corta por operación, `PRAGMA foreign_keys = ON`
  en cada una, espera por bloqueo de 5 s (`busy_timeout_s`).
- **Escritura de un caso:** `save_new_case` inserta todo el caso en una sola
  transacción `BEGIN IMMEDIATE`; ante cualquier error, `ROLLBACK` (sin caso
  parcial, AC-15).
- **Sin `ON DELETE CASCADE`** en ninguna clave foránea.
- **Hechos canónicos de solo escritura:** las tablas de hechos tienen
  triggers que abortan `UPDATE` y `DELETE` (§4). `location_inspections` es
  progreso mutable y no tiene triggers.
- **Lecturas privadas:** el repositorio de S1 **no tiene ningún método** que
  lea `case_solution`, `suspect_private` ni `evidence_private`.

### Clases de dato

| Clase | Significado |
|---|---|
| **Pública** | Se sirve en la API desde el inicio de la partida |
| **Pública condicionada** | Se sirve solo después de inspeccionar su lugar |
| **Interna** | No es secreta pero no se expone en la API (metadatos) |
| **Privada** | Solución o contexto privado; nunca se expone en S1 |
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
suspects_public (game_id, id)`. La semilla narrativa no se persiste.

### 3.7 `suspect_private` — contexto privado de cada sospechoso (**privada**)

| Columna | Tipo y restricciones | Clase | Contenido |
|---|---|---|---|
| `suspect_id` | `TEXT PRIMARY KEY` | Privada | UUID del sospechoso |
| `game_id` | `TEXT NOT NULL` | Privada | Partida |
| `cooperative` | `INTEGER NOT NULL CHECK (cooperative IN (0, 1))` | Privada | Si coopera |
| `declared_alibi_json` | `TEXT NOT NULL` | Privada | `AlibiClaim`: `location_key`, `interval`, `base_text` |
| `whereabouts_json` | `TEXT NOT NULL` | Privada | Paradero real: pares (`location_key`, intervalo) |
| `secret` | `TEXT NOT NULL` | Privada | Secreto |
| `authorized_facts_json` | `TEXT NOT NULL` | Privada | Hechos que el sospechoso puede conocer (base para S2) |

Restricción: `FOREIGN KEY (game_id, suspect_id) REFERENCES suspects_public
(game_id, id)`.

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
REFERENCES suspects_public (game_id, id)`.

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

### Nota sobre los JSON privados

`timeline_json`, `declared_alibi_json`, `whereabouts_json`,
`authorized_facts_json` y `fact_json` son volcados Pydantic de los modelos de
dominio y contienen las **claves canónicas internas** del motor
(`location_key`, `actor_key`, `subject_key`), no los UUID públicos. Solo se
escriben; S1 no los lee.

## 4. Triggers (inmutabilidad, D5)

Todos ejecutan `SELECT RAISE(ABORT, 'canonical facts are immutable')`.

| Trigger | Tabla | Evento |
|---|---|---|
| `games_protect_update` | `games` | `BEFORE UPDATE OF level, origin, created_at, engine_version, catalog_version, model_id, attempts` |
| `case_public_no_update` / `case_public_no_delete` | `case_public` | `BEFORE UPDATE` / `BEFORE DELETE` |
| `locations_no_update` / `locations_no_delete` | `locations` | `BEFORE UPDATE` / `BEFORE DELETE` |
| `suspects_public_no_update` / `suspects_public_no_delete` | `suspects_public` | `BEFORE UPDATE` / `BEFORE DELETE` |
| `evidence_public_no_update` / `evidence_public_no_delete` | `evidence_public` | `BEFORE UPDATE` / `BEFORE DELETE` |
| `case_solution_no_update` / `case_solution_no_delete` | `case_solution` | `BEFORE UPDATE` / `BEFORE DELETE` |
| `suspect_private_no_update` / `suspect_private_no_delete` | `suspect_private` | `BEFORE UPDATE` / `BEFORE DELETE` |
| `evidence_private_no_update` / `evidence_private_no_delete` | `evidence_private` | `BEFORE UPDATE` / `BEFORE DELETE` |

Observaciones:

- `games` solo protege las columnas canónicas actuales con `UPDATE OF`, para
  que futuras columnas de estado (p. ej. de la acusación) sean mutables. No
  tiene trigger de `DELETE`: el borrado de una partida con hechos queda
  bloqueado por las claves foráneas de las tablas hijas (sin cascada), no por
  un trigger.
- `location_inspections` no tiene triggers: es progreso de la partida.

## 5. Relación con el modelo de dominio

| Dominio (`models.py`) | Persistencia |
|---|---|
| `CanonicalCase` (título, hora del hallazgo, víctima, objeto) + `ApprovedCase.origin` | `games`, `case_public` |
| `Location` + texto aprobado `NarrativeTexts.locations` | `locations` |
| `SuspectPublic` + texto aprobado `NarrativeTexts.suspects` | `suspects_public` |
| `SuspectPrivate` | `suspect_private` |
| `EvidenceFact.base_text` (vía `NarrativeTexts.evidence`, D19) | `evidence_public.text` |
| `EvidenceFact` (resto) | `evidence_private` |
| `Solution` + semilla del motor | `case_solution` |

Los modelos de dominio son inmutables en profundidad (`frozen=True`, solo
tuplas). Los textos narrativos y los hechos son tipos separados
(`NarrativeTexts` frente a `CanonicalCase`) y la fusión conserva la identidad
del objeto de hechos (AC-3).
