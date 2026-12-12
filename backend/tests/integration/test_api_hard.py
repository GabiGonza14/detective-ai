"""S4-T18 (Red): Hard level available end to end over the API (B4, Fake provider).

Spec refs: S4-AC-15 (B4: three levels available), S4-AC-19b, S4-AC-20, S4-AC-21, S4-AC-22,
S4-AC-24c, S4-R-13, S4-R-19, S4-R-22; plan sections 6.7 and 6.8.

The production change of T18 is adding `Level.HARD` to `IMPLEMENTED_LEVELS`; until then
`POST /api/games {"level": "hard"}` answers 422 `LEVEL_NOT_AVAILABLE` and every test that
creates a Hard game fails on its first assertion (functionality absent, not a setup error).
The interrogation and accusation tests also need the T17 contracts (4 `others`, 5 suspects).

The reference case of a created game is `CaseFactsEngine(catalog=easy_v1).generate(level=HARD,
seed=engine_seed)`, as the Hard unit tests do.
"""

from __future__ import annotations

import functools
from pathlib import Path
from typing import Any

import _accusation_api_helpers as aapi
import _interrogation_api_helpers as iapi
import _s4_api_helpers as h
import pytest

from app.domain.catalogs import easy_v1
from app.domain.facts_engine import CaseFactsEngine
from app.domain.models import Level, Stance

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
    "cooperative",
}
LEVELS_ALL_AVAILABLE = [
    {"id": "easy", "label": "Fácil", "available": True},
    {"id": "medium", "label": "Medio", "available": True},
    {"id": "hard", "label": "Difícil", "available": True},
]
SUSPECTS = {"easy": 3, "medium": 4, "hard": 5}


@pytest.fixture
def open_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    return functools.partial(h.open_s4, tmp_path, monkeypatch)


@functools.cache
def hard_case(seed: int) -> Any:
    return CaseFactsEngine(catalog=easy_v1).generate(level=Level.HARD, seed=seed)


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


async def make_hard(env: Any) -> iapi.Game:
    """Create a Hard game through the API and pair it with its reference case."""
    index = next(env.counter)
    response = await env.client.post("/api/games", json={"level": "hard"})
    assert response.status_code == 201, response.text
    game_id = str(response.json()["game_id"])
    public = (await env.client.get(f"/api/games/{game_id}")).json()
    ids = tuple(item["id"] for item in public["suspects"])
    return iapi.Game(game_id, hard_case(env.engine_seeds[index]), ids)


async def inspect_all(env: Any, game: iapi.Game) -> aapi.Investigation:
    ids = aapi.db_ids(env.repo, game)
    for location_id in ids.locations.values():
        done = await env.client.post(aapi.inspection_path(game.id, location_id))
        assert done.status_code == 200, done.text
    return aapi.Investigation(game, ids)


async def create_level(env: Any, level: str) -> str:
    response = await env.client.post("/api/games", json={"level": level})
    assert response.status_code == 201, (level, response.text)
    return str(response.json()["game_id"])


# ---------------------------------------------------------------------------
# levels, creation and case file (S4-AC-15 B4, S4-AC-19b, S4-AC-21)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac15_b4_the_levels_endpoint_lists_the_three_levels_as_available(
    open_api: Any,
):
    async with open_api(games=0) as env:
        response = await env.client.get("/api/levels")
    assert response.status_code == 200
    assert response.json() == LEVELS_ALL_AVAILABLE


@pytest.mark.anyio
async def test_s4_ac15_b4_creating_a_hard_game_returns_201_with_only_the_game_id(
    open_api: Any,
):
    async with open_api(games=1) as env:
        response = await env.client.post("/api/games", json={"level": "hard"})
        games = aapi.count_rows(env, "games")
    assert response.status_code == 201, response.text
    assert set(response.json()) == {"game_id"}
    assert games == 1


@pytest.mark.anyio
async def test_s4_ac19b_the_hard_case_file_has_five_suspects_four_places_and_the_level(
    open_api: Any,
):
    async with open_api(games=1) as env:
        game = await make_hard(env)
        response = await env.client.get(f"/api/games/{game.id}")
    body = response.json()
    assert response.status_code == 200
    assert set(body) == CASE_KEYS
    assert body["level"] == "hard"
    assert body["closed"] is False
    assert len(body["suspects"]) == 5
    assert len({s["id"] for s in body["suspects"]}) == 5
    assert len(body["locations"]) == 4
    assert not FORBIDDEN_KEYS & json_keys(body)


@pytest.mark.anyio
async def test_s4_ac21_an_unknown_level_stays_invalid_level_while_hard_is_created(
    open_api: Any,
):
    async with open_api(games=1) as env:
        bad = await env.client.post("/api/games", json={"level": "x"})
        games_after_bad = aapi.count_rows(env, "games")
        hard = await env.client.post("/api/games", json={"level": "hard"})
    assert bad.status_code == 422
    assert bad.json() == h.error_body(("INVALID_LEVEL", "Nivel no válido."))
    assert games_after_bad == 0
    assert hard.status_code == 201, hard.text


