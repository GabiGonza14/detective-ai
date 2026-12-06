"""Red-phase tests of the "startup failure after launch" fix (Issue #22, approved 06-dec-2026).

Defect: when the gateway process was launched (`stdio_client` was entered) but `initialize()`
fails or exceeds `startup_s` before a valid identity arrives, `pids` stays empty and
`identity_missing` stays False, so the state becomes `dead` and another gateway may be launched
without confirming that the previous one ended.

Approved behaviour:
- launched + failed initialize (error or timeout) -> state `unconfirmed` with
  `_identity_unknown is True`; no other gateway is launched (consecutive calls raise
  `AiUnavailable` and the launch counter does not change); the API answers 503 AI_UNAVAILABLE.
- failure BEFORE the effective launch (`stdio_client` raises on entry, or the command does not
  exist) -> state `dead`; a later call asks for a new start attempt (the counter grows).

Launches are counted by wrapping `mcp_session.stdio_client`. No real model; Ollama is not
needed except by the API harness (fake, stdlib). Tests that start a process that never answers
kill it in a `finally` (test code only, never production).
"""

from __future__ import annotations

import importlib
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import anyio
import httpx
import psutil
import pytest
from _mcp_helpers import (
    BACKEND,
    broken_params,
    kill_tree,
    running_manager,
    server_params,
    wait_until,
)
from mcp import StdioServerParameters

SILENT_GATEWAY = Path(__file__).resolve().parent / "_gateway_silent.py"

QUIESCE_S = 0.3
STARTUP_S = 10.0
SHORT_STARTUP_S = 1.0  # the silent gateway never answers: initialize times out
TEST_LIMIT_S = 60.0
SETTLE_S = 15.0
API_STARTUP_S = 8.0
MARGIN_S = 1.0


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def session_module() -> Any:
    return importlib.import_module("app.ai.mcp_session")


def count_launches(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Wraps `mcp_session.stdio_client`: one item per launch attempt (entry not required)."""
    module = session_module()
    real = module.stdio_client
    launches: list[int] = []

    def counting(*args: Any, **kwargs: Any) -> Any:
        launches.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(module, "stdio_client", counting)
    return launches


def fail_on_enter(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Replaces `stdio_client` by a context manager that raises OSError on entry (no process)."""
    module = session_module()
    launches: list[int] = []

    @asynccontextmanager
    async def failing(*_args: Any, **_kwargs: Any) -> Any:
        launches.append(1)
        raise OSError("simulated failure before the process was launched")
        yield  # pragma: no cover - makes this an async generator

    monkeypatch.setattr(module, "stdio_client", failing)
    return launches


def silent_params() -> StdioServerParameters:
    return StdioServerParameters(
        command=sys.executable, args=[str(SILENT_GATEWAY)], cwd=str(BACKEND), env={}
    )


def silent_processes() -> list[psutil.Process]:
    found: list[psutil.Process] = []
    for child in psutil.Process().children(recursive=True):
        try:
            if any("_gateway_silent" in part for part in child.cmdline()):
                found.append(child)
        except psutil.Error:
            continue
    return found


def kill_silent_processes() -> None:
    """Test cleanup only: no orphan silent gateway may survive the test."""
    kill_tree(silent_processes())


async def assert_never_relaunches(
    manager: Any, launches: list[int], ports: Any, calls: int = 3
) -> None:
    """Consecutive calls raise AiUnavailable quickly and do not change the launch counter."""
    expected = len(launches)
    for _ in range(calls):
        started = time.perf_counter()
        with pytest.raises(ports.AiUnavailable):
            await manager.ensure_ready(2.0)
        assert time.perf_counter() - started < 1.0 + MARGIN_S
        assert manager.state == "unconfirmed"
        assert len(launches) == expected, "a new gateway was launched while unconfirmed"
    await anyio.sleep(0.3)  # the owner loop must not launch on its own either
    assert len(launches) == expected
    assert manager.state == "unconfirmed"


# ---------------------------------------------------------------------------
# (a) launched, initialize never answered (startup_s exceeded)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t14_start_initialize_timeout_after_launch_is_unconfirmed_without_identity(
    monkeypatch: pytest.MonkeyPatch, errlog_path: Path
):
    ports = importlib.import_module("app.domain.ports")
    launches = count_launches(monkeypatch)
    try:
        with anyio.fail_after(TEST_LIMIT_S), errlog_path.open("w+", encoding="utf-8") as errlog:
            async with running_manager(
                silent_params(), errlog, startup_s=SHORT_STARTUP_S, quiesce_s=QUIESCE_S
            ) as manager:
                with pytest.raises(ports.AiUnavailable):
                    await manager.ensure_ready(STARTUP_S)
                assert await wait_until(
                    lambda: manager.state not in ("idle", "starting"), SETTLE_S, step_s=0.02
                ), f"state stuck at {manager.state!r}"

                assert manager.state == "unconfirmed", "launched process left the state dead"
                assert manager._identity_unknown is True
                assert manager._pending == frozenset()
                assert len(launches) == 1
                await assert_never_relaunches(manager, launches, ports)
    finally:
        kill_silent_processes()
    assert silent_processes() == []


