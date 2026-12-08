"""SQLite migration scripts as constants (no file is read at run time).

`schema.sql` and `schema_v2.sql` are the versioned reference of the data model. These constants
are their exact content; `tests/architecture/test_schema_sql.py` guarantees they stay identical.
"""

SCHEMA_V1_SQL = """\
-- Detective AI: SQLite schema, slice 1 (plan section 8). Applied when user_version = 0.
-- Atomic: one transaction (user_version is transactional); a failure leaves nothing behind.
BEGIN;

-- Canonical fact tables are write-once (triggers). location_inspections is mutable progress.
-- No ON DELETE CASCADE anywhere. Foreign keys require PRAGMA foreign_keys = ON per connection.

CREATE TABLE games (
    id TEXT PRIMARY KEY,
    level TEXT NOT NULL,
    origin TEXT NOT NULL CHECK (origin IN ('llm', 'template')),
    created_at TEXT NOT NULL,
    engine_version TEXT NOT NULL,
    catalog_version TEXT NOT NULL,
    model_id TEXT,
    attempts INTEGER NOT NULL
);

CREATE TABLE case_public (
    game_id TEXT PRIMARY KEY REFERENCES games (id),
    title TEXT NOT NULL,
    discovery_minute INTEGER NOT NULL CHECK (discovery_minute BETWEEN 0 AND 1439),
    victim_name TEXT NOT NULL,
    victim_relation TEXT NOT NULL,
    victim_text TEXT NOT NULL,
    item_name TEXT NOT NULL,
    item_text TEXT NOT NULL
);

CREATE TABLE locations (
    id TEXT PRIMARY KEY,
    game_id TEXT NOT NULL REFERENCES games (id),
    name TEXT NOT NULL,
    text TEXT NOT NULL,
    display_order INTEGER NOT NULL,
    UNIQUE (game_id, id)
);

CREATE TABLE suspects_public (
    id TEXT PRIMARY KEY,
    game_id TEXT NOT NULL REFERENCES games (id),
    name TEXT NOT NULL,
    role TEXT NOT NULL,
    text TEXT NOT NULL,
    display_order INTEGER NOT NULL,
    UNIQUE (game_id, id)
);

CREATE TABLE evidence_public (
    id TEXT PRIMARY KEY,
    game_id TEXT NOT NULL REFERENCES games (id),
    location_id TEXT NOT NULL,
    text TEXT NOT NULL,
    display_order INTEGER NOT NULL,
    UNIQUE (game_id, id),
    FOREIGN KEY (game_id, location_id) REFERENCES locations (game_id, id)
);

CREATE TABLE case_solution (
    game_id TEXT PRIMARY KEY REFERENCES games (id),
    seed INTEGER NOT NULL,
    culprit_suspect_id TEXT NOT NULL,
    method_id TEXT NOT NULL,
    method_text TEXT NOT NULL,
    motive_id TEXT NOT NULL,
    motive_text TEXT NOT NULL,
    timeline_json TEXT NOT NULL,
    FOREIGN KEY (game_id, culprit_suspect_id) REFERENCES suspects_public (game_id, id)
);

CREATE TABLE suspect_private (
    suspect_id TEXT PRIMARY KEY,
    game_id TEXT NOT NULL,
    cooperative INTEGER NOT NULL CHECK (cooperative IN (0, 1)),
    declared_alibi_json TEXT NOT NULL,
    whereabouts_json TEXT NOT NULL,
    secret TEXT NOT NULL,
    authorized_facts_json TEXT NOT NULL,
    FOREIGN KEY (game_id, suspect_id) REFERENCES suspects_public (game_id, id)
);

CREATE TABLE evidence_private (
    evidence_id TEXT PRIMARY KEY,
    game_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    stance TEXT NOT NULL,
    subject_suspect_id TEXT NOT NULL,
    fact_json TEXT NOT NULL,
    FOREIGN KEY (game_id, evidence_id) REFERENCES evidence_public (game_id, id),
    FOREIGN KEY (game_id, subject_suspect_id) REFERENCES suspects_public (game_id, id)
);

CREATE TABLE location_inspections (
    game_id TEXT NOT NULL,
    location_id TEXT NOT NULL,
    inspected_at TEXT NOT NULL,
    PRIMARY KEY (game_id, location_id),
    FOREIGN KEY (game_id, location_id) REFERENCES locations (game_id, id)
);

-- games: only the canonical columns are protected (future state columns stay mutable).
CREATE TRIGGER games_protect_update
BEFORE UPDATE OF level, origin, created_at, engine_version, catalog_version, model_id, attempts
ON games
BEGIN
    SELECT RAISE(ABORT, 'canonical facts are immutable');
END;

CREATE TRIGGER case_public_no_update BEFORE UPDATE ON case_public
BEGIN SELECT RAISE(ABORT, 'canonical facts are immutable'); END;
CREATE TRIGGER case_public_no_delete BEFORE DELETE ON case_public
BEGIN SELECT RAISE(ABORT, 'canonical facts are immutable'); END;

CREATE TRIGGER locations_no_update BEFORE UPDATE ON locations
BEGIN SELECT RAISE(ABORT, 'canonical facts are immutable'); END;
CREATE TRIGGER locations_no_delete BEFORE DELETE ON locations
BEGIN SELECT RAISE(ABORT, 'canonical facts are immutable'); END;

CREATE TRIGGER suspects_public_no_update BEFORE UPDATE ON suspects_public
BEGIN SELECT RAISE(ABORT, 'canonical facts are immutable'); END;
CREATE TRIGGER suspects_public_no_delete BEFORE DELETE ON suspects_public
BEGIN SELECT RAISE(ABORT, 'canonical facts are immutable'); END;

CREATE TRIGGER evidence_public_no_update BEFORE UPDATE ON evidence_public
BEGIN SELECT RAISE(ABORT, 'canonical facts are immutable'); END;
CREATE TRIGGER evidence_public_no_delete BEFORE DELETE ON evidence_public
BEGIN SELECT RAISE(ABORT, 'canonical facts are immutable'); END;

CREATE TRIGGER case_solution_no_update BEFORE UPDATE ON case_solution
BEGIN SELECT RAISE(ABORT, 'canonical facts are immutable'); END;
CREATE TRIGGER case_solution_no_delete BEFORE DELETE ON case_solution
BEGIN SELECT RAISE(ABORT, 'canonical facts are immutable'); END;

CREATE TRIGGER suspect_private_no_update BEFORE UPDATE ON suspect_private
BEGIN SELECT RAISE(ABORT, 'canonical facts are immutable'); END;
CREATE TRIGGER suspect_private_no_delete BEFORE DELETE ON suspect_private
BEGIN SELECT RAISE(ABORT, 'canonical facts are immutable'); END;

CREATE TRIGGER evidence_private_no_update BEFORE UPDATE ON evidence_private
BEGIN SELECT RAISE(ABORT, 'canonical facts are immutable'); END;
CREATE TRIGGER evidence_private_no_delete BEFORE DELETE ON evidence_private
BEGIN SELECT RAISE(ABORT, 'canonical facts are immutable'); END;

PRAGMA user_version = 1;

COMMIT;
"""

