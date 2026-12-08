"""Red-phase integration tests of `McpAiProvider.suspect_reply` (slice 2, task S2-T13, Issue #30).

Spec refs: S2-AC-3, 4, 13, 32, 33, 34; plan sections 2.5, 4 and 8 ("Integracion IA").

The real API (`create_app` over SQLite, `InterrogationService`, `SuspectAgent`, `GameService`)
runs over a `McpAiProvider` that talks to a real gateway subprocess (`gateway.server`), which
talks to a fake Ollama served by the stdlib. No real model, no external network. The fake answers
`case_narrate` with a valid draft and `suspect_reply` with the declared alibi of the suspect.

Imposed interface: `McpAiProvider.suspect_reply(request, *, timeout_s, attempt, seed)` calls the
gateway tool `suspect_reply` on the same MCP session as `case_narrate`, with the request
serialized without `None` values, and answers `NarrativeResult` or the domain errors of S1.

The "forbidden values" are those of `tests/unit/_interrogation_helpers.find_leaks`, applied to the
text of the messages that the fake Ollama captured, except the guilt-label regex and the
version strings (the gateway prompt is prose that may use such words). The canonical key names
(`culprit`, `method`, ...) are checked separately as JSON keys.
"""

from __future__ import annotations

import asyncio
import functools
import importlib.util
import json
import re
import time
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, TextIO

import _interrogation_api_helpers as api
import pytest
from _mcp_helpers import (
    TrackedProcess,
    any_non_console_alive,
    assert_tree_gone,
    capture_tree,
    combined_responder,
    gateway_pids,
    gateway_roots,
    make_provider,
    message_text,
    running_manager,
    server_params,
    tree_of,
)

QUIESCE_S = 5.0
MARGIN_S = 4.0
HARD_LIMIT_S = 2.0
SLOW_S = 2.0
QUESTION = "¿Dónde estabas cuando ocurrió el robo?"
GAMES = 3
ROUNDS = 2
IGNORED_LEAK_PREFIXES = ("label of guilt", "version:")
FORBIDDEN_KEY_RE = re.compile(
    r'"(culprit\w*|method\w*|motive\w*|timeline|solution|evidence|stance|subject_key|'
    r'suspect_key|location_key|seed|id|suspect_id)"\s*:'
)
WHEREABOUTS_KEY_RE = re.compile(r'"whereabouts"\s*:')
NULL_VALUE_RE = re.compile(r'"\s*:\s*null\b')


@pytest.fixture
def errlog(errlog_path: Path) -> Iterator[TextIO]:
    with errlog_path.open("w+", encoding="utf-8") as handle:
        yield handle


