"""SQLite persistence for canonical cases (plan section 8).

Spec refs: R-7, R-12, R-13, R-14; BR-11; AC-11, AC-15, AC-25..AC-27, AC-29, AC-33.

Private tables (case_solution, suspect_private, evidence_private) are write-only here:
no method reads them in slice 1. Public ids are random UUIDs assigned on persistence;
canonical keys never leave this module.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any

from app.domain.accusation import (
    AccusationInput,
    BasisEvent,
    BasisEvidence,
    BasisLocation,
    BasisSuspect,
    EvaluationBasis,
    GameClosed,
)
from app.domain.interrogation import (
    DossierAlibi,
    DossierLocation,
    DossierStay,
    DossierSuspect,
    InterrogationDossier,
    Turn,
)
from app.domain.models import ApprovedCase, EventKind
from app.domain.notes import NoteLimitReached
from app.domain.ports import AccusationConflict, HintSlotTaken, TurnConflict
from app.domain.revelation import InconsistentCaseData
from app.domain.scoring import (
    CULPRIT_POINTS,
    MOTIVE_POINTS,
    VERDICT_SOLVED,
    VERDICT_UNSOLVED,
    Evaluation,
    SavedAccusation,
)
from app.infra.schema_sql import SCHEMA_V1_SQL, SCHEMA_V2_SQL, SCHEMA_V3_SQL, SCHEMA_V4_SQL

_CURRENT_VERSION = 4
_BEGIN_IMMEDIATE = "BEGIN IMMEDIATE"


class UnsupportedSchemaVersion(RuntimeError):
    """The database was written by a newer version of the application."""


_ID = "id"
_NAME = "name"
_TEXT = "text"
_LOCATION_ID = "location_id"

_Ids = dict[str, str]


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _new_ids(keys: Any) -> _Ids:
    return {key: str(uuid.uuid4()) for key in keys}


def _evidence_dict(row: tuple[Any, ...]) -> dict[str, Any]:
    return {_ID: row[0], _LOCATION_ID: row[1], _TEXT: row[2]}


class SqliteCaseRepository:
    """Concrete repository; one short-lived connection per operation."""

    def __init__(self, path: str, *, busy_timeout_s: float = 5.0) -> None:
        """`busy_timeout_s` is the maximum wait for a lock held by another connection.

        The 5 s default is what remains after the 295 s hard limit when generation ends without
        recycling. It does not bound the I/O time of the write itself.
        """
        self._path = path
        self._busy_timeout_s = busy_timeout_s
        self._migrate()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self._path, timeout=self._busy_timeout_s, isolation_level=None)
        try:
            conn.execute("PRAGMA foreign_keys = ON")
            yield conn
        finally:
            conn.close()

    def _migrate(self) -> None:
        with self._connect() as conn:
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            if version > _CURRENT_VERSION:
                raise UnsupportedSchemaVersion(
                    f"database schema version {version} is newer than {_CURRENT_VERSION}"
                )
            if version == 0:
                _run_script(conn, SCHEMA_V1_SQL)
            if version < 2:
                _run_script(conn, SCHEMA_V2_SQL)
            if version < 3:
                _run_script(conn, SCHEMA_V3_SQL)
            if version < 4:
                _run_script(conn, SCHEMA_V4_SQL)

    # ------------------------------------------------------------------ writes
    def save_new_case(
        self, approved: ApprovedCase, *, seed: int, model_id: str | None, attempts: int
    ) -> str:
        """Persist the whole case atomically and return its public game id."""
        game_id = str(uuid.uuid4())
        with self._connect() as conn:
            conn.execute(_BEGIN_IMMEDIATE)
            try:
                self._insert_case(conn, game_id, approved, seed, model_id, attempts)
                conn.execute("COMMIT")
            except BaseException:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
        return game_id

    def _insert_case(
        self,
        conn: sqlite3.Connection,
        game_id: str,
        approved: ApprovedCase,
        seed: int,
        model_id: str | None,
        attempts: int,
    ) -> None:
        case = approved.facts
        locations = _new_ids(loc.key for loc in case.locations)
        suspects = _new_ids(s.public.key for s in case.suspects)
        evidence = _new_ids(e.key for e in case.evidence)
        _insert_game(conn, game_id, approved, model_id, attempts)
        _insert_case_public(conn, game_id, approved)
        _insert_locations(conn, game_id, approved, locations)
        _insert_suspects(conn, game_id, approved, suspects)
        _insert_evidence(conn, game_id, approved, locations, evidence)
        _insert_solution(conn, game_id, approved, seed, suspects)
        _insert_suspect_private(conn, game_id, approved, suspects)
        _insert_evidence_private(conn, game_id, approved, suspects, evidence)

    def inspect_location(self, game_id: str, location_id: str) -> list[dict[str, Any]]:
        """Mark a location as inspected (idempotent) and return its public evidence."""
        try:
            with self._connect() as conn:
                conn.execute(
                    "INSERT OR IGNORE INTO location_inspections "
                    "(game_id, location_id, inspected_at) VALUES (?, ?, ?)",
                    (game_id, location_id, _now()),
                )
                rows = conn.execute(
                    "SELECT id, location_id, text FROM evidence_public "
                    "WHERE game_id = ? AND location_id = ? ORDER BY display_order",
                    (game_id, location_id),
                ).fetchall()
        except sqlite3.IntegrityError as exc:
            if _is_closed_abort(exc):
                raise GameClosed from None
            raise
        return [_evidence_dict(row) for row in rows]

    def append_turn(
        self,
        game_id: str,
        suspect_id: str,
        expected_index: int,
        player_message: str,
        suspect_reply: str,
        created_at: str,
    ) -> None:
        """Insert one turn (one row). A taken slot raises `TurnConflict`, nothing is overwritten.

        Any other violation (CHECK, foreign key) propagates as `sqlite3.IntegrityError`.
        """
        with self._connect() as conn:
            conn.execute(_BEGIN_IMMEDIATE)
            try:
                conn.execute(
                    "INSERT INTO interrogation_turns (game_id, suspect_id, turn_index, "
                    "player_message, suspect_reply, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        game_id,
                        suspect_id,
                        expected_index,
                        player_message,
                        suspect_reply,
                        created_at,
                    ),
                )
                conn.execute("COMMIT")
            except BaseException as exc:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                if _is_closed_abort(exc):
                    raise GameClosed from None
                if _is_slot_clash(exc):
                    raise TurnConflict("turn slot already taken") from exc
                raise

    def save_accusation(
        self,
        game_id: str,
        accusation: AccusationInput,
        evaluation: Evaluation,
        created_at: str,
    ) -> None:
        """Persist the accusation and its cited evidences in one transaction (closes the game).

        A taken game slot raises `AccusationConflict`; any other violation (CHECK, foreign key,
        duplicated evidence) propagates as `sqlite3.IntegrityError`. Nothing is left behind.
        """
        pertinent = set(evaluation.pertinent_ids)
        with self._connect() as conn:
            conn.execute(_BEGIN_IMMEDIATE)
            try:
                _insert_accusation(conn, game_id, accusation, evaluation, created_at)
                conn.executemany(
                    "INSERT INTO accusation_evidence (game_id, evidence_id, position, pertinent) "
                    "VALUES (?, ?, ?, ?)",
                    [
                        (game_id, evidence_id, position, int(evidence_id in pertinent))
                        for position, evidence_id in enumerate(accusation.evidence_ids)
                    ],
                )
                conn.execute("COMMIT")
            except BaseException:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise

    def save_feedback(self, game_id: str, text: str, prompt_version: str, created_at: str) -> None:
        """Store the approved feedback once; a violation propagates as `sqlite3.IntegrityError`."""
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO accusation_feedback (game_id, text, prompt_version, created_at) "
                "VALUES (?, ?, ?, ?)",
                (game_id, text, prompt_version, created_at),
            )

    def add_note(self, game_id: str, text: str, created_at: str) -> dict[str, Any]:
        """Insert one note. The 51st raises `NoteLimitReached`, a closed game `GameClosed`.

        Any other violation (foreign key, CHECK) propagates as `sqlite3.IntegrityError`.
        """
        note_id = str(uuid.uuid4())
        with self._connect() as conn, _immediate(conn):
            conn.execute(
                "INSERT INTO game_notes (id, game_id, text, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (note_id, game_id, text, created_at, created_at),
            )
        return _note_dict((note_id, text, created_at, created_at))

    def update_note(
        self, game_id: str, note_id: str, text: str, updated_at: str
    ) -> dict[str, Any] | None:
        """Change the text of a note of that game; None if it does not exist there."""
        with self._connect() as conn:
            with _immediate(conn):
                changed = conn.execute(
                    "UPDATE game_notes SET text = ?, updated_at = ? WHERE id = ? AND game_id = ?",
                    (text, updated_at, note_id, game_id),
                ).rowcount
            if not changed:
                return None
            row = conn.execute(
                "SELECT id, text, created_at, updated_at FROM game_notes WHERE id = ?", (note_id,)
            ).fetchone()
        return None if row is None else _note_dict(row)

    def delete_note(self, game_id: str, note_id: str) -> bool:
        """Delete a note of that game; False if it does not exist there."""
        with self._connect() as conn, _immediate(conn):
            return bool(
                conn.execute(
                    "DELETE FROM game_notes WHERE id = ? AND game_id = ?", (note_id, game_id)
                ).rowcount
            )

    def append_hint(self, game_id: str, index: int, key: str, text: str, created_at: str) -> None:
        """Insert one hint. A closed game raises `GameClosed`; a taken slot, `HintSlotTaken`.

        Any other violation (CHECK, foreign key) propagates as `sqlite3.IntegrityError`.
        """
        try:
            with self._connect() as conn, _immediate(conn):
                conn.execute(
                    "INSERT INTO game_hints (game_id, hint_index, hint_key, text, created_at) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (game_id, index, key, text, created_at),
                )
        except sqlite3.IntegrityError as exc:
            if _is_slot_clash(exc):
                raise HintSlotTaken from exc
            raise

    # ------------------------------------------------------------------- reads
    def list_notes(self, game_id: str) -> list[dict[str, Any]]:
        """Notes of a game in creation order; empty for an unknown game."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, text, created_at, updated_at FROM game_notes "
                "WHERE game_id = ? ORDER BY rowid",
                (game_id,),
            ).fetchall()
        return [_note_dict(row) for row in rows]

    def list_hints(self, game_id: str) -> list[dict[str, Any]]:
        """Hints used by a game in the order they were given; empty for an unknown game."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT hint_index, hint_key, text, created_at FROM game_hints "
                "WHERE game_id = ? ORDER BY hint_index",
                (game_id,),
            ).fetchall()
        return [{"index": r[0], "key": r[1], _TEXT: r[2], "created_at": r[3]} for r in rows]

    def list_games(self) -> list[dict[str, Any]]:
        """Summary of every game, newest first. Reads only public data and the result columns."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT g.id, c.title, g.level, g.created_at, a.game_id IS NOT NULL, "
                "a.culprit_correct, a.score, "
                "(SELECT COUNT(*) FROM game_hints h WHERE h.game_id = g.id) "
                "FROM games g JOIN case_public c ON c.game_id = g.id "
                "LEFT JOIN accusations a ON a.game_id = g.id "
                "ORDER BY g.created_at DESC, g.rowid DESC"
            ).fetchall()
        return [
            {
                "game_id": r[0],
                "title": r[1],
                "level": r[2],
                "created_at": r[3],
                "closed": bool(r[4]),
                "verdict": (VERDICT_SOLVED if r[5] else VERDICT_UNSOLVED) if r[4] else None,
                "score": r[6],
                "hints_used": r[7],
            }
            for r in rows
        ]

    def get_accusation(self, game_id: str) -> SavedAccusation | None:
        """The saved accusation with its evaluation; None for an open or unknown game."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT accused_suspect_id, motive_id, reasoning, culprit_correct, "
                "motive_correct, evidence_points, score, scoring_version, created_at "
                "FROM accusations WHERE game_id = ?",
                (game_id,),
            ).fetchone()
            if row is None:
                return None
            cited = conn.execute(
                "SELECT evidence_id, pertinent FROM accusation_evidence "
                "WHERE game_id = ? ORDER BY position",
                (game_id,),
            ).fetchall()
        culprit_correct = bool(row[3])
        motive_correct = bool(row[4])
        return SavedAccusation(
            accusation=AccusationInput(
                suspect_id=row[0],
                motive_id=row[1],
                evidence_ids=tuple(item[0] for item in cited),
                reasoning=row[2],
            ),
            evaluation=Evaluation(
                culprit_correct=culprit_correct,
                motive_correct=motive_correct,
                culprit_points=CULPRIT_POINTS if culprit_correct else 0,
                motive_points=MOTIVE_POINTS if motive_correct else 0,
                evidence_points=row[5],
                score=row[6],
                verdict=VERDICT_SOLVED if culprit_correct else VERDICT_UNSOLVED,
                pertinent_ids=tuple(item[0] for item in cited if item[1]),
                not_pertinent_ids=tuple(item[0] for item in cited if not item[1]),
                scoring_version=row[7],
            ),
            created_at=row[8],
        )

    def get_feedback(self, game_id: str) -> str | None:
        """The approved feedback text, or None."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT text FROM accusation_feedback WHERE game_id = ?", (game_id,)
            ).fetchone()
        return None if row is None else row[0]

    def load_evaluation_basis(self, game_id: str) -> EvaluationBasis | None:
        """Private read for the evaluation (plan 5, S3-D-2); None for an unknown game.

        It never reads the narrative seed nor the private data of the suspects. Of the evidence
        it reads the stance, the subject and the two canonical keys needed to name events.
        """
        with self._connect() as conn:
            head = conn.execute(
                "SELECT title, discovery_minute, victim_name, item_name "
                "FROM case_public WHERE game_id = ?",
                (game_id,),
            ).fetchone()
            if head is None:
                return None
            solution = conn.execute(
                "SELECT culprit_suspect_id, motive_id, method_text, motive_text, timeline_json "
                "FROM case_solution WHERE game_id = ?",
                (game_id,),
            ).fetchone()
            evidence_rows = conn.execute(
                "SELECT e.id, e.location_id, e.text, p.stance, p.subject_suspect_id, "
                "json_extract(p.fact_json, '$.location_key'), "
                "json_extract(p.fact_json, '$.subject_key') "
                "FROM evidence_public e JOIN evidence_private p "
                "ON p.game_id = e.game_id AND p.evidence_id = e.id "
                "WHERE e.game_id = ? ORDER BY e.display_order",
                (game_id,),
            ).fetchall()
            suspect_rows = conn.execute(
                "SELECT id, name FROM suspects_public WHERE game_id = ? ORDER BY display_order",
                (game_id,),
            ).fetchall()
            location_rows = conn.execute(
                "SELECT id, name FROM locations WHERE game_id = ? ORDER BY display_order",
                (game_id,),
            ).fetchall()
            inspected = {
                row[0]
                for row in conn.execute(
                    "SELECT location_id FROM location_inspections WHERE game_id = ?", (game_id,)
                )
            }
        if solution is None:
            raise InconsistentCaseData("case has no solution")
        suspect_keys = {row[4]: row[6] for row in evidence_rows}
        location_keys = {row[1]: row[5] for row in evidence_rows}
        if any(row[0] not in suspect_keys for row in suspect_rows) or any(
            row[0] not in location_keys for row in location_rows
        ):
            raise InconsistentCaseData("suspect or location without a resolvable key")
        return EvaluationBasis(
            title=head[0],
            discovery_minute=head[1],
            victim_name=head[2],
            item_name=head[3],
            suspects=tuple(
                BasisSuspect(id=row[0], key=suspect_keys[row[0]], name=row[1])
                for row in suspect_rows
            ),
            locations=tuple(
                BasisLocation(id=row[0], key=location_keys[row[0]], name=row[1])
                for row in location_rows
            ),
            evidence=tuple(
                BasisEvidence(
                    id=row[0],
                    location_id=row[1],
                    text=row[2],
                    pertinent=row[3] == "incriminating" and row[4] == solution[0],
                    discovered=row[1] in inspected,
                )
                for row in evidence_rows
            ),
            culprit_id=solution[0],
            motive_id=solution[1],
            method_text=solution[2],
            motive_text=solution[3],
            timeline=tuple(
                BasisEvent(
                    minute=event["minute"],
                    kind=EventKind(event["kind"]),
                    actor_key=event["actor_key"],
                    location_key=event["location_key"],
                )
                for event in json.loads(solution[4])["events"]
            ),
        )

    def list_turns(self, game_id: str, suspect_id: str) -> tuple[Turn, ...]:
        """Turns of one suspect in one game, ordered by index."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT turn_index, player_message, suspect_reply FROM interrogation_turns "
                "WHERE game_id = ? AND suspect_id = ? ORDER BY turn_index",
                (game_id, suspect_id),
            ).fetchall()
        return tuple(Turn(index=r[0], player_message=r[1], suspect_reply=r[2]) for r in rows)

    def load_interrogation_dossier(self, game_id: str) -> InterrogationDossier | None:
        """Minimal private read for the interrogation (plan 2.1); None for an unknown game.

        Reads of the solution: only the culprit id. Of `evidence_private`: only the location key.
        """
        with self._connect() as conn:
            head = conn.execute(
                "SELECT title, discovery_minute, victim_name, victim_relation, item_name "
                "FROM case_public WHERE game_id = ?",
                (game_id,),
            ).fetchone()
            if head is None:
                return None
            culprit = conn.execute(
                "SELECT culprit_suspect_id FROM case_solution WHERE game_id = ?", (game_id,)
            ).fetchone()
            locations = _read_dossier_locations(conn, game_id)
            suspects = _read_dossier_suspects(conn, game_id, {loc.key for loc in locations})
        if culprit is None:
            raise InconsistentCaseData("case has no culprit")
        return InterrogationDossier(
            title=head[0],
            discovery_minute=head[1],
            victim_name=head[2],
            victim_relation=head[3],
            item_name=head[4],
            locations=locations,
            suspects=suspects,
            culprit_id=culprit[0],
        )

    def get_public_case(self, game_id: str) -> dict[str, Any] | None:
        """Return the public projection of a case, or None if the game is unknown."""
        with self._connect() as conn:
            head = conn.execute(
                "SELECT c.title, c.discovery_minute, c.victim_name, c.victim_relation, "
                "c.victim_text, c.item_name, c.item_text, g.origin, g.level "
                "FROM case_public c JOIN games g ON g.id = c.game_id WHERE c.game_id = ?",
                (game_id,),
            ).fetchone()
            if head is None:
                return None
            suspects = _read_suspects(conn, game_id)
            locations = _read_locations(conn, game_id)
            closed = conn.execute(
                "SELECT EXISTS (SELECT 1 FROM accusations WHERE game_id = ?)", (game_id,)
            ).fetchone()[0]
        return {
            "game_id": game_id,
            "title": head[0],
            "discovery_minute": head[1],
            "origin": head[7],
            "level": head[8],
            "closed": bool(closed),
            "victim": {_NAME: head[2], "relation": head[3], _TEXT: head[4]},
            "item": {_NAME: head[5], _TEXT: head[6]},
            "suspects": suspects,
            "locations": locations,
        }

    def list_discovered_evidence(self, game_id: str) -> list[dict[str, Any]]:
        """Public evidence of the locations already inspected."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT e.id, e.location_id, e.text FROM evidence_public e "
                "JOIN location_inspections i "
                "ON i.game_id = e.game_id AND i.location_id = e.location_id "
                "WHERE e.game_id = ? ORDER BY i.rowid, e.display_order",
                (game_id,),
            ).fetchall()
        return [_evidence_dict(row) for row in rows]


