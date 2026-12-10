"""Persistence of the notes, public reads of slice 4 and the v4 migration (S4-T2).

Spec refs: S4-R-1..R-4, R-6, R-8, R-12, R-20; S4-BR-9; S4-NFR-1; S4-AC-1, 2, 3, 4, 5, 8, 12, 14, 37;
plan 3.1 (schema_v4), 3.3 (public reads), 4.1; decisions S4-D-2, S4-D-3, S4-D-4, Q-1.

ASSUMED CONTRACT (for the developer; the plan fixes the table, trigger and exception names)

`app.domain.notes` (S4-T1): `NoteLimitReached`, `NoteNotFound`, `MAX_NOTES = 50`.
`app.domain.accusation.GameClosed` (existing, S3).
`app.domain.ports`: `class NoteRepository(Protocol)` with the 4 note methods below, and
`list_games` added to the `CaseRepository` protocol.

`app.infra.sqlite_repository.SqliteCaseRepository` (synchronous; one connection per call). Chosen
here because the plan does not fix them: the method signatures and the shape of the returned dicts
(the same style as `get_public_case` and `list_discovered_evidence`).

    list_notes(game_id) -> list[dict]
        # [{"id", "text", "created_at", "updated_at"}] in creation order (rowid); [] for an
        # unknown game. Never reads a private table.
    add_note(game_id, text, created_at) -> dict
        # the repository assigns a UUID v4; `updated_at == created_at`; `text` is stored as given
        # (the service validated it). ONE statement. The 51st note of a game raises
        # `NoteLimitReached` (the `notes_limit` trigger aborts with 'note limit reached'); a closed
        # game raises `GameClosed` (the trigger aborts with 'game is closed'). Both are domain
        # errors, never a `sqlite3.Error`. An unknown game propagates `sqlite3.IntegrityError`.
    update_note(game_id, note_id, text, updated_at) -> dict | None
        # changes `text` and `updated_at` of that note only and returns it; None (nothing written)
        # when the note does not exist in that game; closed game with the note -> `GameClosed`.
    delete_note(game_id, note_id) -> bool
        # True if it deleted that note of that game; False (nothing written) if it does not
        # exist in that game; closed game with the note -> `GameClosed`.
    get_public_case(game_id)    # + "level" (aditive, plan 3.3)
    list_games() -> list[dict]
        # [{"game_id", "title", "level", "created_at", "closed", "verdict", "score",
        #   "hints_used"}], ordered `created_at DESC, rowid DESC`. `verdict` and `score` are None
        # for an open game; `verdict` is the scoring constant `VERDICT_SOLVED`/`VERDICT_UNSOLVED`.
        # `hints_used` = rows of `game_hints`. It reads `games`, `case_public`, `accusations`
        # (only `game_id`, `culprit_correct`, `score`) and `game_hints`: never a private table.

Schema `infra/schema_v4.sql` + `SCHEMA_V4_SQL` (plan 3.1): tables `game_notes`, `game_hints`;
triggers `notes_limit`, `notes_protect`, `notes_closed_insert|update|delete`, `hints_no_update`,
`hints_no_delete`, `hints_closed`; `user_version = 4`. v0 -> v1..v4, v1 -> v2..v4, v2 -> v3 + v4,
v3 -> v4, v4 -> nothing, > 4 -> `UnsupportedSchemaVersion`. Each script is atomic.
Trigger messages: 'note limit reached', 'note identity is immutable', 'game is closed'.
"""

from __future__ import annotations

import importlib
import json
import re
import sqlite3
import sys
import threading
import uuid
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

UNIT_DIR = Path(__file__).resolve().parents[1] / "unit"
NOW = "2026-12-10T10:00:00+00:00"
LATER = "2026-12-10T11:30:00+00:00"
INSERT_NOTE = (
    "INSERT INTO game_notes (id, game_id, text, created_at, updated_at) VALUES (?, ?, ?, ?, ?)"
)
EXPECTED_LIST_KEYS = {
    "game_id",
    "title",
    "level",
    "created_at",
    "closed",
    "verdict",
    "score",
    "hints_used",
}
PUBLIC_CASE_KEYS = {
    "game_id",
    "title",
    "discovery_minute",
    "origin",
    "closed",
    "victim",
    "item",
    "suspects",
    "locations",
}


