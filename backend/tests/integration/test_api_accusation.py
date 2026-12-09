"""S3-T5 (Red): API of the accusation (`POST`/`GET /api/games/{id}/accusation`, `GET /api/motives`).

Spec refs: S3-R-2, 5, 6, 17..19, 21..27, 30, 31; S3-AC-1, 2, 4, 5..7, 14, 18, 19, 21..26, 29;
plan section 6 (routes, DTO, codes and fixed messages), section 4 (shared gate) and section 1
(composition).

Imposed interface (see `_accusation_api_helpers`):

    app.main.create_app(settings, *, service=None, interrogation=None, accusation=None)
    app.api.dto: AccusationRequest{suspect_id, motive_id, evidence_ids, reasoning},
        AccusationResultDto{verdict, score, culprit, motive, evidence, accusation, feedback,
        solution}, MotiveDto{id, label}; `CaseFileDto` gains `closed: bool`. All strict
        (`extra="forbid"`). The nested objects are fixed by the tests below.
    POST /api/games/{game_id}/accusation -> 201 AccusationResultDto
    GET  /api/games/{game_id}/accusation -> 200 AccusationResultDto
    GET  /api/motives                    -> 200 list[MotiveDto]
    POST .../messages and POST .../inspection of a closed game -> 409 GAME_CLOSED

Block A decision (see `test_accusation_service.py`): `feedback` is always
`{"source": "fallback", "text": <minimal feedback>, "notice": <fixed notice of plan 6>}`; with a
stored feedback it is `{"source": "llm", "text": <stored>, "notice": None}`.

The app is the real one (`create_app`) over a real SQLite repository in `tmp_path`, the real
services and a `FakeAiProvider`. No network, no model.
"""

from __future__ import annotations

import asyncio
import functools
import importlib
import logging
import uuid
from pathlib import Path
from typing import Any

import _accusation_api_helpers as aapi
import _interrogation_api_helpers as iapi
import pytest

from app.domain.catalogs import easy_v1

SOLVED = "Caso resuelto"
UNSOLVED = "Caso no resuelto"
TAG = "ZORGNAK-RAZONAMIENTO-4417"
QUESTION = "¿Dónde estabas cuando ocurrió el robo?"
NOW = "2026-12-09T10:00:00+00:00"
MINIMAL_NOTICE = (
    "No se pudo obtener la retroalimentación de la IA. "
    "Se muestra un resumen automático de tu resultado."
)
MOTIVE_COUNT = 7
FEEDBACK_KEYS = {"source", "text", "notice"}
EVIDENCE_KEYS = {"points", "pertinent", "not_pertinent"}
ACCUSATION_KEYS = {"suspect_id", "suspect_name", "motive_label", "reasoning"}
POINTS_KEYS = {"correct", "points"}


@pytest.fixture
def open_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    return functools.partial(aapi.open_api, tmp_path, monkeypatch)


