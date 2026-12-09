"""Persistence of the interrogation (slice 2, task S2-T5; plan sections 2.1 and 5).

Spec refs: S2-AC-16, S2-AC-22..S2-AC-25, S2-AC-27..S2-AC-29; S2-D-1, S2-D-7.

ASSUMED CONTRACT (for the developer). Everything lives in `app.infra.sqlite_repository`:

    class UnsupportedSchemaVersion(RuntimeError)
        # raised by `SqliteCaseRepository(path)` when PRAGMA user_version > 2; it must not be a
        # sqlite3.Error and must leave the file untouched.
    class TurnConflict(Exception)
        # `append_turn` found the primary key (game, suspect, index) already taken.

    repo.load_interrogation_dossier(game_id) -> InterrogationDossier | None
        # None for an unknown game. Field by field it equals the dossier of the canonical case
        # (`dossier_data` of the tests/unit helpers) with the random UUIDs the repository assigned.
        # Columns it may read of the solution: only `case_solution.culprit_suspect_id`; of
        # `evidence_private` only `json_extract(fact_json, '$.location_key')`.
    repo.list_turns(game_id, suspect_id) -> tuple[Turn, ...]
        # ordered by index; empty tuple when there are none; the SQL filters by both ids.
    repo.append_turn(game_id, suspect_id, expected_index, player_message, suspect_reply,
                     created_at) -> None
        # `created_at` is an ISO-8601 str. One INSERT (one row = one turn) inside BEGIN IMMEDIATE
        # with `turn_index = expected_index`. A primary-key clash raises `TurnConflict` and
        # overwrites nothing. Any other violation (CHECK, foreign key) propagates the original
        # `sqlite3.IntegrityError`, unwrapped, as `save_new_case` does in S1.

Schema (plan section 5): table `interrogation_turns`, triggers `turns_no_update` and
`turns_no_delete` (RAISE(ABORT)), `user_version = 2`; v0 -> schema.sql + schema_v2.sql,
v1 -> schema_v2.sql, v2 -> nothing, > 2 -> controlled startup error. Each script is atomic.

Why the SQL of the dossier is inspected with `set_authorizer` + `set_trace_callback` on the
connection the repository opens (spy on `sqlite3.connect`): the authorizer reports every column
SQLite actually reads, even through `SELECT *`, joins or views, so it proves "does not read
seed/method_*/motive_*/timeline_json" at runtime and is independent of how the developer splits
the SQL into helpers. A source-code scan would be defeated by string building. The trace adds a
textual check of the statements and of the `json_extract` path.
"""

from __future__ import annotations

import functools
import importlib
import importlib.util
import sqlite3
import threading
from pathlib import Path
from typing import Any

import pytest

NOW = "2026-12-07T10:00:00+00:00"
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
INSERT_TURN = (
    "INSERT INTO interrogation_turns "
    "(game_id, suspect_id, turn_index, player_message, suspect_reply, created_at) "
    "VALUES (?, ?, ?, ?, ?, ?)"
)
FORBIDDEN_SQL_WORDS = ("seed", "timeline", "method_", "motive_")


