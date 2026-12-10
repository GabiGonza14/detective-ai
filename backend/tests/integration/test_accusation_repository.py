"""Persistence of the accusation (slice 3, task S3-T3; plan sections 5 and 3.1; S3-D-2, S3-D-3).

Spec refs: S3-R-5, S3-R-6, S3-R-16, S3-R-19, S3-R-20, S3-R-23, S3-R-24; S3-BR-1;
S3-AC-2, S3-AC-4, S3-AC-14, S3-AC-19, S3-AC-20, S3-AC-24.

ASSUMED CONTRACT (for the developer).

`app.domain.ports`
    class AccusationConflict(Exception)    # not a sqlite3.Error (as `TurnConflict`)
    class AccusationRepository(Protocol)   # the 5 methods below

`app.domain.scoring.SavedAccusation(Frozen)`: accusation: AccusationInput, evaluation: Evaluation,
created_at: str. Models: see `tests/unit/test_scoring.py` and `test_accusation_input.py`.

`app.infra.sqlite_repository.SqliteCaseRepository` (synchronous; one connection per call):

    save_accusation(game_id, accusation, evaluation, created_at) -> None
        # ONE transaction (BEGIN IMMEDIATE): one row in `accusations` + one row per cited
        # evidence in `accusation_evidence` (`position` = index in `accusation.evidence_ids`,
        # `pertinent` = id in `evaluation.pertinent_ids`). A taken primary key of `accusations`
        # raises `AccusationConflict` and writes nothing. Any other violation (CHECK, foreign key,
        # primary key of the evidences) propagates the original `sqlite3.IntegrityError`, unwrapped,
        # and leaves no accusation row behind. `created_at` is an ISO-8601 str.
    get_accusation(game_id) -> SavedAccusation | None
        # None for an open or unknown game; otherwise exactly what was saved (cited order kept,
        # pertinent / not pertinent ids split by the stored flag, points from the stored flags).
    save_feedback(game_id, text, prompt_version, created_at) -> None
        # one row of `accusation_feedback`, once: a second one, or one without accusation, or
        # a text outside 1..1200 characters, propagates `sqlite3.IntegrityError`.
    get_feedback(game_id) -> str | None          # the approved text, or None
    load_evaluation_basis(game_id) -> EvaluationBasis | None
        # None for an unknown game. Field by field it equals `expected_basis` of the tests/unit
        # helper (the canonical case with the random UUIDs the repository assigned). `discovered`
        # = the evidence's location is in `location_inspections`. Its SQL never reads
        # `case_solution.seed` nor `suspect_private`; it reads `evidence_private` only through
        # `json_extract(fact_json, '$.location_key' | '$.subject_key')`, `stance` and
        # `subject_suspect_id`.

Schema `infra/schema_v3.sql` + `SCHEMA_V3_SQL` (plan section 5): tables `accusations`,
`accusation_evidence`, `accusation_feedback`; triggers `<table>_no_update` and `<table>_no_delete`
(RAISE(ABORT, 'accusation is immutable')) for the 3 tables; `inspections_closed` (BEFORE INSERT ON
location_inspections) and `turns_closed` (BEFORE INSERT ON interrogation_turns), both
WHEN EXISTS (SELECT 1 FROM accusations WHERE game_id = NEW.game_id) -> RAISE(ABORT,
'game is closed'); `user_version = 3`. v0 -> v1 + v2 + v3, v1 -> v2 + v3, v2 -> v3, v3 -> nothing,
> 3 -> `UnsupportedSchemaVersion`. Each script is atomic.

The closing triggers raise `sqlite3.IntegrityError("game is closed")` (raw SQL keeps seeing it).
`append_turn` and `inspect_location` translate that abort into `app.domain.accusation.GameClosed`
(never a `TurnConflict`), also for a location already inspected (`INSERT OR IGNORE` still fires
a BEFORE INSERT trigger): a game closed after the service checked it must end in 409, not 500.

The SQL of `load_evaluation_basis` is inspected like the dossier in S2: `set_authorizer` reports
every column SQLite really reads and `set_trace_callback` gives the text of the statements.
"""

from __future__ import annotations

import importlib
import re
import sqlite3
import sys
import threading
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