def hhmm(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def pertinent_keys(case: Any) -> list[str]:
    return list(aapi.unit_helpers().pertinent_keys(case))


def other_keys(case: Any) -> list[str]:
    return list(aapi.unit_helpers().other_keys(case))


def innocent_key(case: Any) -> str:
    return str(aapi.unit_helpers().innocent_keys(case)[0])


def expected_core(inv: aapi.Investigation, **kwargs: Any) -> dict[str, Any]:
    """Result fields the reference case alone determines (not the service under test)."""
    case = inv.case
    accused = kwargs.get("accused") or case.solution.culprit_key
    motive_id = kwargs.get("motive_id") or case.solution.motive_id
    cited = kwargs["evidence"] if kwargs.get("evidence") is not None else pertinent_keys(case)
    reasoning = kwargs.get("reasoning", aapi.REASONING)
    good = set(pertinent_keys(case))
    facts = {fact.key: fact for fact in case.evidence}

    def entry(key: str) -> dict[str, str]:
        return {
            "id": inv.ids.evidence[key],
            "location_id": inv.ids.locations[facts[key].location_key],
            "description": facts[key].base_text,
        }

    culprit_ok = accused == case.solution.culprit_key
    motive_ok = motive_id == case.solution.motive_id
    pertinent = [key for key in cited if key in good]
    evidence_points = 10 * min(len(pertinent), 3)
    suspect = next(s for s in case.suspects if s.public.key == accused)
    return {
        "verdict": SOLVED if culprit_ok else UNSOLVED,
        "score": (40 if culprit_ok else 0) + (30 if motive_ok else 0) + evidence_points,
        "culprit": {"correct": culprit_ok, "points": 40 if culprit_ok else 0},
        "motive": {"correct": motive_ok, "points": 30 if motive_ok else 0},
        "evidence": {
            "points": evidence_points,
            "pertinent": [entry(key) for key in pertinent],
            "not_pertinent": [entry(key) for key in cited if key not in good],
        },
        "accusation": {
            "suspect_id": inv.ids.suspects[accused],
            "suspect_name": suspect.public.name,
            "motive_label": next(m.text for m in easy_v1.MOTIVES if m.id == motive_id),
            "reasoning": reasoning,
        },
    }


def expected_solution(inv: aapi.Investigation, env: Any) -> dict[str, Any]:
    """The readable solution: names and texts of the reference case, lines of the revelation."""
    case = inv.case
    revelation = importlib.import_module("app.domain.revelation")
    basis = env.repo.load_evaluation_basis(inv.id)
    culprit = next(s for s in case.suspects if s.public.key == case.solution.culprit_key)
    theft = next(e.minute for e in case.solution.timeline.events if e.kind.value == "theft")
    timeline = list(revelation.reveal(basis).timeline)
    assert len(timeline) == len(case.solution.timeline.events)
    return {
        "culprit_name": culprit.public.name,
        "method": case.solution.method_text,
        "motive": case.solution.motive_text,
        "theft_time": hhmm(theft),
        "timeline": timeline,
    }


def expected_feedback(env: Any, game_id: str) -> dict[str, Any]:
    revelation = importlib.import_module("app.domain.revelation")
    basis = env.repo.load_evaluation_basis(game_id)
    saved = env.repo.get_accusation(game_id)
    text = revelation.minimal_feedback(basis, saved.accusation, saved.evaluation)
    return {"source": "fallback", "text": text, "notice": MINIMAL_NOTICE}


def expected_body(inv: aapi.Investigation, env: Any, **kwargs: Any) -> dict[str, Any]:
    return {
        **expected_core(inv, **kwargs),
        "feedback": expected_feedback(env, inv.id),
        "solution": expected_solution(inv, env),
    }


# ---------------------------------------------------------------------------
# DTO
# ---------------------------------------------------------------------------
def test_s3_ac21_dtos_are_strict_and_expose_only_the_documented_fields():
    dto = importlib.import_module("app.api.dto")
    for name in ("AccusationRequest", "AccusationResultDto", "MotiveDto", "CaseFileDto"):
        assert dto.__dict__[name].model_config.get("extra") == "forbid", name
    assert set(dto.AccusationRequest.model_fields) == {
        "suspect_id",
        "motive_id",
        "evidence_ids",
        "reasoning",
    }
    assert set(dto.AccusationResultDto.model_fields) == aapi.RESULT_KEYS
    assert set(dto.MotiveDto.model_fields) == {"id", "label"}
    assert "closed" in dto.CaseFileDto.model_fields


# ---------------------------------------------------------------------------
# a valid accusation (S3-AC-2, 5, 6, 7, 18)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s3_ac2_ac5_ac18_a_valid_accusation_returns_201_and_the_exact_result(
    open_api: Any,
):
    async with open_api() as env:
        inv = await aapi.open_investigation(env)
        ai_before = (len(env.fake.calls), len(env.fake.reply_calls))
        response = await aapi.post_accusation(env, inv)
        assert response.status_code == 201, response.text
        assert "application/json" in response.headers["content-type"]
        body = response.json()
        assert set(body) == aapi.RESULT_KEYS
        assert set(body["feedback"]) == FEEDBACK_KEYS
        assert set(body["evidence"]) == EVIDENCE_KEYS
        assert set(body["accusation"]) == ACCUSATION_KEYS
        assert set(body["culprit"]) == set(body["motive"]) == POINTS_KEYS
        assert set(body["solution"]) == aapi.SOLUTION_KEYS
        assert (body["verdict"], body["score"]) == (SOLVED, 100)
        assert len(body["evidence"]["pertinent"]) == 3
        assert body["evidence"]["not_pertinent"] == []
        assert body == expected_body(inv, env)
        assert aapi.count_rows(env, "accusations") == 1
        assert aapi.count_rows(env, "accusation_evidence") == 3
        assert aapi.count_rows(env, "accusation_feedback") == 0
        assert (len(env.fake.calls), len(env.fake.reply_calls)) == ai_before  # no AI at all


def _wrong_culprit(case: Any) -> dict[str, Any]:
    return {"accused": innocent_key(case)}