def _run_script(conn: sqlite3.Connection, script: str) -> None:
    """Run a migration script (it holds its own BEGIN/COMMIT); roll back if it fails midway."""
    try:
        conn.executescript(script)
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise


def _insert_accusation(
    conn: sqlite3.Connection,
    game_id: str,
    accusation: AccusationInput,
    evaluation: Evaluation,
    created_at: str,
) -> None:
    try:
        conn.execute(
            "INSERT INTO accusations (game_id, accused_suspect_id, motive_id, reasoning, "
            "culprit_correct, motive_correct, evidence_points, score, scoring_version, "
            "created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                game_id,
                accusation.suspect_id,
                accusation.motive_id,
                accusation.reasoning,
                int(evaluation.culprit_correct),
                int(evaluation.motive_correct),
                evaluation.evidence_points,
                evaluation.score,
                evaluation.scoring_version,
                created_at,
            ),
        )
    except sqlite3.IntegrityError as exc:
        if _is_slot_clash(exc):
            raise AccusationConflict("the game already has an accusation") from exc
        raise


def _is_closed_abort(exc: BaseException) -> bool:
    """The `*_closed` trigger of the schema aborted the insert: the game has an accusation."""
    return isinstance(exc, sqlite3.IntegrityError) and str(exc) == "game is closed"