NOW = "2026-12-09T10:00:00+00:00"
UNIT_DIR = Path(__file__).resolve().parents[1] / "unit"
SEEDS = tuple(100 + 17 * i for i in range(50))
S1_TABLES = (
    "games",
    "case_public",
    "locations",
    "suspects_public",
    "evidence_public",
    "case_solution",
    "suspect_private",
    "evidence_private",
    "location_inspections",
)
V3_TABLES = ("accusations", "accusation_evidence", "accusation_feedback")
V3_TRIGGERS = (
    "accusations_no_update",
    "accusations_no_delete",
    "accusation_evidence_no_update",
    "accusation_evidence_no_delete",
    "accusation_feedback_no_update",
    "accusation_feedback_no_delete",
    "inspections_closed",
    "turns_closed",
)
INSERT_ACCUSATION = (
    "INSERT INTO accusations (game_id, accused_suspect_id, motive_id, reasoning, culprit_correct, "
    "motive_correct, evidence_points, score, scoring_version, created_at) "
    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
)
INSERT_EVIDENCE = (
    "INSERT INTO accusation_evidence (game_id, evidence_id, position, pertinent) "
    "VALUES (?, ?, ?, ?)"
)
INSERT_TURN = (
    "INSERT INTO interrogation_turns "
    "(game_id, suspect_id, turn_index, player_message, suspect_reply, created_at) "
    "VALUES (?, ?, ?, ?, ?, ?)"
)
FACT_JSON_ACCESS = re.compile(
    r"json_extract\(\s*(?:\w+\.)?fact_json\s*,\s*'\$\.(?:location_key|subject_key)'\s*\)",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------- helpers
def _h() -> Any:
    """`tests/unit/_accusation_helpers.py` (shared with the unit tests)."""
    if str(UNIT_DIR) not in sys.path:
        sys.path.append(str(UNIT_DIR))
    return importlib.import_module("_accusation_helpers")


def _attr(module_name: str, name: str) -> Any:
    module = importlib.import_module(module_name)
    if not hasattr(module, name):
        pytest.fail(f"{module_name}.{name} does not exist yet (Red phase)")
    return getattr(module, name)


def _mod() -> Any:
    return importlib.import_module("app.infra.sqlite_repository")


def _open_repo(path: Path) -> Any:
    return _mod().SqliteCaseRepository(str(path))


def _db_ids(repo: Any, db_path: Path, game_id: str, case: Any) -> SimpleNamespace:
    """Canonical key -> public id the repository assigned (display order = canonical order)."""
    public = repo.get_public_case(game_id)
    raw = sqlite3.connect(str(db_path))
    try:
        evidence = [
            row[0]
            for row in raw.execute(
                "SELECT id FROM evidence_public WHERE game_id = ? ORDER BY display_order",
                (game_id,),
            )
        ]
    finally:
        raw.close()
    return SimpleNamespace(
        suspects={
            s.public.key: p["id"]
            for s, p in zip(case.suspects, public["suspects"], strict=True)
        },
        locations={
            loc.key: p["id"] for loc, p in zip(case.locations, public["locations"], strict=True)
        },
        evidence={e.key: i for e, i in zip(case.evidence, evidence, strict=True)},
    )


def _new_game(repo: Any, db_path: Path, seed: int) -> SimpleNamespace:
    case = _h().unit_case(seed)
    models = importlib.import_module("app.domain.models")
    texts = models.NarrativeTexts(
        victim=case.victim.base_description,
        item=case.stolen_item.base_description,
        locations=tuple((loc.key, loc.base_description) for loc in case.locations),
        suspects=tuple((s.public.key, s.public.base_description) for s in case.suspects),
        evidence=tuple((e.key, e.base_text) for e in case.evidence),
    )
    approved = models.ApprovedCase(facts=case, texts=texts, origin="template")
    game_id = repo.save_new_case(approved, seed=seed, model_id=None, attempts=1)
    return SimpleNamespace(id=game_id, case=case, ids=_db_ids(repo, db_path, game_id, case))


def _evaluate(game: SimpleNamespace, accusation: Any) -> Any:
    basis = _h().expected_basis(game.case, game.ids)
    return importlib.import_module("app.domain.scoring").evaluate(basis, accusation)


def _accuse(repo: Any, game: SimpleNamespace, **kwargs: Any) -> tuple[Any, Any]:
    accusation = _h().make_accusation(game.case, game.ids, **kwargs)
    evaluation = _evaluate(game, accusation)
    repo.save_accusation(game.id, accusation, evaluation, NOW)
    return accusation, evaluation


def _suspect(game: SimpleNamespace, index: int = 0) -> str:
    return game.ids.suspects[game.case.suspects[index].public.key]


def _location(game: SimpleNamespace, index: int) -> str:
    return game.ids.locations[game.case.locations[index].key]


def _count(conn: sqlite3.Connection, table: str) -> int:
    return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def _pragma_version(path: Path) -> int:
    raw = sqlite3.connect(str(path))
    try:
        return raw.execute("PRAGMA user_version").fetchone()[0]
    finally:
        raw.close()


def _user_objects(path: Path) -> set[tuple[str, str]]:
    raw = sqlite3.connect(str(path))
    try:
        rows = raw.execute(
            "SELECT type, name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"
        ).fetchall()
    finally:
        raw.close()
    return {(row[0], row[1]) for row in rows}


def _snapshot(path: Path, tables: tuple[str, ...]) -> dict[str, list[tuple[Any, ...]]]:
    raw = sqlite3.connect(str(path))
    try:
        return {t: raw.execute(f"SELECT * FROM {t} ORDER BY rowid").fetchall() for t in tables}
    finally:
        raw.close()


def _make_old_db(path: Path, source: Path, version: int) -> tuple[str, ...]:
    """A true v1 or v2 database (only its schema scripts) filled with the rows of `source`.

    Returns the tables it holds.
    """
    folder = Path(_mod().__file__).parent
    tables = S1_TABLES + (("interrogation_turns",) if version == 2 else ())
    raw = sqlite3.connect(str(path), isolation_level=None)
    try:
        for name in ("schema.sql", "schema_v2.sql")[:version]:
            raw.executescript((folder / name).read_text(encoding="utf-8"))
        assert raw.execute("PRAGMA user_version").fetchone()[0] == version
        raw.execute("ATTACH DATABASE ? AS src", (str(source),))
        raw.execute("PRAGMA foreign_keys = ON")
        raw.execute("BEGIN")
        for table in tables:
            raw.execute(f"INSERT INTO main.{table} SELECT * FROM src.{table}")
        raw.execute("COMMIT")
        raw.execute("DETACH DATABASE src")
    finally:
        raw.close()
    return tables


def _spy_statements(
    monkeypatch: pytest.MonkeyPatch, reads: set[tuple[str, str]] | None = None
) -> list[str]:
    """Record the SQL (and, if asked, the columns read) of every connection the repo opens."""
    statements: list[str] = []
    real_connect = sqlite3.connect

    def authorizer(action: int, arg1: Any, arg2: Any, _db: Any, _source: Any) -> int:
        if reads is not None and action == sqlite3.SQLITE_READ:
            reads.add((arg1, arg2))
        return sqlite3.SQLITE_OK

    def spy_connect(*args: Any, **kwargs: Any) -> sqlite3.Connection:
        connection = real_connect(*args, **kwargs)
        connection.set_trace_callback(statements.append)
        connection.set_authorizer(authorizer)
        return connection

    monkeypatch.setattr(_mod().sqlite3, "connect", spy_connect)
    return statements


# ---------------------------------------------------------------------------- fixtures
@pytest.fixture
def game(repo: Any, db_path: Path) -> SimpleNamespace:
    return _new_game(repo, db_path, SEEDS[0])


@pytest.fixture
def other(repo: Any, db_path: Path) -> SimpleNamespace:
    return _new_game(repo, db_path, SEEDS[1])


# ---------------------------------------------------------------------------- ports
def test_s3_ac2_ports_define_the_conflict_and_the_repository_protocol() -> None:
    conflict = _attr("app.domain.ports", "AccusationConflict")
    protocol = _attr("app.domain.ports", "AccusationRepository")

    assert issubclass(conflict, Exception)
    assert not issubclass(conflict, sqlite3.Error)
    assert {
        "save_accusation",
        "get_accusation",
        "save_feedback",
        "get_feedback",
        "load_evaluation_basis",
    } <= set(dir(protocol))


# ---------------------------------------------------------------------------- migration
def test_s3_ac2_fresh_database_migrates_to_version_3(
    repo: Any, db_path: Path, conn: sqlite3.Connection
) -> None:
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 4
    objects = _user_objects(db_path)
    for table in V3_TABLES:
        assert ("table", table) in objects
    for trigger in V3_TRIGGERS:
        assert ("trigger", trigger) in objects
    assert ("table", "interrogation_turns") in objects
    assert ("table", "games") in objects


@pytest.mark.parametrize("version", [1, 2])
def test_s3_ac20_old_databases_migrate_to_3_keeping_their_data(
    repo: Any,
    game: SimpleNamespace,
    other: SimpleNamespace,
    db_path: Path,
    tmp_path: Path,
    version: int,
) -> None:
    repo.inspect_location(game.id, _location(game, 0))
    repo.append_turn(game.id, _suspect(game), 0, "¿Dónde estaba?", "En la oficina.", NOW)
    old_path = tmp_path / f"v{version}.db"
    tables = _make_old_db(old_path, db_path, version)
    assert ("table", "accusations") not in _user_objects(old_path)
    before = _snapshot(old_path, tables)
    assert len(before["games"]) == 2

    migrated = _open_repo(old_path)

    assert _pragma_version(old_path) == 4
    for table in V3_TABLES:
        assert ("table", table) in _user_objects(old_path)
    assert _snapshot(old_path, tables) == before
    for item in (game, other):
        assert migrated.get_public_case(item.id) == repo.get_public_case(item.id)
        assert migrated.load_evaluation_basis(item.id) == repo.load_evaluation_basis(item.id)
        assert migrated.get_accusation(item.id) is None
    # the migrated game can be accused and then it is closed
    accusation = _h().make_accusation(other.case, other.ids)
    migrated.save_accusation(other.id, accusation, _evaluate(other, accusation), NOW)
    assert migrated.get_accusation(other.id) is not None
    # The repository translates the trigger abort 'game is closed' into the domain `GameClosed`.
    with pytest.raises(_attr("app.domain.accusation", "GameClosed")):
        migrated.inspect_location(other.id, _location(other, 0))


def test_s3_ac20_reopening_a_v3_database_changes_nothing(
    repo: Any, game: SimpleNamespace, db_path: Path
) -> None:
    _accuse(repo, game)
    before_objects = _user_objects(db_path)
    before_rows = _snapshot(db_path, S1_TABLES + V3_TABLES)

    reopened = _open_repo(db_path)

    assert _pragma_version(db_path) == 4
    assert _user_objects(db_path) == before_objects
    assert _snapshot(db_path, S1_TABLES + V3_TABLES) == before_rows
    assert reopened.get_accusation(game.id) == repo.get_accusation(game.id)


@pytest.mark.parametrize("version", [5, 99])
def test_s3_ac20_newer_schema_version_is_a_controlled_startup_error(
    tmp_path: Path, version: int
) -> None:
    path = tmp_path / "future.db"
    raw = sqlite3.connect(str(path))
    raw.execute(f"PRAGMA user_version = {version}")
    raw.close()
    error_type = _attr("app.infra.sqlite_repository", "UnsupportedSchemaVersion")

    with pytest.raises(error_type) as excinfo:
        _open_repo(path)

    assert not isinstance(excinfo.value, sqlite3.Error)
    assert _pragma_version(path) == version
    assert _user_objects(path) == set()


def test_s3_ac20_failed_v3_migration_rolls_back_completely(
    repo: Any, game: SimpleNamespace, db_path: Path, tmp_path: Path
) -> None:
    """A failure half-way through schema_v3.sql leaves the v2 database exactly as it was."""
    old_path = tmp_path / "v2-broken.db"
    tables = _make_old_db(old_path, db_path, 2)
    raw = sqlite3.connect(str(old_path))
    # decoys named like the v3 triggers (plan section 5): CREATE TRIGGER fails after the tables
    for name in ("accusations_no_update", "accusations_no_delete", "inspections_closed"):
        raw.execute(f"CREATE TRIGGER {name} BEFORE DELETE ON games BEGIN SELECT 1; END")
    raw.commit()
    raw.close()
    before_objects = _user_objects(old_path)
    before_rows = _snapshot(old_path, tables)

    with pytest.raises(sqlite3.Error):
        _open_repo(old_path)

    assert _pragma_version(old_path) == 2
    assert ("table", "accusations") not in _user_objects(old_path)
    assert _user_objects(old_path) == before_objects
    assert _snapshot(old_path, tables) == before_rows


# ---------------------------------------------------------------------------- save / get
def test_s3_ac2_an_accusation_round_trips_for_50_seeds(repo: Any, db_path: Path) -> None:
    h = _h()
    scoring = importlib.import_module("app.domain.scoring")
    for index, seed in enumerate(SEEDS):
        item = _new_game(repo, db_path, seed)
        pertinent, other_keys = h.pertinent_keys(item.case), h.other_keys(item.case)
        keys = [*pertinent[: 1 + index % 3], other_keys[index % len(other_keys)]]
        if index % 2:
            keys.reverse()
        accusation, evaluation = _accuse(
            repo,
            item,
            accused=None if index % 3 == 0 else h.innocent_keys(item.case)[index % 2],
            motive_id=item.case.solution.motive_id if index % 4 else h.wrong_motive_id(item.case),
            evidence=keys,
        )

        saved = repo.get_accusation(item.id)

        expected = scoring.SavedAccusation(
            accusation=accusation, evaluation=evaluation, created_at=NOW
        )
        assert saved == expected, seed


def test_s3_ac2_one_accusation_is_one_row_plus_one_row_per_cited_evidence(
    repo: Any, game: SimpleNamespace, conn: sqlite3.Connection
) -> None:
    h = _h()
    first, second, _ = h.pertinent_keys(game.case)
    exculpatory = h.other_keys(game.case)[0]
    accused = h.innocent_keys(game.case)[0]
    accusation, evaluation = _accuse(
        repo, game, accused=accused, evidence=[exculpatory, second, first]
    )

    row = conn.execute("SELECT * FROM accusations").fetchall()
    evidence = conn.execute(
        "SELECT game_id, evidence_id, position, pertinent FROM accusation_evidence "
        "ORDER BY position"
    ).fetchall()

    assert row == [
        (
            game.id,
            game.ids.suspects[accused],
            game.case.solution.motive_id,
            accusation.reasoning,
            0,
            1,
            evaluation.evidence_points,
            evaluation.score,
            "s3-score-1",
            NOW,
        )
    ]
    ids = game.ids.evidence
    assert evidence == [
        (game.id, ids[exculpatory], 0, 0),
        (game.id, ids[second], 1, 1),
        (game.id, ids[first], 2, 1),
    ]
    assert evaluation.score == 0 + 30 + 20


def test_s3_ac14_get_accusation_is_none_when_open_or_unknown(
    repo: Any, game: SimpleNamespace, other: SimpleNamespace
) -> None:
    _accuse(repo, game)

    assert repo.get_accusation(other.id) is None
    assert repo.get_accusation("no-such-game") is None
    assert repo.get_accusation(game.id) is not None


def test_s3_ac4_a_second_accusation_raises_conflict_and_changes_nothing(
    repo: Any, game: SimpleNamespace, conn: sqlite3.Connection
) -> None:
    conflict = _attr("app.domain.ports", "AccusationConflict")
    first, _ = _accuse(repo, game)
    saved = repo.get_accusation(game.id)
    other_keys = _h().other_keys(game.case)
    second = _h().make_accusation(
        game.case, game.ids, accused=_h().innocent_keys(game.case)[0], evidence=other_keys
    )

    with pytest.raises(conflict) as excinfo:
        repo.save_accusation(game.id, second, _evaluate(game, second), "otra hora")

    assert not isinstance(excinfo.value, sqlite3.Error)
    assert repo.get_accusation(game.id) == saved
    assert saved.accusation == first
    assert _count(conn, "accusations") == 1
    assert _count(conn, "accusation_evidence") == len(first.evidence_ids)


def test_s3_ac24_concurrent_accusations_of_one_game_yield_one_winner(
    repo: Any, game: SimpleNamespace, db_path: Path, conn: sqlite3.Connection
) -> None:
    conflict = _attr("app.domain.ports", "AccusationConflict")
    repos = [_open_repo(db_path), _open_repo(db_path)]
    accusations = [
        _h().make_accusation(game.case, game.ids, accused=key)
        for key in (game.case.solution.culprit_key, _h().innocent_keys(game.case)[0])
    ]
    barrier = threading.Barrier(2)
    outcomes: list[str] = []

    def work(slot: int) -> None:
        barrier.wait()
        accusation = accusations[slot]
        try:
            repos[slot].save_accusation(game.id, accusation, _evaluate(game, accusation), NOW)
            outcomes.append("ok")
        except conflict:
            outcomes.append("conflict")
        except Exception as exc:
            outcomes.append(f"unexpected {type(exc).__name__}")

    threads = [threading.Thread(target=work, args=(slot,)) for slot in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert sorted(outcomes) == ["conflict", "ok"]
    assert _count(conn, "accusations") == 1
    winner = repo.get_accusation(game.id)
    assert winner is not None
    assert winner.accusation in accusations
    assert _count(conn, "accusation_evidence") == len(winner.accusation.evidence_ids)


# ---------------------------------------------------------------------------- atomicity
def test_s3_ac2_an_evidence_of_another_game_aborts_the_whole_accusation(
    repo: Any, game: SimpleNamespace, other: SimpleNamespace, conn: sqlite3.Connection
) -> None:
    conflict = _attr("app.domain.ports", "AccusationConflict")
    own = game.ids.evidence[_h().pertinent_keys(game.case)[0]]
    foreign = other.ids.evidence[_h().pertinent_keys(other.case)[0]]
    valid = _h().make_accusation(game.case, game.ids, evidence=[_h().pertinent_keys(game.case)[0]])
    broken = valid.model_copy(update={"evidence_ids": (own, foreign)})
    evaluation = _evaluate(game, valid)

    with pytest.raises(sqlite3.IntegrityError) as excinfo:
        repo.save_accusation(game.id, broken, evaluation, NOW)

    assert not isinstance(excinfo.value, conflict)
    assert _count(conn, "accusations") == 0
    assert _count(conn, "accusation_evidence") == 0
    assert repo.get_accusation(game.id) is None
    # the game is still open and the repository still usable
    repo.inspect_location(game.id, _location(game, 0))
    repo.save_accusation(game.id, valid, _evaluate(game, valid), NOW)
    assert repo.get_accusation(game.id) is not None


def test_s3_ac2_a_duplicated_evidence_is_an_integrity_error_not_a_conflict(
    repo: Any, game: SimpleNamespace, conn: sqlite3.Connection
) -> None:
    conflict = _attr("app.domain.ports", "AccusationConflict")
    key = _h().pertinent_keys(game.case)[0]
    valid = _h().make_accusation(game.case, game.ids, evidence=[key])
    twice = valid.model_copy(update={"evidence_ids": (game.ids.evidence[key],) * 2})
    evaluation = _evaluate(game, valid)

    with pytest.raises(sqlite3.IntegrityError) as excinfo:
        repo.save_accusation(game.id, twice, evaluation, NOW)

    assert not isinstance(excinfo.value, conflict)
    assert _count(conn, "accusations") == 0
    assert _count(conn, "accusation_evidence") == 0


def test_s3_ac2_a_suspect_of_another_game_or_an_unknown_game_is_rejected(
    repo: Any, game: SimpleNamespace, other: SimpleNamespace, conn: sqlite3.Connection
) -> None:
    valid = _h().make_accusation(game.case, game.ids)
    evaluation = _evaluate(game, valid)
    foreign_suspect = valid.model_copy(update={"suspect_id": _suspect(other)})

    with pytest.raises(sqlite3.IntegrityError):
        repo.save_accusation(game.id, foreign_suspect, evaluation, NOW)
    with pytest.raises(sqlite3.IntegrityError):
        repo.save_accusation("no-such-game", valid, evaluation, NOW)

    assert _count(conn, "accusations") == 0
    assert _count(conn, "accusation_evidence") == 0


# ---------------------------------------------------------------------------- CHECK and FK
@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("reasoning", ""),
        ("reasoning", "r" * 1001),
        ("culprit_correct", 2),
        ("motive_correct", -1),
        ("evidence_points", 15),
        ("evidence_points", 40),
        ("score", 101),
        ("score", -1),
    ],
)
def test_s3_ac2_check_constraints_reject_out_of_range_values(
    repo: Any, game: SimpleNamespace, conn: sqlite3.Connection, column: str, value: Any
) -> None:
    row = {
        "game_id": game.id,
        "accused_suspect_id": _suspect(game),
        "motive_id": "revenge",
        "reasoning": "Razonamiento.",
        "culprit_correct": 1,
        "motive_correct": 1,
        "evidence_points": 30,
        "score": 100,
        "scoring_version": "s3-score-1",
        "created_at": NOW,
    }
    row[column] = value
    params = tuple(row.values())

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(INSERT_ACCUSATION, params)
    conn.rollback()

    assert _count(conn, "accusations") == 0