def _wrong_motive_mixed(case: Any) -> dict[str, Any]:
    return {
        "motive_id": aapi.unit_helpers().wrong_motive_id(case),
        "evidence": [pertinent_keys(case)[0], other_keys(case)[0]],
    }


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("kwargs_for", "score", "verdict"),
    [
        pytest.param(lambda case: {}, 100, SOLVED, id="ac5-all-right"),
        pytest.param(_wrong_culprit, 60, UNSOLVED, id="ac6-wrong-culprit"),
        pytest.param(_wrong_motive_mixed, 50, SOLVED, id="ac7-wrong-motive-one-pertinent-one-not"),
    ],
)
async def test_s3_ac5_ac6_ac7_the_score_the_verdict_and_the_breakdown_are_deterministic(
    kwargs_for: Any, score: int, verdict: str, open_api: Any
):
    async with open_api() as env:
        inv = await aapi.open_investigation(env)
        case = inv.case
        kwargs = kwargs_for(case)
        response = await aapi.post_accusation(env, inv, **kwargs)
        assert response.status_code == 201, response.text
        body = response.json()
        assert (body["score"], body["verdict"]) == (score, verdict)
        assert body == expected_body(inv, env, **kwargs)
        culprit = next(s for s in case.suspects if s.public.key == case.solution.culprit_key)
        assert body["solution"]["culprit_name"] == culprit.public.name  # revealed in every case


@pytest.mark.anyio
async def test_s3_ac7_a_repeated_pertinent_evidence_is_rejected_not_counted_twice(open_api: Any):
    async with open_api() as env:
        inv = await aapi.open_investigation(env)
        first = pertinent_keys(inv.case)[0]
        response = await aapi.post_accusation(env, inv, evidence=[first, first])
        assert response.status_code == 422
        assert response.json() == iapi.error_body(aapi.MSG_INVALID_ACCUSATION)
        assert aapi.count_rows(env, "accusations") == 0


@pytest.mark.anyio
async def test_s3_ac14_ac29_the_result_is_read_again_identical_and_without_the_ai(open_api: Any):
    async with open_api() as env:
        inv = await aapi.open_investigation(env)
        posted = await aapi.post_accusation(env, inv)
        ai_before = (len(env.fake.calls), len(env.fake.reply_calls))
        reads = [await aapi.get_result(env, inv.id) for _ in range(3)]
        for read in reads:
            assert read.status_code == 200
            assert read.json() == posted.json()
        assert (len(env.fake.calls), len(env.fake.reply_calls)) == ai_before
        assert aapi.count_rows(env, "accusations") == 1


@pytest.mark.anyio
async def test_s3_ac14_a_stored_feedback_is_served_as_llm_text_without_a_notice(open_api: Any):
    async with open_api() as env:
        inv = await aapi.open_investigation(env)
        posted = (await aapi.post_accusation(env, inv)).json()
        stored = "Retroalimentación guardada."
        env.repo.save_feedback(inv.id, stored, "accusation_feedback.v1", NOW)
        read = (await aapi.get_result(env, inv.id)).json()
        assert read["feedback"] == {"source": "llm", "text": stored, "notice": None}
        assert {k: v for k, v in read.items() if k != "feedback"} == {
            k: v for k, v in posted.items() if k != "feedback"
        }  # the feedback never changes the result


# ---------------------------------------------------------------------------
# invalid input (S3-AC-21, 22)
# ---------------------------------------------------------------------------
def _without(key: str) -> Any:
    return lambda body: {k: v for k, v in body.items() if k != key}


DTO_INVALID = [
    pytest.param(_without("reasoning"), id="missing-reasoning"),
    pytest.param(_without("evidence_ids"), id="missing-evidence"),
    pytest.param(lambda body: {**body, "extra": 1}, id="extra-field"),
    pytest.param(lambda body: {**body, "suspect_id": "no-es-uuid"}, id="suspect-not-a-uuid"),
    pytest.param(lambda body: {**body, "evidence_ids": ["no-es-uuid"]}, id="evidence-not-a-uuid"),
    pytest.param(lambda body: {**body, "evidence_ids": "x"}, id="evidence-not-a-list"),
    pytest.param(
        lambda body: {**body, "evidence_ids": [str(uuid.uuid4()) for _ in range(11)]},
        id="eleven-evidences",
    ),
    pytest.param(lambda body: {**body, "reasoning": "x" * 4001}, id="reasoning-4001"),
    pytest.param(lambda body: {**body, "motive_id": "m" * 65}, id="motive-id-65"),
    pytest.param(lambda body: {**body, "reasoning": 7}, id="reasoning-not-a-string"),
]


@pytest.mark.anyio
@pytest.mark.parametrize("mutate", DTO_INVALID)
async def test_s3_ac21_a_malformed_body_is_422_invalid_request_and_saves_nothing(
    mutate: Any, open_api: Any
):
    async with open_api() as env:
        inv = await aapi.open_investigation(env)
        body = mutate(aapi.accusation_body(inv, reasoning=f"{TAG} {aapi.REASONING}"))
        response = await env.client.post(aapi.accusation_path(inv.id), json=body)
        assert response.status_code == 422
        assert response.json() == iapi.error_body(iapi.MSG_INVALID_REQUEST)
        assert TAG not in response.text
        assert aapi.count_rows(env, "accusations") == 0