def _is_limit_abort(exc: BaseException) -> bool:
    """The `notes_limit` trigger of the schema aborted the insert: the game has 50 notes."""
    return isinstance(exc, sqlite3.IntegrityError) and str(exc) == "note limit reached"


@contextmanager
def _immediate(conn: sqlite3.Connection) -> Iterator[None]:
    """One write transaction. Closing and note-limit aborts become domain errors."""
    conn.execute(_BEGIN_IMMEDIATE)
    try:
        yield
        conn.execute("COMMIT")
    except BaseException as exc:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        if _is_closed_abort(exc):
            raise GameClosed from None
        if _is_limit_abort(exc):
            raise NoteLimitReached from None
        raise


def _note_dict(row: tuple[Any, ...]) -> dict[str, Any]:
    return {_ID: row[0], _TEXT: row[1], "created_at": row[2], "updated_at": row[3]}


def _is_slot_clash(exc: BaseException) -> bool:
    return isinstance(exc, sqlite3.IntegrityError) and exc.sqlite_errorname in (
        "SQLITE_CONSTRAINT_PRIMARYKEY",
        "SQLITE_CONSTRAINT_UNIQUE",
    )


def _read_dossier_locations(conn: sqlite3.Connection, game_id: str) -> tuple[DossierLocation, ...]:
    """Public locations with their canonical key (taken from the evidence that sits there)."""
    keys = dict(
        conn.execute(
            "SELECT DISTINCT e.location_id, json_extract(p.fact_json, '$.location_key') "
            "FROM evidence_private p JOIN evidence_public e "
            "ON e.game_id = p.game_id AND e.id = p.evidence_id WHERE p.game_id = ?",
            (game_id,),
        ).fetchall()
    )
    rows = conn.execute(
        "SELECT id, name, text FROM locations WHERE game_id = ? ORDER BY display_order",
        (game_id,),
    ).fetchall()
    if any(row[0] not in keys for row in rows):
        raise InconsistentCaseData("location without a resolvable key")
    return tuple(DossierLocation(key=keys[r[0]], name=r[1], description=r[2]) for r in rows)


