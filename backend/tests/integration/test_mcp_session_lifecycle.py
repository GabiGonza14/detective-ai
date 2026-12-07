"""Red-phase tests of the MCP session lifecycle in the application (task T14).

Spec refs: R-4, R-15, R-16; NFR-1, NFR-3; AC-15, AC-20, AC-28 (plan sections 2.1, 9, 10.1, 11).

The application is built with `create_app(Settings.from_env())` and `AI_PROVIDER=mcp`, and the
lifespan is entered with `async with app.router.lifespan_context(app)` in the same task that
leaves it (as Uvicorn does). Requests go through `httpx.ASGITransport`. Ollama is a fake served
by the stdlib; the gateway is a real subprocess.

Production seam REQUIRED by these tests (minimum, to document in the design):

- `app.main.build_server_parameters(settings) -> mcp.StdioServerParameters`, called by the
  lifespan through the module attribute (so tests can monkeypatch it);
- `Settings.ollama_base_url`, `Settings.ollama_model` and `Settings.gateway_record_dir`
  (`Path | None`), read from `OLLAMA_BASE_URL` (default `http://127.0.0.1:11434`),
  `OLLAMA_MODEL` (default `qwen2.5:3b`) and `GATEWAY_RECORD_DIR`.
"""

from __future__ import annotations

import importlib
import sys
import time
from pathlib import Path
from typing import Any

import anyio
import httpx
import pytest
from _mcp_helpers import (
    BACKEND,
    NARRATIVE_SEED,
    RESPONSE_CONTENT,
    ChildSampler,
    assert_tree_gone,
    broken_params,
    capture_tree,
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
    wait_until,
)

QUIESCE_S = 5.0
LONG_S = 25.0
IN_FLIGHT_WAIT_S = 30.0
SHUTDOWN_MAX_S = 15.0


def configure(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, provider: str, base_url: str = ""
) -> Any:
    """Sets the backend environment and returns `Settings.from_env()`."""
    monkeypatch.setenv("DETECTIVE_DB_PATH", str(tmp_path / "app.sqlite3"))
    monkeypatch.setenv("FRONTEND_DIST", str(tmp_path / "no-dist"))
    monkeypatch.setenv("AI_PROVIDER", provider)
    monkeypatch.setenv("FAKE_AI_MODE", "valid")
    monkeypatch.setenv("NARRATIVE_FALLBACK", "off")
    if base_url:
        monkeypatch.setenv("OLLAMA_BASE_URL", base_url)
    config = importlib.import_module("app.config")
    return config.Settings.from_env()


def client_for(application: Any) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=application), base_url="http://testserver"
    )


def error_code(response: httpx.Response) -> str:
    return str(response.json()["error"]["code"])


# ---------------------------------------------------------------------------
# application startup and shutdown
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t14_d7_broken_gateway_app_starts_get_works_and_post_is_503(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fake_ollama: Any
):
    main = importlib.import_module("app.main")
    settings = configure(monkeypatch, tmp_path, "mcp", fake_ollama.url)
    monkeypatch.setattr(main, "build_server_parameters", lambda _settings: broken_params())
    application = main.create_app(settings)

    async with application.router.lifespan_context(application):
        async with client_for(application) as client:
            levels = await client.get("/api/levels")
            assert levels.status_code == 200
            started = time.perf_counter()
            created = await client.post("/api/games", json={"level": "easy"})
            elapsed = time.perf_counter() - started
    assert created.status_code == 503
    assert error_code(created) == "AI_UNAVAILABLE"
    assert elapsed < 20.0
    assert fake_ollama.count == 0
    assert gateway_pids() == set()


@pytest.mark.anyio
async def test_t14_d7_lifespan_shutdown_with_ready_session_is_clean(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fake_ollama: Any
):
    main = importlib.import_module("app.main")
    settings = configure(monkeypatch, tmp_path, "mcp", fake_ollama.url)
    application = main.create_app(settings)

    async with application.router.lifespan_context(application):
        async with client_for(application) as client:
            await client.post("/api/games", json={"level": "easy"})  # session becomes ready
        assert fake_ollama.count >= 1
        roots = gateway_pids()
        assert len(roots) == 1
        everything = capture_tree(tree_of(gateway_roots()))  # names while alive
        leaving = time.perf_counter()
    # Leaving the lifespan must not raise (no "different task" RuntimeError of the cancel scope).
    assert time.perf_counter() - leaving < SHUTDOWN_MAX_S
    assert_tree_gone(everything, "gateway tree alive after the lifespan shutdown")
    assert gateway_pids() == set()


