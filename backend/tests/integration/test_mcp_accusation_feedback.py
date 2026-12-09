"""Red-phase integration tests of `McpAiProvider.accusation_feedback` (S3-T12, Issue #38).

Spec refs: S3-AC-13, 15, 16, 25, 27 (S3-R-10, 11, 15, 25, 27); plan sections 2.3, 2.4, 4, 8
("Integración IA"), decisions S3-D-7, S3-D-11, P-4, P-5.

The real API (`create_app` over SQLite, `GameService`, `InterrogationService` and
`AccusationService` with its `EvaluatorAgent`) runs over a `McpAiProvider` that talks to a real
gateway subprocess (`gateway.server`), which talks to a fake Ollama served by the stdlib. No real
model, no external network. The fake answers `case_narrate` with a valid draft, `suspect_reply`
with the declared alibi of the suspect and `accusation_feedback` with a plain text that passes the
validator (built from the request embedded in the prompt).

Imposed interface: `McpAiProvider.accusation_feedback(request, *, timeout_s, attempt, seed)` calls
the gateway tool `accusation_feedback` on the same MCP session as the other two tools, with the
request serialized without `None` values, and answers `NarrativeResult` or the domain errors of
S1 and S2 (`AiUnavailable`, `AiTimeout`, `AiProviderError`). The composition of the service is
the one of the unit tests: `AccusationService(repository=, gate=, feedback_writer=
EvaluatorAgent(provider=), clock=)`.

The existing MCP tests of S1 and S2 are not touched: they have to stay green.
"""

from __future__ import annotations

import asyncio
import functools
import importlib
import itertools
import json
import re
import time
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any, TextIO

import _accusation_api_helpers as aapi
import _interrogation_api_helpers as iapi
import pytest
from _mcp_helpers import (
    combined_responder,
    embedded_dict,
    gateway_pids,
    make_provider,
    message_text,
    running_manager,
    server_params,
)

QUIESCE_S = 5.0
SLOW_S = 2.0
QUESTION = "¿Dónde estabas cuando ocurrió el robo?"
GAMES = 2
MINIMAL_NOTICE = (
    "No se pudo obtener la retroalimentación de la IA. "
    "Se muestra un resumen automático de tu resultado."
)
PROMPT_FIRST_LINE = "1. Eres el evaluador de un juego de detectives"
# JSON keys that identify internal or private data. The request has legitimate keys such as
# `solution`, `motive` and `culprit_correct`; those are not in this list.
FORBIDDEN_KEY_RE = re.compile(
    r'"(id|seed|game_id|suspect_id|motive_id|evidence_id|evidence_ids|stance|subject_key|'
    r'suspect_key|location_key|history|turns|player|player_message|whereabouts|'
    r'authorized_facts|declared_alibi|secret|alibi|me|others)"\s*:'
)
NULL_VALUE_RE = re.compile(r'"\s*:\s*null\b')


@pytest.fixture
def errlog(errlog_path: Path) -> Iterator[TextIO]:
    with errlog_path.open("w+", encoding="utf-8") as handle:
        yield handle


@functools.cache
def feedback_helpers() -> Any:
    """`tests/unit/_feedback_helpers.py` (the path is added by `aapi.unit_helpers`)."""
    aapi.unit_helpers()
    return importlib.import_module("_feedback_helpers")


def feedback_responder(body: str) -> str:
    """Fake Ollama content: a plain feedback for `accusation_feedback`, else as in S1 and S2."""
    request = embedded_dict(message_text(body), ("solution", "accusation", "result"))
    if request is None:
        return combined_responder(body)
    contracts = importlib.import_module("contracts.accusation")
    parsed = contracts.AccusationFeedbackRequest.model_validate(request)
    text = feedback_helpers().clean_feedback(parsed)
    return json.dumps({"feedback": text}, ensure_ascii=False)