# ---------------------------------------------------------------------------
# (b) launched, the process exits immediately (initialize fails with an error)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t14_start_process_exits_immediately_after_launch_is_unconfirmed_without_identity(
    monkeypatch: pytest.MonkeyPatch, errlog_path: Path
):
    ports = importlib.import_module("app.domain.ports")
    launches = count_launches(monkeypatch)
    with anyio.fail_after(TEST_LIMIT_S), errlog_path.open("w+", encoding="utf-8") as errlog:
        async with running_manager(
            broken_params(), errlog, startup_s=STARTUP_S, quiesce_s=QUIESCE_S
        ) as manager:
            with pytest.raises(ports.AiUnavailable):
                await manager.ensure_ready(STARTUP_S)
            assert await wait_until(
                lambda: manager.state not in ("idle", "starting"), SETTLE_S, step_s=0.02
            ), f"state stuck at {manager.state!r}"

            assert manager.state == "unconfirmed", "launched process left the state dead"
            assert manager._identity_unknown is True
            assert manager._pending == frozenset()
            assert len(launches) == 1
            await assert_never_relaunches(manager, launches, ports)


# ---------------------------------------------------------------------------
# (c) failure BEFORE the effective launch: dead, and a later call retries
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t14_start_failure_before_launch_stays_dead_and_a_later_call_retries(
    monkeypatch: pytest.MonkeyPatch, errlog_path: Path
):
    ports = importlib.import_module("app.domain.ports")
    launches = fail_on_enter(monkeypatch)
    with anyio.fail_after(TEST_LIMIT_S), errlog_path.open("w+", encoding="utf-8") as errlog:
        async with running_manager(
            server_params("http://127.0.0.1:9"), errlog, startup_s=STARTUP_S, quiesce_s=QUIESCE_S
        ) as manager:
            assert await wait_until(lambda: manager.state == "dead", SETTLE_S, step_s=0.02)
            assert manager._identity_unknown is False
            before = len(launches)
            assert before >= 1

            for attempt in range(1, 3):
                with pytest.raises(ports.AiUnavailable):
                    await manager.ensure_ready(STARTUP_S)
                assert manager.state == "dead"
                assert manager._identity_unknown is False
                assert len(launches) == before + attempt, "a later call must retry the start"


@pytest.mark.anyio
async def test_t14_start_nonexistent_command_stays_dead_and_a_later_call_retries(
    monkeypatch: pytest.MonkeyPatch, errlog_path: Path
):
    ports = importlib.import_module("app.domain.ports")
    launches = count_launches(monkeypatch)
    params = StdioServerParameters(
        command="detective-ai-no-such-command-zz", args=[], cwd=str(BACKEND), env={}
    )
    with anyio.fail_after(TEST_LIMIT_S), errlog_path.open("w+", encoding="utf-8") as errlog:
        async with running_manager(
            params, errlog, startup_s=STARTUP_S, quiesce_s=QUIESCE_S
        ) as manager:
            assert await wait_until(lambda: manager.state == "dead", SETTLE_S, step_s=0.02)
            assert manager._identity_unknown is False
            before = len(launches)

            with pytest.raises(ports.AiUnavailable):
                await manager.ensure_ready(STARTUP_S)
            assert manager.state == "dead"
            assert manager._identity_unknown is False
            assert len(launches) == before + 1, "a later call must retry the start"


# ---------------------------------------------------------------------------
# (d) API: 503 AI_UNAVAILABLE and no relaunch while unconfirmed
# ---------------------------------------------------------------------------
def build_application(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    base_url: str,
    params: StdioServerParameters,
) -> tuple[Any, list[Any]]:
    main = importlib.import_module("app.main")
    monkeypatch.setenv("DETECTIVE_DB_PATH", str(tmp_path / "app.sqlite3"))
    monkeypatch.setenv("FRONTEND_DIST", str(tmp_path / "no-dist"))
    monkeypatch.setenv("AI_PROVIDER", "mcp")
    monkeypatch.setenv("FAKE_AI_MODE", "valid")
    monkeypatch.setenv("NARRATIVE_FALLBACK", "off")
    monkeypatch.setenv("OLLAMA_BASE_URL", base_url)
    settings = importlib.import_module("app.config").Settings.from_env()
    monkeypatch.setattr(main, "build_server_parameters", lambda _settings: params)
    real_cls = main.GatewaySessionManager
    created: list[Any] = []

    def factory(server: Any, **_kwargs: Any) -> Any:
        manager = real_cls(server, startup_s=API_STARTUP_S, quiesce_s=QUIESCE_S)
        created.append(manager)
        return manager

    monkeypatch.setattr(main, "GatewaySessionManager", factory)
    return main.create_app(settings), created


def client_for(application: Any) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=application), base_url="http://testserver"
    )


@pytest.mark.anyio
async def test_t14_start_api_returns_503_and_does_not_relaunch_after_failed_initialize(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fake_ollama: Any
):
    launches = count_launches(monkeypatch)
    application, created = build_application(
        monkeypatch, tmp_path, fake_ollama.url, broken_params()
    )

    with anyio.fail_after(TEST_LIMIT_S):
        async with application.router.lifespan_context(application):
            async with client_for(application) as client:
                first = await client.post("/api/games", json={"level": "easy"})
                (manager,) = created
                assert await wait_until(
                    lambda: manager.state not in ("idle", "starting"), SETTLE_S, step_s=0.02
                )
                assert manager.state == "unconfirmed"
                assert manager._identity_unknown is True
                launched = len(launches)

                started = time.perf_counter()
                second = await client.post("/api/games", json={"level": "easy"})
                elapsed = time.perf_counter() - started
                third = await client.post("/api/games", json={"level": "easy"})

    for response in (first, second, third):
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "AI_UNAVAILABLE"
    assert elapsed <= API_STARTUP_S + 2.0
    assert len(launches) == launched == 1, "the API relaunched an unconfirmed gateway"
    assert fake_ollama.count == 0
