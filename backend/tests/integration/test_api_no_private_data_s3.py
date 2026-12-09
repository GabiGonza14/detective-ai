"""S3-T5 (Red): leak scan of the accusation routes and of the logs (slice 3).

Spec refs: S3-R-17, 18, 20, 27; S3-AC-17, 18, 27; plan section 6 and the risks of section 10.
The scanners and the private-data helpers are the ones of `test_api_no_private_data` (slices 1
and 2), reused through that module.

Before the closing (AC-17), four Fake games are played through every response and error of the
whole API, including the new ones: the case file, inspections, conversations and messages, the
motives, the result (409), and every kind of rejected accusation (invalid body, invalid
accusation, unknown game, busy gate, undiscovered evidence, `PUT`/`DELETE`). Every response is
scanned for the solution (method, motive text of the case, real timeline, theft time), the
culprit as such (solution keys) and the private data of the case. `GET /api/motives` lists the
whole catalog, the motive text of every case included: that is allowed only because the list is
independent of the game, so the tests prove that independence instead of the absence of the text.
The error of an accusation must not reveal whether the accused is the culprit.

After the closing (AC-18, AC-27), the result shows the solution and nothing else that is private,
and the logs of the whole lifecycle carry neither the reasoning, the solution nor the feedback.
"""

from __future__ import annotations

import functools
import importlib
import json
import logging
import re
from pathlib import Path
from typing import Any, NamedTuple

import _accusation_api_helpers as aapi
import _interrogation_api_helpers as iapi
import pytest
import test_api_no_private_data as base

from app.domain.catalogs import easy_v1
from app.domain.models import normalize_text

GAMES = 4
LOG_GAMES = 3
SUSPECTS = 3
TAG = "ZORGNAK-RAZONAMIENTO-4417"
PLAYER_TAG = "PREGUNTA-ZQ"
TIMELINE_RE = re.compile(r"\d{2}:\d{2} — ")
S3_NEVER_PRESENT_KEYS = base.S2_NEVER_PRESENT_KEYS | {
    "verdict",
    "score",
    "accusation",
    "pertinent",
    "not_pertinent",
    "reasoning",
    "revelation",
    "evidence_points",
    "culprit_name",
}
EXPECTED_S3_CODES = {
    "INVALID_ACCUSATION",
    "INVALID_REQUEST",
    "GAME_NOT_FOUND",
    "INFERENCE_IN_PROGRESS",
    "GAME_NOT_CLOSED",
    "NOT_FOUND",
}
SAME_MESSAGE_LABELS = (
    "invalid_culprit",
    "invalid_innocent",
    "bad_motive",
    "blank_reasoning",
    "undiscovered",
    "invalid_late",
)


class Exchange(NamedTuple):
    label: str
    game: int | None
    suspect: int | None  # asked suspect; None where no suspect is authorized to speak
    status: int
    text: str
    payload: Any


class World(NamedTuple):
    references: list[Any]
    engine_seeds: list[int]
    narrative_seeds: list[int]
    exchanges: list[Exchange]
    timelines: list[tuple[str, ...]]


@pytest.fixture
def open_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    return functools.partial(aapi.open_api, tmp_path, monkeypatch)


def recorder(exchanges: list[Exchange]) -> Any:
    def record(
        label: str, game: int | None, suspect: int | None, response: Any, status: int
    ) -> Any:
        assert response.status_code == status, (label, response.status_code, response.text)
        exchanges.append(
            Exchange(label, game, suspect, response.status_code, response.text, response.json())
        )
        return response

    return record


def timeline_of(env: Any, game_id: str) -> tuple[str, ...]:
    revelation = importlib.import_module("app.domain.revelation")
    return tuple(revelation.reveal(env.repo.load_evaluation_basis(game_id)).timeline)