@asynccontextmanager
async def compose(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, provider: Any, *, games: int
) -> AsyncIterator[Any]:
    """The real app over SQLite and `provider`; one gate shared by the three services."""
    import httpx

    main = importlib.import_module("app.main")
    game_service = importlib.import_module("app.domain.game_service")
    interrogation_service = importlib.import_module("app.domain.interrogation_service")
    accusation_service = importlib.import_module("app.domain.accusation_service")
    facts_engine = importlib.import_module("app.domain.facts_engine")
    easy = importlib.import_module("app.domain.catalogs.easy_v1")
    sqlite_mod = importlib.import_module("app.infra.sqlite_repository")
    clock_mod = importlib.import_module("app.infra.system_clock")
    case_writer = importlib.import_module("app.agents.case_writer")
    suspect_agent = importlib.import_module("app.agents.suspect_agent")
    evaluator_agent = importlib.import_module("app.agents.evaluator_agent")

    db_path = tmp_path / f"mcp-accusation-{time.perf_counter_ns()}.sqlite3"
    settings = aapi.set_fake_env(tmp_path, monkeypatch, db_path)
    clock = clock_mod.SystemClock()
    gate = game_service.GenerationGate()
    repo = sqlite_mod.SqliteCaseRepository(str(db_path))
    seeds = iapi.seed_pairs(games)
    feed = iter(seeds)
    games_service = game_service.GameService(
        engine=facts_engine.CaseFactsEngine(catalog=easy),
        writer=case_writer.CaseWriter(provider=provider),
        repository=repo,
        clock=clock,
        seed_source=lambda: next(feed),
        gate=gate,
    )
    interrogation = interrogation_service.InterrogationService(
        repository=repo,
        responder=suspect_agent.SuspectAgent(provider=provider),
        gate=gate,
        clock=clock,
    )
    accusation = accusation_service.AccusationService(
        repository=repo,
        gate=gate,
        feedback_writer=evaluator_agent.EvaluatorAgent(provider=provider),
        clock=clock,
    )
    application = main.create_app(
        settings, service=games_service, interrogation=interrogation, accusation=accusation
    )
    transport = httpx.ASGITransport(app=application)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield SimpleNamespace(
            client=client,
            app=application,
            repo=repo,
            db_path=db_path,
            settings=settings,
            gate=gate,
            games=games_service,
            interrogation=interrogation,
            accusation=accusation,
            counter=itertools.count(),
            engine_seeds=seeds[0::2],
            narrative_seeds=seeds[1::2],
        )


@asynccontextmanager
async def open_mcp_api(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    errlog: TextIO,
    ollama: Any,
    *,
    games: int = 1,
) -> AsyncIterator[Any]:
    """API over `McpAiProvider` + gateway subprocess + fake Ollama; adds `manager` to the env."""
    ollama.responder = feedback_responder
    params = server_params(ollama.url)
    async with running_manager(params, errlog, quiesce_s=QUIESCE_S) as manager:
        provider = make_provider(manager)
        async with compose(tmp_path, monkeypatch, provider, games=games) as env:
            env.manager = manager
            yield env


def request_problems(
    body: str, inv: aapi.Investigation, posted: dict[str, Any], engine_seed: int,
    reasoning_mark: str, turn_markers: list[str],
) -> list[str]:
    """Everything wrong with one captured Ollama request of `accusation_feedback`."""
    blob = message_text(body)
    sent = json.loads(body)
    scenario = SimpleNamespace(
        seed=engine_seed,
        case=inv.case,
        ids=inv.ids,
        accusation=SimpleNamespace(evidence_ids=tuple(posted["evidence_ids"])),
    )
    problems = [f"leak: {leak}" for leak in feedback_helpers().find_leaks(scenario, blob)]
    if str(engine_seed) in body:
        problems.append("engine seed in the raw body")
    forbidden_key = FORBIDDEN_KEY_RE.search(blob)
    if forbidden_key is not None:
        problems.append(f"forbidden key: {forbidden_key.group(0)}")
    if NULL_VALUE_RE.search(blob):
        problems.append("the request carries a null value")
    if blob.count(reasoning_mark) != 1:
        problems.append("the reasoning is not exactly once in the data")
    problems += [f"turn of the interrogation: {mark}" for mark in turn_markers if mark in blob]
    if sent.get("tools"):
        problems.append("the evaluator request offered tools")
    if [m["role"] for m in sent["messages"]] != ["system", "user"]:
        problems.append("messages are not system + user")
    if sent["options"]["num_predict"] != 500 or sent["options"]["num_ctx"] != 4096:
        problems.append("options are not num_predict 500 and num_ctx 4096")
    if not sent["messages"][0]["content"].startswith(PROMPT_FIRST_LINE):
        problems.append("system is not the accusation_feedback prompt")
    return problems