# ---------------------------------------------------------------------------- helpers
def _h() -> Any:
    """`tests/unit/_s4_helpers.py` (shared with the unit tests)."""
    if str(UNIT_DIR) not in sys.path:
        sys.path.append(str(UNIT_DIR))
    return importlib.import_module("_s4_helpers")


def _attr(module_name: str, name: str) -> Any:
    module = importlib.import_module(module_name)
    if not hasattr(module, name):
        pytest.fail(f"{module_name}.{name} does not exist yet (Red phase)")
    return getattr(module, name)


def _stamp(second: int) -> str:
    return f"2026-12-10T10:00:{second:02d}+00:00"


def _add(
    repo: Any, game: SimpleNamespace, count: int, prefix: str = "nota"
) -> list[dict[str, Any]]:
    return [repo.add_note(game.id, f"{prefix} {i}", _stamp(i)) for i in range(count)]


def _texts(repo: Any, game: SimpleNamespace) -> list[str]:
    return [note["text"] for note in repo.list_notes(game.id)]


def _suspect(game: SimpleNamespace, index: int = 0) -> str:
    return game.ids.suspects[game.case.suspects[index].public.key]


def _location(game: SimpleNamespace, index: int = 0) -> str:
    return game.ids.locations[game.case.locations[index].key]


def _without(public: dict[str, Any], *keys: str) -> dict[str, Any]:
    return {k: v for k, v in public.items() if k not in keys}


def _raw_note(
    conn: sqlite3.Connection, game_id: str, text: str = "nota", note_id: str = ""
) -> str:
    note_id = note_id or str(uuid.uuid4())
    conn.execute(INSERT_NOTE, (note_id, game_id, text, NOW, NOW))
    return note_id


# ---------------------------------------------------------------------------- fixtures
@pytest.fixture
def game(repo: Any) -> SimpleNamespace:
    return _h().new_game(repo, _h().SEEDS[0])


@pytest.fixture
def other(repo: Any) -> SimpleNamespace:
    return _h().new_game(repo, _h().SEEDS[1])


# ---------------------------------------------------------------------------- ports
def test_s4_ac1_ports_define_the_note_repository_and_the_game_list() -> None:
    protocol = _attr("app.domain.ports", "NoteRepository")
    assert {"list_notes", "add_note", "update_note", "delete_note"} <= set(dir(protocol))
    assert "list_games" in dir(_attr("app.domain.ports", "CaseRepository"))


def test_s4_ac3_the_note_errors_are_domain_errors_not_sqlite_errors() -> None:
    for name in ("NoteLimitReached", "NoteNotFound"):
        error = _attr("app.domain.notes", name)
        assert issubclass(error, Exception)
        assert not issubclass(error, sqlite3.Error)


# ---------------------------------------------------------------------------- migration
def test_s4_ac12_fresh_database_migrates_to_version_4(
    repo: Any, db_path: Path, conn: sqlite3.Connection
) -> None:
    h = _h()
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 4
    objects = h.user_objects(db_path)
    for table in (*h.V4_TABLES, *h.V3_TABLES, *h.S2_TABLES, "games"):
        assert ("table", table) in objects, table
    for trigger in h.V4_TRIGGERS:
        assert ("trigger", trigger) in objects, trigger