def test_s3_ac2_check_constraints_accept_the_exact_limits(
    repo: Any, game: SimpleNamespace, conn: sqlite3.Connection
) -> None:
    conn.execute(
        INSERT_ACCUSATION,
        (game.id, _suspect(game), "revenge", "é" * 1000, 1, 1, 30, 100, "s3-score-1", NOW),
    )
    conn.commit()

    assert _count(conn, "accusations") == 1


@pytest.mark.parametrize(
    ("culprit", "motive", "evidence_points", "score"),
    [
        (1, 1, 30, 99),  # one point short
        (0, 0, 0, 1),  # a point out of nowhere
        (1, 0, 10, 40),  # the evidence points were not added
        (0, 1, 30, 100),  # the score of a correct culprit with a wrong one
        (1, 1, 30, 60),  # a wrong culprit's total on a fully correct row
    ],
)
def test_s3_ac2_a_score_that_is_not_the_sum_of_its_components_is_rejected(
    repo: Any,
    game: SimpleNamespace,
    conn: sqlite3.Connection,
    culprit: int,
    motive: int,
    evidence_points: int,
    score: int,
) -> None:
    assert score != 40 * culprit + 30 * motive + evidence_points  # the row is incoherent
    row = (
        game.id, _suspect(game), "revenge", "Razonamiento.", culprit, motive, evidence_points,
        score, "s3-score-1", NOW,
    )  # fmt: skip

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(INSERT_ACCUSATION, row)
    conn.rollback()

    assert _count(conn, "accusations") == 0