@pytest.mark.anyio
@pytest.mark.parametrize(
    "content", [b"{broken", b"", b"[]"], ids=["broken-json", "empty-body", "not-an-object"]
)
async def test_s3_ac21_a_body_that_is_not_json_is_422_invalid_request(
    content: bytes, open_api: Any
):
    async with open_api() as env:
        inv = await aapi.open_investigation(env)
        response = await env.client.post(
            aapi.accusation_path(inv.id),
            content=content,
            headers={"content-type": "application/json"},
        )
        assert response.status_code == 422
        assert response.json() == iapi.error_body(iapi.MSG_INVALID_REQUEST)
        assert aapi.count_rows(env, "accusations") == 0


@pytest.mark.anyio
async def test_s3_ac21_ac22_every_domain_rule_answers_422_invalid_accusation(open_api: Any):
    async with open_api(games=3) as env:
        inv = await aapi.open_investigation(env)
        other = await aapi.open_investigation(env)
        blank = await aapi.open_investigation(env, inspect=[])
        ai_before = (len(env.fake.calls), len(env.fake.reply_calls))
        reasoning = f"{TAG} {aapi.REASONING}"
        every_evidence = list(inv.ids.evidence.values())
        foreign = other.ids.evidence[pertinent_keys(other.case)[0]]
        mine = [inv.ids.evidence[k] for k in pertinent_keys(inv.case)[:2]]
        first = pertinent_keys(inv.case)[0]
        cases = {
            "motive-not-in-catalog": (inv, {"motive_id": "no_such_motive"}),
            "no-evidence": (inv, {"evidence_ids": []}),
            "six-evidences": (inv, {"evidence_ids": [*every_evidence, str(uuid.uuid4())][:6]}),
            "duplicated-evidence": (
                inv,
                {"evidence_ids": [inv.ids.evidence[first], inv.ids.evidence[first]]},
            ),
            "blank-reasoning": (inv, {"reasoning": "   \n\t "}),
            "reasoning-1001": (inv, {"reasoning": "x" * 1001}),
            "control-character": (inv, {"reasoning": f"{TAG}\u0000"}),
            "accused-of-another-game": (
                inv,
                {"suspect_id": other.ids.suspects[other.case.solution.culprit_key]},
            ),
            "unknown-accused": (inv, {"suspect_id": str(uuid.uuid4())}),
            "evidence-not-discovered": (blank, {}),
            "evidence-of-another-game": (inv, {"evidence_ids": [*mine, foreign]}),
            "unknown-evidence": (inv, {"evidence_ids": [*mine, str(uuid.uuid4())]}),
        }
        for label, (target, changes) in cases.items():
            body = {**aapi.accusation_body(target, reasoning=reasoning), **changes}
            response = await env.client.post(aapi.accusation_path(target.id), json=body)
            assert response.status_code == 422, (label, response.text)
            assert response.json() == iapi.error_body(aapi.MSG_INVALID_ACCUSATION), label
            assert TAG not in response.text, label  # the rejected text is never echoed
            assert aapi.count_rows(env, "accusations") == 0, label
        assert (len(env.fake.calls), len(env.fake.reply_calls)) == ai_before  # no AI call


@pytest.mark.anyio
async def test_s3_ac21_the_limits_of_the_reasoning_are_accepted(open_api: Any):
    async with open_api(games=2) as env:
        for length in (1, 1000):
            inv = await aapi.open_investigation(env)
            response = await aapi.post_accusation(env, inv, reasoning="x" * length)
            assert response.status_code == 201, (length, response.text)
            assert response.json()["accusation"]["reasoning"] == "x" * length


@pytest.mark.anyio
async def test_s3_ac21_the_reasoning_is_returned_trimmed(open_api: Any):
    async with open_api() as env:
        inv = await aapi.open_investigation(env)
        response = await aapi.post_accusation(env, inv, reasoning=f"  \n{aapi.REASONING}\t \n")
        assert response.status_code == 201
        assert response.json()["accusation"]["reasoning"] == aapi.REASONING


# ---------------------------------------------------------------------------
# unknown games (S3-AC-23) and an open game (S3-AC-26)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s3_ac23_an_unknown_game_is_404_game_not_found_for_post_and_get(open_api: Any):
    async with open_api() as env:
        inv = await aapi.open_investigation(env)
        missing = str(uuid.uuid4())
        body = aapi.accusation_body(inv)
        posted = await env.client.post(aapi.accusation_path(missing), json=body)
        assert posted.status_code == 404
        assert posted.json() == iapi.error_body(aapi.MSG_NO_GAME)
        read = await aapi.get_result(env, missing)
        assert read.status_code == 404
        assert read.json() == iapi.error_body(aapi.MSG_NO_GAME)
        assert aapi.count_rows(env, "accusations") == 0


