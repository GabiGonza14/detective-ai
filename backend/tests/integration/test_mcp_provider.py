"""Red-phase tests of `McpAiProvider` against a real gateway subprocess (task T14).

Spec refs: R-4, R-15, R-16; NFR-1, NFR-3; AC-15, AC-20, AC-28 (plan sections 2.1, 10, 10.1).

Each test starts `sys.executable -m gateway.server` (cwd = backend) through a
`GatewaySessionManager` and talks to a fake Ollama served by the stdlib (127.0.0.1, ephemeral
port). No real model, no external network. Times are small: `startup_s=10`, `quiesce_s=5` and
`timeout_s` of a few seconds (the gateway cuts Ollama at `timeout_s - 2`).

Process identity: the "gateway PID" is the direct child of pytest whose command line contains
`gateway.server` (a venv launcher may add a grandchild; the whole tree is checked as dead).

Ambiguity decided: after killing the gateway, the next call may be `AiUnavailable` (transport
error, session marked dead) or succeed (death already detected); the call after must succeed.
The "impossible recovery" test mutates `params.args` of the `StdioServerParameters` object
passed to the manager, so the manager must read `server` when it spawns (not copy it).
"""

from __future__ import annotations

import json
import logging
import re
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any, TextIO

import anyio
import pytest
from _mcp_helpers import (
    EXC_MARK,
    NARRATIVE_SEED,
    PRIVATE_KEYS,
    RESPONSE_CONTENT,
    RESPONSE_MARK,
    TITLE_MARK,
    TrackedProcess,
    assert_tree_gone,
    capture_tree,
    closed_port_url,
    gateway_pids,
    gateway_roots,
    kill_tree,
    make_provider,
    public_request,
    resume_tree,
    running_manager,
    server_params,
    suspend_tree,
    tree_of,
)

PROMPT_PATH = Path(__file__).resolve().parents[2] / "gateway" / "prompts" / "case_narrate.v2.md"
STARTUP_S = 10.0
QUIESCE_S = 5.0
TIMEOUT_S = 4.0  # the gateway cuts Ollama at TIMEOUT_S - 2
LONG_S = 25.0
MARGIN_S = 3.0


@pytest.fixture
def errlog(errlog_path: Path) -> Iterator[TextIO]:
    with errlog_path.open("w+", encoding="utf-8") as handle:
        yield handle


def exc_classes() -> Any:
    import importlib

    return importlib.import_module("app.domain.ports")


async def narrate(
    provider: Any, request: Any, *, timeout_s: float = LONG_S, attempt: int = 0
) -> Any:
    return await provider.narrate_case(
        request, timeout_s=timeout_s, attempt=attempt, seed=NARRATIVE_SEED
    )


def old_tree() -> list[TrackedProcess]:
    """Gateway tree with the names captured while the processes are alive."""
    return capture_tree(tree_of(gateway_roots()))


# ---------------------------------------------------------------------------
# success and what Ollama receives
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t14_ac15_success_returns_the_content_of_ollama(
    case: Any, fake_ollama: Any, errlog: TextIO
):
    ports = exc_classes()
    async with running_manager(server_params(fake_ollama.url), errlog) as manager:
        result = await narrate(make_provider(manager), public_request(case))
    assert isinstance(result, ports.NarrativeResult)
    assert result.content == RESPONSE_CONTENT
    assert result.meta["prompt_version"] == "case_narrate.v2"
    assert fake_ollama.count == 1


@pytest.mark.anyio
async def test_t14_nfr1_ollama_receives_narrative_seed_and_no_private_data(
    case: Any, engine_seed: int, fake_ollama: Any, errlog: TextIO
):
    async with running_manager(server_params(fake_ollama.url), errlog) as manager:
        provider = make_provider(manager)
        await narrate(provider, public_request(case), attempt=0)
        await narrate(provider, public_request(case), attempt=1)
    assert fake_ollama.count == 2
    private_values = [
        case.solution.method_text,
        case.solution.motive_text,
        *(s.private.secret for s in case.suspects),
    ]
    key_pattern = re.compile(r'\\*"(' + "|".join(PRIVATE_KEYS) + r')\\*"\s*:')
    for body in fake_ollama.bodies:
        payload = json.loads(body)
        assert payload["options"]["seed"] == NARRATIVE_SEED
        assert str(engine_seed) not in body
        assert key_pattern.search(body) is None
        for value in private_values:
            assert value not in body
        assert TITLE_MARK in body