@pytest.mark.anyio
async def test_t14_d16_simultaneous_request_during_generation_is_409_and_one_ollama_call(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fake_ollama: Any
):
    main = importlib.import_module("app.main")
    settings = configure(monkeypatch, tmp_path, "mcp", fake_ollama.url)
    fake_ollama.delay_s = 60.0
    application = main.create_app(settings)

    async with application.router.lifespan_context(application):
        async with client_for(application) as client:
            async with anyio.create_task_group() as tg:

                async def first() -> None:
                    await client.post("/api/games", json={"level": "easy"})

                tg.start_soon(first)
                assert await wait_until(lambda: fake_ollama.count >= 1, IN_FLIGHT_WAIT_S)
                everything = capture_tree(tree_of(gateway_roots()))  # names while alive
                second = await client.post("/api/games", json={"level": "easy"})
                assert second.status_code == 409
                assert error_code(second) == "GENERATION_IN_PROGRESS"
                assert fake_ollama.count == 1
                tg.cancel_scope.cancel()  # hard stop of the first generation
            # The cancellation recycled the session before the task finished.
            assert_tree_gone(everything, "gateway tree alive after the cancellation")
    assert fake_ollama.count == 1


# ---------------------------------------------------------------------------
# one gateway process at a time (section 2.1, point 7)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t14_d16_manager_never_has_two_gateway_processes_alive_while_recycling(
    case: Any, fake_ollama: Any, errlog_path: Path
):
    ports = importlib.import_module("app.domain.ports")
    with errlog_path.open("w+", encoding="utf-8") as errlog, ChildSampler() as sampler:
        async with running_manager(
            server_params(fake_ollama.url), errlog, quiesce_s=QUIESCE_S
        ) as manager:
            provider = make_provider(manager)

            async def call(timeout_s: float) -> Any:
                return await provider.narrate_case(
                    public_request(case), timeout_s=timeout_s, attempt=0, seed=NARRATIVE_SEED
                )

            assert (await call(LONG_S)).content == RESPONSE_CONTENT
            # 1) client timeout -> recycle
            procs = tree_of(gateway_roots())
            suspend_tree(procs)
            try:
                with pytest.raises(ports.AiTimeout):
                    await call(4.0)
            finally:
                resume_tree(procs)
            assert (await call(LONG_S)).content == RESPONSE_CONTENT
            # 2) killed process -> recreation
            kill_tree(tree_of(gateway_roots()))
            try:
                await call(15.0)
            except ports.AiUnavailable:
                pass
            assert (await call(LONG_S)).content == RESPONSE_CONTENT
    assert sampler.max_alive == 1
    assert len(sampler.seen) >= 3


