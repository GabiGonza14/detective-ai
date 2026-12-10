"""Persistence of the hints: table `game_hints` of schema v4 and its repository (S4-T2).

Spec refs: S4-R-6, S4-R-22..R-26 (the log of used hints), S4-BR-9, S4-NFR-1; S4-AC-5, 12, 14, 23,
28; plan 3.1 (schema_v4), 4.3; decisions S4-D-2, S4-D-5, Q-4. Only the persistence: `select_hint`
and `HintService` (B2, S4-T4 and S4-T5) are NOT tested here.

ASSUMED CONTRACT (for the developer; the plan fixes the table and trigger names)

`app.domain.accusation.GameClosed` (existing, S3).
`app.domain.ports`: `class HintRepository(Protocol)` with the 2 methods below.

`app.infra.sqlite_repository.SqliteCaseRepository` (synchronous; one connection per call). Chosen
here because the plan does not fix them: the signatures and the shape of the returned dicts.

    list_hints(game_id) -> list[dict]
        # [{"index", "key", "text", "created_at"}] in creation order (`hint_index`, 0..2); [] for
        # an unknown game. Never reads a private table.
    append_hint(game_id, index, key, text, created_at) -> None
        # ONE row. A closed game raises `GameClosed` (the `hints_closed` trigger aborts with
        # 'game is closed'; a domain error, never a `sqlite3.Error`). A violation of a CHECK or of
        # the foreign key propagates the original `sqlite3.IntegrityError`, unwrapped. What the
        # repository does with a taken `hint_index` or `hint_key` (primary key / unique) is the
        # developer's choice, so these tests check it only with raw SQL and with "one of two
        # simultaneous writers fails".

Schema (plan 3.1): `game_hints (game_id FK games, hint_index CHECK 0..2, hint_key, text CHECK
length 1..300, created_at, PRIMARY KEY (game_id, hint_index), UNIQUE (game_id, hint_key))`;
triggers `hints_no_update` and `hints_no_delete` abort with 'hint is immutable'; `hints_closed`
(BEFORE INSERT, an accusation exists) aborts with 'game is closed'.

`list_games()` (see `test_notes_repository.py`) counts the rows of `game_hints` as `hints_used`.
"""

from __future__ import annotations

import importlib
import sqlite3
import sys
import threading
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

UNIT_DIR = Path(__file__).resolve().parents[1] / "unit"
NOW = "2026-12-10T10:00:00+00:00"
INSERT_HINT = (
    "INSERT INTO game_hints (game_id, hint_index, hint_key, text, created_at) "
    "VALUES (?, ?, ?, ?, ?)"
)
HINT_COLUMNS = ("game_id", "hint_index", "hint_key", "text", "created_at")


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


def _location_key(game: SimpleNamespace, index: int) -> str:
    return f"inspect:{game.ids.locations[game.case.locations[index].key]}"


def _hint(index: int, key: str, text: str | None = None) -> dict[str, Any]:
    return {"index": index, "key": key, "text": text or f"Pista {index}", "created_at": NOW}


def _append(repo: Any, game: SimpleNamespace, count: int) -> list[dict[str, Any]]:
    expected = []
    for index in range(count):
        item = _hint(index, _location_key(game, index))
        repo.append_hint(game.id, index, item["key"], item["text"], NOW)
        expected.append(item)
    return expected


def _raw_hint(
    conn: sqlite3.Connection, game_id: str, index: int, key: str, text: str = "Pista"
) -> None:
    conn.execute(INSERT_HINT, (game_id, index, key, text, NOW))


# ---------------------------------------------------------------------------- fixtures
@pytest.fixture
def game(repo: Any) -> SimpleNamespace:
    return _h().new_game(repo, _h().SEEDS[0])


@pytest.fixture
def other(repo: Any) -> SimpleNamespace:
    return _h().new_game(repo, _h().SEEDS[1])


# ---------------------------------------------------------------------------- ports and shape
def test_s4_ac23_ports_define_the_hint_repository() -> None:
    protocol = _attr("app.domain.ports", "HintRepository")
    assert {"list_hints", "append_hint"} <= set(dir(protocol))


def test_s4_ac23_a_new_game_has_no_hints(repo: Any, game: SimpleNamespace) -> None:
    assert repo.list_hints(game.id) == []
    assert repo.list_hints("no-such-game") == []


def test_s4_ac23_appended_hints_come_back_in_creation_order(
    repo: Any, game: SimpleNamespace
) -> None:
    rows = [
        ("inspect:loc-1", "Primera"),
        ("interrogate:sus-1", "Segunda"),
        ("reason:1", "Tercera"),
    ]
    expected = []
    for index, (key, text) in enumerate(rows):
        stamp = f"2026-12-10T10:00:0{9 - index}+00:00"  # the clock goes backwards on purpose
        repo.append_hint(game.id, index, key, text, stamp)
        expected.append({"index": index, "key": key, "text": text, "created_at": stamp})

    assert repo.list_hints(game.id) == expected