@pytest.mark.anyio
async def test_s3_ac23_the_input_is_validated_before_the_game_is_looked_up(open_api: Any):
    async with open_api() as env:
        inv = await aapi.open_investigation(env)
        missing = aapi.accusation_path(str(uuid.uuid4()))
        bad = await env.client.post(missing, json={**aapi.accusation_body(inv), "extra": 1})
        assert bad.status_code == 422
        assert bad.json() == iapi.error_body(iapi.MSG_INVALID_REQUEST)
        domain = await env.client.post(missing, json=aapi.accusation_body(inv, reasoning=" "))
        assert domain.status_code == 422
        assert domain.json() == iapi.error_body(aapi.MSG_INVALID_ACCUSATION)


@pytest.mark.anyio
async def test_s3_ac21_a_game_id_that_is_not_a_uuid_is_422_invalid_request(open_api: Any):
    async with open_api() as env:
        inv = await aapi.open_investigation(env)
        body = aapi.accusation_body(inv)
        posted = await env.client.post("/api/games/no-es-uuid/accusation", json=body)
        read = await env.client.get("/api/games/no-es-uuid/accusation")
        for response in (posted, read):
            assert response.status_code == 422
            assert response.json() == iapi.error_body(iapi.MSG_INVALID_REQUEST)


@pytest.mark.anyio
async def test_s3_ac26_the_result_of_an_open_game_is_409_game_not_closed_without_the_solution(
    open_api: Any,
):
    async with open_api(games=2) as env:
        for inspect in (None, []):  # with and without discovered evidence
            inv = await aapi.open_investigation(env, inspect=inspect)
            response = await aapi.get_result(env, inv.id)
            assert response.status_code == 409
            assert response.json() == iapi.error_body(aapi.MSG_GAME_NOT_CLOSED)
            assert set(response.json()) == {"error"}
        assert aapi.count_rows(env, "accusations") == 0


# ---------------------------------------------------------------------------
# a closed game, concurrency and the shared gate (S3-AC-4, 19, 24, 25)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s3_ac19_a_second_accusation_is_409_game_closed_and_the_first_stays(open_api: Any):
    async with open_api() as env:
        inv = await aapi.open_investigation(env)
        first = await aapi.post_accusation(env, inv)
        assert first.status_code == 201
        other = await aapi.post_accusation(
            env, inv, accused=innocent_key(inv.case), reasoning=f"{TAG} otra"
        )
        assert other.status_code == 409
        assert other.json() == iapi.error_body(aapi.MSG_GAME_CLOSED)
        assert TAG not in other.text
        assert (await aapi.get_result(env, inv.id)).json() == first.json()
        assert aapi.count_rows(env, "accusations") == 1
        assert aapi.count_rows(env, "accusation_evidence") == 3


@pytest.mark.anyio
async def test_s3_ac24_two_simultaneous_accusations_one_is_201_and_the_other_409(open_api: Any):
    async with open_api() as env:
        inv = await aapi.open_investigation(env)
        responses = await asyncio.gather(
            aapi.post_accusation(env, inv),
            aapi.post_accusation(env, inv, accused=innocent_key(inv.case)),
        )
        statuses = sorted(response.status_code for response in responses)
        assert statuses == [201, 409]
        loser = next(r for r in responses if r.status_code == 409)
        assert loser.json()["error"]["code"] in {"GAME_CLOSED", "INFERENCE_IN_PROGRESS"}
        winner = next(r for r in responses if r.status_code == 201)
        assert (await aapi.get_result(env, inv.id)).json() == winner.json()
        assert aapi.count_rows(env, "accusations") == 1
        assert aapi.count_rows(env, "accusation_evidence") == 3


@pytest.mark.anyio
async def test_s3_ac25_a_busy_gate_is_409_inference_in_progress_and_nothing_is_saved(
    open_api: Any,
):
    async with open_api() as env:
        inv = await aapi.open_investigation(env)
        async with env.gate.hold():
            response = await aapi.post_accusation(env, inv)
            assert response.status_code == 409
            assert response.json() == iapi.error_body(iapi.MSG_INFERENCE)
            assert aapi.count_rows(env, "accusations") == 0
        retry = await aapi.post_accusation(env, inv)  # no queue: nothing came back later
        assert retry.status_code == 201
        assert aapi.count_rows(env, "accusations") == 1