def _read_dossier_suspects(
    conn: sqlite3.Connection, game_id: str, location_keys: set[str]
) -> tuple[DossierSuspect, ...]:
    rows = conn.execute(
        "SELECT s.id, s.name, s.role, s.text, p.cooperative, p.declared_alibi_json, "
        "p.whereabouts_json, p.secret, p.authorized_facts_json "
        "FROM suspects_public s JOIN suspect_private p "
        "ON p.game_id = s.game_id AND p.suspect_id = s.id "
        "WHERE s.game_id = ? ORDER BY s.display_order",
        (game_id,),
    ).fetchall()
    suspects = []
    for row in rows:
        alibi = json.loads(row[5])
        stays = tuple(
            DossierStay(location_key=key, start=span["start"], end=span["end"])
            for key, span in json.loads(row[6])
        )
        if {alibi["location_key"], *(stay.location_key for stay in stays)} - location_keys:
            raise InconsistentCaseData("suspect refers to an unresolved location")
        suspects.append(
            DossierSuspect(
                id=row[0],
                name=row[1],
                role=row[2],
                description=row[3],
                cooperative=bool(row[4]),
                declared_alibi=DossierAlibi(
                    location_key=alibi["location_key"],
                    start=alibi["interval"]["start"],
                    end=alibi["interval"]["end"],
                    statement=alibi["base_text"],
                ),
                whereabouts=stays,
                secret=row[7],
                authorized_facts=tuple(json.loads(row[8])),
            )
        )
    return tuple(suspects)