def test_s4_ac12_hints_survive_reopening_the_repository(
    repo: Any, game: SimpleNamespace, db_path: Path
) -> None:
    expected = _append(repo, game, 2)

    reopened = _h().open_repo(db_path)

    assert reopened.list_hints(game.id) == expected


def test_s4_ac23_each_game_has_its_own_hints_with_the_same_indexes_and_keys(
    repo: Any, game: SimpleNamespace, other: SimpleNamespace
) -> None:
    repo.append_hint(game.id, 0, "reason:1", "De la mía", NOW)
    repo.append_hint(other.id, 0, "reason:1", "De la ajena", NOW)  # same index and same key

    assert [h["text"] for h in repo.list_hints(game.id)] == ["De la mía"]
    assert [h["text"] for h in repo.list_hints(other.id)] == ["De la ajena"]


def test_s4_ac12_hints_never_touch_the_facts_of_earlier_slices(
    repo: Any, game: SimpleNamespace, other: SimpleNamespace, db_path: Path
) -> None:
    h = _h()
    repo.inspect_location(game.id, game.ids.locations[game.case.locations[0].key])
    h.close_game(repo, other)
    unchanged = (*h.S1_TABLES, *h.S2_TABLES, *h.V3_TABLES, "game_notes")
    before = h.snapshot(db_path, unchanged)

    _append(repo, game, 3)
    repo.list_hints(game.id)

    assert h.snapshot(db_path, unchanged) == before


# ---------------------------------------------------------------------------- limits and keys
def test_s4_ac23_the_database_holds_at_most_three_hints_per_game(
    repo: Any, game: SimpleNamespace, other: SimpleNamespace, db_path: Path
) -> None:
    _append(repo, game, 3)

    with pytest.raises(sqlite3.IntegrityError) as excinfo:
        repo.append_hint(game.id, 3, "reason:3", "La cuarta", NOW)

    assert "closed" not in str(excinfo.value)
    assert _h().count_rows(db_path, "game_hints") == 3
    repo.append_hint(other.id, 0, "reason:1", "Otra partida", NOW)  # the limit is per game


@pytest.mark.parametrize("text", ["", "p" * 301])
def test_s4_ac23_a_text_out_of_range_is_an_integrity_error_and_leaves_no_row(
    repo: Any, game: SimpleNamespace, db_path: Path, text: str
) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        repo.append_hint(game.id, 0, "reason:1", text, NOW)

    assert _h().count_rows(db_path, "game_hints") == 0
    repo.append_hint(game.id, 0, "reason:1", "p" * 300, NOW)  # the 300 limit is accepted
    assert len(repo.list_hints(game.id)[0]["text"]) == 300


@pytest.mark.parametrize("index", [-1, 3, 4, 100])
def test_s4_ac23_check_rejects_an_index_outside_0_to_2(
    repo: Any, game: SimpleNamespace, conn: sqlite3.Connection, db_path: Path, index: int
) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        _raw_hint(conn, game.id, index, f"reason:{index}")
    conn.rollback()

    assert _h().count_rows(db_path, "game_hints") == 0


@pytest.mark.parametrize("index", [0, 1, 2])
def test_s4_ac23_check_accepts_each_index_from_0_to_2(
    repo: Any, game: SimpleNamespace, conn: sqlite3.Connection, index: int
) -> None:
    _raw_hint(conn, game.id, index, f"reason:{index}")
    conn.commit()

    assert [h["index"] for h in repo.list_hints(game.id)] == [index]


def test_s4_ac23_an_index_and_a_key_are_unique_per_game(
    repo: Any, game: SimpleNamespace, other: SimpleNamespace, conn: sqlite3.Connection,
    db_path: Path,
) -> None:
    _raw_hint(conn, game.id, 0, "reason:1")
    conn.commit()

    with pytest.raises(sqlite3.IntegrityError):
        _raw_hint(conn, game.id, 0, "reason:2")  # taken index
    conn.rollback()
    with pytest.raises(sqlite3.IntegrityError):
        _raw_hint(conn, game.id, 1, "reason:1")  # taken key
    conn.rollback()
    _raw_hint(conn, other.id, 0, "reason:1")  # another game may reuse both
    conn.commit()

    assert _h().count_rows(db_path, "game_hints") == 2


def test_s4_ac23_a_hint_of_an_unknown_game_is_an_integrity_error(
    repo: Any, db_path: Path
) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        repo.append_hint("no-such-game", 0, "reason:1", "huérfana", NOW)

    assert _h().count_rows(db_path, "game_hints") == 0


