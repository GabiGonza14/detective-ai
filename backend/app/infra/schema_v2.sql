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