def _read_suspects(conn: sqlite3.Connection, game_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT id, name, role, text FROM suspects_public WHERE game_id = ? "
        "ORDER BY display_order",
        (game_id,),
    ).fetchall()
    return [{_ID: r[0], _NAME: r[1], "role": r[2], _TEXT: r[3]} for r in rows]


def _read_locations(conn: sqlite3.Connection, game_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT l.id, l.name, l.text, i.location_id IS NOT NULL FROM locations l "
        "LEFT JOIN location_inspections i ON i.game_id = l.game_id AND i.location_id = l.id "
        "WHERE l.game_id = ? ORDER BY l.display_order",
        (game_id,),
    ).fetchall()
    return [{_ID: r[0], _NAME: r[1], _TEXT: r[2], "inspected": bool(r[3])} for r in rows]


def _insert_game(
    conn: sqlite3.Connection,
    game_id: str,
    approved: ApprovedCase,
    model_id: str | None,
    attempts: int,
) -> None:
    case = approved.facts
    conn.execute(
        "INSERT INTO games (id, level, origin, created_at, engine_version, catalog_version, "
        "model_id, attempts) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            game_id,
            case.level.value,
            approved.origin,
            _now(),
            case.engine_version,
            case.catalog_version,
            model_id,
            attempts,
        ),
    )


