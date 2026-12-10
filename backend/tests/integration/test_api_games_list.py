"""S4-T6 (Red): `GET /api/games` (B1).

Spec refs: S4-R-7..R-12; S4-AC-7, 8, 9, 13, 14, 31 (lista), 37; plan sections 3.3 and 3.4.

`GameSummaryDto{game_id, title, level, created_at, closed, verdict, score, hints_used}`; the list
is newest first; `verdict` and `score` are null while the game is open. The route takes no gate.
"""

from __future__ import annotations

import functools
import json
from pathlib import Path
from typing import Any

import _s4_api_helpers as h
import pytest


@pytest.fixture
def open_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    return functools.partial(h.open_s4, tmp_path, monkeypatch)


async def listing(env: Any) -> list[dict[str, Any]]:
    response = await env.client.get("/api/games")
    assert response.status_code == 200
    return list(response.json())


@pytest.mark.anyio
async def test_s4_ac9_without_games_the_list_is_empty(open_api: Any):
    async with open_api() as env:
        response = await env.client.get("/api/games")
    assert response.status_code == 200
    assert response.json() == []
    assert "application/json" in response.headers["content-type"]


@pytest.mark.anyio
async def test_s4_ac7_the_list_is_newest_first_with_title_level_date_and_state(open_api: Any):
    async with open_api() as env:
        first = await h.new_game(env)
        second = await h.new_game(env)
        third = await h.new_game(env)
        rows = await listing(env)
        files = [
            (await env.client.get(f"/api/games/{g.id}")).json() for g in (first, second, third)
        ]
    assert [r["game_id"] for r in rows] == [third.id, second.id, first.id]
    for row, file in zip(rows, reversed(files), strict=True):
        assert set(row) == h.SUMMARY_KEYS
        assert row["title"] == file["title"]
        assert row["level"] == "easy"
        assert isinstance(row["created_at"], str)
        assert row["created_at"]
        assert row["closed"] is False
        assert row["hints_used"] == 0


@pytest.mark.anyio
async def test_s4_ac7_a_closed_game_shows_verdict_and_score(open_api: Any):
    async with open_api() as env:
        open_game = await h.new_game(env)
        closed_game = await h.new_game(env)
        posted = (await h.close_by_accusation(env, closed_game)).json()
        rows = {r["game_id"]: r for r in await listing(env)}
    assert rows[closed_game.id]["closed"] is True
    assert rows[closed_game.id]["verdict"] == posted["verdict"]
    assert rows[closed_game.id]["score"] == posted["score"]
    assert isinstance(rows[closed_game.id]["score"], int)
    assert rows[open_game.id]["closed"] is False


@pytest.mark.anyio
async def test_s4_ac8_open_games_have_null_verdict_and_score_and_no_solution_keys(
    open_api: Any,
):
    async with open_api() as env:
        game = await h.new_game(env)
        await h.add_note(env, game.id, "nota")
        await h.request_hints(env, game.id, 1)
        rows = await listing(env)
    assert len(rows) == 1
    assert rows[0]["verdict"] is None
    assert rows[0]["score"] is None
    assert rows[0]["closed"] is False
    forbidden = {"solution", "culprit", "motive", "method", "accusation", "feedback", "reasoning"}
    assert not forbidden & set(rows[0])


@pytest.mark.anyio
async def test_s4_ac31_the_list_shows_the_hints_used(open_api: Any):
    async with open_api() as env:
        none = await h.new_game(env)
        some = await h.new_game(env)
        await h.request_hints(env, some.id, 2)
        rows = {r["game_id"]: r for r in await listing(env)}
    assert rows[none.id]["hints_used"] == 0
    assert rows[some.id]["hints_used"] == 2


@pytest.mark.anyio
async def test_s4_ac13_the_list_answers_with_the_gate_taken_and_without_the_ai(open_api: Any):
    async with open_api() as env:
        await h.new_game(env)
        before = (len(env.fake.calls), len(env.fake.reply_calls), len(env.fake.feedback_calls))
        async with env.gate.hold():
            response = await env.client.get("/api/games")
        after = (len(env.fake.calls), len(env.fake.reply_calls), len(env.fake.feedback_calls))
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert after == before


@pytest.mark.anyio
async def test_s4_ac37_the_list_has_no_private_data_while_games_are_open(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        text = (await env.client.get("/api/games")).text
        case = game.case
    for value in (
        case.solution.method_text,
        case.solution.motive_text,
        case.solution.culprit_key,
        case.solution.motive_id,
        *(s.private.secret for s in case.suspects),
    ):
        assert value not in text
    assert json.loads(text)[0]["level"] == "easy"


@pytest.mark.anyio
async def test_s4_ac14_a_database_of_slices_1_to_3_is_listed_and_opened(
    open_api: Any, tmp_path: Path
):
    s4 = h.unit_helpers()
    source = tmp_path / "source.sqlite3"
    old = tmp_path / "old-v3.sqlite3"
    repo = s4.open_repo(source)
    open_game = s4.new_game(repo, s4.SEEDS[0])
    closed_game = s4.new_game(repo, s4.SEEDS[1])
    _, evaluation = s4.close_game(repo, closed_game)
    s4.make_old_db(old, source, 3)
    assert s4.pragma_version(old) == 3
    async with open_api(db_file=old) as env:
        rows = {r["game_id"]: r for r in await listing(env)}
        opened = await env.client.get(f"/api/games/{open_game.id}")
        result = await env.client.get(f"/api/games/{closed_game.id}/accusation")
        notes = await env.client.get(h.notes_path(open_game.id))
        hints = await env.client.get(h.hints_path(open_game.id))
        calls = (env.fake.calls, env.fake.reply_calls, env.fake.feedback_calls)
    assert s4.pragma_version(old) == 4
    assert set(rows) == {open_game.id, closed_game.id}
    assert {r["level"] for r in rows.values()} == {"easy"}
    assert rows[open_game.id]["verdict"] is None
    assert rows[open_game.id]["score"] is None
    assert rows[closed_game.id]["closed"] is True
    assert rows[closed_game.id]["score"] == evaluation.score
    assert rows[open_game.id]["hints_used"] == 0
    assert opened.status_code == 200
    assert opened.json()["level"] == "easy"
    assert result.status_code == 200
    assert notes.json() == {"notes": [], "limit": 50}
    assert hints.status_code == 200
    assert calls == ([], [], [])