# ---------------------------------------------------------------------------
# Settings and subprocess environment
# ---------------------------------------------------------------------------
def test_t14_settings_accepts_mcp_and_reads_ollama_variables(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    for name in ("OLLAMA_BASE_URL", "OLLAMA_MODEL", "GATEWAY_RECORD_DIR"):
        monkeypatch.delenv(name, raising=False)
    settings = configure(monkeypatch, tmp_path, "mcp")
    assert settings.ai_provider == "mcp"
    assert settings.ollama_base_url == "http://127.0.0.1:11434"
    assert settings.ollama_model == "qwen2.5:3b"
    assert settings.gateway_record_dir is None


def test_t14_settings_rejects_unknown_provider(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    with pytest.raises(ValueError):
        configure(monkeypatch, tmp_path, "openai")


def test_t14_settings_fake_is_still_the_default(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("AI_PROVIDER", raising=False)
    config = importlib.import_module("app.config")
    assert config.Settings.from_env().ai_provider == "fake"


def test_t14_subprocess_env_has_only_gateway_variables_and_no_record_dir_by_default(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    main = importlib.import_module("app.main")
    monkeypatch.delenv("GATEWAY_RECORD_DIR", raising=False)
    monkeypatch.setenv("OLLAMA_MODEL", "some-model:1b")
    monkeypatch.setenv("SECRET_BACKEND_TOKEN", "must-not-leak")
    settings = configure(monkeypatch, tmp_path, "mcp", "http://127.0.0.1:9")
    params = main.build_server_parameters(settings)
    assert params.command == sys.executable
    assert list(params.args) == ["-m", "gateway.server"]
    assert Path(str(params.cwd)).resolve() == BACKEND.resolve()
    env = dict(params.env or {})
    assert env["OLLAMA_BASE_URL"] == "http://127.0.0.1:9"
    assert env["OLLAMA_MODEL"] == "some-model:1b"
    assert "GATEWAY_RECORD_DIR" not in env
    assert set(env) <= {"OLLAMA_BASE_URL", "OLLAMA_MODEL", "GATEWAY_RECORD_DIR"}
    assert "DETECTIVE_DB_PATH" not in env
    assert "must-not-leak" not in env.values()


def test_t14_subprocess_env_passes_record_dir_only_when_defined(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    main = importlib.import_module("app.main")
    record_dir = tmp_path / "records"
    monkeypatch.setenv("GATEWAY_RECORD_DIR", str(record_dir))
    settings = configure(monkeypatch, tmp_path, "mcp", "http://127.0.0.1:9")
    env = dict(main.build_server_parameters(settings).env or {})
    assert Path(env["GATEWAY_RECORD_DIR"]) == record_dir
    assert "DETECTIVE_DB_PATH" not in env


# ---------------------------------------------------------------------------
# the fake provider is untouched
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t14_fake_provider_launches_no_subprocess(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fake_ollama: Any
):
    main = importlib.import_module("app.main")
    calls: list[object] = []

    def spy(_settings: object) -> object:
        calls.append(_settings)
        raise AssertionError("AI_PROVIDER=fake must not build gateway parameters")

    settings = configure(monkeypatch, tmp_path, "fake", fake_ollama.url)
    monkeypatch.setattr(main, "build_server_parameters", spy)
    application = main.create_app(settings)

    async with application.router.lifespan_context(application):
        async with client_for(application) as client:
            assert (await client.get("/api/levels")).status_code == 200
            created = await client.post("/api/games", json={"level": "easy"})
            assert created.status_code == 201
            assert gateway_pids() == set()
    assert calls == []
    assert fake_ollama.count == 0
    assert gateway_pids() == set()


# ---------------------------------------------------------------------------
# real hard limit (native asyncio cancellation of GameService) and recycle logs
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t14_d16_hard_limit_cancels_recycles_and_frees_the_lock(
    case: Any, fake_ollama: Any, errlog_path: Path, tmp_path: Path
):
    from _mcp_helpers import valid_draft_responder

    service_mod = importlib.import_module("app.domain.game_service")
    policy_mod = importlib.import_module("app.domain.generation_policy")
    models = importlib.import_module("app.domain.models")
    engine_mod = importlib.import_module("app.domain.facts_engine")
    easy = importlib.import_module("app.domain.catalogs.easy_v1")
    writer_mod = importlib.import_module("app.agents.case_writer")
    sqlite_mod = importlib.import_module("app.infra.sqlite_repository")
    clock_mod = importlib.import_module("app.infra.system_clock")

    hard_limit_s = 3.0
    gate = service_mod.GenerationGate()  # shared: proves the lock is released

    def build(limit: float | None) -> Any:
        kwargs: dict[str, Any] = {"hard_limit_s": limit} if limit is not None else {}
        return service_mod.GameService(
            engine=engine_mod.CaseFactsEngine(catalog=easy),
            writer=writer_mod.CaseWriter(provider=provider),
            repository=sqlite_mod.SqliteCaseRepository(str(tmp_path / "hard.sqlite3")),
            clock=clock_mod.SystemClock(),
            gate=gate,
            **kwargs,
        )

    fake_ollama.responder = valid_draft_responder
    with errlog_path.open("w+", encoding="utf-8") as errlog:
        async with running_manager(
            server_params(fake_ollama.url), errlog, quiesce_s=QUIESCE_S
        ) as manager:
            provider = make_provider(manager)
            # Warm-up so that the session is ready and the hard limit measures the call only.
            warm = await provider.narrate_case(
                public_request(case), timeout_s=LONG_S, attempt=0, seed=NARRATIVE_SEED
            )
            assert warm.content
            old_roots = gateway_pids()
            old_all = capture_tree(tree_of(gateway_roots()))  # names while alive
            calls_before = fake_ollama.count

            fake_ollama.delay_s = 60.0
            started = time.perf_counter()
            with pytest.raises(policy_mod.GenerationTimeout):
                await build(hard_limit_s).create_game(models.Level.EASY)
            elapsed = time.perf_counter() - started
            assert elapsed <= hard_limit_s + QUIESCE_S + 3.0
            assert_tree_gone(old_all, "old gateway alive when create_game returned")
            assert not gate.locked()
            assert fake_ollama.count == calls_before + 1

            fake_ollama.delay_s = 0.0
            game_id = await build(None).create_game(models.Level.EASY)  # no 409
            assert isinstance(game_id, str) and game_id
            new_roots = gateway_pids()
            assert len(new_roots) == 1
            assert new_roots.isdisjoint(old_roots)


@pytest.mark.anyio
async def test_t14_d16_recycle_and_start_logs_carry_timing_and_process_kind(
    case: Any, fake_ollama: Any, errlog_path: Path, caplog: pytest.LogCaptureFixture
):
    import logging
    import re

    caplog.set_level(logging.INFO, logger="app.ai.mcp_session")
    with errlog_path.open("w+", encoding="utf-8") as errlog:
        async with running_manager(
            server_params(fake_ollama.url), errlog, quiesce_s=QUIESCE_S
        ) as manager:
            provider = make_provider(manager)
            await provider.narrate_case(
                public_request(case), timeout_s=LONG_S, attempt=0, seed=NARRATIVE_SEED
            )
            fake_ollama.delay_s = 30.0
            with anyio.move_on_after(1.5) as scope:
                await provider.narrate_case(
                    public_request(case), timeout_s=LONG_S, attempt=0, seed=NARRATIVE_SEED
                )
            assert scope.cancelled_caught
    messages = [
        r.getMessage() for r in caplog.records if r.name == "app.ai.mcp_session"
    ]
    assert any(re.search(r"recycle_s=\d+(\.\d+)?", m) for m in messages), messages
    assert any(re.search(r"process=(native|fallback)\b", m) for m in messages), messages