@pytest.mark.anyio
async def test_s3_ac25_a_slow_turn_makes_the_accusation_409_and_it_is_not_queued(open_api: Any):
    async with open_api() as env:
        inv = await aapi.open_investigation(env)
        game = inv.game
        env.fake.push_reply(iapi.reply_json(game.statement(0)), delay_s=1.0)
        turn = asyncio.create_task(iapi.post_message(env, game, 0, QUESTION))
        await iapi.wait_until(lambda: len(env.fake.reply_calls) == 1)
        response = await aapi.post_accusation(env, inv)
        assert response.status_code == 409
        assert response.json() == iapi.error_body(iapi.MSG_INFERENCE)
        assert (await turn).status_code == 201
        assert aapi.count_rows(env, "accusations") == 0
        assert (await aapi.post_accusation(env, inv)).status_code == 201


@pytest.mark.anyio
async def test_s3_ac4_there_is_no_way_to_edit_delete_or_redo_an_accusation(open_api: Any):
    async with open_api() as env:
        opened = await aapi.open_investigation(env)
        closed = await aapi.open_investigation(env)
        posted = await aapi.post_accusation(env, closed)
        body = aapi.accusation_body(closed, reasoning=f"{TAG} cambio")
        for target in (opened, closed):
            path = aapi.accusation_path(target.id)
            for response in (
                await env.client.put(path, json=body),
                await env.client.patch(path, json=body),
                await env.client.delete(path),
            ):
                assert response.status_code == 404
                assert response.json() == iapi.error_body(iapi.MSG_NOT_FOUND)
        assert (await aapi.get_result(env, closed.id)).json() == posted.json()
        assert aapi.count_rows(env, "accusations") == 1  # the open game is still open
        assert (await aapi.get_result(env, opened.id)).status_code == 409


# ---------------------------------------------------------------------------
# motives (Q-1)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s3_ac1_the_motives_are_the_whole_catalog_with_the_catalog_text(open_api: Any):
    async with open_api() as env:
        response = await env.client.get("/api/motives")
        assert response.status_code == 200
        assert "application/json" in response.headers["content-type"]
        motives = response.json()
        assert motives == [{"id": m.id, "label": m.text} for m in easy_v1.MOTIVES]
        assert len(motives) == MOTIVE_COUNT == len(easy_v1.MOTIVES)
        assert all(set(item) == {"id", "label"} for item in motives)
        assert len({item["id"] for item in motives}) == MOTIVE_COUNT


@pytest.mark.anyio
async def test_s3_ac17_the_motives_do_not_depend_on_the_game_or_on_its_state(open_api: Any):
    async with open_api(games=2) as env:
        empty = (await env.client.get("/api/motives")).text
        first = await aapi.open_investigation(env)
        second = await aapi.open_investigation(env)
        assert first.case.solution != second.case.solution  # two different cases
        assert (await env.client.get("/api/motives")).text == empty
        await aapi.post_accusation(env, first)
        assert (await env.client.get("/api/motives")).text == empty
        wrong = aapi.unit_helpers().wrong_motive_id(second.case)
        await aapi.post_accusation(env, second, motive_id=wrong)
        assert (await env.client.get("/api/motives")).text == empty


# ---------------------------------------------------------------------------
# the `closed` flag and the read-only game (S3-AC-19, P-3)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s3_ac19_the_case_file_says_whether_the_game_is_closed(open_api: Any):
    async with open_api() as env:
        inv = await aapi.open_investigation(env)
        before = (await env.client.get(f"/api/games/{inv.id}")).json()
        assert before["closed"] is False
        assert (await aapi.post_accusation(env, inv)).status_code == 201
        after = (await env.client.get(f"/api/games/{inv.id}")).json()
        assert after["closed"] is True
        assert {k: v for k, v in after.items() if k != "closed"} == {
            k: v for k, v in before.items() if k != "closed"
        }