SCHEMA_V2_SQL = """\
-- Detective AI: SQLite schema, slice 2 (plan section 5). Applied when user_version < 2.
-- Atomic: one transaction (user_version is transactional); a failure leaves nothing behind.
BEGIN;

-- One turn = one row: the player message and the suspect reply are written together.
-- The key holds game and suspect, and the composite foreign key ties the suspect to its game.
CREATE TABLE interrogation_turns (
    game_id TEXT NOT NULL,
    suspect_id TEXT NOT NULL,
    turn_index INTEGER NOT NULL CHECK (turn_index BETWEEN 0 AND 19),
    player_message TEXT NOT NULL CHECK (length(player_message) BETWEEN 1 AND 500),
    suspect_reply TEXT NOT NULL CHECK (length(suspect_reply) BETWEEN 1 AND 800),
    created_at TEXT NOT NULL,
    PRIMARY KEY (game_id, suspect_id, turn_index),
    FOREIGN KEY (game_id, suspect_id) REFERENCES suspects_public (game_id, id)
);

-- Append-only.
CREATE TRIGGER turns_no_update BEFORE UPDATE ON interrogation_turns
BEGIN SELECT RAISE(ABORT, 'interrogation turns are immutable'); END;
CREATE TRIGGER turns_no_delete BEFORE DELETE ON interrogation_turns
BEGIN SELECT RAISE(ABORT, 'interrogation turns are immutable'); END;

PRAGMA user_version = 2;

COMMIT;
"""
