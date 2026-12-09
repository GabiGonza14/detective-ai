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