# ---------------------------------------------------------------------------
# the games before the closing
# ---------------------------------------------------------------------------
async def play_open(env: Any) -> tuple[list[Exchange], list[tuple[str, ...]]]:
    """Play `GAMES` games through every route and error path, without closing any."""
    exchanges: list[Exchange] = []
    timelines: list[tuple[str, ...]] = []
    record = recorder(exchanges)
    client = env.client
    record("motives", None, None, await client.get("/api/motives"), 200)
    for g in range(GAMES):
        game = await iapi.make_game(env)
        inv = aapi.Investigation(game, aapi.db_ids(env.repo, game))
        case = game.case
        timelines.append(timeline_of(env, game.id))
        path = aapi.accusation_path(game.id)
        reasoning = f"{TAG} {aapi.REASONING}"
        innocent = next(
            s.public.key for s in case.suspects if s.public.key != case.solution.culprit_key
        )
        case_before = await client.get(f"/api/games/{game.id}")
        record("case_before", g, None, case_before, 200)
        listed = await client.get(f"/api/games/{game.id}/evidence")
        record("evidence_before", g, None, listed, 200)
        record("result_open", g, None, await aapi.get_result(env, game.id), 409)

        # every rejected accusation, with nothing discovered yet
        for who, accused in (("culprit", case.solution.culprit_key), ("innocent", innocent)):
            body = aapi.accusation_body(inv, accused=accused, evidence=[], reasoning=reasoning)
            record(f"invalid_{who}", g, None, await client.post(path, json=body), 422)
        body = aapi.accusation_body(inv, reasoning=reasoning)
        record("undiscovered", g, None, await client.post(path, json=body), 422)
        wrong = {**body, "motive_id": "no_such_motive"}
        record("bad_motive", g, None, await client.post(path, json=wrong), 422)
        blank = {**body, "reasoning": " "}
        record("blank_reasoning", g, None, await client.post(path, json=blank), 422)
        record("bad_request", g, None, await client.post(path, json={**body, "extra": 1}), 422)
        unknown = aapi.accusation_path(base.MISSING_ID)
        record("no_game", g, None, await client.post(unknown, json=body), 404)
        async with env.gate.hold():
            record("busy", g, None, await client.post(path, json=body), 409)
        record("put", g, None, await client.put(path, json=body), 404)
        record("delete", g, None, await client.delete(path), 404)

        # the investigation itself
        locations = case_before.json()["locations"]
        for location in locations:
            inspected = await client.post(aapi.inspection_path(game.id, location["id"]))
            record("inspect", g, None, inspected, 200)
        again = await client.post(aapi.inspection_path(game.id, locations[0]["id"]))
        record("reinspect", g, None, again, 200)
        listed = await client.get(f"/api/games/{game.id}/evidence")
        record("evidence_after", g, None, listed, 200)
        for s in range(SUSPECTS):
            record("conv_empty", g, s, await iapi.get_conversation(env, game, s), 200)
            for n in range(2):
                message = f"{PLAYER_TAG}-{g}-{s}-{n} ¿qué puedes contarme?"
                record("turn", g, s, await iapi.post_message(env, game, s, message), 201)
            record("conv_full", g, s, await iapi.get_conversation(env, game, s), 200)
        record("motives", g, None, await client.get("/api/motives"), 200)
        record("result_open", g, None, await aapi.get_result(env, game.id), 409)
        empty = aapi.accusation_body(inv, accused=case.solution.culprit_key, evidence=[])
        record("invalid_late", g, None, await client.post(path, json=empty), 422)
        record("case_after", g, None, await client.get(f"/api/games/{game.id}"), 200)
    return exchanges, timelines


async def play_world(open_api: Any) -> World:
    async with open_api(games=GAMES) as env:
        exchanges, timelines = await play_open(env)
        engine_seeds, narrative_seeds = env.engine_seeds, env.narrative_seeds
    references = [iapi.reference_case(seed) for seed in engine_seeds]
    return World(references, engine_seeds, narrative_seeds, exchanges, timelines)


def all_values(world: World, *, motive_text: bool) -> list[str]:
    """Private values of every game (the motive texts only where they may not appear)."""
    values: list[str] = []
    for index, case in enumerate(world.references):
        found = base.private_values(case, world.engine_seeds[index], world.narrative_seeds[index])
        values += found if motive_text else [v for v in found if v != case.solution.motive_text]
    return values


# ---------------------------------------------------------------------------
# the scan covers every path (guards against a vacuous scan)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s3_ac17_the_exercise_covers_every_route_and_error_path(open_api: Any):
    world = await play_world(open_api)
    labels = [ex.label for ex in world.exchanges]
    assert labels.count("motives") == 1 + GAMES
    assert labels.count("turn") == GAMES * SUSPECTS * 2
    assert labels.count("inspect") == GAMES * 4
    for label in ("invalid_culprit", "invalid_innocent", "undiscovered", "bad_motive", "busy"):
        assert labels.count(label) == GAMES, label
    codes = {ex.payload["error"]["code"] for ex in world.exchanges if ex.status >= 400}
    assert EXPECTED_S3_CODES <= codes


# ---------------------------------------------------------------------------
# AC-17: nothing of the solution or of the private data before the closing
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s3_ac17_no_response_before_the_closing_has_a_solution_or_private_key(
    open_api: Any,
):
    world = await play_world(open_api)
    for ex in world.exchanges:
        leaked = S3_NEVER_PRESENT_KEYS.intersection(base.json_keys(ex.payload))
        assert not leaked, f"{ex.label} (game {ex.game}): private keys {sorted(leaked)}"


