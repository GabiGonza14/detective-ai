"""S4-T13 (Red): Medium level available end to end over the API (B3, Fake provider).

Spec refs: S4-AC-15 (B3), S4-AC-19a, S4-AC-20, S4-AC-24a, S4-AC-21 (Hard stays unavailable),
S4-R-14, S4-R-17, S4-R-22; plan sections 5.5 and 5.6.

The only production change of B3 is adding `Level.MEDIUM` to `IMPLEMENTED_LEVELS`; until then
`POST /api/games {"level": "medium"}` answers 422 `LEVEL_NOT_AVAILABLE` and every test here fails
on its first assertion (functionality absent, not an import or setup error).

The reference case of a created game is `CaseFactsEngine(catalog=easy_v1).generate(level=MEDIUM,
seed=engine_seed)`, as the Medium unit tests do (`tests/unit/_medium_helpers.py`).
"""

from __future__ import annotations

import functools
import importlib
from pathlib import Path
from typing import Any

import _accusation_api_helpers as aapi
import _interrogation_api_helpers as iapi
import _s4_api_helpers as h
import pytest

SOLVED = "Caso resuelto"
UNSOLVED = "Caso no resuelto"
QUESTION = "¿Dónde estabas cuando ocurrió el robo?"
CASE_KEYS = {
    "game_id",
    "title",
    "discovery_time",
    "origin",
    "victim",
    "stolen_item",
    "suspects",
    "locations",
    "closed",
    "level",
}
FORBIDDEN_KEYS = {
    "solution",
    "culprit",
    "culprit_id",
    "culprit_key",
    "culprit_name",
    "method",
    "motive",
    "timeline",
    "alibi",
    "declared_alibi",
    "whereabouts",
    "secret",
    "stance",
    "points_to",
    "seed",
    "theft_time",
    "reasoning",
    "revelation",
}
MEDIUM_HINT_LIMIT = 1


@pytest.fixture
def open_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    return functools.partial(h.open_s4, tmp_path, monkeypatch)


def medium_case(seed: int) -> Any:
    h.unit_helpers()  # puts tests/unit on sys.path
    return importlib.import_module("_medium_helpers").medium_case(seed)


def distractor_keys(case: Any) -> list[str]:
    return list(importlib.import_module("_medium_helpers").distractor_keys(case))


def json_keys(value: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(value, dict):
        for key, item in value.items():
            found.add(str(key).lower())
            found |= json_keys(item)
    elif isinstance(value, list):
        for item in value:
            found |= json_keys(item)
    return found


async def make_medium(env: Any) -> iapi.Game:
    """Create a Medium game through the API and pair it with its reference case."""
    index = next(env.counter)
    response = await env.client.post("/api/games", json={"level": "medium"})
    assert response.status_code == 201, response.text
    game_id = str(response.json()["game_id"])
    public = (await env.client.get(f"/api/games/{game_id}")).json()
    ids = tuple(item["id"] for item in public["suspects"])
    return iapi.Game(game_id, medium_case(env.engine_seeds[index]), ids)


async def inspect_all(env: Any, game: iapi.Game) -> aapi.Investigation:
    ids = aapi.db_ids(env.repo, game)
    for location_id in ids.locations.values():
        done = await env.client.post(aapi.inspection_path(game.id, location_id))
        assert done.status_code == 200, done.text
    return aapi.Investigation(game, ids)


# ---------------------------------------------------------------------------
# creation and case file (S4-AC-15 B3, S4-AC-19a, S4-AC-21)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac15_b3_creating_a_medium_game_returns_201_with_only_the_game_id(
    open_api: Any,
):
    async with open_api(games=1) as env:
        response = await env.client.post("/api/games", json={"level": "medium"})
        games = aapi.count_rows(env, "games")
    assert response.status_code == 201, response.text
    assert set(response.json()) == {"game_id"}
    assert games == 1


