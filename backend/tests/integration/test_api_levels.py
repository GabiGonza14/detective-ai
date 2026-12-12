"""S4-T6 (Red): levels and creation over the API (B1+B2).

Spec refs: S4-R-19, S4-AC-15 (B3: Easy and Medium available), S4-AC-21, S4-AC-37; plan 3.4, 5.6.

`GET /api/levels` and `LevelDto` do not change. `POST /api/games` with a valid level that is not
implemented (hard) answers 422 `LEVEL_NOT_AVAILABLE`; a value that is not a level answers
422 `INVALID_LEVEL`; no game is created and the AI is never called. The case file gains `level`.
"""

from __future__ import annotations

import functools
from pathlib import Path
from typing import Any

import _s4_api_helpers as h
import pytest

LEVELS = [
    {"id": "easy", "label": "Fácil", "available": True},
    {"id": "medium", "label": "Medio", "available": True},
    {"id": "hard", "label": "Difícil", "available": True},
]
MSG_INVALID_LEVEL = ("INVALID_LEVEL", "Nivel no válido.")
MSG_NOT_AVAILABLE = ("LEVEL_NOT_AVAILABLE", "Este nivel estará disponible próximamente.")


@pytest.fixture
def open_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    return functools.partial(h.open_s4, tmp_path, monkeypatch)


@pytest.mark.anyio
async def test_s4_ac15_levels_endpoint_lists_the_three_levels_available(open_api: Any):
    async with open_api() as env:
        response = await env.client.get("/api/levels")
    assert response.status_code == 200
    assert response.json() == LEVELS


@pytest.mark.anyio
async def test_s4_ac15_a_simulated_unimplemented_hard_is_listed_as_not_available(
    open_api: Any, monkeypatch: pytest.MonkeyPatch
):
    h.simulate_unimplemented_hard(monkeypatch)
    async with open_api() as env:
        response = await env.client.get("/api/levels")
    assert response.status_code == 200
    assert response.json() == [*LEVELS[:2], {**LEVELS[2], "available": False}]


@pytest.mark.anyio
@pytest.mark.parametrize("level_id", ["hard"])
async def test_s4_ac21_a_valid_unimplemented_level_is_not_available(
    open_api: Any, monkeypatch: pytest.MonkeyPatch, level_id: str
):
    h.simulate_unimplemented_hard(monkeypatch)  # S4-T18: Hard is implemented; simulate it not
    async with open_api() as env:
        response = await env.client.post("/api/games", json={"level": level_id})
        games = h.aapi.count_rows(env, "games")
        listed = (await env.client.get("/api/games")).json()
        calls = (env.fake.calls, env.fake.reply_calls, env.fake.feedback_calls)
    assert response.status_code == 422
    assert response.json() == h.error_body(MSG_NOT_AVAILABLE)
    assert games == 0
    assert listed == []
    assert calls == ([], [], [])


@pytest.mark.anyio
@pytest.mark.parametrize("level_id", ["x", "", "impossible", "EASY", "Hard"])
async def test_s4_ac21_a_value_that_is_not_a_level_is_invalid_level(
    open_api: Any, level_id: str
):
    async with open_api() as env:
        response = await env.client.post("/api/games", json={"level": level_id})
        games = h.aapi.count_rows(env, "games")
    assert response.status_code == 422
    assert response.json() == h.error_body(MSG_INVALID_LEVEL)
    assert games == 0


@pytest.mark.anyio
async def test_s4_ac21_a_level_of_the_wrong_type_is_invalid_request_as_in_s1(open_api: Any):
    async with open_api() as env:
        response = await env.client.post("/api/games", json={"level": 3})
        games = h.aapi.count_rows(env, "games")
        calls = (env.fake.calls, env.fake.reply_calls, env.fake.feedback_calls)
    assert response.status_code == 422
    assert response.json() == h.error_body(h.MSG_INVALID_REQUEST)
    assert games == 0
    assert calls == ([], [], [])


@pytest.mark.anyio
async def test_s4_ac21_no_unimplemented_level_game_is_ever_created_through_the_api(
    open_api: Any, monkeypatch: pytest.MonkeyPatch
):
    h.simulate_unimplemented_hard(monkeypatch)
    async with open_api() as env:
        for level_id in ("hard", "x"):
            await env.client.post("/api/games", json={"level": level_id})
        rows = [
            r["level"] for r in (await env.client.get("/api/games")).json()
        ]
        count = h.aapi.count_rows(env, "games")
    assert rows == []
    assert count == 0


@pytest.mark.anyio
async def test_s4_ac21_the_unavailable_level_does_not_wait_for_the_gate(
    open_api: Any, monkeypatch: pytest.MonkeyPatch
):
    h.simulate_unimplemented_hard(monkeypatch)
    async with open_api() as env:
        async with env.gate.hold():
            response = await env.client.post("/api/games", json={"level": "hard"})
    assert response.status_code == 422
    assert response.json() == h.error_body(MSG_NOT_AVAILABLE)


@pytest.mark.anyio
async def test_s4_ac37_the_case_file_exposes_its_level(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        body = (await env.client.get(f"/api/games/{game.id}")).json()
    assert body["level"] == "easy"