@pytest.mark.parametrize(
    ("culprit", "motive", "evidence_points"),
    [(0, 0, 0), (1, 0, 0), (0, 1, 20), (1, 0, 10), (0, 0, 30), (1, 1, 30)],
)
def test_s3_ac2_a_coherent_score_is_inserted(
    repo: Any,
    game: SimpleNamespace,
    conn: sqlite3.Connection,
    culprit: int,
    motive: int,
    evidence_points: int,
) -> None:
    score = 40 * culprit + 30 * motive + evidence_points
    row = (
        game.id, _suspect(game), "revenge", "Razonamiento.", culprit, motive, evidence_points,
        score, "s3-score-1", NOW,
    )  # fmt: skip

    conn.execute(INSERT_ACCUSATION, row)

    assert _count(conn, "accusations") == 1
    conn.rollback()  # the primary key allows one row per game: each case starts clean


def test_s3_ac2_evidence_rows_reject_a_bad_position_a_taken_position_and_a_foreign_evidence(
    repo: Any, game: SimpleNamespace, other: SimpleNamespace, conn: sqlite3.Connection
) -> None:
    keys = _h().pertinent_keys(game.case)
    _accuse(repo, game, evidence=keys[:1])
    free = game.ids.evidence[keys[1]]
    foreign = other.ids.evidence[_h().pertinent_keys(other.case)[0]]
    rows = [
        (game.id, free, 5, 1),  # position out of 0..4
        (game.id, free, 0, 1),  # position 0 is taken
        (game.id, free, 1, 2),  # pertinent not in (0, 1)
        (game.id, foreign, 1, 1),  # evidence of another game
    ]

    for row in rows:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(INSERT_EVIDENCE, row)
        conn.rollback()

    assert _count(conn, "accusation_evidence") == 1


