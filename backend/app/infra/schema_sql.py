"""SQLite migration scripts as constants (no file is read at run time).

`schema.sql` and `schema_v2.sql` to `schema_v4.sql` are the versioned reference of the model.
These constants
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

SCHEMA_V3_SQL = """\
-- Detective AI: SQLite schema, slice 3 (plan section 5). Applied when user_version < 3.
-- Atomic: one transaction (user_version is transactional); a failure leaves nothing behind.
BEGIN;

-- Closed game = a row in accusations (one per game). No mutable state column anywhere.
CREATE TABLE accusations (
    game_id TEXT PRIMARY KEY REFERENCES games (id),
    accused_suspect_id TEXT NOT NULL,
    motive_id TEXT NOT NULL,
    reasoning TEXT NOT NULL CHECK (length(reasoning) BETWEEN 1 AND 1000),
    culprit_correct INTEGER NOT NULL CHECK (culprit_correct IN (0, 1)),
    motive_correct INTEGER NOT NULL CHECK (motive_correct IN (0, 1)),
    evidence_points INTEGER NOT NULL CHECK (evidence_points IN (0, 10, 20, 30)),
    score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100),
    scoring_version TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (game_id, accused_suspect_id) REFERENCES suspects_public (game_id, id),
    CHECK (score = 40 * culprit_correct + 30 * motive_correct + evidence_points)
);

-- Cited evidences, in cited order; the foreign key ties each one to the evidence of its game.
CREATE TABLE accusation_evidence (
    game_id TEXT NOT NULL REFERENCES accusations (game_id),
    evidence_id TEXT NOT NULL,
    position INTEGER NOT NULL CHECK (position BETWEEN 0 AND 4),
    pertinent INTEGER NOT NULL CHECK (pertinent IN (0, 1)),
    PRIMARY KEY (game_id, evidence_id),
    UNIQUE (game_id, position),
    FOREIGN KEY (game_id, evidence_id) REFERENCES evidence_public (game_id, id)
);

-- Only the feedback approved by the validator is stored; the minimal one is computed on read.
CREATE TABLE accusation_feedback (
    game_id TEXT PRIMARY KEY REFERENCES accusations (game_id),
    text TEXT NOT NULL CHECK (length(text) BETWEEN 1 AND 1200),
    prompt_version TEXT NOT NULL,
    created_at TEXT NOT NULL
);

-- Immutable.
CREATE TRIGGER accusations_no_update BEFORE UPDATE ON accusations
BEGIN SELECT RAISE(ABORT, 'accusation is immutable'); END;
CREATE TRIGGER accusations_no_delete BEFORE DELETE ON accusations
BEGIN SELECT RAISE(ABORT, 'accusation is immutable'); END;

CREATE TRIGGER accusation_evidence_no_update BEFORE UPDATE ON accusation_evidence
BEGIN SELECT RAISE(ABORT, 'accusation is immutable'); END;
CREATE TRIGGER accusation_evidence_no_delete BEFORE DELETE ON accusation_evidence
BEGIN SELECT RAISE(ABORT, 'accusation is immutable'); END;

CREATE TRIGGER accusation_feedback_no_update BEFORE UPDATE ON accusation_feedback
BEGIN SELECT RAISE(ABORT, 'accusation is immutable'); END;
CREATE TRIGGER accusation_feedback_no_delete BEFORE DELETE ON accusation_feedback
BEGIN SELECT RAISE(ABORT, 'accusation is immutable'); END;

-- A closed game accepts no inspections (also a repeated INSERT OR IGNORE) and no turns.
CREATE TRIGGER inspections_closed BEFORE INSERT ON location_inspections
WHEN EXISTS (SELECT 1 FROM accusations WHERE game_id = NEW.game_id)
BEGIN SELECT RAISE(ABORT, 'game is closed'); END;
CREATE TRIGGER turns_closed BEFORE INSERT ON interrogation_turns
WHEN EXISTS (SELECT 1 FROM accusations WHERE game_id = NEW.game_id)
BEGIN SELECT RAISE(ABORT, 'game is closed'); END;

PRAGMA user_version = 3;

COMMIT;
"""

SCHEMA_V4_SQL = """\
-- Detective AI: SQLite schema, slice 4 (plan section 3.1). Applied when user_version < 4.
-- Atomic: one transaction (user_version is transactional); a failure leaves nothing behind.
BEGIN;

-- Notes of the player: mutable text, immutable identity, at most 50 per game.
CREATE TABLE game_notes (
    id TEXT PRIMARY KEY,
    game_id TEXT NOT NULL REFERENCES games (id),
    text TEXT NOT NULL CHECK (length(text) BETWEEN 1 AND 500),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE (game_id, id)
);

-- Hints used, in the order they were given. Absolute cap of 3 per game (levels give 3, 1 or 0).
CREATE TABLE game_hints (
    game_id TEXT NOT NULL REFERENCES games (id),
    hint_index INTEGER NOT NULL CHECK (hint_index BETWEEN 0 AND 2),
    hint_key TEXT NOT NULL,
    text TEXT NOT NULL CHECK (length(text) BETWEEN 1 AND 300),
    created_at TEXT NOT NULL,
    PRIMARY KEY (game_id, hint_index),
    UNIQUE (game_id, hint_key)
);

-- The limit leaves a closed game to `notes_closed_insert` (trigger order is not guaranteed).
CREATE TRIGGER notes_limit BEFORE INSERT ON game_notes
WHEN (SELECT COUNT(*) FROM game_notes WHERE game_id = NEW.game_id) >= 50
    AND NOT EXISTS (SELECT 1 FROM accusations WHERE game_id = NEW.game_id)
BEGIN SELECT RAISE(ABORT, 'note limit reached'); END;

CREATE TRIGGER notes_protect BEFORE UPDATE OF id, game_id, created_at ON game_notes
BEGIN SELECT RAISE(ABORT, 'note identity is immutable'); END;

-- A closed game (a row in accusations) keeps its notes and hints as they were.
CREATE TRIGGER notes_closed_insert BEFORE INSERT ON game_notes
WHEN EXISTS (SELECT 1 FROM accusations WHERE game_id = NEW.game_id)
BEGIN SELECT RAISE(ABORT, 'game is closed'); END;
CREATE TRIGGER notes_closed_update BEFORE UPDATE ON game_notes
WHEN EXISTS (SELECT 1 FROM accusations WHERE game_id = OLD.game_id)
BEGIN SELECT RAISE(ABORT, 'game is closed'); END;
CREATE TRIGGER notes_closed_delete BEFORE DELETE ON game_notes
WHEN EXISTS (SELECT 1 FROM accusations WHERE game_id = OLD.game_id)
BEGIN SELECT RAISE(ABORT, 'game is closed'); END;

-- Hints are append-only.
CREATE TRIGGER hints_no_update BEFORE UPDATE ON game_hints
BEGIN SELECT RAISE(ABORT, 'hint is immutable'); END;
CREATE TRIGGER hints_no_delete BEFORE DELETE ON game_hints
BEGIN SELECT RAISE(ABORT, 'hint is immutable'); END;
CREATE TRIGGER hints_closed BEFORE INSERT ON game_hints
WHEN EXISTS (SELECT 1 FROM accusations WHERE game_id = NEW.game_id)
BEGIN SELECT RAISE(ABORT, 'game is closed'); END;

PRAGMA user_version = 4;

COMMIT;
"""