# ---------------------------------------------------------------------------
# AC-15: one gateway process for the three tools, an approved feedback from the model
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s3_ac15_the_three_tools_share_one_gateway_process_and_the_feedback_is_llm(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_ollama: Any, errlog: TextIO
):
    async with open_mcp_api(tmp_path, monkeypatch, errlog, fake_ollama) as env:
        inv = await aapi.open_investigation(env)  # case_narrate through the gateway
        first = gateway_pids()
        assert len(first) == 1
        narrations = fake_ollama.count

        turn = await iapi.post_message(env, inv.game, 0, QUESTION)  # suspect_reply
        assert turn.status_code == 201
        assert fake_ollama.count == narrations + 1
        assert gateway_pids() == first

        before = fake_ollama.count
        response = await aapi.post_accusation(env, inv)  # accusation_feedback
        assert response.status_code == 201, response.text
        body = response.json()
        assert body["feedback"]["source"] == "llm"
        assert body["feedback"]["notice"] is None
        assert body["feedback"]["text"].strip()
        assert fake_ollama.count == before + 1  # one inference per attempt, the first one passed
        assert gateway_pids() == first  # no restart: the same MCP session served the three tools
        assert json.loads(fake_ollama.bodies[-1]).get("tools") in (None, [])
        assert env.repo.get_feedback(inv.id) == body["feedback"]["text"]
        assert aapi.count_rows(env, "accusations") == 1
        assert aapi.count_rows(env, "accusation_feedback") == 1
        again = await aapi.get_result(env, inv.id)  # reopening never calls the model
        assert again.status_code == 200
        assert again.json() == body
        assert fake_ollama.count == before + 1
    assert gateway_pids() == set()


# ---------------------------------------------------------------------------
# AC-15 and AC-27: what Ollama receives and what the gateway writes to stderr
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s3_ac15_ac27_ollama_body_has_no_ids_secrets_alibis_or_turns_and_stderr_is_clean(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_ollama: Any, errlog: TextIO
):
    problems: list[str] = []
    solutions: list[str] = []
    reasonings: list[str] = []
    async with open_mcp_api(tmp_path, monkeypatch, errlog, fake_ollama, games=GAMES) as env:
        for number in range(GAMES):
            inv = await aapi.open_investigation(env)
            case = inv.case
            reasoning_mark = f"ZRAZ{number}Q"
            turn_markers = [f"ZTURNO{number}{index}Q" for index in range(3)]
            for index, marker in enumerate(turn_markers):
                reply = await iapi.post_message(env, inv.game, index, f"{QUESTION} {marker}")
                assert reply.status_code == 201, (number, index, reply.text)
            accused = None if number % 2 == 0 else aapi.unit_helpers().innocent_keys(case)[0]
            reasoning = f"{aapi.REASONING} {reasoning_mark}"
            posted = aapi.accusation_body(inv, accused=accused, reasoning=reasoning)
            start = fake_ollama.count
            response = await env.client.post(aapi.accusation_path(inv.id), json=posted)
            assert response.status_code == 201, (number, response.text)
            assert response.json()["feedback"]["source"] == "llm"
            bodies = fake_ollama.bodies[start:]
            assert len(bodies) == 1  # the fake answers validly: one attempt
            found = request_problems(
                bodies[0], inv, posted, env.engine_seeds[number], reasoning_mark, turn_markers
            )
            problems += [f"game {number}: {item}" for item in found]
            basis = env.repo.load_evaluation_basis(inv.id)
            assert basis is not None
            solutions += [basis.method_text, basis.motive_text]
            reasonings.append(reasoning_mark)
    assert problems == []
    # stderr of the gateway: only codes and durations, never content (S3-R-27).
    errlog.seek(0)
    stderr = errlog.read()
    for forbidden in (*solutions, *reasonings, aapi.REASONING, QUESTION, PROMPT_FIRST_LINE):
        assert forbidden not in stderr, forbidden
    assert "Caso resuelto" not in stderr
    assert "Caso no resuelto" not in stderr