@pytest.mark.anyio
async def test_s3_ac19_a_closed_game_rejects_messages_and_inspections_but_stays_readable(
    open_api: Any,
):
    async with open_api() as env:
        inv = await aapi.open_investigation(env, inspect=[])
        game, case = inv.game, inv.case
        first = case.evidence[0]
        path = aapi.inspection_path(inv.id, inv.ids.locations[first.location_key])
        assert (await env.client.post(path)).status_code == 200
        assert (await env.client.post(path)).status_code == 200  # open: re-inspecting is fine
        sent = await iapi.post_message(env, game, 0, QUESTION)
        assert sent.status_code == 201
        evidence = (await env.client.get(f"/api/games/{inv.id}/evidence")).json()
        file_before = (await env.client.get(f"/api/games/{inv.id}")).json()
        conversation = (await iapi.get_conversation(env, game, 0)).json()
        replies = len(env.fake.reply_calls)
        turns = aapi.count_rows(env, "interrogation_turns")
        inspections = aapi.count_rows(env, "location_inspections")

        accused = await aapi.post_accusation(env, inv, evidence=[first.key])
        assert accused.status_code == 201, accused.text

        for index in range(3):  # every suspect, also those never asked
            response = await iapi.post_message(env, game, index, QUESTION)
            assert response.status_code == 409
            assert response.json() == iapi.error_body(aapi.MSG_GAME_CLOSED)
        for key, location_id in inv.ids.locations.items():  # inspected or not
            response = await env.client.post(aapi.inspection_path(inv.id, location_id))
            assert response.status_code == 409, key
            assert response.json() == iapi.error_body(aapi.MSG_GAME_CLOSED), key
        assert len(env.fake.reply_calls) == replies  # the AI is not called
        assert aapi.count_rows(env, "interrogation_turns") == turns
        assert aapi.count_rows(env, "location_inspections") == inspections

        # P-3: everything discovered and the earlier conversations stay readable
        assert (await env.client.get(f"/api/games/{inv.id}/evidence")).json() == evidence
        file_after = (await env.client.get(f"/api/games/{inv.id}")).json()
        assert file_after["closed"] is True
        assert {k: v for k, v in file_after.items() if k != "closed"} == {
            k: v for k, v in file_before.items() if k != "closed"
        }
        assert (await iapi.get_conversation(env, game, 0)).json() == conversation
        assert (await aapi.get_result(env, inv.id)).json() == accused.json()


@pytest.mark.anyio
async def test_s3_ac19_the_game_before_the_closing_behaves_as_in_slices_1_and_2(open_api: Any):
    async with open_api(games=2) as env:
        a = await aapi.open_investigation(env)
        b = await aapi.open_investigation(env, inspect=[])
        await aapi.post_accusation(env, a)  # closing one game closes only that game
        assert (await iapi.post_message(env, b.game, 0, QUESTION)).status_code == 201
        location = next(iter(b.ids.locations.values()))
        assert (await env.client.post(aapi.inspection_path(b.id, location))).status_code == 200
        assert (await env.client.get(f"/api/games/{b.id}")).json()["closed"] is False
        assert (await iapi.post_message(env, a.game, 0, QUESTION)).status_code == 409


