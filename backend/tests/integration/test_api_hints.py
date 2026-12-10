"""S4-T6 (Red): hints API (B2).

Spec refs: S4-R-21..R-30; S4-BR-4; S4-AC-23, 28..32, 12; plan section 4.4.

`GET /api/games/{id}/hints` -> 200 `HintsDto{hints: [{index, text}], limit, remaining}`;
`POST /api/games/{id}/hints` -> 201 `HintCreatedDto{index, text, remaining}`. Errors: 404
`GAME_NOT_FOUND`, 409 `GAME_CLOSED`, 409 `HINT_LIMIT_REACHED`, 409 `NO_USEFUL_HINT`. Easy has a
limit of 3. No gate and no AI.
"""

from __future__ import annotations

import asyncio
import functools
from pathlib import Path
from typing import Any

import _s4_api_helpers as h
import pytest


@pytest.fixture
def open_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    return functools.partial(h.open_s4, tmp_path, monkeypatch)


@pytest.mark.anyio
async def test_s4_ac23_a_new_game_has_three_hints_remaining_and_none_used(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        response = await env.client.get(h.hints_path(game.id))
    assert response.status_code == 200
    assert response.json() == {"hints": [], "limit": 3, "remaining": 3}


@pytest.mark.anyio
async def test_s4_ac23_four_requests_give_three_distinct_hints_and_then_the_limit_error(
    open_api: Any,
):
    async with open_api() as env:
        game = await h.new_game(env)
        given = await h.request_hints(env, game.id, 3)
        fourth = await env.client.post(h.hints_path(game.id))
        listed = (await env.client.get(h.hints_path(game.id))).json()
        count = h.aapi.count_rows(env, "game_hints")
    for expected, hint in zip((0, 1, 2), given, strict=True):
        assert set(hint) == h.HINT_CREATED_KEYS
        assert hint["index"] == expected
        assert hint["remaining"] == 2 - expected
        assert isinstance(hint["text"], str)
        assert hint["text"]
    assert len({hint["text"] for hint in given}) == 3
    assert fourth.status_code == 409
    assert fourth.json() == h.error_body(h.MSG_HINT_LIMIT)
    assert listed["limit"] == 3
    assert listed["remaining"] == 0
    assert listed["hints"] == [{"index": g["index"], "text": g["text"]} for g in given]
    assert count == 3


@pytest.mark.anyio
async def test_s4_ac28_used_hints_are_the_same_after_reopening_and_the_counter_is_right(
    open_api: Any, tmp_path: Path
):
    db_file = tmp_path / "hints.sqlite3"
    async with open_api(db_file=db_file) as env:
        game = await h.new_game(env)
        given = await h.request_hints(env, game.id, 2)
    async with open_api(db_file=db_file) as env:
        listed = (await env.client.get(h.hints_path(game.id))).json()
        third = await env.client.post(h.hints_path(game.id))
    assert set(listed) == h.HINTS_KEYS
    assert listed["hints"] == [{"index": g["index"], "text": g["text"]} for g in given]
    assert listed["remaining"] == 1
    assert third.status_code == 201
    assert third.json()["index"] == 2
    assert third.json()["remaining"] == 0
    assert third.json()["text"] not in {g["text"] for g in given}


@pytest.mark.anyio
async def test_s4_ac29_a_closed_game_rejects_hints_but_keeps_the_used_ones(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        given = await h.request_hints(env, game.id, 1)
        await h.close_by_accusation(env, game)
        post = await env.client.post(h.hints_path(game.id))
        listed = await env.client.get(h.hints_path(game.id))
        count = h.aapi.count_rows(env, "game_hints")
    assert post.status_code == 409
    assert post.json() == h.error_body(h.MSG_GAME_CLOSED)
    assert listed.status_code == 200
    assert listed.json()["hints"] == [{"index": 0, "text": given[0]["text"]}]
    assert count == 1


@pytest.mark.anyio
async def test_s4_ac29_closed_wins_over_the_limit(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        await h.request_hints(env, game.id, 3)
        await h.close_by_accusation(env, game)
        post = await env.client.post(h.hints_path(game.id))
    assert post.status_code == 409
    assert post.json() == h.error_body(h.MSG_GAME_CLOSED)


@pytest.mark.anyio
async def test_s4_ac30_two_simultaneous_requests_with_one_remaining_give_one_hint(
    open_api: Any,
):
    async with open_api() as env:
        game = await h.new_game(env)
        await h.request_hints(env, game.id, 2)
        first, second = await asyncio.gather(
            env.client.post(h.hints_path(game.id)), env.client.post(h.hints_path(game.id))
        )
        count = h.aapi.count_rows(env, "game_hints")
        listed = (await env.client.get(h.hints_path(game.id))).json()
    assert sorted([first.status_code, second.status_code]) == [201, 409]
    loser = first if first.status_code == 409 else second
    assert loser.json() == h.error_body(h.MSG_HINT_LIMIT)
    assert count == 3
    assert listed["remaining"] == 0
    assert [x["index"] for x in listed["hints"]] == [0, 1, 2]


@pytest.mark.anyio
async def test_s4_ac30_many_simultaneous_requests_never_exceed_the_limit(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        responses = await asyncio.gather(
            *(env.client.post(h.hints_path(game.id)) for _ in range(6))
        )
        count = h.aapi.count_rows(env, "game_hints")
    statuses = sorted(r.status_code for r in responses)
    assert statuses == [201, 201, 201, 409, 409, 409]
    assert count == 3
    assert len({r.json()["index"] for r in responses if r.status_code == 201}) == 3


@pytest.mark.anyio
async def test_s4_ac32_an_unknown_game_is_not_found_for_both_hint_routes(open_api: Any):
    async with open_api() as env:
        get = await env.client.get(h.hints_path(h.MISSING_ID))
        post = await env.client.post(h.hints_path(h.MISSING_ID))
        calls = (env.fake.calls, env.fake.reply_calls, env.fake.feedback_calls)
    for response in (get, post):
        assert response.status_code == 404
        assert response.json() == h.error_body(h.MSG_NO_GAME)
    assert calls == ([], [], [])


@pytest.mark.anyio
async def test_s4_ac32_a_bad_uuid_is_invalid_request_without_echo(open_api: Any):
    bad = "ZZ_PISTA_77123-no-es-uuid"
    async with open_api() as env:
        get = await env.client.get(h.hints_path(bad))
        post = await env.client.post(h.hints_path(bad))
    for response in (get, post):
        assert response.status_code == 422
        assert response.json() == h.error_body(h.MSG_INVALID_REQUEST)
        assert "ZZ_PISTA_77123" not in response.text


@pytest.mark.anyio
async def test_s4_ac32_undefined_methods_on_the_hints_route_keep_the_json_404(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        responses = [
            await env.client.put(h.hints_path(game.id), json={}),
            await env.client.delete(h.hints_path(game.id)),
            await env.client.patch(h.hints_path(game.id), json={}),
        ]
    for response in responses:
        assert response.status_code == 404
        assert response.json() == h.error_body(h.MSG_NOT_FOUND)


@pytest.mark.anyio
async def test_s4_r23_hints_take_no_gate_and_call_no_ai(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        before = (len(env.fake.calls), len(env.fake.reply_calls), len(env.fake.feedback_calls))
        async with env.gate.hold():
            post = await env.client.post(h.hints_path(game.id))
            get = await env.client.get(h.hints_path(game.id))
        after = (len(env.fake.calls), len(env.fake.reply_calls), len(env.fake.feedback_calls))
    assert (post.status_code, get.status_code) == (201, 200)
    assert after == before


@pytest.mark.anyio
async def test_s4_ac12_a_hint_is_persisted_right_after_it_is_given(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        given = (await env.client.post(h.hints_path(game.id))).json()
        count = h.aapi.count_rows(env, "game_hints")
    assert count == 1
    assert given["index"] == 0


@pytest.mark.anyio
async def test_s4_ac31_the_same_accusation_scores_the_same_with_and_without_hints(
    open_api: Any,
):
    async with open_api() as env:
        plain = await h.new_game(env)
        hinted = await h.new_game(env)
        await h.request_hints(env, hinted.id, 3)
        plain_result = (await h.close_by_accusation(env, plain)).json()
        hinted_result = (await h.close_by_accusation(env, hinted)).json()
        reread = (await env.client.get(f"/api/games/{hinted.id}/accusation")).json()
        rows = {r["game_id"]: r for r in (await env.client.get("/api/games")).json()}
    assert hinted_result["score"] == plain_result["score"]
    assert hinted_result["verdict"] == plain_result["verdict"]
    assert reread == hinted_result
    assert set(hinted_result) == h.aapi.RESULT_KEYS  # AccusationResultDto of S3 unchanged
    assert rows[hinted.id]["score"] == rows[plain.id]["score"]
    assert rows[hinted.id]["hints_used"] == 3
    assert rows[plain.id]["hints_used"] == 0