@pytest.mark.parametrize("version", [0, 1, 2, 3])
def test_s4_ac14_old_databases_migrate_to_4_keeping_their_data_and_level_easy(
    repo: Any, game: SimpleNamespace, other: SimpleNamespace, db_path: Path, tmp_path: Path,
    version: int,
) -> None:
    h = _h()
    repo.inspect_location(game.id, _location(game))
    repo.append_turn(game.id, _suspect(game), 0, "¿Dónde estaba?", "En la oficina.", NOW)
    h.close_game(repo, other)  # a closed game: its accusation exists only in v3 databases
    old_path = tmp_path / f"v{version}.db"
    tables = h.make_old_db(old_path, db_path, version)
    before = h.snapshot(old_path, tables)
    assert ("table", "game_notes") not in h.user_objects(old_path)
    assert len(before.get("games", [])) == (2 if version else 0)

    migrated = h.open_repo(old_path)

    assert h.pragma_version(old_path) == 4
    objects = h.user_objects(old_path)
    for table in h.V4_TABLES:
        assert ("table", table) in objects
    for trigger in h.V4_TRIGGERS:
        assert ("trigger", trigger) in objects
    assert h.snapshot(old_path, tables) == before  # the old rows are exactly what they were
    assert h.count_rows(old_path, "game_notes") == 0
    assert h.count_rows(old_path, "game_hints") == 0
    if not version:
        assert migrated.list_games() == []
        return
    raw = sqlite3.connect(str(old_path))
    try:
        assert [r[0] for r in raw.execute("SELECT level FROM games")] == ["easy", "easy"]
    finally:
        raw.close()
    closed_now = version >= 3
    for item in (game, other):
        assert _without(migrated.get_public_case(item.id), "closed") == _without(
            repo.get_public_case(item.id), "closed"
        )
    assert migrated.get_public_case(game.id)["closed"] is False
    assert migrated.get_public_case(other.id)["closed"] is closed_now
    listed = {entry["game_id"]: entry for entry in migrated.list_games()}
    assert set(listed) == {game.id, other.id}
    assert {entry["level"] for entry in listed.values()} == {"easy"}
    assert listed[game.id]["title"] == game.case.title
    assert listed[other.id]["closed"] is closed_now
    # the migrated games take notes (the closed one only if the accusation survived the copy)
    assert migrated.add_note(game.id, "nota en una partida antigua", NOW)["text"]
    if closed_now:
        with pytest.raises(_attr("app.domain.accusation", "GameClosed")):
            migrated.add_note(other.id, "no debe guardarse", NOW)
    else:
        assert migrated.add_note(other.id, "nota", NOW)["text"] == "nota"


def test_s4_ac12_reopening_a_v4_database_changes_nothing(
    repo: Any, game: SimpleNamespace, db_path: Path
) -> None:
    h = _h()
    _add(repo, game, 2)
    tables = (*h.S1_TABLES, *h.S2_TABLES, *h.V3_TABLES, *h.V4_TABLES)
    before_objects = h.user_objects(db_path)
    before_rows = h.snapshot(db_path, tables)

    reopened = h.open_repo(db_path)

    assert h.pragma_version(db_path) == 4
    assert h.user_objects(db_path) == before_objects
    assert h.snapshot(db_path, tables) == before_rows
    assert reopened.list_notes(game.id) == repo.list_notes(game.id)


@pytest.mark.parametrize("version", [5, 99])
def test_s4_ac12_newer_schema_version_is_a_controlled_startup_error(
    tmp_path: Path, version: int
) -> None:
    h = _h()
    path = tmp_path / "future.db"
    raw = sqlite3.connect(str(path))
    raw.execute(f"PRAGMA user_version = {version}")
    raw.close()
    error_type = _attr("app.infra.sqlite_repository", "UnsupportedSchemaVersion")

    with pytest.raises(error_type) as excinfo:
        h.open_repo(path)

    assert not isinstance(excinfo.value, sqlite3.Error)
    assert h.pragma_version(path) == version
    assert h.user_objects(path) == set()


