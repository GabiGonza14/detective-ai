"""Red-phase tests of the "unconfirmed shutdown" correction (Issue #22, approved 06-dec-2026).

Design: a new state `"unconfirmed"` (distinct from `"dead"`) means that the previous gateway
could not be confirmed as terminated (pids still alive after `quiesce_s`, or pids absent or
invalid). No other gateway is ever launched from that state; `ensure_ready` polls the pending
pids within `min(timeout_s, startup_s)` and raises `AiUnavailable` when the budget runs out.

"The old gateway is still alive" is simulated by monkeypatching `mcp_session._process_alive`
(the real subprocess does end). Launches are counted by wrapping `mcp_session.stdio_client`
and checked with psutil. Ollama is the stdlib `FakeOllama`; no real model.
"""

from __future__ import annotations

import importlib
import logging
import re
import sys
import threading
import time
from pathlib import Path
from typing import Any

import anyio
import httpx
import psutil
import pytest
from _mcp_helpers import (
    BACKEND,
    NARRATIVE_SEED,
    RESPONSE_CONTENT,
    all_terminated,
    gateway_roots,
    is_terminated,
    public_request,
    running_manager,
    server_params,
    tree_of,
    valid_draft_responder,
    wait_until,
)
from mcp import StdioServerParameters

NO_IDENTITY_GATEWAY = Path(__file__).resolve().parent / "_gateway_no_identity.py"
SESSION_SOURCE = BACKEND / "app" / "ai" / "mcp_session.py"

QUIESCE_S = 0.3  # small: "still alive" is detected quickly
STARTUP_S = 10.0
LONG_S = 25.0
CANCEL_AFTER_S = 1.5
TEST_LIMIT_S = 90.0
MARGIN_S = 1.0
API_STARTUP_S = 8.0
MODES = ["absent", "not-json", "invalid-values"]


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def session_module() -> Any:
    return importlib.import_module("app.ai.mcp_session")