# ---------------------------------------------------------------------------- helpers
@functools.cache
def _helpers() -> Any:
    """The unit helpers (`tests/unit/_interrogation_helpers.py`), loaded by path."""
    path = Path(__file__).resolve().parents[1] / "unit" / "_interrogation_helpers.py"
    spec = importlib.util.spec_from_file_location("_interrogation_helpers_it", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _mod() -> Any:
    return importlib.import_module("app.infra.sqlite_repository")


def _attr(name: str) -> Any:
    module = _mod()
    if not hasattr(module, name):
        pytest.fail(f"app.infra.sqlite_repository.{name} does not exist yet (Red phase)")
    return getattr(module, name)


def _open_repo(path: Path) -> Any:
    return _mod().SqliteCaseRepository(str(path))


def _turn(index: int, message: str, reply: str) -> Any:
    domain = importlib.import_module("app.domain.interrogation")
    return domain.Turn(index=index, player_message=message, suspect_reply=reply)


def _save(repo: Any, seed: int) -> tuple[str, Any]:
    """Persist the canonical case of `seed` with its base texts; return (game_id, case)."""
    case = _helpers().generate_case(seed)
    models = importlib.import_module("app.domain.models")
    texts = models.NarrativeTexts(
        victim=case.victim.base_description,
        item=case.stolen_item.base_description,
        locations=tuple((loc.key, loc.base_description) for loc in case.locations),
        suspects=tuple((s.public.key, s.public.base_description) for s in case.suspects),
        evidence=tuple((e.key, e.base_text) for e in case.evidence),
    )
    approved = models.ApprovedCase(facts=case, texts=texts, origin="template")
    return repo.save_new_case(approved, seed=seed, model_id=None, attempts=1), case


def _suspect_ids(repo: Any, game_id: str) -> list[str]:
    return [s["id"] for s in repo.get_public_case(game_id)["suspects"]]


def _append(repo: Any, game_id: str, suspect_id: str, index: int, tag: str = "x") -> None:
    repo.append_turn(game_id, suspect_id, index, f"pregunta {tag}{index}", f"respuesta {tag}", NOW)


def _raw_insert(
    conn: sqlite3.Connection,
    game_id: str,
    suspect_id: str,
    index: int = 0,
    message: str = "¿Dónde estaba?",
    reply: str = "En la oficina.",
) -> None:
    conn.execute(INSERT_TURN, (game_id, suspect_id, index, message, reply, NOW))


def _count_turns(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) FROM interrogation_turns").fetchone()[0]


def _expected_dossier(case: Any, public_ids: list[str]) -> Any:
    """Dossier of the canonical case with the UUIDs the repository assigned to its suspects."""
    helpers = _helpers()
    data = helpers.dossier_data(case)
    remap = dict(zip((s["id"] for s in data["suspects"]), public_ids, strict=True))
    for suspect in data["suspects"]:
        suspect["id"] = remap[suspect["id"]]
    data["culprit_id"] = remap[data["culprit_id"]]
    domain = importlib.import_module("app.domain.interrogation")
    return domain.InterrogationDossier.model_validate(data)


def _snapshot(path: Path) -> dict[str, list[tuple[Any, ...]]]:
    raw = sqlite3.connect(str(path))
    try:
        return {
            table: raw.execute(f"SELECT * FROM {table} ORDER BY rowid").fetchall()
            for table in S1_TABLES
        }
    finally:
        raw.close()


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


def _make_v1_db(path: Path, source: Path) -> None:
    """A true S1 database: only the S1 `schema.sql` is applied, then the rows of `source`."""
    schema = Path(_mod().__file__).with_name("schema.sql").read_text(encoding="utf-8")
    raw = sqlite3.connect(str(path), isolation_level=None)
    try:
        raw.executescript(schema)
        assert raw.execute("PRAGMA user_version").fetchone()[0] == 1
        raw.execute("ATTACH DATABASE ? AS src", (str(source),))
        raw.execute("PRAGMA foreign_keys = ON")
        raw.execute("BEGIN")
        for table in S1_TABLES:
            raw.execute(f"INSERT INTO main.{table} SELECT * FROM src.{table}")
        raw.execute("COMMIT")
        raw.execute("DETACH DATABASE src")
    finally:
        raw.close()


# ---------------------------------------------------------------------------- fixtures
@pytest.fixture
def two_games(repo: Any) -> tuple[tuple[str, Any], tuple[str, Any]]:
    return _save(repo, SEEDS[0]), _save(repo, SEEDS[1])


@pytest.fixture
def game_a(two_games: Any) -> str:
    return two_games[0][0]


@pytest.fixture
def game_b(two_games: Any) -> str:
    return two_games[1][0]


@pytest.fixture
def suspects_a(repo: Any, game_a: str) -> list[str]:
    return _suspect_ids(repo, game_a)


@pytest.fixture
def suspects_b(repo: Any, game_b: str) -> list[str]:
    return _suspect_ids(repo, game_b)


# ---------------------------------------------------------------------------- migration
def test_s2_ac27_fresh_database_migrates_to_version_2(
    repo: Any, db_path: Path, conn: sqlite3.Connection
) -> None:
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 3
    objects = _user_objects(db_path)
    assert ("table", "interrogation_turns") in objects
    assert ("trigger", "turns_no_update") in objects
    assert ("trigger", "turns_no_delete") in objects
    assert ("table", "games") in objects


def test_s2_ac27_v1_database_migrates_keeping_games_and_data(
    repo: Any, two_games: Any, db_path: Path, tmp_path: Path
) -> None:
    v1_path = tmp_path / "s1.db"
    _make_v1_db(v1_path, db_path)
    assert ("table", "interrogation_turns") not in _user_objects(v1_path)
    before = _snapshot(v1_path)
    assert len(before["games"]) == 2
    assert len(before["suspect_private"]) == 6

    migrated = _open_repo(v1_path)

    assert _pragma_version(v1_path) == 3
    assert ("table", "interrogation_turns") in _user_objects(v1_path)
    assert _snapshot(v1_path) == before
    for game_id, case in (two_games[0], two_games[1]):
        assert migrated.get_public_case(game_id) == repo.get_public_case(game_id)
        ids = _suspect_ids(migrated, game_id)
        assert migrated.load_interrogation_dossier(game_id) == _expected_dossier(case, ids)
    # the migrated games are interrogable
    first = _suspect_ids(migrated, two_games[0][0])[0]
    _append(migrated, two_games[0][0], first, 0)
    assert len(migrated.list_turns(two_games[0][0], first)) == 1


def test_s2_ac27_reopening_a_v2_database_changes_nothing(
    repo: Any, game_a: str, suspects_a: list[str], db_path: Path
) -> None:
    _append(repo, game_a, suspects_a[0], 0)
    before_objects = _user_objects(db_path)
    before_rows = _snapshot(db_path)

    reopened = _open_repo(db_path)

    assert _pragma_version(db_path) == 3
    assert _user_objects(db_path) == before_objects
    assert _snapshot(db_path) == before_rows
    assert len(reopened.list_turns(game_a, suspects_a[0])) == 1


@pytest.mark.parametrize("version", [4, 99])
def test_s2_ac27_newer_schema_version_is_a_controlled_startup_error(
    tmp_path: Path, version: int
) -> None:
    path = tmp_path / "future.db"
    raw = sqlite3.connect(str(path))
    raw.execute(f"PRAGMA user_version = {version}")
    raw.close()
    error_type = _attr("UnsupportedSchemaVersion")

    with pytest.raises(error_type) as excinfo:
        _open_repo(path)

    assert not isinstance(excinfo.value, sqlite3.Error)
    assert _pragma_version(path) == version
    assert _user_objects(path) == set()


def test_s2_ac27_failed_v2_migration_rolls_back_completely(
    repo: Any, two_games: Any, db_path: Path, tmp_path: Path
) -> None:
    """A failure half-way through schema_v2.sql leaves the S1 database exactly as it was."""
    v1_path = tmp_path / "s1-broken.db"
    _make_v1_db(v1_path, db_path)
    raw = sqlite3.connect(str(v1_path))
    # decoys named like the v2 triggers (plan section 5): CREATE TRIGGER fails after the table
    for name in ("turns_no_update", "turns_no_delete"):
        raw.execute(f"CREATE TRIGGER {name} BEFORE DELETE ON games BEGIN SELECT 1; END")
    raw.commit()
    raw.close()
    before_objects = _user_objects(v1_path)
    before_rows = _snapshot(v1_path)

    with pytest.raises(sqlite3.Error):
        _open_repo(v1_path)

    assert _pragma_version(v1_path) == 1
    assert ("table", "interrogation_turns") not in _user_objects(v1_path)
    assert _user_objects(v1_path) == before_objects
    assert _snapshot(v1_path) == before_rows


# ---------------------------------------------------------------------------- append-only
def test_s2_ac22_update_of_a_turn_is_rejected(
    conn: sqlite3.Connection, game_a: str, suspects_a: list[str]
) -> None:
    _raw_insert(conn, game_a, suspects_a[0])
    conn.commit()
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE interrogation_turns SET suspect_reply = 'otra cosa'")
    conn.rollback()
    row = conn.execute("SELECT suspect_reply FROM interrogation_turns").fetchone()
    assert row == ("En la oficina.",)


def test_s2_ac22_delete_of_a_turn_is_rejected(
    conn: sqlite3.Connection, game_a: str, suspects_a: list[str]
) -> None:
    _raw_insert(conn, game_a, suspects_a[0])
    conn.commit()
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("DELETE FROM interrogation_turns")
    conn.rollback()
    assert _count_turns(conn) == 1


@pytest.mark.parametrize("column", ["turn_index", "game_id", "suspect_id", "created_at"])
def test_s2_ac22_update_of_any_column_is_rejected(
    conn: sqlite3.Connection, game_a: str, suspects_a: list[str], column: str
) -> None:
    _raw_insert(conn, game_a, suspects_a[0])
    conn.commit()
    new_value = {"turn_index": 5, "created_at": "x"}.get(column, suspects_a[1])
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(f"UPDATE interrogation_turns SET {column} = ?", (new_value,))
    conn.rollback()
    assert _count_turns(conn) == 1


# ---------------------------------------------------------------------------- limits (CHECK)
def test_s2_ac25_turn_index_19_is_accepted_and_20_is_rejected_by_the_database(
    repo: Any, game_a: str, suspects_a: list[str]
) -> None:
    for index in range(20):
        _append(repo, game_a, suspects_a[0], index)
    assert len(repo.list_turns(game_a, suspects_a[0])) == 20

    with pytest.raises(sqlite3.IntegrityError) as excinfo:
        _append(repo, game_a, suspects_a[0], 20)

    assert not isinstance(excinfo.value, _attr("TurnConflict"))
    assert len(repo.list_turns(game_a, suspects_a[0])) == 20


@pytest.mark.parametrize("index", [20, 21, -1])
def test_s2_ac25_raw_insert_out_of_range_is_rejected(
    conn: sqlite3.Connection, game_a: str, suspects_a: list[str], index: int
) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        _raw_insert(conn, game_a, suspects_a[0], index)
    conn.rollback()
    assert _count_turns(conn) == 0


@pytest.mark.parametrize(
    ("message", "reply"),
    [
        ("", "respuesta"),
        ("m" * 501, "respuesta"),
        ("pregunta", ""),
        ("pregunta", "r" * 801),
    ],
    ids=["empty-message", "message-501", "empty-reply", "reply-801"],
)
def test_s2_ac28_length_checks_reject_out_of_range_texts(
    conn: sqlite3.Connection, game_a: str, suspects_a: list[str], message: str, reply: str
) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        _raw_insert(conn, game_a, suspects_a[0], 0, message, reply)
    conn.rollback()
    assert _count_turns(conn) == 0


def test_s2_ac28_length_checks_accept_the_exact_limits(
    conn: sqlite3.Connection, game_a: str, suspects_a: list[str]
) -> None:
    _raw_insert(conn, game_a, suspects_a[0], 0, "ñ" * 500, "é" * 800)
    _raw_insert(conn, game_a, suspects_a[0], 1, "m", "r")
    conn.commit()
    assert _count_turns(conn) == 2


def test_s2_ac28_repository_rejects_an_empty_message_without_writing(
    repo: Any, conn: sqlite3.Connection, game_a: str, suspects_a: list[str]
) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        repo.append_turn(game_a, suspects_a[0], 0, "", "respuesta", NOW)
    assert _count_turns(conn) == 0


# ---------------------------------------------------------------------------- foreign key
def test_s2_ac23_composite_foreign_key_rejects_a_suspect_of_another_game(
    conn: sqlite3.Connection, game_a: str, suspects_b: list[str]
) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        _raw_insert(conn, game_a, suspects_b[0])
    conn.rollback()
    assert _count_turns(conn) == 0


def test_s2_ac23_append_turn_rejects_a_suspect_of_another_game(
    repo: Any, conn: sqlite3.Connection, game_a: str, suspects_b: list[str]
) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        _append(repo, game_a, suspects_b[0], 0)
    assert _count_turns(conn) == 0


def test_s2_ac23_append_turn_rejects_unknown_game_and_suspect(
    repo: Any, conn: sqlite3.Connection, game_a: str, suspects_a: list[str]
) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        _append(repo, "no-such-game", suspects_a[0], 0)
    with pytest.raises(sqlite3.IntegrityError):
        _append(repo, game_a, "no-such-suspect", 0)
    assert _count_turns(conn) == 0


# ---------------------------------------------------------------------------- append / read
def test_s2_ac22_one_turn_is_one_row_with_message_and_reply_together(
    repo: Any, conn: sqlite3.Connection, game_a: str, suspects_a: list[str]
) -> None:
    repo.append_turn(game_a, suspects_a[0], 0, "¿Dónde estaba?", "En la oficina.", NOW)

    rows = conn.execute(
        "SELECT game_id, suspect_id, turn_index, player_message, suspect_reply, created_at "
        "FROM interrogation_turns"
    ).fetchall()
    assert rows == [(game_a, suspects_a[0], 0, "¿Dónde estaba?", "En la oficina.", NOW)]


def test_s2_ac22_failed_append_leaves_no_half_turn(
    repo: Any, conn: sqlite3.Connection, game_a: str, suspects_a: list[str]
) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        repo.append_turn(game_a, suspects_a[0], 0, "pregunta válida", "r" * 801, NOW)
    assert _count_turns(conn) == 0
    assert repo.list_turns(game_a, suspects_a[0]) == ()
    # the repository is still usable and the slot is free
    _append(repo, game_a, suspects_a[0], 0)
    assert _count_turns(conn) == 1


def test_s2_ac24_list_turns_returns_ordered_turn_tuple(
    repo: Any, game_a: str, suspects_a: list[str]
) -> None:
    for index in (0, 1, 2):
        repo.append_turn(game_a, suspects_a[0], index, f"p{index}", f"r{index}", NOW)

    turns = repo.list_turns(game_a, suspects_a[0])

    assert isinstance(turns, tuple)
    assert turns == tuple(_turn(i, f"p{i}", f"r{i}") for i in (0, 1, 2))


def test_s2_ac24_list_turns_is_empty_without_turns_or_for_unknown_ids(
    repo: Any, game_a: str, suspects_a: list[str]
) -> None:
    assert repo.list_turns(game_a, suspects_a[0]) == ()
    assert repo.list_turns("no-such-game", suspects_a[0]) == ()
    assert repo.list_turns(game_a, "no-such-suspect") == ()


def test_s2_ac24_turn_order_follows_the_index_not_the_insertion_order(
    repo: Any, game_a: str, suspects_a: list[str]
) -> None:
    repo.append_turn(game_a, suspects_a[0], 1, "p1", "r1", NOW)
    repo.append_turn(game_a, suspects_a[0], 0, "p0", "r0", NOW)

    assert [t.index for t in repo.list_turns(game_a, suspects_a[0])] == [0, 1]


def test_s2_ac29_turns_survive_a_new_repository_instance(
    repo: Any, db_path: Path, game_a: str, suspects_a: list[str]
) -> None:
    _append(repo, game_a, suspects_a[0], 0, "a")
    _append(repo, game_a, suspects_a[0], 1, "a")

    other = _open_repo(db_path)

    assert other.list_turns(game_a, suspects_a[0]) == repo.list_turns(game_a, suspects_a[0])
    assert [t.index for t in other.list_turns(game_a, suspects_a[0])] == [0, 1]
    assert other.load_interrogation_dossier(game_a) == repo.load_interrogation_dossier(game_a)


# ---------------------------------------------------------------------------- conflicts
def test_s2_ac22_primary_key_clash_raises_turn_conflict_without_overwriting(
    repo: Any, conn: sqlite3.Connection, game_a: str, suspects_a: list[str]
) -> None:
    repo.append_turn(game_a, suspects_a[0], 0, "primera", "respuesta original", NOW)

    with pytest.raises(_attr("TurnConflict")):
        repo.append_turn(game_a, suspects_a[0], 0, "segunda", "respuesta nueva", "otra hora")

    assert repo.list_turns(game_a, suspects_a[0]) == (_turn(0, "primera", "respuesta original"),)
    assert _count_turns(conn) == 1
    assert conn.execute("SELECT created_at FROM interrogation_turns").fetchone() == (NOW,)


def test_s2_ac22_concurrent_appends_to_the_same_slot_yield_one_winner(
    repo: Any, db_path: Path, game_a: str, suspects_a: list[str]
) -> None:
    conflict = _attr("TurnConflict")
    repos = [_open_repo(db_path), _open_repo(db_path)]
    barrier = threading.Barrier(2)
    outcomes: list[str] = []

    def work(slot: int) -> None:
        barrier.wait()
        try:
            repos[slot].append_turn(game_a, suspects_a[0], 0, f"m{slot}", f"r{slot}", NOW)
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
    (turn,) = repo.list_turns(game_a, suspects_a[0])
    assert turn.player_message[1:] == turn.suspect_reply[1:]  # one writer's message and reply


# ---------------------------------------------------------------------------- isolation
def test_s2_ac16_turns_are_isolated_by_suspect(
    repo: Any, game_a: str, suspects_a: list[str]
) -> None:
    first, second, third = suspects_a
    _append(repo, game_a, first, 0, "uno")
    _append(repo, game_a, first, 1, "uno")
    _append(repo, game_a, second, 0, "dos")  # same index, other suspect: no conflict

    assert [t.suspect_reply for t in repo.list_turns(game_a, first)] == ["respuesta uno"] * 2
    assert [t.suspect_reply for t in repo.list_turns(game_a, second)] == ["respuesta dos"]
    assert repo.list_turns(game_a, third) == ()


def test_s2_ac16_turns_are_isolated_by_game(
    repo: Any, game_a: str, game_b: str, suspects_a: list[str], suspects_b: list[str]
) -> None:
    _append(repo, game_a, suspects_a[0], 0, "a")
    _append(repo, game_b, suspects_b[0], 0, "b")  # same index in another game: no conflict

    assert [t.suspect_reply for t in repo.list_turns(game_a, suspects_a[0])] == ["respuesta a"]
    assert [t.suspect_reply for t in repo.list_turns(game_b, suspects_b[0])] == ["respuesta b"]
    # a suspect id never reads the turns of the other game, and the reverse
    assert repo.list_turns(game_b, suspects_a[0]) == ()
    assert repo.list_turns(game_a, suspects_b[0]) == ()


def test_s2_ac16_reads_filter_by_game_and_suspect_in_sql(
    repo: Any,
    game_a: str,
    suspects_a: list[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _append(repo, game_a, suspects_a[0], 0)
    statements = _spy_statements(monkeypatch)

    repo.list_turns(game_a, suspects_a[0])

    selects = [
        s
        for s in statements
        if "interrogation_turns" in s and s.lstrip().upper().startswith("SELECT")
    ]
    assert selects
    for sql in selects:
        assert game_a in sql
        assert suspects_a[0] in sql


# ---------------------------------------------------------------------------- dossier
def test_s2_ac16_dossier_of_an_unknown_game_is_none(repo: Any, game_a: str) -> None:
    assert repo.load_interrogation_dossier("no-such-game") is None


def test_s2_ac16_dossier_equals_the_canonical_dossier_for_50_seeds(repo: Any) -> None:
    saved = [_save(repo, seed) for seed in SEEDS]
    domain = importlib.import_module("app.domain.interrogation")

    for game_id, case in saved:
        dossier = repo.load_interrogation_dossier(game_id)
        assert isinstance(dossier, domain.InterrogationDossier)
        ids = _suspect_ids(repo, game_id)
        assert dossier == _expected_dossier(case, ids)
        assert dossier.culprit_id in ids
        # the dossier of this game holds only this game's suspects
        assert [s.id for s in dossier.suspects] == ids


def test_s2_ac16_dossier_exposes_no_solution_fields(repo: Any, game_a: str) -> None:
    dossier = repo.load_interrogation_dossier(game_a)

    assert set(type(dossier).model_fields) == {
        "title",
        "discovery_minute",
        "victim_name",
        "victim_relation",
        "item_name",
        "locations",
        "suspects",
        "culprit_id",
    }
    blob = dossier.model_dump_json().lower()
    for word in ("seed", "method", "motive", "timeline"):
        assert f'"{word}' not in blob


def test_s2_ac16_dossier_sql_does_not_read_the_solution_beyond_the_culprit(
    repo: Any, game_a: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    reads: set[tuple[str, str]] = set()
    statements = _spy_statements(monkeypatch, reads)

    dossier = repo.load_interrogation_dossier(game_a)

    assert dossier is not None
    # runtime column access reported by SQLite itself (authorizer)
    solution_columns = {col for table, col in reads if table == "case_solution"}
    assert "culprit_suspect_id" in solution_columns
    assert solution_columns <= {"game_id", "culprit_suspect_id"}
    evidence_columns = {col for table, col in reads if table == "evidence_private"}
    assert evidence_columns <= {"fact_json", "game_id", "evidence_id"}
    assert ("suspect_private", "secret") in reads
    # textual check of the executed statements
    sql = "\n".join(statements).lower()
    for word in FORBIDDEN_SQL_WORDS:
        assert word not in sql, f"dossier SQL mentions {word!r}"
    private_statements = [s for s in statements if "evidence_private" in s.lower()]
    assert private_statements
    for statement in private_statements:
        assert "json_extract" in statement.lower()
        assert "$.location_key" in statement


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