def test_s4_ac12_failed_v4_migration_rolls_back_completely(
    repo: Any, game: SimpleNamespace, other: SimpleNamespace, db_path: Path, tmp_path: Path
) -> None:
    """A failure half-way through schema_v4.sql leaves the v3 database exactly as it was."""
    h = _h()
    old_path = tmp_path / "v3-broken.db"
    tables = h.make_old_db(old_path, db_path, 3)
    raw = sqlite3.connect(str(old_path))
    # decoys named like two v4 triggers (plan 3.1): CREATE TRIGGER fails after the tables
    for name in ("notes_limit", "hints_closed"):
        raw.execute(f"CREATE TRIGGER {name} BEFORE DELETE ON games BEGIN SELECT 1; END")
    raw.commit()
    raw.close()
    before_objects = h.user_objects(old_path)
    before_rows = h.snapshot(old_path, tables)

    with pytest.raises(sqlite3.Error):
        h.open_repo(old_path)

    assert h.pragma_version(old_path) == 3
    assert ("table", "game_notes") not in h.user_objects(old_path)
    assert ("table", "game_hints") not in h.user_objects(old_path)
    assert h.user_objects(old_path) == before_objects
    assert h.snapshot(old_path, tables) == before_rows


# ---------------------------------------------------------------------------- notes: CRUD
def test_s4_ac1_an_added_note_is_returned_and_listed(repo: Any, game: SimpleNamespace) -> None:
    assert repo.list_notes(game.id) == []

    note = repo.add_note(game.id, "Sospechar de la coartada.\nRevisar el jardín.", NOW)

    assert set(note) == {"id", "text", "created_at", "updated_at"}
    assert str(uuid.UUID(note["id"], version=4)) == note["id"]
    assert note["text"] == "Sospechar de la coartada.\nRevisar el jardín."
    assert note["created_at"] == note["updated_at"] == NOW
    assert repo.list_notes(game.id) == [note]


def test_s4_ac1_notes_come_in_creation_order_not_in_timestamp_order(
    repo: Any, game: SimpleNamespace
) -> None:
    stamps = [_stamp(9 - i) for i in range(5)]  # the clock goes backwards on purpose
    notes = [repo.add_note(game.id, f"nota {i}", stamps[i]) for i in range(5)]

    assert repo.list_notes(game.id) == notes
    assert _texts(repo, game) == [f"nota {i}" for i in range(5)]
    assert len({note["id"] for note in notes}) == 5


def test_s4_ac1_notes_survive_reopening_the_repository(
    repo: Any, game: SimpleNamespace, db_path: Path
) -> None:
    first, second = _add(repo, game, 2)
    edited = repo.update_note(game.id, first["id"], "editada", LATER)

    reopened = _h().open_repo(db_path)

    assert reopened.list_notes(game.id) == [edited, second]


def test_s4_ac4_each_game_lists_only_its_own_notes(
    repo: Any, game: SimpleNamespace, other: SimpleNamespace
) -> None:
    mine = _add(repo, game, 3, "mía")
    theirs = _add(repo, other, 2, "ajena")

    assert repo.list_notes(game.id) == mine
    assert repo.list_notes(other.id) == theirs
    assert repo.list_notes("no-such-game") == []
    assert {n["id"] for n in mine}.isdisjoint({n["id"] for n in theirs})


def test_s4_ac2_editing_changes_only_that_note(repo: Any, game: SimpleNamespace) -> None:
    first, second, third = _add(repo, game, 3)

    updated = repo.update_note(game.id, second["id"], "editada\ncon salto", LATER)

    assert updated == {
        "id": second["id"],
        "text": "editada\ncon salto",
        "created_at": second["created_at"],  # the creation date never changes
        "updated_at": LATER,
    }
    assert repo.list_notes(game.id) == [first, updated, third]  # same position, others intact


def test_s4_ac2_deleting_removes_only_that_note_and_new_notes_go_last(
    repo: Any, game: SimpleNamespace
) -> None:
    first, second, third = _add(repo, game, 3)

    assert repo.delete_note(game.id, second["id"]) is True

    assert repo.list_notes(game.id) == [first, third]
    fourth = repo.add_note(game.id, "nueva", _stamp(30))
    assert repo.list_notes(game.id) == [first, third, fourth]
    assert repo.delete_note(game.id, second["id"]) is False  # already gone: nothing happens
    assert repo.list_notes(game.id) == [first, third, fourth]