def _insert_case_public(conn: sqlite3.Connection, game_id: str, approved: ApprovedCase) -> None:
    case = approved.facts
    conn.execute(
        "INSERT INTO case_public (game_id, title, discovery_minute, victim_name, "
        "victim_relation, victim_text, item_name, item_text) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            game_id,
            case.title,
            case.discovery_minute,
            case.victim.name,
            case.victim.relation,
            approved.texts.victim,
            case.stolen_item.name,
            approved.texts.item,
        ),
    )


def _insert_locations(
    conn: sqlite3.Connection, game_id: str, approved: ApprovedCase, ids: _Ids
) -> None:
    texts = dict(approved.texts.locations)
    rows = [
        (ids[loc.key], game_id, loc.name, texts[loc.key], order)
        for order, loc in enumerate(approved.facts.locations)
    ]
    conn.executemany(
        "INSERT INTO locations (id, game_id, name, text, display_order) VALUES (?, ?, ?, ?, ?)",
        rows,
    )


def _insert_suspects(
    conn: sqlite3.Connection, game_id: str, approved: ApprovedCase, ids: _Ids
) -> None:
    texts = dict(approved.texts.suspects)
    rows = [
        (ids[s.public.key], game_id, s.public.name, s.public.role, texts[s.public.key], order)
        for order, s in enumerate(approved.facts.suspects)
    ]
    conn.executemany(
        "INSERT INTO suspects_public (id, game_id, name, role, text, display_order) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        rows,
    )