# ---------------------------------------------------------------------------
# persistent session (D7)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t14_d7_two_calls_reuse_the_same_gateway_process(
    case: Any, fake_ollama: Any, errlog: TextIO
):
    async with running_manager(server_params(fake_ollama.url), errlog) as manager:
        provider = make_provider(manager)
        await narrate(provider, public_request(case))
        first = gateway_pids()
        await narrate(provider, public_request(case))
        second = gateway_pids()
    assert len(first) == 1
    assert first == second
    assert fake_ollama.count == 2
    assert gateway_pids() == set()


# ---------------------------------------------------------------------------
# Ollama failures keep the session (AC-20)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t14_ac20_ollama_down_is_unavailable_and_session_stays_ready(
    case: Any, errlog: TextIO
):
    ports = exc_classes()
    async with running_manager(server_params(closed_port_url()), errlog) as manager:
        provider = make_provider(manager)
        with pytest.raises(ports.AiUnavailable):
            await narrate(provider, public_request(case))
        pids = gateway_pids()
        assert len(pids) == 1
        assert manager.state == "ready"
        with pytest.raises(ports.AiUnavailable):
            await narrate(provider, public_request(case))
        assert gateway_pids() == pids
        assert manager.state == "ready"


@pytest.mark.anyio
async def test_t14_ac20_slow_ollama_is_timeout_without_recycling(
    case: Any, fake_ollama: Any, errlog: TextIO
):
    ports = exc_classes()
    async with running_manager(server_params(fake_ollama.url), errlog) as manager:
        provider = make_provider(manager)
        await narrate(provider, public_request(case))  # warm-up: session ready
        pids = gateway_pids()
        fake_ollama.delay_s = 30.0
        started = time.perf_counter()
        with pytest.raises(ports.AiTimeout):
            await narrate(provider, public_request(case), timeout_s=TIMEOUT_S)
        elapsed = time.perf_counter() - started
        assert elapsed < TIMEOUT_S + MARGIN_S
        assert gateway_pids() == pids
        assert manager.state == "ready"
        fake_ollama.delay_s = 0.0
        result = await narrate(provider, public_request(case))
        assert result.content == RESPONSE_CONTENT
        assert gateway_pids() == pids


@pytest.mark.anyio
async def test_t14_ac20_provider_error_from_ollama_is_provider_error(
    case: Any, fake_ollama: Any, errlog: TextIO
):
    ports = exc_classes()
    fake_ollama.status = 500
    fake_ollama.content = f"{RESPONSE_MARK} {EXC_MARK}"
    async with running_manager(server_params(fake_ollama.url), errlog) as manager:
        with pytest.raises(ports.AiProviderError) as info:
            await narrate(make_provider(manager), public_request(case))
        assert manager.state == "ready"
    assert RESPONSE_MARK not in str(info.value)
    assert EXC_MARK not in str(info.value)


# ---------------------------------------------------------------------------
# gateway process dies (R-15)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t14_r15_killed_gateway_is_recreated_on_a_later_call(
    case: Any, fake_ollama: Any, errlog: TextIO
):
    ports = exc_classes()
    async with running_manager(server_params(fake_ollama.url), errlog) as manager:
        provider = make_provider(manager)
        await narrate(provider, public_request(case))
        old_roots = gateway_pids()
        old_all = old_tree()
        kill_tree(tree_of(gateway_roots()))
        try:
            await narrate(provider, public_request(case), timeout_s=15.0)
        except ports.AiUnavailable:
            pass  # transport error detected on the call: the session is marked dead
        result = await narrate(provider, public_request(case), timeout_s=20.0)
        assert result.content == RESPONSE_CONTENT
        new_roots = gateway_pids()
        assert len(new_roots) == 1
        assert new_roots.isdisjoint(old_roots)
        assert_tree_gone(old_all, "killed gateway tree still alive")


@pytest.mark.anyio
async def test_t14_d16_impossible_recovery_is_unavailable_within_startup_and_never_reaches_ollama(
    case: Any, fake_ollama: Any, errlog: TextIO
):
    ports = exc_classes()
    startup_s = 4.0
    params = server_params(fake_ollama.url)
    async with running_manager(params, errlog, startup_s=startup_s) as manager:
        provider = make_provider(manager)
        await narrate(provider, public_request(case))
        assert fake_ollama.count == 1
        kill_tree(tree_of(gateway_roots()))
        params.args = ["-m", "gateway_missing_module_zz"]  # the next spawn cannot start
        for _ in range(2):
            started = time.perf_counter()
            with pytest.raises(ports.AiUnavailable):
                await narrate(provider, public_request(case), timeout_s=20.0)
            assert time.perf_counter() - started <= startup_s + MARGIN_S
        assert fake_ollama.count == 1
        assert manager.state != "ready"