def test_s4_ac2_a_note_of_another_game_or_an_unknown_one_is_never_touched(
    repo: Any, game: SimpleNamespace, other: SimpleNamespace, db_path: Path
) -> None:
    mine = _add(repo, game, 2, "mía")
    theirs = _add(repo, other, 2, "ajena")
    before = _h().snapshot(db_path, ("game_notes",))
    foreign, unknown = theirs[0]["id"], str(uuid.uuid4())

    assert repo.update_note(game.id, foreign, "robada", LATER) is None
    assert repo.update_note(game.id, unknown, "nada", LATER) is None
    assert repo.update_note("no-such-game", mine[0]["id"], "nada", LATER) is None
    assert repo.delete_note(game.id, foreign) is False
    assert repo.delete_note(game.id, unknown) is False
    assert repo.delete_note("no-such-game", mine[0]["id"]) is False

    assert _h().snapshot(db_path, ("game_notes",)) == before
    assert repo.list_notes(game.id) == mine
    assert repo.list_notes(other.id) == theirs


def test_s4_ac1_a_note_of_an_unknown_game_is_an_integrity_error(
    repo: Any, db_path: Path
) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        repo.add_note("no-such-game", "huérfana", NOW)

    assert _h().count_rows(db_path, "game_notes") == 0


def test_s4_ac12_notes_never_touch_the_facts_of_earlier_slices(
    repo: Any, game: SimpleNamespace, other: SimpleNamespace, db_path: Path
) -> None:
    h = _h()
    repo.inspect_location(game.id, _location(game))
    repo.append_turn(game.id, _suspect(game), 0, "pregunta", "respuesta", NOW)
    h.close_game(repo, other)
    unchanged = (*h.S1_TABLES, *h.S2_TABLES, *h.V3_TABLES)
    before = h.snapshot(db_path, unchanged)

    first, second = _add(repo, game, 2)
    repo.update_note(game.id, first["id"], "editada", LATER)
    repo.delete_note(game.id, second["id"])
    repo.list_notes(game.id)

    assert h.snapshot(db_path, unchanged) == before


# ---------------------------------------------------------------------------- notes: limit
def test_s4_ac3_the_51st_note_is_rejected_and_nothing_is_written(
    repo: Any, game: SimpleNamespace, other: SimpleNamespace, db_path: Path
) -> None:
    limit_reached = _attr("app.domain.notes", "NoteLimitReached")
    notes = _add(repo, game, 50)
    before = _h().snapshot(db_path, ("game_notes",))

    with pytest.raises(limit_reached) as excinfo:
        repo.add_note(game.id, "ZORGNAK-NOTA-51", NOW)

    assert not isinstance(excinfo.value, sqlite3.Error)
    assert "ZORGNAK-NOTA-51" not in f"{excinfo.value!s} {excinfo.value!r}"
    assert _h().snapshot(db_path, ("game_notes",)) == before
    assert repo.list_notes(game.id) == notes
    # the limit is per game, editing at the limit still works and deleting frees one slot
    assert repo.add_note(other.id, "otra partida", NOW)["text"] == "otra partida"
    assert repo.update_note(game.id, notes[0]["id"], "editada", LATER) is not None
    assert repo.delete_note(game.id, notes[1]["id"]) is True
    assert repo.add_note(game.id, "ahora sí", NOW)["text"] == "ahora sí"
    with pytest.raises(limit_reached):
        repo.add_note(game.id, "otra más", NOW)
    assert len(repo.list_notes(game.id)) == 50