# ---------------------------------------------------------------------------- immutability
ACCUSATION_COLUMNS = (
    "game_id",
    "accused_suspect_id",
    "motive_id",
    "reasoning",
    "culprit_correct",
    "motive_correct",
    "evidence_points",
    "score",
    "scoring_version",
    "created_at",
)
EVIDENCE_COLUMNS = ("game_id", "evidence_id", "position", "pertinent")
FEEDBACK_COLUMNS = ("game_id", "text", "prompt_version", "created_at")


@pytest.mark.parametrize(
    ("table", "columns"),
    [
        ("accusations", ACCUSATION_COLUMNS),
        ("accusation_evidence", EVIDENCE_COLUMNS),
        ("accusation_feedback", FEEDBACK_COLUMNS),
    ],
)
def test_s3_ac4_update_and_delete_are_rejected_in_the_three_tables(
    repo: Any,
    game: SimpleNamespace,
    conn: sqlite3.Connection,
    table: str,
    columns: tuple[str, ...],
) -> None:
    _accuse(repo, game)
    repo.save_feedback(game.id, "Buen trabajo.", "accusation_feedback.v1", NOW)
    before = conn.execute(f"SELECT * FROM {table} ORDER BY rowid").fetchall()
    assert before

    for column in columns:
        with pytest.raises(sqlite3.IntegrityError, match="accusation is immutable"):
            conn.execute(f"UPDATE {table} SET {column} = {column}")
        conn.rollback()
    with pytest.raises(sqlite3.IntegrityError, match="accusation is immutable"):
        conn.execute(f"DELETE FROM {table}")
    conn.rollback()

    assert conn.execute(f"SELECT * FROM {table} ORDER BY rowid").fetchall() == before