@functools.cache
def unit_helpers() -> Any:
    """The unit helpers (`tests/unit/_interrogation_helpers.py`), loaded by path."""
    path = Path(__file__).resolve().parents[1] / "unit" / "_interrogation_helpers.py"
    spec = importlib.util.spec_from_file_location("_interrogation_helpers_t13", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@asynccontextmanager
async def open_mcp_api(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    errlog: TextIO,
    ollama: Any,
    *,
    games: int = 1,
    hard_limit_s: float | None = None,
) -> AsyncIterator[Any]:
    """API over `McpAiProvider` + gateway subprocess + fake Ollama; yields the env namespace
    of `open_api` plus `manager` (the `GatewaySessionManager`)."""
    ollama.responder = combined_responder
    params = server_params(ollama.url)
    async with running_manager(params, errlog, quiesce_s=QUIESCE_S) as manager:
        provider = make_provider(manager)
        async with api.open_api(
            tmp_path, monkeypatch, games=games, fake=provider, hard_limit_s=hard_limit_s
        ) as env:
            env.manager = manager
            yield env


def turn_count(env: Any, game: api.Game, index: int) -> int:
    return len(env.repo.list_turns(game.id, game.suspect_ids[index]))


def request_problems(
    body: str, game: api.Game, index: int, seed: int, own: str, foreign: list[str]
) -> list[str]:
    """Everything wrong with one captured Ollama request of the suspect `index`."""
    helpers = unit_helpers()
    case = game.case
    key = case.suspects[index].public.key
    is_culprit = key == case.solution.culprit_key
    blob = message_text(body)
    problems = [
        f"leak: {leak}"
        for leak in helpers.find_leaks(blob, case, key, seed)
        if not leak.startswith(IGNORED_LEAK_PREFIXES)
    ]
    if str(seed) in body:
        problems.append("engine seed in the raw body")
    forbidden_key = FORBIDDEN_KEY_RE.search(blob)
    if forbidden_key is not None:
        problems.append(f"canonical key: {forbidden_key.group(0)}")
    has_whereabouts = WHEREABOUTS_KEY_RE.search(blob) is not None
    if is_culprit and has_whereabouts:
        problems.append("the culprit received the whereabouts key")
    if not is_culprit and not has_whereabouts:
        problems.append("an innocent did not receive its whereabouts")
    if NULL_VALUE_RE.search(blob):
        problems.append("the request carries a null value")
    if own not in blob:
        problems.append("own player message missing")
    problems += [f"foreign marker: {marker}" for marker in foreign if marker in blob]
    if json.loads(body).get("tools"):
        problems.append("the suspect request offered tools")
    return problems


# ---------------------------------------------------------------------------
# AC-3: same session, same process, one call per attempt, no tools
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s2_ac3_case_narrate_and_suspect_reply_share_one_gateway_process(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_ollama: Any, errlog: TextIO
):
    async with open_mcp_api(tmp_path, monkeypatch, errlog, fake_ollama) as env:
        game = await api.make_game(env)  # case_narrate through the gateway
        first = gateway_pids()
        assert len(first) == 1
        narrations = fake_ollama.count
        assert narrations >= 1

        response = await api.post_message(env, game, 0, QUESTION)  # suspect_reply
        assert response.status_code == 201
        assert response.json()["suspect_reply"]
        assert gateway_pids() == first  # no restart: the same MCP session served both tools
        assert fake_ollama.count == narrations + 1  # one inference per attempt
        assert json.loads(fake_ollama.bodies[-1]).get("tools") in (None, [])  # no other tools
        assert turn_count(env, game, 0) == 1
    assert gateway_pids() == set()


# ---------------------------------------------------------------------------
# AC-4 and AC-13: what Ollama receives, for the 3 suspects of several seeds
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s2_ac4_ac13_ollama_body_has_no_forbidden_values_and_the_culprit_no_whereabouts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_ollama: Any, errlog: TextIO
):
    problems: list[str] = []
    culprits = 0
    async with open_mcp_api(tmp_path, monkeypatch, errlog, fake_ollama, games=GAMES) as env:
        for number in range(GAMES):
            game = await api.make_game(env)
            seed = env.engine_seeds[number]
            markers = [f"ZMARCA{number}{index}Q" for index in range(3)]
            culprits += sum(
                s.public.key == game.case.solution.culprit_key for s in game.case.suspects
            )
            for round_number in range(ROUNDS):
                for index in range(3):
                    start = fake_ollama.count
                    message = f"{QUESTION} {markers[index]} ronda {round_number}"
                    response = await api.post_message(env, game, index, message)
                    assert response.status_code == 201, (number, index, response.text)
                    bodies = fake_ollama.bodies[start:]
                    assert len(bodies) == 1  # the fake always answers validly: one attempt
                    foreign = [m for other, m in enumerate(markers) if other != index]
                    where = f"game {number} suspect {index} round {round_number}"
                    found = request_problems(bodies[0], game, index, seed, markers[index], foreign)
                    problems += [f"{where}: {item}" for item in found]
                    if round_number == 1:  # the own history travels, only the own one
                        assert markers[index] in message_text(bodies[0])
    assert culprits == GAMES  # every game exercised its culprit
    assert problems == []