@pytest.mark.anyio
async def test_s3_ac17_no_response_before_the_closing_has_a_private_value_or_canonical_key(
    open_api: Any,
):
    world = await play_world(open_api)
    keys = [key for case in world.references for key in base.private_keys(case)]
    # `private_keys` holds the `motive_id` of each case ('blackmail', ...), which are ids of the
    # catalog: they only may appear in the motives list. Every other key stays scanned there.
    catalog_ids = {motive.id for motive in easy_v1.MOTIVES}
    motive_list_keys = [key for key in keys if key not in catalog_ids]
    for ex in world.exchanges:
        where = f"{ex.label} (game {ex.game}, suspect {ex.suspect})"
        # The motives list holds every catalog text and id, those of the cases included: it is
        # the same list for every game (tested below), so they are not private there.
        forbidden = all_values(world, motive_text=ex.label != "motives")
        case = world.references[ex.game] if ex.game is not None else None
        own = case.suspects[ex.suspect] if case is not None and ex.suspect is not None else None
        if case is not None and own is not None:
            forbidden += base.foreign_facts(case, own)
        stripped, descriptions = base.split_evidence_descriptions(ex.payload)
        allowed = own.private.declared_alibi.base_text if own is not None else ""
        haystack = base.scrub(stripped, allowed)
        found = [value for value in forbidden if normalize_text(value) in haystack]
        assert not found, f"{where}: private values found: {found}"
        if ex.label == "motives":
            assert ex.payload == [{"id": m.id, "label": m.text} for m in easy_v1.MOTIVES], where
            base.assert_no_keys(haystack, motive_list_keys, where)
        else:
            base.assert_no_keys(haystack, keys, where)
        if case is not None:
            base_texts = {fact.base_text for fact in case.evidence}
            assert all(d in base_texts for d in descriptions), where  # discovered evidence only


@pytest.mark.anyio
async def test_s3_ac17_the_theft_time_and_the_real_timeline_never_appear_before_the_closing(
    open_api: Any,
):
    world = await play_world(open_api)
    for ex in world.exchanges:
        where = f"{ex.label} (game {ex.game}, suspect {ex.suspect})"
        assert not TIMELINE_RE.search(ex.text), where
        if ex.game is None:
            continue
        case = world.references[ex.game]
        own = case.suspects[ex.suspect] if ex.suspect is not None else None
        stripped, _ = base.split_evidence_descriptions(ex.payload)
        allowed = own.private.declared_alibi.base_text if own is not None else ""
        assert base.theft_time(case) not in base.scrub(stripped, allowed), where
        for line in world.timelines[ex.game]:
            assert normalize_text(line) not in normalize_text(ex.text), (where, line)


@pytest.mark.anyio
async def test_s3_ac17_the_error_of_an_accusation_does_not_reveal_the_culprit(open_api: Any):
    world = await play_world(open_api)
    for g in range(GAMES):
        mine = [ex for ex in world.exchanges if ex.game == g]
        culprit = next(ex for ex in mine if ex.label == "invalid_culprit")
        innocent = next(ex for ex in mine if ex.label == "invalid_innocent")
        assert (culprit.status, culprit.text) == (innocent.status, innocent.text)
        # one fixed message for every rule: it does not say which rule failed
        texts = {ex.text for ex in mine if ex.label in SAME_MESSAGE_LABELS}
        assert len(texts) == 1
        assert json.loads(texts.pop()) == iapi.error_body(aapi.MSG_INVALID_ACCUSATION)


@pytest.mark.anyio
async def test_s3_ac17_the_motives_are_one_list_for_every_game_and_every_moment(open_api: Any):
    world = await play_world(open_api)
    lists = [ex.text for ex in world.exchanges if ex.label == "motives"]
    assert len(lists) == 1 + GAMES
    assert len(set(lists)) == 1  # before any game, during and after the investigation
    assert world.exchanges[0].payload == [{"id": m.id, "label": m.text} for m in easy_v1.MOTIVES]
    # the games differ, so the list cannot have been built from any of them
    assert len({case.solution.model_dump_json() for case in world.references}) == GAMES


@pytest.mark.anyio
async def test_s3_ac17_every_error_of_the_accusation_routes_is_one_of_the_fixed_messages(
    open_api: Any,
):
    world = await play_world(open_api)
    for ex in world.exchanges:
        if ex.status < 400:
            continue
        where = f"{ex.label} (game {ex.game})"
        assert set(ex.payload) == {"error"}, where
        assert set(ex.payload["error"]) == {"code", "message"}, where
        found = (ex.status, ex.payload["error"]["code"], ex.payload["error"]["message"])
        assert found in aapi.S3_ROUTE_ERRORS, f"{where}: {found}"
        assert TAG not in ex.text, where  # the rejected reasoning is never echoed