# ---------------------------------------------------------------------------- feedback
def test_s3_ac14_feedback_is_saved_once_and_read_back(
    repo: Any, game: SimpleNamespace, conn: sqlite3.Connection
) -> None:
    _accuse(repo, game)
    assert repo.get_feedback(game.id) is None

    repo.save_feedback(game.id, "Tu análisis fue sólido.", "accusation_feedback.v1", NOW)

    assert repo.get_feedback(game.id) == "Tu análisis fue sólido."
    assert conn.execute("SELECT * FROM accusation_feedback").fetchall() == [
        (game.id, "Tu análisis fue sólido.", "accusation_feedback.v1", NOW)
    ]
    with pytest.raises(sqlite3.IntegrityError):
        repo.save_feedback(game.id, "Otro texto.", "accusation_feedback.v1", "otra hora")
    assert repo.get_feedback(game.id) == "Tu análisis fue sólido."
    assert _count(conn, "accusation_feedback") == 1


def test_s3_ac13_feedback_without_an_accusation_is_rejected(
    repo: Any, game: SimpleNamespace, conn: sqlite3.Connection
) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        repo.save_feedback(game.id, "Texto.", "accusation_feedback.v1", NOW)
    with pytest.raises(sqlite3.IntegrityError):
        repo.save_feedback("no-such-game", "Texto.", "accusation_feedback.v1", NOW)

    assert _count(conn, "accusation_feedback") == 0
    assert repo.get_feedback(game.id) is None
    assert repo.get_feedback("no-such-game") is None