@pytest.mark.anyio
async def test_s4_ac19a_the_medium_case_file_has_four_suspects_and_the_level_without_solution(
    open_api: Any,
):
    async with open_api(games=1) as env:
        game = await make_medium(env)
        response = await env.client.get(f"/api/games/{game.id}")
    body = response.json()
    assert response.status_code == 200
    assert set(body) == CASE_KEYS
    assert body["level"] == "medium"
    assert body["closed"] is False
    assert len(body["suspects"]) == 4
    assert len({s["id"] for s in body["suspects"]}) == 4
    assert len(body["locations"]) == 4
    assert not FORBIDDEN_KEYS & json_keys(body)


@pytest.mark.anyio
async def test_s4_ac19a_the_four_medium_suspects_answer_and_the_medium_game_is_listed(
    open_api: Any,
):
    async with open_api(games=1) as env:
        game = await make_medium(env)
        for index in range(4):
            response = await iapi.post_message(env, game, index, QUESTION)
            assert response.status_code == 201, (index, response.text)
        listed = (await env.client.get("/api/games")).json()
    assert [(row["game_id"], row["level"], row["closed"]) for row in listed] == [
        (game.id, "medium", False)
    ]
    assert set(listed[0]) == h.SUMMARY_KEYS


@pytest.mark.anyio
async def test_s4_ac21_an_unimplemented_level_stays_unavailable_while_medium_is_created(
    open_api: Any, monkeypatch: pytest.MonkeyPatch
):
    h.simulate_unimplemented_hard(monkeypatch)  # S4-T18: Hard is implemented; simulate it not
    async with open_api(games=1) as env:
        hard = await env.client.post("/api/games", json={"level": "hard"})
        games_after_hard = aapi.count_rows(env, "games")
        medium = await env.client.post("/api/games", json={"level": "medium"})
    assert hard.status_code == 422
    assert hard.json() == h.error_body(
        ("LEVEL_NOT_AVAILABLE", "Este nivel estará disponible próximamente.")
    )
    assert games_after_hard == 0
    assert medium.status_code == 201, medium.text


# ---------------------------------------------------------------------------
# hints (S4-AC-24a)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac24a_a_medium_game_has_one_hint_and_rejects_the_second(open_api: Any):
    async with open_api(games=1) as env:
        game = await make_medium(env)
        empty = await env.client.get(h.hints_path(game.id))
        first = await env.client.post(h.hints_path(game.id))
        second = await env.client.post(h.hints_path(game.id))
        after = await env.client.get(h.hints_path(game.id))
    assert empty.status_code == 200
    assert empty.json() == {"hints": [], "limit": MEDIUM_HINT_LIMIT, "remaining": 1}
    assert first.status_code == 201, first.text
    assert set(first.json()) == h.HINT_CREATED_KEYS
    assert first.json()["index"] == 0  # hint indexes are 0-based (api.md, HintCreatedDto)
    assert first.json()["remaining"] == 0
    assert second.status_code == 409
    assert second.json() == h.error_body(h.MSG_HINT_LIMIT)
    assert after.json()["limit"] == MEDIUM_HINT_LIMIT
    assert after.json()["remaining"] == 0
    assert len(after.json()["hints"]) == 1


@pytest.mark.anyio
async def test_s4_ac24a_the_medium_hint_counts_in_the_list_summary(open_api: Any):
    async with open_api(games=1) as env:
        game = await make_medium(env)
        await h.request_hints(env, game.id, 1)
        listed = (await env.client.get("/api/games")).json()
    assert listed[0]["level"] == "medium"
    assert listed[0]["hints_used"] == 1


