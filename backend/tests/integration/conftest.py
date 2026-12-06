"""Shared fixtures for integration tests (task T8: SQLite persistence).

Production modules are imported lazily inside fixtures so that a missing module
fails each test on its own instead of breaking collection of unrelated tests.
"""

from __future__ import annotations

import importlib
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

# Private engine seed. Long and unusual so it cannot collide with other values.
ENGINE_SEED = 7_340_182_956_431_002
ATTEMPTS = 2
MODEL_ID = "fake-model-1"


@pytest.fixture
def engine_seed() -> int:
    return ENGINE_SEED


@pytest.fixture
def attempts() -> int:
    return ATTEMPTS


@pytest.fixture
def model_id() -> str:
    return MODEL_ID


@pytest.fixture
def case(engine_seed: int) -> Any:
    models = importlib.import_module("app.domain.models")
    engine_module = importlib.import_module("app.domain.facts_engine")
    easy = importlib.import_module("app.domain.catalogs.easy_v1")
    engine = engine_module.CaseFactsEngine(catalog=easy)
    return engine.generate(level=models.Level.EASY, seed=engine_seed)


@pytest.fixture
def approved(case: Any) -> Any:
    """ApprovedCase whose texts are the base texts of the canonical case."""
    models = importlib.import_module("app.domain.models")
    texts = models.NarrativeTexts(
        victim=case.victim.base_description,
        item=case.stolen_item.base_description,
        locations=tuple((loc.key, loc.base_description) for loc in case.locations),
        suspects=tuple((s.public.key, s.public.base_description) for s in case.suspects),
        evidence=tuple((e.key, e.base_text) for e in case.evidence),
    )
    return models.ApprovedCase(facts=case, texts=texts, origin="template")


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "detective.db"


@pytest.fixture
def repo(db_path: Path) -> Any:
    module = importlib.import_module("app.infra.sqlite_repository")
    return module.SqliteCaseRepository(str(db_path))


@pytest.fixture
def game_id(
    repo: Any, approved: Any, engine_seed: int, model_id: str, attempts: int
) -> str:
    return repo.save_new_case(approved, seed=engine_seed, model_id=model_id, attempts=attempts)


@pytest.fixture
def conn(db_path: Path, repo: Any) -> Iterator[sqlite3.Connection]:
    """Independent raw connection (foreign keys ON), opened after the migration."""
    connection = sqlite3.connect(str(db_path))
    connection.execute("PRAGMA foreign_keys = ON")
    yield connection
    connection.close()


# ---------------------------------------------------------------------------
# API harness (task T10): fixtures added for test_api.py and test_api_no_private_data.py
# ---------------------------------------------------------------------------
@pytest.fixture
def anyio_backend() -> str:
    """Pin the anyio pytest plugin to asyncio (as in tests/unit/conftest.py)."""
    return "asyncio"


@pytest.fixture
def api_factory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Factory of async context managers that yield a ready API harness.

    Usage: `async with api_factory(seeds=[...]) as env:` with `env.client` (httpx),
    `env.fake`, `env.service`, `env.db_path`, `env.repo`, `env.app`.

    Optional keyword arguments: `fake`, `seeds` (iterable of ints, engine seed first),
    `fallback`, `hard_limit_s`, `engine_factory(real_engine)`, `repository_factory(real_repo)`,
    `frontend_dist`. The Fake and the service use the real `SystemClock` (delays are real).
    Production modules are imported lazily so a missing module fails each test on its own.
    """
    import itertools
    from contextlib import asynccontextmanager
    from types import SimpleNamespace

    import httpx

    counter = itertools.count()

    @asynccontextmanager
    async def _open(
        *,
        fake: Any = None,
        seeds: Any = None,
        fallback: bool = False,
        hard_limit_s: float | None = None,
        engine_factory: Any = None,
        repository_factory: Any = None,
        frontend_dist: Path | None = None,
    ) -> Any:
        config = importlib.import_module("app.config")
        main = importlib.import_module("app.main")
        service_mod = importlib.import_module("app.domain.game_service")
        facts_engine = importlib.import_module("app.domain.facts_engine")
        easy = importlib.import_module("app.domain.catalogs.easy_v1")
        fake_mod = importlib.import_module("app.ai.fake_provider")
        sqlite_mod = importlib.import_module("app.infra.sqlite_repository")
        clock_mod = importlib.import_module("app.infra.system_clock")
        case_writer = importlib.import_module("app.agents.case_writer")

        db_file = tmp_path / f"api-{next(counter)}.sqlite3"
        monkeypatch.setenv("DETECTIVE_DB_PATH", str(db_file))
        monkeypatch.setenv("AI_PROVIDER", "fake")
        monkeypatch.setenv("FAKE_AI_MODE", "valid")
        monkeypatch.setenv("NARRATIVE_FALLBACK", "on" if fallback else "off")
        monkeypatch.setenv("FRONTEND_DIST", str(frontend_dist or tmp_path / "no-dist"))
        settings = config.Settings.from_env()

        clock = clock_mod.SystemClock()
        provider = fake or fake_mod.FakeAiProvider(clock=clock, when_empty="valid")
        real_engine = facts_engine.CaseFactsEngine(catalog=easy)
        engine = engine_factory(real_engine) if engine_factory else real_engine
        real_repo = sqlite_mod.SqliteCaseRepository(str(db_file))
        repo = repository_factory(real_repo) if repository_factory else real_repo

        kwargs: dict[str, Any] = {
            "engine": engine,
            "writer": case_writer.CaseWriter(provider=provider),
            "repository": repo,
            "clock": clock,
            "fallback_enabled": fallback,
        }
        if seeds is not None:
            feed = iter(seeds)

            def seed_source() -> int:
                return next(feed)

            kwargs["seed_source"] = seed_source
        if hard_limit_s is not None:
            kwargs["hard_limit_s"] = hard_limit_s
        service = service_mod.GameService(**kwargs)
        application = main.create_app(settings, service=service)
        transport = httpx.ASGITransport(app=application)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            yield SimpleNamespace(
                client=client,
                app=application,
                service=service,
                fake=provider,
                repo=repo,
                db_path=db_file,
                settings=settings,
            )

    return _open


# ---------------------------------------------------------------------------
# MCP harness (tasks T13/T14): fake Ollama served by the stdlib in a thread
# ---------------------------------------------------------------------------
@pytest.fixture
def fake_ollama() -> Iterator[Any]:
    from _mcp_helpers import FakeOllama

    server = FakeOllama().start()
    yield server
    server.stop()


@pytest.fixture
def errlog_path(tmp_path: Path) -> Path:
    return tmp_path / "gateway-stderr.log"