# ---------------------------------------------------------------------------
# hints (S4-AC-24c)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac24c_a_hard_game_has_no_hints_and_the_request_is_rejected(open_api: Any):
    async with open_api(games=1) as env:
        game = await make_hard(env)
        empty = await env.client.get(h.hints_path(game.id))
        asked = await env.client.post(h.hints_path(game.id))
        after = await env.client.get(h.hints_path(game.id))
        listed = (await env.client.get("/api/games")).json()
    assert empty.status_code == 200
    assert empty.json() == {"hints": [], "limit": 0, "remaining": 0}
    assert asked.status_code == 409
    assert asked.json() == h.error_body(h.MSG_HINT_LIMIT)
    assert after.json() == {"hints": [], "limit": 0, "remaining": 0}
    assert listed[0]["hints_used"] == 0


@pytest.mark.anyio
async def test_s4_ac24c_repeated_hint_requests_in_hard_never_fail_with_a_server_error(
    open_api: Any,
):
    async with open_api(games=1) as env:
        game = await make_hard(env)
        statuses = [(await env.client.post(h.hints_path(game.id))).status_code for _ in range(3)]
    assert statuses == [409, 409, 409]


# ---------------------------------------------------------------------------
# interrogation of the five suspects, two of them evasive (S4-AC-22)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac22_the_five_hard_suspects_answer_including_the_two_evasive_ones(
    open_api: Any,
):
    async with open_api(games=1) as env:
        game = await make_hard(env)
        evasive = [i for i, s in enumerate(game.case.suspects) if not s.private.cooperative]
        responses = [await iapi.post_message(env, game, i, QUESTION) for i in range(5)]
        replies = len(env.fake.reply_calls)
        conversations = [await iapi.get_conversation(env, game, i) for i in range(5)]
    assert len(evasive) == 2
    for index, response in enumerate(responses):
        assert response.status_code == 201, (index, response.text)
    assert replies == 5
    for index, conversation in enumerate(conversations):
        turns = conversation.json()["turns"]
        assert [t["player_message"] for t in turns] == [QUESTION], index
        assert turns[0]["suspect_reply"].strip(), index


@pytest.mark.anyio
async def test_s4_ac22_an_evasive_suspect_keeps_answering_over_several_turns(open_api: Any):
    async with open_api(games=1) as env:
        game = await make_hard(env)
        evasive = next(i for i, s in enumerate(game.case.suspects) if not s.private.cooperative)
        for turn in range(3):
            response = await iapi.post_message(env, game, evasive, f"{QUESTION} {turn}")
            assert response.status_code == 201, (turn, response.text)
        body = (await iapi.get_conversation(env, game, evasive)).json()
    assert len(body["turns"]) == 3
    assert body["turns_remaining"] == body["turn_limit"] - 3


# ---------------------------------------------------------------------------
# notes and list (S4-AC-19b)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac19b_notes_work_in_a_hard_game(open_api: Any):
    async with open_api(games=1) as env:
        game = await make_hard(env)
        added = await h.add_note(env, game.id, "El mozo dudó al responder.")
        note_id = added.json()["id"]
        edited = await env.client.put(h.notes_path(game.id, note_id), json={"text": "v2"})
        listed = await env.client.get(h.notes_path(game.id))
        removed = await env.client.delete(h.notes_path(game.id, note_id))
        after = await env.client.get(h.notes_path(game.id))
    assert added.status_code == 201, added.text
    assert edited.status_code == 200
    assert [n["text"] for n in listed.json()["notes"]] == ["v2"]
    assert removed.status_code == 204
    assert after.json()["notes"] == []


@pytest.mark.anyio
async def test_s4_ac19b_the_hard_game_is_listed_with_its_level_and_no_result(open_api: Any):
    async with open_api(games=1) as env:
        game = await make_hard(env)
        listed = (await env.client.get("/api/games")).json()
    assert [(row["game_id"], row["level"], row["closed"]) for row in listed] == [
        (game.id, "hard", False)
    ]
    assert set(listed[0]) == h.SUMMARY_KEYS
    assert (listed[0]["verdict"], listed[0]["score"], listed[0]["hints_used"]) == (None, None, 0)


# ---------------------------------------------------------------------------
# accusation (S4-AC-20)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac20_a_right_hard_accusation_scores_40_30_30_and_reveals_the_solution(
    open_api: Any,
):
    async with open_api(games=1) as env:
        game = await make_hard(env)
        inv = await inspect_all(env, game)
        before = await aapi.get_result(env, game.id)
        case_before = (await env.client.get(f"/api/games/{game.id}")).json()
        posted = await aapi.post_accusation(env, inv)
        after = await aapi.get_result(env, game.id)
        case_after = (await env.client.get(f"/api/games/{game.id}")).json()
    assert before.status_code == 409
    assert before.json() == h.error_body(aapi.MSG_GAME_NOT_CLOSED)
    assert not FORBIDDEN_KEYS & json_keys(case_before)
    assert case_before["closed"] is False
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
    assert case_after["level"] == "hard"