@pytest.mark.parametrize("text", ["", "t" * 1201])
def test_s3_ac14_feedback_length_checks_reject_out_of_range_texts(
    repo: Any, game: SimpleNamespace, conn: sqlite3.Connection, text: str
) -> None:
    _accuse(repo, game)

    with pytest.raises(sqlite3.IntegrityError):
        repo.save_feedback(game.id, text, "accusation_feedback.v1", NOW)

    assert _count(conn, "accusation_feedback") == 0
    repo.save_feedback(game.id, "t" * 1200, "accusation_feedback.v1", NOW)  # still usable
    assert len(repo.get_feedback(game.id) or "") == 1200


def test_s3_ac13_a_missing_feedback_does_not_touch_the_accusation(
    repo: Any, game: SimpleNamespace
) -> None:
    accusation, evaluation = _accuse(repo, game)

    saved = repo.get_accusation(game.id)

    assert saved is not None
    assert (saved.accusation, saved.evaluation) == (accusation, evaluation)
    assert repo.get_feedback(game.id) is None


# ---------------------------------------------------------------------------- closing triggers
def test_s3_ac19_inspecting_after_the_close_aborts_even_for_an_inspected_location(
    repo: Any, game: SimpleNamespace, other: SimpleNamespace, conn: sqlite3.Connection
) -> None:
    game_closed = _attr("app.domain.accusation", "GameClosed")
    repo.inspect_location(game.id, _location(game, 0))
    inspected = conn.execute("SELECT * FROM location_inspections").fetchall()
    _accuse(repo, game)
    new_location = _location(game, 1)
    inspected_location = _location(game, 0)

    # Defense in depth: the repository turns the trigger abort into `GameClosed` (not a 500).
    with pytest.raises(game_closed):
        repo.inspect_location(game.id, new_location)
    with pytest.raises(game_closed):
        repo.inspect_location(game.id, inspected_location)  # INSERT OR IGNORE case

    assert conn.execute("SELECT * FROM location_inspections").fetchall() == inspected
    assert repo.inspect_location(other.id, _location(other, 0))  # another game is unaffected


def test_s3_ac19_appending_a_turn_after_the_close_aborts(
    repo: Any, game: SimpleNamespace, other: SimpleNamespace, conn: sqlite3.Connection
) -> None:
    repo.append_turn(game.id, _suspect(game), 0, "pregunta", "respuesta", NOW)
    turn_conflict = _attr("app.domain.ports", "TurnConflict")
    _accuse(repo, game)

    game_closed = _attr("app.domain.accusation", "GameClosed")
    suspect = _suspect(game)
    for index in (1, 0):  # a free slot and an already taken slot: the close wins in both
        # The repository translates the trigger abort into `GameClosed` (not IntegrityError).
        with pytest.raises(game_closed) as excinfo:
            repo.append_turn(game.id, suspect, index, "otra", "otra respuesta", NOW)
        assert not isinstance(excinfo.value, turn_conflict)

    assert _count(conn, "interrogation_turns") == 1
    repo.append_turn(other.id, _suspect(other), 0, "pregunta", "respuesta", NOW)  # unaffected
    assert _count(conn, "interrogation_turns") == 2