# ---------------------------------------------------------------------------
# client timeout and external cancellation: recycle before returning (D16)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t14_d16_client_timeout_recycles_and_old_process_is_gone_on_return(
    case: Any, fake_ollama: Any, errlog: TextIO
):
    ports = exc_classes()
    async with running_manager(server_params(fake_ollama.url), errlog, quiesce_s=QUIESCE_S) as m:
        provider = make_provider(m)
        await narrate(provider, public_request(case))  # warm-up
        old_roots = gateway_pids()
        procs = tree_of(gateway_roots())
        old_all = capture_tree(procs)  # names while alive
        suspend_tree(procs)  # the gateway cannot answer: the client read timeout expires
        try:
            started = time.perf_counter()
            with pytest.raises(ports.AiTimeout):
                await narrate(provider, public_request(case), timeout_s=TIMEOUT_S)
            elapsed = time.perf_counter() - started
        finally:
            resume_tree(procs)
        assert elapsed <= TIMEOUT_S + QUIESCE_S + MARGIN_S
        assert_tree_gone(old_all, "old gateway still alive when the call returned")
        result = await narrate(provider, public_request(case), timeout_s=20.0)
        assert result.content == RESPONSE_CONTENT
        new_roots = gateway_pids()
        assert len(new_roots) == 1
        assert new_roots.isdisjoint(old_roots)


@pytest.mark.anyio
async def test_t14_d16_external_cancellation_recycles_before_leaving(
    case: Any, fake_ollama: Any, errlog: TextIO
):
    async with running_manager(server_params(fake_ollama.url), errlog, quiesce_s=QUIESCE_S) as m:
        provider = make_provider(m)
        await narrate(provider, public_request(case))  # warm-up
        old_roots = gateway_pids()
        old_all = capture_tree(tree_of(gateway_roots()))  # names while alive
        count_before = fake_ollama.count
        fake_ollama.delay_s = 30.0
        cancel_after = 1.5
        started = time.perf_counter()
        with anyio.move_on_after(cancel_after) as scope:
            await narrate(provider, public_request(case), timeout_s=LONG_S)
        elapsed = time.perf_counter() - started
        assert scope.cancelled_caught
        assert elapsed <= cancel_after + QUIESCE_S + MARGIN_S
        assert_tree_gone(old_all, "old gateway still alive after the cancellation")
        assert fake_ollama.count == count_before + 1
        fake_ollama.delay_s = 0.0
        result = await narrate(provider, public_request(case), timeout_s=20.0)
        assert result.content == RESPONSE_CONTENT
        new_roots = gateway_pids()
        assert len(new_roots) == 1
        assert new_roots.isdisjoint(old_roots)


# ---------------------------------------------------------------------------
# no content in stderr or logs (D10, NFR-1)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t14_d10_gateway_stderr_and_backend_logs_carry_no_request_or_response(
    case: Any,
    fake_ollama: Any,
    errlog: TextIO,
    errlog_path: Path,
    caplog: pytest.LogCaptureFixture,
):
    ports = exc_classes()
    caplog.set_level(logging.DEBUG, logger="app")
    async with running_manager(server_params(fake_ollama.url), errlog) as manager:
        provider = make_provider(manager)
        await narrate(provider, public_request(case))
        fake_ollama.status = 500
        fake_ollama.content = f"{RESPONSE_MARK} {EXC_MARK}"
        with pytest.raises(ports.AiProviderError):
            await narrate(provider, public_request(case))
        fake_ollama.delay_s = 30.0
        with pytest.raises(ports.AiTimeout):
            await narrate(provider, public_request(case), timeout_s=TIMEOUT_S)
    errlog.flush()
    stderr_text = errlog_path.read_text(encoding="utf-8", errors="replace")
    app_logs = "\n".join(r.getMessage() for r in caplog.records if r.name.startswith("app"))
    prompt_lines = [
        line.strip()
        for line in PROMPT_PATH.read_text(encoding="utf-8").splitlines()
        if len(line.strip()) >= 30
    ]
    assert prompt_lines
    for text in (stderr_text, app_logs):
        for marker in (TITLE_MARK, RESPONSE_MARK, EXC_MARK):
            assert marker not in text
        for line in prompt_lines:
            assert line not in text