@pytest.mark.anyio
async def test_s4_ac20_a_wrong_hard_culprit_scores_zero_for_the_culprit_and_is_unsolved(
    open_api: Any,
):
    async with open_api(games=1) as env:
        game = await make_hard(env)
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


@pytest.mark.anyio
async def test_s4_ac20_the_fifth_hard_suspect_can_be_accused(open_api: Any):
    async with open_api(games=1) as env:
        game = await make_hard(env)
        inv = await inspect_all(env, game)
        fifth = game.case.suspects[4].public.key
        posted = await aapi.post_accusation(env, inv, accused=fifth)
    assert posted.status_code == 201, posted.text
    body = posted.json()
    assert body["culprit"]["correct"] is (fifth == game.case.solution.culprit_key)
    assert set(body["solution"]) == aapi.SOLUTION_KEYS


@pytest.mark.anyio
async def test_s4_ac20_the_hard_distractor_is_not_pertinent_and_scores_nothing(open_api: Any):
    async with open_api(games=1) as env:
        game = await make_hard(env)
        inv = await inspect_all(env, game)
        pertinent = list(aapi.unit_helpers().pertinent_keys(game.case))
        distractors = [e.key for e in game.case.evidence if e.stance is Stance.NEUTRAL]
        assert len(distractors) == 1
        posted = await aapi.post_accusation(env, inv, evidence=[pertinent[0], distractors[0]])
    assert posted.status_code == 201, posted.text
    body = posted.json()
    assert body["evidence"]["points"] == 10
    assert [e["id"] for e in body["evidence"]["pertinent"]] == [inv.ids.evidence[pertinent[0]]]
    assert [e["id"] for e in body["evidence"]["not_pertinent"]] == [
        inv.ids.evidence[distractors[0]]
    ]
    assert body["score"] == 40 + 30 + 10


@pytest.mark.anyio
async def test_s4_ac20_a_closed_hard_game_rejects_a_second_accusation(open_api: Any):
    async with open_api(games=1) as env:
        game = await make_hard(env)
        inv = await inspect_all(env, game)
        first = await aapi.post_accusation(env, inv)
        second = await aapi.post_accusation(env, inv)
    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json() == h.error_body(h.MSG_GAME_CLOSED)


# ---------------------------------------------------------------------------
# resuming saved games and compatibility (S4-R-13)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_r13_a_saved_hard_game_resumes_after_restarting_the_app(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    db = tmp_path / "resume-hard.sqlite3"
    async with h.open_s4(tmp_path, monkeypatch, db_file=db, games=1) as env:
        game = await make_hard(env)
        sent = await iapi.post_message(env, game, 4, QUESTION)
        note = await h.add_note(env, game.id, "Nota guardada")
        assert sent.status_code == 201, sent.text
        assert note.status_code == 201, note.text
    async with h.open_s4(tmp_path, monkeypatch, db_file=db, games=0) as env:
        listed = (await env.client.get("/api/games")).json()
        case = (await env.client.get(f"/api/games/{game.id}")).json()
        conversation = (await iapi.get_conversation(env, game, 4)).json()
        notes = (await env.client.get(h.notes_path(game.id))).json()
        hints = await env.client.get(h.hints_path(game.id))
        again = await iapi.post_message(env, game, 0, QUESTION)
    assert [(r["game_id"], r["level"], r["closed"]) for r in listed] == [(game.id, "hard", False)]
    assert (case["level"], len(case["suspects"]), case["closed"]) == ("hard", 5, False)
    assert [t["player_message"] for t in conversation["turns"]] == [QUESTION]
    assert [n["text"] for n in notes["notes"]] == ["Nota guardada"]
    assert hints.json() == {"hints": [], "limit": 0, "remaining": 0}
    assert again.status_code == 201, again.text


@pytest.mark.anyio
async def test_s4_r13_easy_and_medium_games_saved_before_keep_working_next_to_a_hard_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    db = tmp_path / "mixed-levels.sqlite3"
    async with h.open_s4(tmp_path, monkeypatch, db_file=db, games=3) as env:
        ids = {level: await create_level(env, level) for level in ("easy", "medium", "hard")}
    async with h.open_s4(tmp_path, monkeypatch, db_file=db, games=0) as env:
        listed = {r["game_id"]: r["level"] for r in (await env.client.get("/api/games")).json()}
        for level, game_id in ids.items():
            case = (await env.client.get(f"/api/games/{game_id}")).json()
            assert (case["level"], len(case["suspects"])) == (level, SUSPECTS[level])
            first = case["suspects"][0]["id"]
            sent = await env.client.post(
                iapi.messages_path(game_id, first), json={"message": QUESTION}
            )
            assert sent.status_code == 201, (level, sent.text)
            hints = (await env.client.get(h.hints_path(game_id))).json()
            assert hints["limit"] == {"easy": 3, "medium": 1, "hard": 0}[level]
    assert listed == {game_id: level for level, game_id in ids.items()}