def test_s4_ac23_two_simultaneous_hints_for_the_same_slot_accept_exactly_one(
    repo: Any, game: SimpleNamespace, db_path: Path
) -> None:
    h = _h()
    repos = [h.open_repo(db_path), h.open_repo(db_path)]
    barrier = threading.Barrier(2)
    outcomes: list[str] = []

    def work(slot: int) -> None:
        barrier.wait()
        try:
            repos[slot].append_hint(game.id, 0, f"reason:{slot + 1}", f"Pista {slot}", NOW)
            outcomes.append("ok")
        except Exception:
            outcomes.append("error")

    threads = [threading.Thread(target=work, args=(slot,)) for slot in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert sorted(outcomes) == ["error", "ok"]
    assert h.count_rows(db_path, "game_hints") == 1
    assert len(repo.list_hints(game.id)) == 1


def test_s4_ac23_two_simultaneous_hints_with_the_same_key_accept_exactly_one(
    repo: Any, game: SimpleNamespace, db_path: Path
) -> None:
    h = _h()
    repos = [h.open_repo(db_path), h.open_repo(db_path)]
    barrier = threading.Barrier(2)
    outcomes: list[str] = []

    def work(slot: int) -> None:
        barrier.wait()
        try:
            repos[slot].append_hint(game.id, slot, "reason:1", f"Pista {slot}", NOW)
            outcomes.append("ok")
        except Exception:
            outcomes.append("error")

    threads = [threading.Thread(target=work, args=(slot,)) for slot in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert sorted(outcomes) == ["error", "ok"]
    assert h.count_rows(db_path, "game_hints") == 1


# ---------------------------------------------------------------------------- immutability
def test_s4_ac23_update_and_delete_of_a_hint_abort_in_every_column(
    repo: Any, game: SimpleNamespace, conn: sqlite3.Connection
) -> None:
    expected = _append(repo, game, 2)
    values = {
        "game_id": "x",
        "hint_index": 2,
        "hint_key": "otra",
        "text": "otro texto",
        "created_at": "otra hora",
    }

    for column in HINT_COLUMNS:
        with pytest.raises(sqlite3.IntegrityError, match="hint is immutable"):
            conn.execute(f"UPDATE game_hints SET {column} = ?", (values[column],))
        conn.rollback()
        with pytest.raises(sqlite3.IntegrityError, match="hint is immutable"):
            conn.execute(f"UPDATE game_hints SET {column} = {column}")  # even a no-op update
        conn.rollback()
    with pytest.raises(sqlite3.IntegrityError, match="hint is immutable"):
        conn.execute("DELETE FROM game_hints WHERE hint_index = 0")
    conn.rollback()
    with pytest.raises(sqlite3.IntegrityError, match="hint is immutable"):
        conn.execute("DELETE FROM game_hints")
    conn.rollback()

    assert repo.list_hints(game.id) == expected


# ---------------------------------------------------------------------------- closed game
def test_s4_ac5_appending_to_a_closed_game_raises_game_closed_and_the_used_hints_stay(
    repo: Any, game: SimpleNamespace, other: SimpleNamespace, db_path: Path
) -> None:
    h = _h()
    game_closed = _attr("app.domain.accusation", "GameClosed")
    used = _append(repo, game, 2)
    h.close_game(repo, game)
    before = h.snapshot(db_path, ("game_hints",))

    for index in (2, 0):  # a free slot and a taken one: the close wins in both
        with pytest.raises(game_closed) as excinfo:
            repo.append_hint(game.id, index, "reason:1", "tarde", NOW)
        assert not isinstance(excinfo.value, sqlite3.Error)

    assert h.snapshot(db_path, ("game_hints",)) == before
    assert repo.list_hints(game.id) == used  # S4-BR-9: still consultable
    repo.append_hint(other.id, 0, "reason:1", "otra partida", NOW)  # unaffected


def test_s4_ac5_a_raw_hint_after_the_close_aborts_in_the_database_itself(
    repo: Any, game: SimpleNamespace, conn: sqlite3.Connection, db_path: Path
) -> None:
    _h().close_game(repo, game)

    with pytest.raises(sqlite3.IntegrityError, match="game is closed"):
        _raw_hint(conn, game.id, 0, "reason:1")
    conn.rollback()

    assert _h().count_rows(db_path, "game_hints") == 0


# ---------------------------------------------------------------------------- the game list
def test_s4_ac28_the_game_list_counts_the_hints_used_of_each_game(
    repo: Any, game: SimpleNamespace, other: SimpleNamespace
) -> None:
    def used() -> dict[str, int]:
        return {entry["game_id"]: entry["hints_used"] for entry in repo.list_games()}

    assert used() == {game.id: 0, other.id: 0}
    _append(repo, game, 2)
    assert used() == {game.id: 2, other.id: 0}
    repo.append_hint(other.id, 0, "reason:1", "Una", NOW)
    repo.append_hint(game.id, 2, "reason:3", "Tercera", NOW)
    assert used() == {game.id: 3, other.id: 1}
    _h().close_game(repo, game)
    assert used() == {game.id: 3, other.id: 1}  # a closed game keeps its count (S4-R-7)


# ---------------------------------------------------------------------------- privacy
def test_s4_nfr1_hint_statements_never_read_a_private_table(
    repo: Any, game: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    h = _h()
    reads: set[tuple[str, str]] = set()
    statements = h.spy_statements(monkeypatch, reads)

    repo.append_hint(game.id, 0, "reason:1", "Pista", NOW)
    repo.list_hints(game.id)
    repo.list_games()

    assert {table for table, _ in reads}.isdisjoint(h.PRIVATE_TABLES)
    sql = "\n".join(statements).lower()
    assert statements
    for table in h.PRIVATE_TABLES:
        assert table not in sql
