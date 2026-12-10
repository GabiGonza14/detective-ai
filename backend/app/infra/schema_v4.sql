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