def test_s4_ac3_two_simultaneous_adds_at_note_50_accept_exactly_one(
    repo: Any, game: SimpleNamespace, db_path: Path
) -> None:
    h = _h()
    limit_reached = _attr("app.domain.notes", "NoteLimitReached")
    _add(repo, game, 49)
    repos = [h.open_repo(db_path), h.open_repo(db_path)]
    barrier = threading.Barrier(2)
    outcomes: list[str] = []

    def work(slot: int) -> None:
        barrier.wait()
        try:
            repos[slot].add_note(game.id, f"carrera {slot}", NOW)
            outcomes.append("ok")
        except limit_reached:
            outcomes.append("limit")
        except Exception as exc:
            outcomes.append(f"unexpected {type(exc).__name__}")

    threads = [threading.Thread(target=work, args=(slot,)) for slot in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert sorted(outcomes) == ["limit", "ok"]
    assert h.count_rows(db_path, "game_notes") == 50


# ---------------------------------------------------------------------------- notes: closed game
def test_s4_ac5_writes_on_a_closed_game_raise_game_closed_and_reads_still_work(
    repo: Any, game: SimpleNamespace, other: SimpleNamespace, db_path: Path
) -> None:
    h = _h()
    game_closed = _attr("app.domain.accusation", "GameClosed")
    kept = _add(repo, game, 2)
    h.close_game(repo, game)
    before = h.snapshot(db_path, ("game_notes",))

    with pytest.raises(game_closed) as excinfo:
        repo.add_note(game.id, "tarde", NOW)
    assert not isinstance(excinfo.value, sqlite3.Error)
    with pytest.raises(game_closed):
        repo.update_note(game.id, kept[0]["id"], "tarde", LATER)
    with pytest.raises(game_closed):
        repo.delete_note(game.id, kept[0]["id"])

    assert h.snapshot(db_path, ("game_notes",)) == before
    assert repo.list_notes(game.id) == kept  # S4-BR-9: still consultable
    assert repo.add_note(other.id, "otra partida abierta", NOW)["text"]  # unaffected


def test_s4_ac5_a_game_closed_with_50_notes_says_closed_not_limit(
    repo: Any, game: SimpleNamespace
) -> None:
    _add(repo, game, 50)
    _h().close_game(repo, game)

    with pytest.raises(_attr("app.domain.accusation", "GameClosed")):
        repo.add_note(game.id, "tarde", NOW)


# ---------------------------------------------------------------------------- notes: the database
@pytest.mark.parametrize("text", ["", "n" * 501])
def test_s4_ac3_check_rejects_a_text_out_of_range(
    repo: Any, game: SimpleNamespace, conn: sqlite3.Connection, db_path: Path, text: str
) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        _raw_note(conn, game.id, text)
    conn.rollback()

    assert _h().count_rows(db_path, "game_notes") == 0


@pytest.mark.parametrize("text", ["n", "n" * 500, "é" * 500, "a\nb"])
def test_s4_ac3_check_accepts_the_limits(
    repo: Any, game: SimpleNamespace, conn: sqlite3.Connection, text: str
) -> None:
    _raw_note(conn, game.id, text)
    conn.commit()

    assert [n["text"] for n in repo.list_notes(game.id)] == [text]


def test_s4_ac1_foreign_key_and_primary_key_are_enforced(
    repo: Any, game: SimpleNamespace, other: SimpleNamespace, conn: sqlite3.Connection
) -> None:
    note_id = _raw_note(conn, game.id)
    conn.commit()

    with pytest.raises(sqlite3.IntegrityError):
        _raw_note(conn, "no-such-game")  # foreign key
    conn.rollback()
    with pytest.raises(sqlite3.IntegrityError):
        _raw_note(conn, other.id, note_id=note_id)  # the id is a primary key
    conn.rollback()

    assert len(repo.list_notes(game.id)) == 1
    assert repo.list_notes(other.id) == []


def test_s4_ac2_identity_columns_are_immutable_but_text_and_update_date_are_not(
    repo: Any, game: SimpleNamespace, other: SimpleNamespace, conn: sqlite3.Connection
) -> None:
    note_id = _raw_note(conn, game.id)
    conn.commit()
    changes = {"id": str(uuid.uuid4()), "game_id": other.id, "created_at": LATER}

    for column, value in changes.items():
        with pytest.raises(sqlite3.IntegrityError, match="note identity is immutable"):
            conn.execute(f"UPDATE game_notes SET {column} = ? WHERE id = ?", (value, note_id))
        conn.rollback()
    conn.execute(
        "UPDATE game_notes SET text = ?, updated_at = ? WHERE id = ?", ("editada", LATER, note_id)
    )
    conn.commit()

    assert repo.list_notes(game.id) == [
        {"id": note_id, "text": "editada", "created_at": NOW, "updated_at": LATER}
    ]
    assert repo.list_notes(other.id) == []


def test_s4_ac3_the_database_itself_rejects_the_51st_note_of_a_game(
    repo: Any, game: SimpleNamespace, other: SimpleNamespace, conn: sqlite3.Connection
) -> None:
    for _ in range(50):
        _raw_note(conn, game.id)
    conn.commit()

    with pytest.raises(sqlite3.IntegrityError, match="note limit reached"):
        _raw_note(conn, game.id)
    conn.rollback()
    _raw_note(conn, other.id)  # another game has its own 50
    conn.commit()

    assert len(repo.list_notes(game.id)) == 50
    assert len(repo.list_notes(other.id)) == 1


def test_s4_ac5_raw_writes_after_the_close_abort_in_the_database_itself(
    repo: Any, game: SimpleNamespace, conn: sqlite3.Connection
) -> None:
    note_id = _raw_note(conn, game.id)
    conn.commit()
    _h().close_game(repo, game)

    with pytest.raises(sqlite3.IntegrityError, match="game is closed"):
        _raw_note(conn, game.id)
    conn.rollback()
    with pytest.raises(sqlite3.IntegrityError, match="game is closed"):
        conn.execute("UPDATE game_notes SET text = 'tarde' WHERE id = ?", (note_id,))
    conn.rollback()
    with pytest.raises(sqlite3.IntegrityError, match="game is closed"):
        conn.execute("DELETE FROM game_notes WHERE id = ?", (note_id,))
    conn.rollback()

    assert [n["text"] for n in repo.list_notes(game.id)] == ["nota"]


def test_s4_nfr1_note_statements_never_read_a_private_table(
    repo: Any, game: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    h = _h()
    reads: set[tuple[str, str]] = set()
    statements = h.spy_statements(monkeypatch, reads)

    note = repo.add_note(game.id, "nota", NOW)
    repo.list_notes(game.id)
    repo.update_note(game.id, note["id"], "editada", LATER)
    repo.delete_note(game.id, note["id"])

    assert {table for table, _ in reads}.isdisjoint(h.PRIVATE_TABLES)
    sql = "\n".join(statements).lower()
    assert statements
    for table in h.PRIVATE_TABLES:
        assert table not in sql


# ---------------------------------------------------------------------------- public reads
def test_s4_ac37_the_public_case_adds_only_the_level(repo: Any, game: SimpleNamespace) -> None:
    public = repo.get_public_case(game.id)

    assert set(public) == PUBLIC_CASE_KEYS | {"level"}
    assert public["level"] == "easy"
    assert json.loads(json.dumps(public))["level"] == "easy"  # plain JSON value


def test_s4_ac7_list_games_is_empty_without_games(repo: Any) -> None:
    assert repo.list_games() == []


def test_s4_ac7_list_games_gives_title_level_date_and_state_of_open_and_closed_games(
    repo: Any, monkeypatch: pytest.MonkeyPatch, db_path: Path
) -> None:
    h = _h()
    stamps = iter([_stamp(1), _stamp(2), _stamp(3)])
    monkeypatch.setattr(h.repo_module(), "_now", lambda: next(stamps))
    open_game = h.new_game(repo, h.SEEDS[0])
    solved = h.new_game(repo, h.SEEDS[1])
    unsolved = h.new_game(repo, h.SEEDS[2])
    h.close_game(repo, solved)
    h.close_game(repo, unsolved, accused=h.acc.innocent_keys(unsolved.case)[0])
    scoring = importlib.import_module("app.domain.scoring")
    before = h.snapshot(db_path, (*h.S1_TABLES, *h.V3_TABLES, *h.V4_TABLES))

    listed = repo.list_games()

    assert listed == [
        {
            "game_id": unsolved.id,
            "title": unsolved.case.title,
            "level": "easy",
            "created_at": _stamp(3),
            "closed": True,
            "verdict": scoring.VERDICT_UNSOLVED,
            "score": 60,
            "hints_used": 0,
        },
        {
            "game_id": solved.id,
            "title": solved.case.title,
            "level": "easy",
            "created_at": _stamp(2),
            "closed": True,
            "verdict": scoring.VERDICT_SOLVED,
            "score": 100,
            "hints_used": 0,
        },
        {
            "game_id": open_game.id,
            "title": open_game.case.title,
            "level": "easy",
            "created_at": _stamp(1),
            "closed": False,
            "verdict": None,
            "score": None,
            "hints_used": 0,
        },
    ]
    assert h.snapshot(db_path, (*h.S1_TABLES, *h.V3_TABLES, *h.V4_TABLES)) == before  # read-only


def test_s4_ac7_list_games_orders_by_creation_date_then_by_insertion_newest_first(
    repo: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    h = _h()
    stamps = iter([_stamp(10), _stamp(30), _stamp(20)])  # created last, dated before the second
    monkeypatch.setattr(h.repo_module(), "_now", lambda: next(stamps))
    first, second, third = (h.new_game(repo, h.SEEDS[i]) for i in range(3))

    assert [g["game_id"] for g in repo.list_games()] == [second.id, third.id, first.id]


def test_s4_ac7_games_created_at_the_same_instant_list_the_last_one_first(
    repo: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    h = _h()
    monkeypatch.setattr(h.repo_module(), "_now", lambda: NOW)
    games = [h.new_game(repo, h.SEEDS[i]) for i in range(4)]

    assert [g["game_id"] for g in repo.list_games()] == [g.id for g in reversed(games)]


def test_s4_ac8_the_list_exposes_no_solution_and_no_private_data(
    repo: Any, game: SimpleNamespace, other: SimpleNamespace
) -> None:
    h = _h()
    tag = "RAZONAMIENTO-S4-7731"
    h.close_game(repo, other, reasoning=f"{tag} la cámara lo muestra en el lugar del robo.")
    listed = repo.list_games()
    dumped = json.dumps(listed, ensure_ascii=False)

    assert set(re.findall(r'"([A-Za-z_]+)":', dumped)) == EXPECTED_LIST_KEYS
    assert {entry["game_id"]: entry["verdict"] is None for entry in listed} == {
        game.id: True,
        other.id: False,
    }
    forbidden: list[str] = [tag]
    for item in (game, other):
        solution = item.case.solution
        forbidden += [solution.method_text, solution.motive_text, solution.method_id]
        forbidden += [solution.motive_id]
        forbidden += [s.private.secret for s in item.case.suspects]
        forbidden += [s.private.declared_alibi.base_text for s in item.case.suspects]
        forbidden += [e.base_text for e in item.case.evidence]
        forbidden += list(item.ids.suspects.values()) + list(item.ids.evidence.values())
    for value in forbidden:
        assert value not in dumped, value


def test_s4_ac8_an_open_game_has_no_result_fields_filled(
    repo: Any, game: SimpleNamespace
) -> None:
    (entry,) = repo.list_games()

    assert entry["closed"] is False
    assert entry["verdict"] is None
    assert entry["score"] is None


def test_s4_nfr1_the_game_list_sql_never_reads_a_private_table(
    repo: Any, game: SimpleNamespace, other: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    h = _h()
    h.close_game(repo, other)
    reads: set[tuple[str, str]] = set()
    statements = h.spy_statements(monkeypatch, reads)

    assert len(repo.list_games()) == 2

    assert {table for table, _ in reads}.isdisjoint(h.PRIVATE_TABLES)
    assert {column for table, column in reads if table == "accusations"} <= {
        "game_id",
        "culprit_correct",
        "score",
    }
    sql = "\n".join(statements).lower()
    assert "select" in sql
    for table in h.PRIVATE_TABLES:
        assert table not in sql