# ---------------------------------------------------------------------------
# a game closed between the closed check and the write (S3-AC-19, defense in depth)
# ---------------------------------------------------------------------------
class RacingRepository:
    """Delegates to the real repository; right after a chosen read it runs a one-shot callback
    (a writer that closes the game in the window between the closed check and the insert)."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.after_read: dict[str, Any] = {}  # method name -> callback(game_id)

    def _read(self, name: str, game_id: str) -> Any:
        result = getattr(self._inner, name)(game_id)
        callback = self.after_read.pop(name, None)
        if callback is not None:
            callback(game_id)
        return result

    def get_public_case(self, game_id: str) -> Any:
        return self._read("get_public_case", game_id)

    def get_accusation(self, game_id: str) -> Any:
        return self._read("get_accusation", game_id)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


def closer(env: Any, inv: aapi.Investigation, evidence_key: str) -> Any:
    """Callback that saves a valid accusation straight in the database (the racing writer)."""
    scoring = importlib.import_module("app.domain.scoring")

    def close(game_id: str) -> None:
        raw = aapi.unit_helpers().make_accusation(inv.case, inv.ids, evidence=[evidence_key])
        basis = env.repo.load_evaluation_basis(game_id)
        env.repo.save_accusation(game_id, raw, scoring.evaluate(basis, raw), NOW)

    return close


@pytest.mark.anyio
async def test_s3_ac19_an_inspection_racing_the_closing_is_409_game_closed_not_a_500(
    open_api: Any,
):
    async with open_api(repository_factory=RacingRepository) as env:
        inv = await aapi.open_investigation(env, inspect=[])
        first = inv.case.evidence[0]
        elsewhere = next(k for k in inv.ids.locations if k != first.location_key)
        path = aapi.inspection_path(inv.id, inv.ids.locations[first.location_key])
        assert (await env.client.post(path)).status_code == 200
        inspections = aapi.count_rows(env, "location_inspections")
        # the game is still open when its public case is read, and closed when the row is written
        env.service_repo.after_read["get_public_case"] = closer(env, inv, first.key)
        response = await env.client.post(aapi.inspection_path(inv.id, inv.ids.locations[elsewhere]))
        assert "get_public_case" not in env.service_repo.after_read  # the race really happened
        assert response.status_code == 409, response.text
        assert response.json() == iapi.error_body(aapi.MSG_GAME_CLOSED)
        assert aapi.count_rows(env, "location_inspections") == inspections
        assert aapi.count_rows(env, "accusations") == 1


@pytest.mark.anyio
async def test_s3_ac19_a_message_racing_the_closing_is_409_game_closed_not_a_500(open_api: Any):
    async with open_api(repository_factory=RacingRepository) as env:
        inv = await aapi.open_investigation(env, inspect=[])
        first = inv.case.evidence[0]
        path = aapi.inspection_path(inv.id, inv.ids.locations[first.location_key])
        assert (await env.client.post(path)).status_code == 200
        env.service_repo.after_read["get_accusation"] = closer(env, inv, first.key)
        response = await iapi.post_message(env, inv.game, 0, QUESTION)
        assert "get_accusation" not in env.service_repo.after_read  # the race really happened
        assert response.status_code == 409, response.text
        assert response.json() == iapi.error_body(aapi.MSG_GAME_CLOSED)
        assert aapi.count_rows(env, "interrogation_turns") == 0
        assert env.gate.locked() is False


# ---------------------------------------------------------------------------
# persistence and composition (S3-AC-29)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s3_ac29_a_new_app_over_the_same_database_shows_the_same_result(
    open_api: Any, tmp_path: Path
):
    db_file = tmp_path / "restart.sqlite3"
    async with open_api(db_file=db_file) as env:
        inv = await aapi.open_investigation(env)
        posted = await aapi.post_accusation(env, inv)
        assert posted.status_code == 201
        game_id = inv.id
    async with open_api(db_file=db_file) as again:
        read = await aapi.get_result(again, game_id)
        assert read.status_code == 200
        assert read.json() == posted.json()
        assert (await again.client.get(f"/api/games/{game_id}")).json()["closed"] is True
        closed = await again.client.post(
            aapi.accusation_path(game_id), json=aapi.accusation_body(inv, reasoning=f"{TAG} otra")
        )
        assert closed.status_code == 409
        assert closed.json() == iapi.error_body(aapi.MSG_GAME_CLOSED)


@pytest.mark.anyio
async def test_s3_nfr2_the_fake_composition_wires_the_accusation_over_the_shared_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    import httpx

    main = importlib.import_module("app.main")
    application = main.create_app(aapi.set_fake_env(tmp_path, monkeypatch))
    async with application.router.lifespan_context(application):
        transport = httpx.ASGITransport(app=application)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            created = await client.post("/api/games", json={"level": "easy"})
            assert created.status_code == 201
            game_id = created.json()["game_id"]
            case_file = (await client.get(f"/api/games/{game_id}")).json()
            for location in case_file["locations"]:
                inspected = await client.post(aapi.inspection_path(game_id, location["id"]))
                assert inspected.status_code == 200
            evidence = (await client.get(f"/api/games/{game_id}/evidence")).json()["evidence"]
            motives = (await client.get("/api/motives")).json()
            body = {
                "suspect_id": case_file["suspects"][0]["id"],
                "motive_id": motives[0]["id"],
                "evidence_ids": [evidence[0]["id"]],
                "reasoning": aapi.REASONING,
            }
            async with application.state.gate.hold():
                busy = await client.post(aapi.accusation_path(game_id), json=body)
                assert busy.status_code == 409
                assert busy.json() == iapi.error_body(iapi.MSG_INFERENCE)
            accused = await client.post(aapi.accusation_path(game_id), json=body)
            assert accused.status_code == 201, accused.text
            assert set(accused.json()) == aapi.RESULT_KEYS
            assert (await client.get(f"/api/games/{game_id}")).json()["closed"] is True


# ---------------------------------------------------------------------------
# logs of the routes (S3-AC-27)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
@pytest.mark.parametrize("log_level", [logging.INFO, logging.DEBUG], ids=["info", "debug"])
async def test_s3_ac27_the_logs_of_the_accusation_routes_have_no_reasoning_or_solution(
    log_level: int, caplog: pytest.LogCaptureFixture, open_api: Any
):
    caplog.set_level(log_level)
    async with open_api() as env:
        inv = await aapi.open_investigation(env)
        reasoning = f"{TAG} {aapi.REASONING}"
        await aapi.post_accusation(env, inv, evidence=[], reasoning=reasoning)  # 422
        await aapi.post_accusation(env, inv, reasoning=reasoning)  # 201
        await aapi.post_accusation(env, inv, reasoning=reasoning)  # 409
        await aapi.get_result(env, inv.id)
        solution = expected_solution(inv, env)
    server_text = "\n".join(
        caplog.handler.format(record)
        for record in caplog.records
        if record.name != "httpx" and not record.name.startswith("httpx.")
    )
    forbidden = [
        TAG,
        solution["method"],
        solution["motive"],
        solution["culprit_name"],
        solution["theft_time"],
        *solution["timeline"],
        "Puntuación",
    ]
    for value in forbidden:
        assert value not in server_text, value
    assert not [record for record in caplog.records if record.exc_info]