def test_s3_ac19_raw_inserts_after_the_close_abort_in_the_database_itself(
    repo: Any, game: SimpleNamespace, conn: sqlite3.Connection
) -> None:
    _accuse(repo, game)
    inspection_params = (game.id, _location(game, 2), NOW)
    turn_params = (game.id, _suspect(game), 0, "m", "r", NOW)

    with pytest.raises(sqlite3.IntegrityError, match="game is closed"):
        conn.execute(
            "INSERT INTO location_inspections (game_id, location_id, inspected_at) "
            "VALUES (?, ?, ?)",
            inspection_params,
        )
    conn.rollback()
    with pytest.raises(sqlite3.IntegrityError, match="game is closed"):
        conn.execute(INSERT_TURN, turn_params)
    conn.rollback()

    assert _count(conn, "location_inspections") == 0
    assert _count(conn, "interrogation_turns") == 0


def test_s3_ac19_reads_keep_working_and_return_the_same_after_the_close(
    repo: Any, game: SimpleNamespace
) -> None:
    repo.inspect_location(game.id, _location(game, 0))
    repo.append_turn(game.id, _suspect(game), 0, "pregunta", "respuesta", NOW)

    def reads() -> tuple[Any, ...]:
        # `closed` is the one additive public field (S3-D-9) that must flip: compared apart below.
        public = {k: v for k, v in repo.get_public_case(game.id).items() if k != "closed"}
        return (
            public,
            repo.list_discovered_evidence(game.id),
            repo.list_turns(game.id, _suspect(game)),
            repo.load_interrogation_dossier(game.id),
            repo.load_evaluation_basis(game.id),
        )

    before = reads()
    assert repo.get_public_case(game.id)["closed"] is False
    _accuse(repo, game)

    assert repo.get_public_case(game.id)["closed"] is True
    assert reads() == before
    assert before[1]  # the evidence discovered before the close is still listed


def test_s3_ac20_closing_a_game_adds_only_accusation_rows(
    repo: Any, game: SimpleNamespace, other: SimpleNamespace, db_path: Path
) -> None:
    repo.inspect_location(game.id, _location(game, 0))
    repo.append_turn(game.id, _suspect(game), 0, "pregunta", "respuesta", NOW)
    unchanged = (*S1_TABLES, "interrogation_turns")
    before = _snapshot(db_path, unchanged)

    _accuse(repo, game)
    repo.save_feedback(game.id, "Texto.", "accusation_feedback.v1", NOW)

    assert _snapshot(db_path, unchanged) == before
    assert repo.get_accusation(other.id) is None


# ---------------------------------------------------------------------------- evaluation basis
def test_s3_ac20_basis_equals_the_canonical_expectation_for_50_seeds(
    repo: Any, db_path: Path
) -> None:
    domain = importlib.import_module("app.domain.accusation")
    for index, seed in enumerate(SEEDS):
        item = _new_game(repo, db_path, seed)
        inspected = [loc.key for loc in item.case.locations[: index % 5]]
        for key in inspected:
            repo.inspect_location(item.id, item.ids.locations[key])

        basis = repo.load_evaluation_basis(item.id)

        assert isinstance(basis, domain.EvaluationBasis)
        assert basis == _h().expected_basis(item.case, item.ids, inspected), seed


def test_s3_ac20_basis_of_an_unknown_game_is_none(repo: Any, game: SimpleNamespace) -> None:
    assert repo.load_evaluation_basis("no-such-game") is None


def test_s3_ac20_basis_marks_exactly_three_pertinent_evidences(
    repo: Any, game: SimpleNamespace
) -> None:
    basis = repo.load_evaluation_basis(game.id)

    assert basis is not None
    assert {e.id for e in basis.evidence if e.pertinent} == {
        game.ids.evidence[key] for key in _h().pertinent_keys(game.case)
    }
    assert not any(e.discovered for e in basis.evidence)
    assert basis.culprit_id == game.ids.suspects[game.case.solution.culprit_key]


def test_s3_ac20_basis_sql_never_reads_the_seed_or_the_private_suspect_data(
    repo: Any, game: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    reads: set[tuple[str, str]] = set()
    statements = _spy_statements(monkeypatch, reads)

    basis = repo.load_evaluation_basis(game.id)

    assert basis is not None
    # runtime column access reported by SQLite itself (authorizer)
    assert ("case_solution", "seed") not in reads
    assert {table for table, _ in reads if table == "suspect_private"} == set()
    solution_columns = {col for table, col in reads if table == "case_solution"}
    assert {"culprit_suspect_id", "motive_id", "method_text", "motive_text"} <= solution_columns
    assert "timeline_json" in solution_columns
    evidence_columns = {col for table, col in reads if table == "evidence_private"}
    assert evidence_columns <= {
        "game_id",
        "evidence_id",
        "stance",
        "subject_suspect_id",
        "fact_json",
    }
    # textual check of the executed statements
    sql = "\n".join(statements)
    assert "seed" not in sql.lower()
    assert "suspect_private" not in sql.lower()
    private = [s for s in statements if "evidence_private" in s.lower()]
    assert private
    for statement in private:
        assert "fact_json" not in FACT_JSON_ACCESS.sub("", statement).lower()
    assert "$.location_key" in sql
    assert "$.subject_key" in sql