# ---------------------------------------------------------------------------
# AC-13: Ollama down -> 201 with the minimal feedback, one accusation, closed game
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s3_ac13_ollama_down_is_201_with_the_minimal_feedback_and_the_game_is_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_ollama: Any, errlog: TextIO
):
    revelation = importlib.import_module("app.domain.revelation")
    async with open_mcp_api(tmp_path, monkeypatch, errlog, fake_ollama) as env:
        inv = await aapi.open_investigation(env)
        pids = gateway_pids()
        fake_ollama.stop()  # nothing listens any more: the gateway answers UNAVAILABLE

        started = time.perf_counter()
        response = await aapi.post_accusation(env, inv)
        assert time.perf_counter() - started < 20.0
        assert response.status_code == 201, response.text
        body = response.json()
        assert (body["verdict"], body["score"]) == ("Caso resuelto", 100)  # P-1: not the AI's
        assert body["feedback"]["source"] == "fallback"
        assert body["feedback"]["notice"] == MINIMAL_NOTICE
        basis = env.repo.load_evaluation_basis(inv.id)
        saved = env.repo.get_accusation(inv.id)
        assert basis is not None
        assert saved is not None
        assert body["feedback"]["text"] == revelation.minimal_feedback(
            basis, saved.accusation, saved.evaluation
        )
        assert body["solution"]["culprit_name"]  # the solution is revealed all the same
        assert aapi.count_rows(env, "accusations") == 1
        assert aapi.count_rows(env, "accusation_evidence") == 3
        assert aapi.count_rows(env, "accusation_feedback") == 0
        assert not env.gate.locked()
        assert env.manager.state == "ready"  # a down Ollama is not a session failure
        assert gateway_pids() == pids

        again = await aapi.post_accusation(env, inv)  # P-4: the resubmission is a closed game
        assert again.status_code == 409
        assert again.json() == iapi.error_body(aapi.MSG_GAME_CLOSED)
        assert aapi.count_rows(env, "accusations") == 1
        assert aapi.count_rows(env, "accusation_feedback") == 0
        reread = await aapi.get_result(env, inv.id)
        assert reread.status_code == 200
        assert reread.json() == body


# ---------------------------------------------------------------------------
# AC-25: an accusation during a slow generation, and a slow feedback holds the gate
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s3_ac25_an_accusation_during_a_slow_generation_is_409_inference_in_progress(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_ollama: Any, errlog: TextIO
):
    async with open_mcp_api(tmp_path, monkeypatch, errlog, fake_ollama, games=2) as env:
        inv = await aapi.open_investigation(env)
        pids = gateway_pids()
        fake_ollama.delay_s = SLOW_S
        before = fake_ollama.count
        creating = asyncio.create_task(env.client.post("/api/games", json={"level": "easy"}))
        await iapi.wait_until(lambda: fake_ollama.count == before + 1, timeout_s=10.0)

        started = time.perf_counter()
        blocked = await aapi.post_accusation(env, inv)
        assert time.perf_counter() - started < SLOW_S / 2
        assert blocked.status_code == 409
        assert blocked.json() == iapi.error_body(iapi.MSG_INFERENCE)
        assert fake_ollama.count == before + 1  # the rejected accusation never reached Ollama
        assert aapi.count_rows(env, "accusations") == 0

        assert (await creating).status_code == 201
        fake_ollama.delay_s = 0.0
        accepted = await aapi.post_accusation(env, inv)
        assert accepted.status_code == 201
        assert accepted.json()["feedback"]["source"] == "llm"
        assert aapi.count_rows(env, "accusations") == 1
        assert gateway_pids() == pids  # the slow generation did not restart the session