# ---------------------------------------------------------------------------
# AC-32: Ollama down
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s2_ac32_ollama_down_is_503_suspect_unavailable_and_keeps_the_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_ollama: Any, errlog: TextIO
):
    async with open_mcp_api(tmp_path, monkeypatch, errlog, fake_ollama) as env:
        game = await api.make_game(env)
        pids = gateway_pids()
        fake_ollama.stop()  # nothing listens any more: the gateway answers UNAVAILABLE

        started = time.perf_counter()
        response = await api.post_message(env, game, 0, QUESTION)
        assert time.perf_counter() - started < 20.0
        assert response.status_code == 503
        assert response.json() == api.error_body(api.MSG_SUSPECT_UNAVAILABLE)
        assert turn_count(env, game, 0) == 0
        assert not env.gate.locked()
        assert env.manager.state == "ready"  # a down Ollama is not a session failure
        assert gateway_pids() == pids


# ---------------------------------------------------------------------------
# AC-33: hard limit -> recycle BEFORE releasing the gate (plan section 4, step 7)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s2_ac33_hard_limit_recycles_the_gateway_before_the_gate_is_released(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_ollama: Any, errlog: TextIO
):
    async with open_mcp_api(
        tmp_path, monkeypatch, errlog, fake_ollama, hard_limit_s=HARD_LIMIT_S
    ) as env:
        game = await api.make_game(env)
        old_pids = gateway_pids()
        old_tree: list[TrackedProcess] = capture_tree(tree_of(gateway_roots()))
        assert len(old_pids) == 1
        fake_ollama.delay_s = 30.0
        before = fake_ollama.count

        started = time.perf_counter()
        turn = asyncio.create_task(api.post_message(env, game, 0, "pregunta lenta"))
        await api.wait_until(env.gate.locked, timeout_s=5.0)
        violations: list[str] = []
        while not turn.done():
            if not env.gate.locked() and any_non_console_alive(old_tree):
                violations.append("gate free while the old gateway was still alive")
            await asyncio.sleep(0.02)
        response = await turn
        elapsed = time.perf_counter() - started

        assert response.status_code == 504
        assert response.json() == api.error_body(api.MSG_REPLY_TIMEOUT)
        assert elapsed <= HARD_LIMIT_S + QUIESCE_S + MARGIN_S
        assert violations == []
        assert_tree_gone(old_tree, "old gateway still alive when the turn returned")
        assert not env.gate.locked()
        assert fake_ollama.count == before + 1  # the cut turn is not retried
        assert turn_count(env, game, 0) == 0

        fake_ollama.delay_s = 0.0
        # Spawn the fresh gateway outside the 2 s hard limit: under a loaded full suite the
        # interpreter start alone can exceed it, which made the recovery turn flaky (504).
        # What is asserted below is unchanged: a new process attends the next turn.
        await env.manager.ensure_ready(timeout_s=30.0)
        recovered = await api.post_message(env, game, 0, QUESTION)
        assert recovered.status_code == 201
        new_pids = gateway_pids()
        assert len(new_pids) == 1
        assert new_pids.isdisjoint(old_pids)  # a fresh process attended the next turn


# ---------------------------------------------------------------------------
# AC-34: a turn during a slow generation
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s2_ac34_a_turn_during_a_slow_generation_is_409_inference_in_progress(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_ollama: Any, errlog: TextIO
):
    async with open_mcp_api(tmp_path, monkeypatch, errlog, fake_ollama, games=2) as env:
        game = await api.make_game(env)
        pids = gateway_pids()
        fake_ollama.delay_s = SLOW_S
        before = fake_ollama.count
        creating = asyncio.create_task(env.client.post("/api/games", json={"level": "easy"}))
        await api.wait_until(lambda: fake_ollama.count == before + 1, timeout_s=10.0)

        started = time.perf_counter()
        blocked = await api.post_message(env, game, 0, QUESTION)
        assert time.perf_counter() - started < SLOW_S / 2
        assert blocked.status_code == 409
        assert blocked.json() == api.error_body(api.MSG_INFERENCE)
        assert fake_ollama.count == before + 1  # the rejected turn never reached Ollama
        assert turn_count(env, game, 0) == 0

        assert (await creating).status_code == 201
        fake_ollama.delay_s = 0.0
        assert (await api.post_message(env, game, 0, QUESTION)).status_code == 201
        assert gateway_pids() == pids  # the slow generation did not restart the session