def _insert_evidence(
    conn: sqlite3.Connection,
    game_id: str,
    approved: ApprovedCase,
    locations: _Ids,
    evidence: _Ids,
) -> None:
    texts = dict(approved.texts.evidence)
    rows = [
        (evidence[e.key], game_id, locations[e.location_key], texts[e.key], order)
        for order, e in enumerate(approved.facts.evidence)
    ]
    conn.executemany(
        "INSERT INTO evidence_public (id, game_id, location_id, text, display_order) "
        "VALUES (?, ?, ?, ?, ?)",
        rows,
    )


def _insert_solution(
    conn: sqlite3.Connection, game_id: str, approved: ApprovedCase, seed: int, suspects: _Ids
) -> None:
    solution = approved.facts.solution
    conn.execute(
        "INSERT INTO case_solution (game_id, seed, culprit_suspect_id, method_id, method_text, "
        "motive_id, motive_text, timeline_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            game_id,
            seed,
            suspects[solution.culprit_key],
            solution.method_id,
            solution.method_text,
            solution.motive_id,
            solution.motive_text,
            _dumps(solution.timeline.model_dump(mode="json")),
        ),
    )


def _insert_suspect_private(
    conn: sqlite3.Connection, game_id: str, approved: ApprovedCase, suspects: _Ids
) -> None:
    rows = []
    for suspect in approved.facts.suspects:
        private = suspect.private.model_dump(mode="json")
        rows.append(
            (
                suspects[suspect.public.key],
                game_id,
                int(suspect.private.cooperative),
                _dumps(private["declared_alibi"]),
                _dumps(private["whereabouts"]),
                suspect.private.secret,
                _dumps(private["authorized_facts"]),
            )
        )
    conn.executemany(
        "INSERT INTO suspect_private (suspect_id, game_id, cooperative, declared_alibi_json, "
        "whereabouts_json, secret, authorized_facts_json) VALUES (?, ?, ?, ?, ?, ?, ?)",
        rows,
    )


def _insert_evidence_private(
    conn: sqlite3.Connection,
    game_id: str,
    approved: ApprovedCase,
    suspects: _Ids,
    evidence: _Ids,
) -> None:
    rows = [
        (
            evidence[e.key],
            game_id,
            e.kind.value,
            e.stance.value,
            suspects[e.subject_key],
            _dumps(e.model_dump(mode="json")),
        )
        for e in approved.facts.evidence
    ]
    conn.executemany(
        "INSERT INTO evidence_private (evidence_id, game_id, kind, stance, "
        "subject_suspect_id, fact_json) VALUES (?, ?, ?, ?, ?, ?)",
        rows,
    )