def count_launches(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Wraps `mcp_session.stdio_client`: one item per subprocess launch attempt."""
    module = session_module()
    real = module.stdio_client
    launches: list[int] = []

    def counting(*args: Any, **kwargs: Any) -> Any:
        launches.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(module, "stdio_client", counting)
    return launches


def pids_always_alive(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(session_module(), "_process_alive", lambda _pid: True)


def live_gateway_roots() -> list[psutil.Process]:
    return [p for p in gateway_roots() if not is_terminated(p.pid)]


async def warm_up(provider: Any, case: Any) -> None:
    result = await provider.narrate_case(
        public_request(case), timeout_s=LONG_S, attempt=0, seed=NARRATIVE_SEED
    )
    assert result.content == RESPONSE_CONTENT


async def recycle_by_external_cancellation(provider: Any, case: Any, fake_ollama: Any) -> None:
    """In-flight call (slow Ollama) cancelled from outside: the provider recycles the session."""
    fake_ollama.delay_s = 30.0
    with anyio.move_on_after(CANCEL_AFTER_S) as scope:
        await provider.narrate_case(
            public_request(case), timeout_s=LONG_S, attempt=0, seed=NARRATIVE_SEED
        )
    assert scope.cancelled_caught
    fake_ollama.delay_s = 0.0


async def settle(manager: Any) -> None:
    """Waits until the recycle finished (state is no longer ready/recycling/starting)."""
    done = await wait_until(
        lambda: manager.state not in ("ready", "recycling", "starting"), 10.0, step_s=0.02
    )
    assert done, f"state stuck at {manager.state!r}"


async def reach_unconfirmed(
    monkeypatch: pytest.MonkeyPatch,
    manager: Any,
    provider: Any,
    case: Any,
    fake_ollama: Any,
) -> None:
    """Warm up, make every pid look alive, recycle by cancellation, expect `unconfirmed`."""
    await warm_up(provider, case)
    pids_always_alive(monkeypatch)
    await recycle_by_external_cancellation(provider, case, fake_ollama)
    await settle(manager)
    assert manager.state == "unconfirmed"


async def narrate(provider: Any, case: Any, timeout_s: float) -> Any:
    return await provider.narrate_case(
        public_request(case), timeout_s=timeout_s, attempt=0, seed=NARRATIVE_SEED
    )


def build_provider(manager: Any) -> Any:
    return importlib.import_module("app.ai.mcp_provider").McpAiProvider(manager)


# ---------------------------------------------------------------------------
# 1. pids that stay alive: state unconfirmed, no new gateway, no Ollama request
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t14_pid_alive_after_recycle_state_is_unconfirmed_and_next_call_is_unavailable(
    monkeypatch: pytest.MonkeyPatch, case: Any, fake_ollama: Any, errlog_path: Path
):
    ports = importlib.import_module("app.domain.ports")
    launches = count_launches(monkeypatch)
    with anyio.fail_after(TEST_LIMIT_S), errlog_path.open("w+", encoding="utf-8") as errlog:
        async with running_manager(
            server_params(fake_ollama.url), errlog, startup_s=STARTUP_S, quiesce_s=QUIESCE_S
        ) as manager:
            provider = build_provider(manager)
            await reach_unconfirmed(monkeypatch, manager, provider, case, fake_ollama)
            assert len(launches) == 1
            ollama_before = fake_ollama.count

            budget_s = 1.5
            started = time.perf_counter()
            with pytest.raises(ports.AiUnavailable):
                await narrate(provider, case, budget_s)
            elapsed = time.perf_counter() - started

            assert elapsed <= budget_s + MARGIN_S
            assert manager.state == "unconfirmed"
            assert len(launches) == 1, "a new gateway was launched while the old one is unconfirmed"
            assert live_gateway_roots() == []
            assert fake_ollama.count == ollama_before


# ---------------------------------------------------------------------------
# 2. several consecutive requests
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t14_pid_alive_three_consecutive_requests_are_all_unavailable_without_new_process(
    monkeypatch: pytest.MonkeyPatch, case: Any, fake_ollama: Any, errlog_path: Path
):
    ports = importlib.import_module("app.domain.ports")
    launches = count_launches(monkeypatch)
    with anyio.fail_after(TEST_LIMIT_S), errlog_path.open("w+", encoding="utf-8") as errlog:
        async with running_manager(
            server_params(fake_ollama.url), errlog, startup_s=STARTUP_S, quiesce_s=QUIESCE_S
        ) as manager:
            provider = build_provider(manager)
            await reach_unconfirmed(monkeypatch, manager, provider, case, fake_ollama)
            ollama_before = fake_ollama.count

            for _ in range(3):
                with pytest.raises(ports.AiUnavailable):
                    await narrate(provider, case, 1.0)
                assert manager.state == "unconfirmed"
                assert live_gateway_roots() == []

            assert len(launches) == 1
            assert fake_ollama.count == ollama_before


# ---------------------------------------------------------------------------
# 3. recovery once the pids are really gone
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t14_pid_recovery_when_old_pids_end_launches_one_new_gateway_and_succeeds(
    monkeypatch: pytest.MonkeyPatch, case: Any, fake_ollama: Any, errlog_path: Path
):
    ports = importlib.import_module("app.domain.ports")
    module = session_module()
    real_alive = module._process_alive
    launches = count_launches(monkeypatch)
    with anyio.fail_after(TEST_LIMIT_S), errlog_path.open("w+", encoding="utf-8") as errlog:
        async with running_manager(
            server_params(fake_ollama.url), errlog, startup_s=STARTUP_S, quiesce_s=QUIESCE_S
        ) as manager:
            provider = build_provider(manager)
            await reach_unconfirmed(monkeypatch, manager, provider, case, fake_ollama)
            with pytest.raises(ports.AiUnavailable):
                await narrate(provider, case, 1.0)
            assert len(launches) == 1

            # The old process really ended: the real check now confirms it.
            monkeypatch.setattr(module, "_process_alive", real_alive)
            result = await narrate(provider, case, LONG_S)

            assert result.content == RESPONSE_CONTENT
            assert manager.state == "ready"
            assert len(launches) == 2
            assert len(live_gateway_roots()) == 1


# ---------------------------------------------------------------------------
# 4. absent or invalid identity
# ---------------------------------------------------------------------------
class IdentitylessWatcher:
    """Thread that records manager states and the pids of the identity-less gateway."""

    def __init__(self, manager: Any) -> None:
        self.states: set[str] = set()
        self.pids: set[int] = set()
        self._manager = manager
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _run(self) -> None:
        me = psutil.Process()
        while not self._stop.is_set():
            self.states.add(str(self._manager.state))
            try:
                for child in me.children(recursive=True):
                    try:
                        if any("_gateway_no_identity" in part for part in child.cmdline()):
                            self.pids.add(child.pid)
                    except psutil.Error:
                        continue
            except psutil.Error:
                pass
            time.sleep(0.01)

    def __enter__(self) -> IdentitylessWatcher:
        self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._stop.set()
        self._thread.join(timeout=2)


def identityless_live() -> list[psutil.Process]:
    live: list[psutil.Process] = []
    for child in psutil.Process().children(recursive=True):
        try:
            if any("_gateway_no_identity" in p for p in child.cmdline()) and not is_terminated(
                child.pid
            ):
                live.append(child)
        except psutil.Error:
            continue
    return live


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.anyio
async def test_t14_pid_missing_identity_is_rejected_closed_and_state_unconfirmed(
    mode: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, errlog_path: Path
):
    ports = importlib.import_module("app.domain.ports")
    launches = count_launches(monkeypatch)
    marker = tmp_path / "tool-called.marker"
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(NO_IDENTITY_GATEWAY)],
        cwd=str(BACKEND),
        env={"NO_IDENTITY_MODE": mode, "NO_IDENTITY_MARKER": str(marker)},
    )
    with anyio.fail_after(TEST_LIMIT_S), errlog_path.open("w+", encoding="utf-8") as errlog:
        async with running_manager(
            params, errlog, startup_s=STARTUP_S, quiesce_s=QUIESCE_S
        ) as manager:
            with IdentitylessWatcher(manager) as watcher:
                with pytest.raises(ports.AiUnavailable):
                    await manager.ensure_ready(LONG_S)
                assert await wait_until(lambda: manager.state == "unconfirmed", 5.0, step_s=0.02)
                assert await wait_until(lambda: all_terminated(watcher.pids), 5.0, step_s=0.02)

            assert watcher.pids, "the identity-less gateway was never seen running"
            assert "ready" not in watcher.states
            assert not marker.exists(), "the tool was called on a session without identity"
            assert all_terminated(watcher.pids)
            assert identityless_live() == []
            assert manager.state == "unconfirmed"
            assert len(launches) == 1

            started = time.perf_counter()
            with pytest.raises(ports.AiUnavailable):
                await manager.ensure_ready(2.0)
            assert time.perf_counter() - started < 1.0  # immediate: nothing to wait for
            assert len(launches) == 1
            assert identityless_live() == []
            assert not marker.exists()


# ---------------------------------------------------------------------------
# 5. exhausted budget
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t14_pid_alive_budget_exhausted_is_unavailable_within_timeout_without_new_process(
    monkeypatch: pytest.MonkeyPatch, case: Any, fake_ollama: Any, errlog_path: Path
):
    ports = importlib.import_module("app.domain.ports")
    launches = count_launches(monkeypatch)
    timeout_s = 1.0
    with anyio.fail_after(TEST_LIMIT_S), errlog_path.open("w+", encoding="utf-8") as errlog:
        async with running_manager(
            server_params(fake_ollama.url), errlog, startup_s=STARTUP_S, quiesce_s=QUIESCE_S
        ) as manager:
            provider = build_provider(manager)
            await reach_unconfirmed(monkeypatch, manager, provider, case, fake_ollama)
            ollama_before = fake_ollama.count

            started = time.perf_counter()
            with pytest.raises(ports.AiUnavailable):
                await manager.ensure_ready(timeout_s)
            assert time.perf_counter() - started <= timeout_s + MARGIN_S
            assert manager.state == "unconfirmed"

            started = time.perf_counter()
            with pytest.raises(ports.AiUnavailable):
                await narrate(provider, case, timeout_s)
            assert time.perf_counter() - started <= timeout_s + MARGIN_S
            assert manager.state == "unconfirmed"

            assert len(launches) == 1
            assert live_gateway_roots() == []
            assert fake_ollama.count == ollama_before


# ---------------------------------------------------------------------------
# API harness
# ---------------------------------------------------------------------------
def configure(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, base_url: str) -> Any:
    monkeypatch.setenv("DETECTIVE_DB_PATH", str(tmp_path / "app.sqlite3"))
    monkeypatch.setenv("FRONTEND_DIST", str(tmp_path / "no-dist"))
    monkeypatch.setenv("AI_PROVIDER", "mcp")
    monkeypatch.setenv("FAKE_AI_MODE", "valid")
    monkeypatch.setenv("NARRATIVE_FALLBACK", "off")
    monkeypatch.setenv("OLLAMA_BASE_URL", base_url)
    return importlib.import_module("app.config").Settings.from_env()


def client_for(application: Any) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=application), base_url="http://testserver"
    )


def hook_application(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fake_ollama: Any
) -> tuple[Any, list[Any]]:
    """App with `AI_PROVIDER=mcp` against the fake Ollama; captures the manager it creates."""
    main = importlib.import_module("app.main")
    settings = configure(monkeypatch, tmp_path, fake_ollama.url)
    monkeypatch.setattr(
        main, "build_server_parameters", lambda _settings: server_params(fake_ollama.url)
    )
    real_cls = main.GatewaySessionManager
    created: list[Any] = []

    def factory(params: Any, **_kwargs: Any) -> Any:
        manager = real_cls(params, startup_s=API_STARTUP_S, quiesce_s=QUIESCE_S)
        created.append(manager)
        return manager

    monkeypatch.setattr(main, "GatewaySessionManager", factory)
    fake_ollama.responder = valid_draft_responder
    return main.create_app(settings), created


# ---------------------------------------------------------------------------
# 6. API: 503 AI_UNAVAILABLE while the previous gateway is unconfirmed
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t14_pid_api_returns_503_ai_unavailable_while_previous_gateway_unconfirmed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fake_ollama: Any
):
    launches = count_launches(monkeypatch)
    application, created = hook_application(monkeypatch, tmp_path, fake_ollama)

    with anyio.fail_after(TEST_LIMIT_S):
        async with application.router.lifespan_context(application):
            async with client_for(application) as client:
                first = await client.post("/api/games", json={"level": "easy"})
                assert first.status_code == 201
                (manager,) = created
                assert manager.state == "ready"

                pids_always_alive(monkeypatch)
                manager.mark_dead()  # transport error path: recycle with the pids "alive"
                await settle(manager)
                assert manager.state == "unconfirmed"
                ollama_before = fake_ollama.count

                started = time.perf_counter()
                second = await client.post("/api/games", json={"level": "easy"})
                elapsed = time.perf_counter() - started

        assert second.status_code == 503
        assert second.json()["error"]["code"] == "AI_UNAVAILABLE"
        assert elapsed <= API_STARTUP_S + 2.0
        assert len(launches) == 1
        assert fake_ollama.count == ollama_before


# ---------------------------------------------------------------------------
# 7. the pids never reach the API or the logs
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t14_pid_real_gateway_pids_never_appear_in_api_bodies_or_logs(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    fake_ollama: Any,
    caplog: pytest.LogCaptureFixture,
):
    caplog.set_level(logging.DEBUG)
    application, _created = hook_application(monkeypatch, tmp_path, fake_ollama)
    bodies: list[str] = []

    with anyio.fail_after(TEST_LIMIT_S):
        async with application.router.lifespan_context(application):
            async with client_for(application) as client:
                created = await client.post("/api/games", json={"level": "easy"})
                assert created.status_code == 201
                bodies.append(created.text)
                game_id = created.json()["game_id"]
                for path in (f"/api/games/{game_id}", f"/api/games/{game_id}/evidence"):
                    response = await client.get(path)
                    assert response.status_code == 200
                    bodies.append(response.text)
                tree = tree_of(gateway_roots())
                real_pids = {p.pid for p in tree}
                assert real_pids, "no gateway process found"

    # Very small pids could match unrelated numbers by chance: only pids with 4+ digits count.
    significant = {pid for pid in real_pids if pid >= 1000}
    assert significant, f"no significant pid to look for: {sorted(real_pids)}"
    logs = caplog.text + "\n".join(record.getMessage() for record in caplog.records)
    for pid in significant:
        pattern = re.compile(rf"\b{pid}\b")
        for body in bodies:
            assert not pattern.search(body), "a gateway pid leaked into an API response"
        assert not pattern.search(logs), "a gateway pid leaked into the logs"


# ---------------------------------------------------------------------------
# 8. safety (source reading): pids are only queried, never signalled or terminated
# ---------------------------------------------------------------------------
def test_t14_pid_session_source_never_terminates_by_pid_and_does_not_use_psutil():
    source = SESSION_SOURCE.read_text(encoding="utf-8")
    assert "TerminateProcess" not in source
    assert "taskkill" not in source.lower()
    assert not re.search(r"^\s*(import|from)\s+psutil\b", source, re.MULTILINE)
    for match in re.finditer(r"os\.kill\(([^)]*)\)", source):
        args = [part.strip() for part in match.group(1).split(",")]
        assert len(args) == 2 and args[1] == "0", (
            f"os.kill with a signal other than 0: {match.group(0)}"
        )