# ---------------------------------------------------------------------------
# AC-18 and AC-27: after the closing
# ---------------------------------------------------------------------------
class Lifecycle(NamedTuple):
    references: list[Any]
    engine_seeds: list[int]
    narrative_seeds: list[int]
    results: list[Any]  # (the 201, the later GET) of each game
    solution_strings: list[str]  # method, motive, culprit, timeline and feedback lines
    minutes: list[str]  # real theft time of each game


async def play_lifecycle(open_api: Any) -> Lifecycle:
    results: list[Any] = []
    solution_strings: list[str] = []
    minutes: list[str] = []
    async with open_api(games=LOG_GAMES) as env:
        for _ in range(LOG_GAMES):
            inv = await aapi.open_investigation(env)
            game = inv.game
            asked = await iapi.post_message(env, game, 0, f"{PLAYER_TAG} pregunta")
            assert asked.status_code == 201
            path = aapi.accusation_path(game.id)
            body = aapi.accusation_body(inv, reasoning=f"{TAG} {aapi.REASONING}")
            rejected = await env.client.post(path, json={**body, "evidence_ids": []})
            assert rejected.status_code == 422
            posted = await env.client.post(path, json=body)
            assert posted.status_code == 201, posted.text
            read = await aapi.get_result(env, game.id)
            assert (await env.client.post(path, json=body)).status_code == 409
            late = await iapi.post_message(env, game, 0, "otra pregunta")
            assert late.status_code == 409
            place = next(iter(inv.ids.locations.values()))
            assert (await env.client.post(aapi.inspection_path(game.id, place))).status_code == 409
            results.append((posted.json(), read.json()))
            result = posted.json()
            solution = result["solution"]
            solution_strings += [solution["method"], solution["motive"], solution["culprit_name"]]
            solution_strings += [*solution["timeline"], *result["feedback"]["text"].split("\n")]
            minutes.append(solution["theft_time"])
        engine_seeds, narrative_seeds = env.engine_seeds, env.narrative_seeds
    references = [iapi.reference_case(seed) for seed in engine_seeds]
    return Lifecycle(references, engine_seeds, narrative_seeds, results, solution_strings, minutes)


@pytest.mark.anyio
async def test_s3_ac18_the_closed_result_shows_the_solution_and_no_other_private_data(
    open_api: Any,
):
    life = await play_lifecycle(open_api)
    keys = [key for case in life.references for key in base.private_keys(case)]
    for index, (posted, read) in enumerate(life.results):
        where = f"result of game {index}"
        case = life.references[index]
        assert posted == read
        assert set(posted) == aapi.RESULT_KEYS
        solution = posted["solution"]
        assert solution["method"] == case.solution.method_text
        assert solution["motive"] == case.solution.motive_text
        assert solution["theft_time"] == base.theft_time(case)
        assert base.UUID_RE.search(json.dumps(solution)) is None  # readable text, no ids
        revealed = {case.solution.method_text, case.solution.motive_text}
        private = [
            value
            for value in base.private_values(
                case, life.engine_seeds[index], life.narrative_seeds[index]
            )
            if value not in revealed
        ]
        base.assert_absent(json.dumps(posted, ensure_ascii=False), private, where)
        outside = {key: value for key, value in posted.items() if key != "solution"}
        base.assert_no_keys(json.dumps(outside, ensure_ascii=False), keys, where)


@pytest.mark.anyio
@pytest.mark.parametrize("log_level", [logging.INFO, logging.DEBUG], ids=["info", "debug"])
async def test_s3_ac27_logs_of_the_whole_lifecycle_have_no_reasoning_solution_or_feedback(
    log_level: int, caplog: pytest.LogCaptureFixture, open_api: Any
):
    caplog.set_level(log_level)
    life = await play_lifecycle(open_api)
    forbidden = [TAG, PLAYER_TAG, "otra pregunta", *life.solution_strings]
    for index, case in enumerate(life.references):
        forbidden += base.private_values(
            case, life.engine_seeds[index], life.narrative_seeds[index]
        )
    keys = [key for case in life.references for key in base.private_keys(case)]
    # The httpx logger belongs to the test CLIENT (it logs the URL the test itself sends); every
    # other logger is still checked, including the formatted exception text of each record.
    server_records = [
        record
        for record in caplog.records
        if record.name != "httpx" and not record.name.startswith("httpx.")
    ]
    server_text = "\n".join(caplog.handler.format(record) for record in server_records)
    messages = "\n".join(record.getMessage() for record in server_records)
    base.assert_absent(server_text, forbidden, "caplog.text (server loggers)")
    base.assert_absent(messages, forbidden, "messages")
    base.assert_no_keys(messages, keys, "messages")
    for minute in life.minutes:
        assert minute not in messages
    assert not [record for record in server_records if record.exc_info]