@pytest.mark.anyio
async def test_s3_d11_a_slow_feedback_keeps_the_gate_for_turns_generations_and_accusations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_ollama: Any, errlog: TextIO
):
    async with open_mcp_api(tmp_path, monkeypatch, errlog, fake_ollama) as env:
        inv = await aapi.open_investigation(env)
        fake_ollama.delay_s = SLOW_S
        before = fake_ollama.count
        posting = asyncio.create_task(aapi.post_accusation(env, inv))
        await iapi.wait_until(lambda: fake_ollama.count == before + 1, timeout_s=10.0)
        assert env.gate.locked()
        assert aapi.count_rows(env, "accusations") == 1  # committed before the feedback (P-5)

        turn = await iapi.post_message(env, inv.game, 0, QUESTION)
        assert turn.status_code == 409
        assert turn.json() == iapi.error_body(iapi.MSG_INFERENCE)
        creation = await env.client.post("/api/games", json={"level": "easy"})
        assert creation.status_code == 409
        assert creation.json() == iapi.error_body(iapi.MSG_GENERATION_IN_PROGRESS)
        duplicate = await aapi.post_accusation(env, inv)
        assert duplicate.status_code == 409
        assert duplicate.json() == iapi.error_body(iapi.MSG_INFERENCE)
        assert fake_ollama.count == before + 1  # nothing else reached Ollama

        response = await posting
        assert response.status_code == 201
        assert response.json()["feedback"]["source"] == "llm"
        assert not env.gate.locked()
        assert aapi.count_rows(env, "accusations") == 1
        assert aapi.count_rows(env, "accusation_feedback") == 1


# ---------------------------------------------------------------------------
# the provider on its own (plan 2.4): result, identity of the prompt and domain errors
# ---------------------------------------------------------------------------
def a_request() -> Any:
    helpers = feedback_helpers()
    contracts = importlib.import_module("contracts.accusation")
    scenario = helpers.make_scenario(100)  # first engine seed validated in S1
    return contracts.AccusationFeedbackRequest.model_validate(helpers.expected_request(scenario))


@pytest.mark.anyio
async def test_s3_t12_the_provider_answers_a_draft_with_the_identity_of_the_prompt(
    fake_ollama: Any, errlog: TextIO
):
    contracts = importlib.import_module("contracts.accusation")
    fake_ollama.responder = feedback_responder
    async with running_manager(server_params(fake_ollama.url), errlog) as manager:
        provider = make_provider(manager)
        result = await provider.accusation_feedback(
            a_request(), timeout_s=20.0, attempt=0, seed=4242
        )
    draft = contracts.AccusationFeedbackDraft.model_validate_json(result.content)
    assert draft.feedback.strip()
    assert result.meta["prompt_version"] == "accusation_feedback.v1"
    assert len(result.meta["prompt_sha256"]) == 64
    sent = json.loads(fake_ollama.bodies[-1])
    assert sent["options"]["seed"] == 4242
    assert sent["format"] == contracts.AccusationFeedbackDraft.model_json_schema()
    assert sent["messages"][0]["content"].startswith(PROMPT_FIRST_LINE)


@pytest.mark.anyio
async def test_s3_t12_ollama_down_is_ai_unavailable_and_keeps_the_session(
    fake_ollama: Any, errlog: TextIO
):
    ports = importlib.import_module("app.domain.ports")
    fake_ollama.responder = feedback_responder
    async with running_manager(server_params(fake_ollama.url), errlog) as manager:
        provider = make_provider(manager)
        # First a call that works, so that the later error cannot be the stub of Red.
        answered = await provider.accusation_feedback(
            a_request(), timeout_s=20.0, attempt=0, seed=1
        )
        assert answered.content.strip()
        pids = gateway_pids()
        fake_ollama.stop()
        request = a_request()
        with pytest.raises(ports.AiUnavailable):
            await provider.accusation_feedback(request, timeout_s=20.0, attempt=0, seed=1)
        assert manager.state == "ready"
        assert gateway_pids() == pids


@pytest.mark.anyio
async def test_s3_t12_a_request_the_gateway_rejects_is_a_provider_error_without_ollama(
    fake_ollama: Any, errlog: TextIO
):
    ports = importlib.import_module("app.domain.ports")
    request = a_request()
    too_big = request.model_copy(
        update={"case": request.case.model_copy(update={"title": "x" * 20_000})}
    )
    async with running_manager(server_params(fake_ollama.url), errlog) as manager:
        provider = make_provider(manager)
        before = fake_ollama.count
        with pytest.raises(ports.AiProviderError):
            await provider.accusation_feedback(too_big, timeout_s=20.0, attempt=0, seed=1)
        assert fake_ollama.count == before  # INVALID_REQUEST: nothing reached Ollama
        assert manager.state == "ready"