# ---------------------------------------------------------------------------
# accusation (S4-AC-20)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac20_a_right_medium_accusation_scores_40_30_30_and_reveals_the_solution(
    open_api: Any,
):
    async with open_api(games=1) as env:
        game = await make_medium(env)
        inv = await inspect_all(env, game)
        before = await aapi.get_result(env, game.id)
        case_before = (await env.client.get(f"/api/games/{game.id}")).json()
        posted = await aapi.post_accusation(env, inv)
        after = await aapi.get_result(env, game.id)
        case_after = (await env.client.get(f"/api/games/{game.id}")).json()
    # Nothing of the solution before the closing.
    assert before.status_code == 409
    assert before.json() == h.error_body(aapi.MSG_GAME_NOT_CLOSED)
    assert not FORBIDDEN_KEYS & json_keys(case_before)
    assert case_before["closed"] is False
    # 40 + 30 + 30 and the solution only now.
    assert posted.status_code == 201, posted.text
    body = posted.json()
    assert set(body) == aapi.RESULT_KEYS
    assert (body["verdict"], body["score"]) == (SOLVED, 100)
    assert body["culprit"] == {"correct": True, "points": 40}
    assert body["motive"] == {"correct": True, "points": 30}
    assert body["evidence"]["points"] == 30
    assert len(body["evidence"]["pertinent"]) == 3
    assert body["evidence"]["not_pertinent"] == []
    assert set(body["solution"]) == aapi.SOLUTION_KEYS
    culprit_key = game.case.solution.culprit_key
    culprit = next(s for s in game.case.suspects if s.public.key == culprit_key)
    assert body["solution"]["culprit_name"] == culprit.public.name
    assert after.status_code == 200
    assert after.json() == body
    assert case_after["closed"] is True
    assert case_after["level"] == "medium"


@pytest.mark.anyio
async def test_s4_ac20_a_wrong_medium_culprit_scores_zero_for_the_culprit_and_is_unsolved(
    open_api: Any,
):
    async with open_api(games=1) as env:
        game = await make_medium(env)
        inv = await inspect_all(env, game)
        culprit_key = game.case.solution.culprit_key
        innocent = next(s.public.key for s in game.case.suspects if s.public.key != culprit_key)
        posted = await aapi.post_accusation(env, inv, accused=innocent)
    assert posted.status_code == 201, posted.text
    body = posted.json()
    assert body["culprit"] == {"correct": False, "points": 0}
    assert body["motive"] == {"correct": True, "points": 30}
    assert body["score"] == 60
    assert body["verdict"] == UNSOLVED
    assert set(body["solution"]) == aapi.SOLUTION_KEYS


@pytest.mark.anyio
async def test_s4_ac20_a_cited_distractor_is_not_pertinent_and_scores_nothing(open_api: Any):
    async with open_api(games=1) as env:
        game = await make_medium(env)
        inv = await inspect_all(env, game)
        pertinent = list(aapi.unit_helpers().pertinent_keys(game.case))
        distractor = distractor_keys(game.case)
        assert len(distractor) == 2
        posted = await aapi.post_accusation(env, inv, evidence=[pertinent[0], distractor[0]])
    assert posted.status_code == 201, posted.text
    body = posted.json()
    assert body["evidence"]["points"] == 10
    assert [e["id"] for e in body["evidence"]["pertinent"]] == [inv.ids.evidence[pertinent[0]]]
    assert [e["id"] for e in body["evidence"]["not_pertinent"]] == [
        inv.ids.evidence[distractor[0]]
    ]
    assert body["score"] == 40 + 30 + 10


@pytest.mark.anyio
async def test_s4_ac20_a_closed_medium_game_rejects_the_second_accusation_and_more_hints(
    open_api: Any,
):
    async with open_api(games=1) as env:
        game = await make_medium(env)
        inv = await inspect_all(env, game)
        first = await aapi.post_accusation(env, inv)
        second = await aapi.post_accusation(env, inv)
        hint = await env.client.post(h.hints_path(game.id))
    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json() == h.error_body(h.MSG_GAME_CLOSED)
    assert hint.status_code == 409
    assert hint.json() == h.error_body(h.MSG_GAME_CLOSED)
