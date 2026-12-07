"""Red-phase tests for `GameService`, `GenerationGate`, `SystemClock` and the new
`FakeAiProvider(when_empty=...)` mode (task T9).

Spec refs: R-2, R-3, R-10, R-14, R-16, R-18, R-19, R-21, R-22; AC-2, AC-3, AC-15, AC-23,
AC-28, AC-30, AC-35, AC-36; AC-14 (seed isolation, plan 5.1) and D10 (logs).

ASSUMED API (fixed by the orchestrator design, `design-t9-t12.md`):

    app/domain/game_service.py
        GenerationInProgress, GameNotFound, LocationNotFound (plain exceptions)
        random_seed() -> int                      # secrets.randbits(63)
        GenerationGate: locked() -> bool; hold() -> async context manager that raises
            GenerationInProgress at once (no waiting, no queue) when already held
        GameService(*, engine, writer, repository, clock, fallback_enabled=False,
                    seed_source=random_seed, model_id=None, gate=None, hard_limit_s=295)
            async create_game(level) -> str
            async get_case(game_id) / inspect_location(game_id, location_id) /
            async list_evidence(game_id)
            Seeds: 1st seed_source() call is the private engine seed, 2nd the narrative
            seed. Persistence runs in a worker thread. The gate is released only after the
            provider coroutine has finished (including a shielded cleanup).
    app/infra/system_clock.py: SystemClock (monotonic, async sleep)
    app/ai/fake_provider.py: FakeAiProvider(clock=None, *, when_empty="error"|"valid"|
        "unavailable")

Red-phase note: the modules do not exist yet; every production module is imported lazily
inside fixtures, so each test fails on its own with ModuleNotFoundError.
"""

from __future__ import annotations

import asyncio
import importlib
import json
import logging
import sqlite3
import threading
import time
import uuid
from collections.abc import Callable
from contextlib import closing
from pathlib import Path
from typing import Any

import anyio
import pytest

from app.domain.models import normalize_text

# Private seeds: long, unusual and below 2**63 so that text scans are reliable.
ENGINE_SEED = 6_182_947_350_281_937_204
NARRATIVE_SEED = 3_907_218_466_052_718_391
OTHER_ENGINE_SEED = 5_270_361_894_127_645_533
OTHER_NARRATIVE_SEED = 2_816_450_973_318_204_907
THIRD_ENGINE_SEED = 4_731_620_598_302_117_846
THIRD_NARRATIVE_SEED = 1_648_093_275_516_730_912
MODEL_ID = "fake-model-test-1"
SMALL_HARD_LIMIT_S = 0.05
CLEANUP_S = 0.3
SEED_BITS = 63
MARKER = "ZZ_PROVIDER_TEXT_58213"
KIND_FACTS = "facts"
KIND_NARRATIVE = "narrative"
EVIDENCE_COUNT = 5
ProviderFactory = Callable[..., Any]


# ---------------------------------------------------------------------------
# test doubles
# ---------------------------------------------------------------------------
class FakeClock:
    """Deterministic `Clock`: `sleep` advances time instantly."""

    def __init__(self) -> None:
        self.now = 1000.0

    def monotonic(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.now += seconds


class SeedFeed:
    """`seed_source` double: scripted seeds in order; records how many were drawn."""

    def __init__(self, *seeds: int) -> None:
        self._seeds = list(seeds)
        self.calls = 0

    def __call__(self) -> int:
        if self.calls >= len(self._seeds):
            raise AssertionError("seed_source drawn more times than scripted")
        value = self._seeds[self.calls]
        self.calls += 1
        return value


class SpyEngine:
    """Delegates to the real engine and records what it was asked and what it returned."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.calls: list[tuple[Any, int]] = []
        self.cases: list[Any] = []

    def generate(self, *, level: Any, seed: int) -> Any:
        case = self._inner.generate(level=level, seed=seed)
        self.calls.append((level, seed))
        self.cases.append(case)
        return case


class StubEngine:
    """Engine double that always returns the same (possibly invalid) case."""

    def __init__(self, case: Any) -> None:
        self.case = case
        self.calls = 0

    def generate(self, *, level: Any, seed: int) -> Any:
        self.calls += 1
        return self.case


class SpyRepository:
    """Delegates to the real SQLite repository and records every save."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.saved: list[dict[str, Any]] = []

    def save_new_case(
        self, approved: Any, *, seed: int, model_id: str | None, attempts: int
    ) -> str:
        self.saved.append(
            {
                "approved": approved,
                "seed": seed,
                "model_id": model_id,
                "attempts": attempts,
                "thread": threading.get_ident(),
            }
        )
        return self._inner.save_new_case(
            approved, seed=seed, model_id=model_id, attempts=attempts
        )

    def get_public_case(self, game_id: str) -> Any:
        return self._inner.get_public_case(game_id)

    def inspect_location(self, game_id: str, location_id: str) -> Any:
        return self._inner.inspect_location(game_id, location_id)

    def list_discovered_evidence(self, game_id: str) -> Any:
        return self._inner.list_discovered_evidence(game_id)


class SlowSaveRepository:
    """Repository whose save blocks its thread (synchronous sleep) before delegating."""

    def __init__(self, inner: Any, delay_s: float) -> None:
        self._inner = inner
        self._delay_s = delay_s

    def save_new_case(
        self, approved: Any, *, seed: int, model_id: str | None, attempts: int
    ) -> str:
        time.sleep(self._delay_s)
        return self._inner.save_new_case(
            approved, seed=seed, model_id=model_id, attempts=attempts
        )

    def get_public_case(self, game_id: str) -> Any:
        return self._inner.get_public_case(game_id)

    def inspect_location(self, game_id: str, location_id: str) -> Any:
        return self._inner.inspect_location(game_id, location_id)

    def list_discovered_evidence(self, game_id: str) -> Any:
        return self._inner.list_discovered_evidence(game_id)


class BlockingProvider:
    """Waits for `release` and then delegates to a scripted Fake (generation in progress)."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def narrate_case(
        self, request: Any, *, timeout_s: float, attempt: int, seed: int
    ) -> Any:
        self.entered.set()
        await self.release.wait()
        return await self._inner.narrate_case(
            request, timeout_s=timeout_s, attempt=attempt, seed=seed
        )


class NeverAnswersProvider:
    """Never answers: only the hard limit of the service can end the call."""

    def __init__(self) -> None:
        self.calls = 0

    async def narrate_case(
        self, request: Any, *, timeout_s: float, attempt: int, seed: int
    ) -> Any:
        self.calls += 1
        await asyncio.sleep(30)
        raise AssertionError("the hard limit did not cancel the provider")


class SlowCleanupProvider:
    """On cancellation it runs a slow shielded cleanup (like the session recycling)."""

    def __init__(self, gate: Any, cleanup_s: float) -> None:
        self._gate = gate
        self._cleanup_s = cleanup_s
        self.calls = 0
        self.cleanup_started = asyncio.Event()
        self.cleanup_done = False
        self.locked_at_cleanup_end: bool | None = None

    async def narrate_case(
        self, request: Any, *, timeout_s: float, attempt: int, seed: int
    ) -> Any:
        self.calls += 1
        try:
            await asyncio.sleep(30)
        except asyncio.CancelledError:
            with anyio.CancelScope(shield=True):
                self.cleanup_started.set()
                await asyncio.sleep(self._cleanup_s)
                self.locked_at_cleanup_end = self._gate.locked()
                self.cleanup_done = True
            raise
        raise AssertionError("the hard limit did not cancel the provider")


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def count_rows(db_path: Path, table: str) -> int:
    with closing(sqlite3.connect(str(db_path))) as conn:
        return int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])


def query_one(db_path: Path, sql: str, params: tuple[Any, ...] = ()) -> Any:
    with closing(sqlite3.connect(str(db_path))) as conn:
        row = conn.execute(sql, params).fetchone()
    return None if row is None else row[0]


def private_values(case: Any) -> list[str]:
    """Texts of the solution and of the private context that must never reach the logs."""
    solution = case.solution
    values = [solution.method_text, solution.motive_text]
    for suspect in case.suspects:
        values.append(suspect.private.secret)
        values.append(suspect.private.declared_alibi.base_text)
        values.extend(suspect.private.authorized_facts)
    return values


def seed_strings(*seeds: int) -> list[str]:
    """Each seed and its `seed + attempt` variants (the narrative seed grows per attempt)."""
    return [str(seed + attempt) for seed in seeds for attempt in range(3)]


def assert_absent(text: str, forbidden: list[str]) -> None:
    haystack = normalize_text(text)
    found = [value for value in forbidden if normalize_text(value) in haystack]
    assert not found, f"forbidden values found: {found}"


# ---------------------------------------------------------------------------
# fixtures
# ---------------------------------------------------------------------------
@pytest.fixture
def service_mod() -> Any:
    return importlib.import_module("app.domain.game_service")


@pytest.fixture
def policy_mod() -> Any:
    return importlib.import_module("app.domain.generation_policy")


@pytest.fixture
def ports() -> Any:
    return importlib.import_module("app.domain.ports")


@pytest.fixture
def level(models: Any) -> Any:
    return models.Level.EASY


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "game_service.sqlite3"


@pytest.fixture
def repo(db_path: Path) -> SpyRepository:
    module = importlib.import_module("app.infra.sqlite_repository")
    return SpyRepository(module.SqliteCaseRepository(str(db_path)))


@pytest.fixture
def real_engine() -> Any:
    facts_engine = importlib.import_module("app.domain.facts_engine")
    easy = importlib.import_module("app.domain.catalogs.easy_v1")
    return facts_engine.CaseFactsEngine(catalog=easy)


@pytest.fixture
def engine(real_engine: Any) -> SpyEngine:
    return SpyEngine(real_engine)


@pytest.fixture
def fake(clock: FakeClock) -> Any:
    module = importlib.import_module("app.ai.fake_provider")
    return module.FakeAiProvider(clock=clock, when_empty="valid")


@pytest.fixture
def gate(service_mod: Any) -> Any:
    return service_mod.GenerationGate()


@pytest.fixture
def make_service(
    service_mod: Any, engine: SpyEngine, fake: Any, repo: SpyRepository, clock: FakeClock, gate: Any
) -> ProviderFactory:
    def _make(**overrides: Any) -> Any:
        case_writer = importlib.import_module("app.agents.case_writer")
        # The service takes a `writer`; tests keep passing a provider double and wrap it.
        provider = overrides.pop("provider", fake)
        kwargs: dict[str, Any] = {
            "engine": engine,
            "writer": case_writer.CaseWriter(provider=provider),
            "repository": repo,
            "clock": clock,
            "gate": gate,
            "seed_source": SeedFeed(ENGINE_SEED, NARRATIVE_SEED),
        }
        kwargs.update(overrides)
        if kwargs["seed_source"] is None:  # use the production default (`random_seed`)
            del kwargs["seed_source"]
        return service_mod.GameService(**kwargs)

    return _make


# ---------------------------------------------------------------------------
# facts = engine (AC-3, AC-2)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_rf01_ac3_game_facts_are_the_engine_facts_of_the_injected_seed(
    make_service: ProviderFactory,
    engine: SpyEngine,
    repo: SpyRepository,
    real_engine: Any,
    level: Any,
):
    game_id = await make_service().create_game(level)
    reference = real_engine.generate(level=level, seed=ENGINE_SEED)
    assert engine.calls == [(level, ENGINE_SEED)]
    approved = repo.saved[0]["approved"]
    assert approved.facts is engine.cases[0]
    assert approved.facts == reference
    assert approved.origin == "llm"
    assert str(uuid.UUID(game_id)) == game_id


@pytest.mark.anyio
async def test_rf01_ac2_created_case_has_three_suspects_and_four_locations(
    make_service: ProviderFactory, level: Any
):
    service = make_service()
    public = await service.get_case(await service.create_game(level))
    assert len(public["suspects"]) == 3
    assert len(public["locations"]) == 4
    assert all(location["inspected"] is False for location in public["locations"])


# ---------------------------------------------------------------------------
# concurrency (AC-28) and hard limit (AC-20 / AC-15)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_rf01_ac28_second_request_during_generation_is_rejected_without_waiting(
    make_service: ProviderFactory, service_mod: Any, fake: Any, db_path: Path, gate: Any, level: Any
):
    blocking = BlockingProvider(fake)
    seeds = SeedFeed(ENGINE_SEED, NARRATIVE_SEED)
    service = make_service(provider=blocking, seed_source=seeds)
    first = asyncio.create_task(service.create_game(level))
    await asyncio.wait_for(blocking.entered.wait(), timeout=2)
    assert gate.locked() is True
    started = time.perf_counter()
    with pytest.raises(service_mod.GenerationInProgress):
        await asyncio.wait_for(service.create_game(level), timeout=5)
    assert time.perf_counter() - started < 2.0
    assert seeds.calls == 2  # the rejected request drew no seeds and reached no provider
    assert fake.calls == []
    blocking.release.set()
    await asyncio.wait_for(first, timeout=5)
    assert count_rows(db_path, "games") == 1
    assert gate.locked() is False


@pytest.mark.anyio
async def test_rf01_ac28_gate_rejects_a_second_holder_and_releases_on_exit(service_mod: Any):
    gate = service_mod.GenerationGate()
    assert gate.locked() is False
    async with gate.hold():
        assert gate.locked() is True
        with pytest.raises(service_mod.GenerationInProgress):
            async with gate.hold():
                pytest.fail("a second holder must not enter")
        assert gate.locked() is True
    assert gate.locked() is False


@pytest.mark.anyio
async def test_rf01_ac28_gate_is_released_when_the_body_raises(service_mod: Any):
    gate = service_mod.GenerationGate()
    with pytest.raises(RuntimeError):
        async with gate.hold():
            raise RuntimeError("boom")
    assert gate.locked() is False
    async with gate.hold():
        assert gate.locked() is True


@pytest.mark.anyio
async def test_rf01_ac28_lock_stays_taken_until_the_slow_cleanup_ends(
    make_service: ProviderFactory,
    service_mod: Any,
    policy_mod: Any,
    gate: Any,
    db_path: Path,
    level: Any,
):
    provider = SlowCleanupProvider(gate, CLEANUP_S)
    service = make_service(provider=provider, hard_limit_s=SMALL_HARD_LIMIT_S)
    task = asyncio.create_task(service.create_game(level))
    await asyncio.wait_for(provider.cleanup_started.wait(), timeout=2)
    # The hard limit fired and the provider is still cleaning up: lock taken, no new run.
    assert task.done() is False
    assert gate.locked() is True
    with pytest.raises(service_mod.GenerationInProgress):
        await service.create_game(level)
    with pytest.raises(policy_mod.GenerationTimeout):
        await asyncio.wait_for(task, timeout=3)
    assert provider.cleanup_done is True
    assert provider.locked_at_cleanup_end is True
    assert provider.calls == 1
    assert gate.locked() is False
    assert count_rows(db_path, "games") == 0


@pytest.mark.anyio
async def test_rf01_ac20_hard_limit_raises_generation_timeout_and_persists_nothing(
    make_service: ProviderFactory,
    policy_mod: Any,
    repo: SpyRepository,
    gate: Any,
    db_path: Path,
    level: Any,
):
    provider = NeverAnswersProvider()
    service = make_service(provider=provider, hard_limit_s=SMALL_HARD_LIMIT_S)
    started = time.perf_counter()
    with pytest.raises(policy_mod.GenerationTimeout):
        await service.create_game(level)
    assert time.perf_counter() - started < 2
    assert provider.calls == 1
    assert repo.saved == []
    assert gate.locked() is False
    for table in ("games", "case_public", "case_solution", "evidence_public"):
        assert count_rows(db_path, table) == 0


@pytest.mark.anyio
async def test_rf01_ac20_hard_limit_expiring_during_the_save_still_returns_the_game(
    make_service: ProviderFactory, repo: SpyRepository, gate: Any, db_path: Path, level: Any
):
    # Persistence is outside the hard limit (RESERVE_S covers it): the approved case is saved.
    slow = SlowSaveRepository(repo, delay_s=0.8)
    service = make_service(repository=slow, hard_limit_s=0.25)
    game_id = await service.create_game(level)
    assert str(uuid.UUID(game_id)) == game_id
    assert len(repo.saved) == 1
    assert count_rows(db_path, "games") == 1
    assert gate.locked() is False


@pytest.mark.anyio
async def test_rf01_issue20_locked_repository_propagates_operational_error_and_frees_the_gate(
    make_service: ProviderFactory, gate: Any, db_path: Path, level: Any
):
    # The domain does not translate the infrastructure error (the API maps it to a 500).
    module = importlib.import_module("app.infra.sqlite_repository")
    locked_repo = module.SqliteCaseRepository(str(db_path), busy_timeout_s=0.2)
    seeds = SeedFeed(ENGINE_SEED, NARRATIVE_SEED, OTHER_ENGINE_SEED, OTHER_NARRATIVE_SEED)
    service = make_service(repository=locked_repo, seed_source=seeds)
    blocker = sqlite3.connect(str(db_path), isolation_level=None)
    try:
        blocker.execute("BEGIN IMMEDIATE")
        started = time.perf_counter()
        with pytest.raises(sqlite3.OperationalError):
            await service.create_game(level)
        elapsed = time.perf_counter() - started
        blocker.execute("ROLLBACK")
    finally:
        blocker.close()
    assert elapsed < 3.0
    assert gate.locked() is False
    for table in ("games", "case_public", "case_solution", "evidence_public"):
        assert count_rows(db_path, table) == 0
    game_id = await service.create_game(level)  # not InProgress: the gate was released
    assert str(uuid.UUID(game_id)) == game_id
    assert count_rows(db_path, "games") == 1


def test_rf01_ac20_default_hard_limit_is_deadline_minus_quiesce(
    service_mod: Any, policy_mod: Any
):
    policy = policy_mod.GenerationPolicy
    assert service_mod.GameService.HARD_LIMIT_S == policy.DEADLINE_S - policy.QUIESCE_S == 295


# ---------------------------------------------------------------------------
# definitive failures leave nothing behind (AC-15, AC-35, AC-36)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_rf01_ac35_invalid_facts_stop_before_the_provider_and_persist_nothing(
    build: Any,
    make_service: ProviderFactory,
    policy_mod: Any,
    fake: Any,
    repo: SpyRepository,
    gate: Any,
    db_path: Path,
    level: Any,
):
    invalid = build.case(evidence=build.evidence()[:4])  # BR-13: 5 evidences are required
    coherence = importlib.import_module("app.domain.coherence")
    assert not coherence.CoherenceValidator().validate(invalid).ok  # precondition of the test
    stub = StubEngine(invalid)
    with pytest.raises(policy_mod.GenerationFailed) as raised:
        await make_service(engine=stub).create_game(level)
    assert raised.value.kind == KIND_FACTS
    assert stub.calls == 1
    assert fake.calls == []
    assert repo.saved == []
    assert gate.locked() is False
    assert count_rows(db_path, "games") == 0
    assert count_rows(db_path, "case_solution") == 0


@pytest.mark.anyio
async def test_rf01_ac15_exhausted_narrative_attempts_leave_no_game(
    make_service: ProviderFactory,
    policy_mod: Any,
    fake: Any,
    repo: SpyRepository,
    gate: Any,
    db_path: Path,
    level: Any,
):
    for _ in range(3):
        fake.push_broken_json()
    with pytest.raises(policy_mod.GenerationFailed) as raised:
        await make_service().create_game(level)
    assert raised.value.kind == KIND_NARRATIVE
    assert len(fake.calls) == 3
    assert repo.saved == []
    assert gate.locked() is False
    for table in ("games", "case_public", "locations", "suspects_public", "case_solution"):
        assert count_rows(db_path, table) == 0


@pytest.mark.anyio
async def test_rf01_ac15_unavailable_provider_propagates_without_retry_or_rows(
    make_service: ProviderFactory, ports: Any, fake: Any, db_path: Path, level: Any
):
    fake.push_error(ports.AiUnavailable())
    with pytest.raises(ports.AiUnavailable):
        await make_service().create_game(level)
    assert len(fake.calls) == 1
    assert count_rows(db_path, "games") == 0


@pytest.mark.anyio
async def test_rf01_ac23_fallback_enabled_persists_a_template_case_after_invalid_narrative(
    make_service: ProviderFactory,
    fake: Any,
    repo: SpyRepository,
    db_path: Path,
    level: Any,
):
    for _ in range(3):
        fake.push_broken_json()
    service = make_service(fallback_enabled=True)
    game_id = await service.create_game(level)
    assert repo.saved[0]["approved"].origin == "template"
    assert (await service.get_case(game_id))["origin"] == "template"
    assert query_one(db_path, "SELECT origin FROM games WHERE id = ?", (game_id,)) == "template"
    assert repo.saved[0]["attempts"] == 3


@pytest.mark.anyio
async def test_rf01_ac36_attempts_persisted_equal_the_provider_calls(
    make_service: ProviderFactory, fake: Any, repo: SpyRepository, db_path: Path, level: Any
):
    fake.push_broken_json()
    fake.push_broken_json()
    fake.push_valid()
    game_id = await make_service().create_game(level)
    assert len(fake.calls) == 3
    assert repo.saved[0]["attempts"] == 3
    assert query_one(db_path, "SELECT attempts FROM games WHERE id = ?", (game_id,)) == 3


@pytest.mark.anyio
async def test_rf01_ac36_a_first_valid_answer_persists_one_attempt_and_the_model_id(
    make_service: ProviderFactory, fake: Any, db_path: Path, level: Any
):
    game_id = await make_service(model_id=MODEL_ID).create_game(level)
    assert len(fake.calls) == 1
    row = query_one(db_path, "SELECT attempts FROM games WHERE id = ?", (game_id,))
    assert row == 1
    stored = query_one(db_path, "SELECT model_id FROM games WHERE id = ?", (game_id,))
    assert stored == MODEL_ID


@pytest.mark.anyio
async def test_rf01_ac36_model_id_defaults_to_null(
    make_service: ProviderFactory, db_path: Path, level: Any
):
    game_id = await make_service().create_game(level)
    assert query_one(db_path, "SELECT model_id FROM games WHERE id = ?", (game_id,)) is None


@pytest.mark.anyio
async def test_rf01_issue20_template_narrative_origin_persists_template_and_fake_model_id(
    make_service: ProviderFactory,
    engine: SpyEngine,
    repo: SpyRepository,
    real_engine: Any,
    db_path: Path,
    level: Any,
):
    # Option A (director): with the simulated provider the case is not labelled "llm".
    service = make_service(narrative_origin="template", model_id="fake")
    game_id = await service.create_game(level)
    sql = "SELECT {} FROM games WHERE id = ?"
    assert query_one(db_path, sql.format("origin"), (game_id,)) == "template"
    assert query_one(db_path, sql.format("model_id"), (game_id,)) == "fake"
    assert repo.saved[0]["model_id"] == "fake"
    public = await service.get_case(game_id)
    assert public["origin"] == "template"
    assert "model_id" not in public
    # AC-3: the facts are still the engine's own object and equal the reference facts.
    approved = repo.saved[0]["approved"]
    assert approved.origin == "template"
    assert approved.facts is engine.cases[0]
    assert approved.facts == real_engine.generate(level=level, seed=ENGINE_SEED)
    assert public["title"] == approved.facts.title


@pytest.mark.anyio
async def test_rf01_issue20_template_narrative_origin_with_fallback_stays_template(
    make_service: ProviderFactory, fake: Any, db_path: Path, level: Any
):
    for _ in range(3):
        fake.push_broken_json()
    service = make_service(narrative_origin="template", model_id="fake", fallback_enabled=True)
    game_id = await service.create_game(level)
    assert query_one(db_path, "SELECT origin FROM games WHERE id = ?", (game_id,)) == "template"
    assert (await service.get_case(game_id))["origin"] == "template"


@pytest.mark.anyio
async def test_rf01_issue20_default_narrative_origin_is_llm_with_the_given_model_id(
    make_service: ProviderFactory, repo: SpyRepository, db_path: Path, level: Any
):
    service = make_service(model_id=MODEL_ID)
    game_id = await service.create_game(level)
    assert repo.saved[0]["approved"].origin == "llm"
    assert query_one(db_path, "SELECT origin FROM games WHERE id = ?", (game_id,)) == "llm"
    assert (await service.get_case(game_id))["origin"] == "llm"


@pytest.mark.anyio
async def test_rf01_r14_persistence_runs_outside_the_event_loop_thread(
    make_service: ProviderFactory, repo: SpyRepository, level: Any
):
    await make_service().create_game(level)
    assert repo.saved[0]["thread"] != threading.get_ident()


# ---------------------------------------------------------------------------
# regenerate / reproducible (R-18, R-19, AC-30)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_rf01_r18_regenerating_returns_a_different_game_id(
    make_service: ProviderFactory, repo: SpyRepository, db_path: Path, level: Any
):
    seeds = SeedFeed(ENGINE_SEED, NARRATIVE_SEED, OTHER_ENGINE_SEED, OTHER_NARRATIVE_SEED)
    service = make_service(seed_source=seeds)
    first = await service.create_game(level)
    second = await service.create_game(level)
    assert first != second
    assert count_rows(db_path, "games") == 2
    assert [saved["seed"] for saved in repo.saved] == [ENGINE_SEED, OTHER_ENGINE_SEED]


@pytest.mark.anyio
async def test_rf01_ac30_injected_seeds_reproduce_the_same_case(
    make_service: ProviderFactory, repo: SpyRepository, level: Any
):
    first = await make_service().create_game(level)
    second = await make_service().create_game(level)
    assert first != second  # same facts, but each game has its own public id
    left, right = (saved["approved"] for saved in repo.saved)
    assert left.facts == right.facts
    assert left.texts == right.texts
    assert [saved["seed"] for saved in repo.saved] == [ENGINE_SEED, ENGINE_SEED]


# ---------------------------------------------------------------------------
# seed isolation (plan 5.1, AC-14, AC-30)
# ---------------------------------------------------------------------------
def test_rf01_ac30_random_seed_draws_63_bits_from_secrets(
    service_mod: Any, monkeypatch: pytest.MonkeyPatch
):
    bits: list[int] = []

    def fake_randbits(k: int) -> int:
        bits.append(k)
        return ENGINE_SEED

    monkeypatch.setattr(service_mod.secrets, "randbits", fake_randbits)
    assert service_mod.random_seed() == ENGINE_SEED
    assert bits == [SEED_BITS]


def test_rf01_ac30_random_seed_is_a_non_negative_63_bit_integer(service_mod: Any):
    drawn = [service_mod.random_seed() for _ in range(5)]
    assert all(isinstance(value, int) and 0 <= value < 2**SEED_BITS for value in drawn)
    assert len(set(drawn)) > 1


@pytest.mark.anyio
async def test_rf01_ac30_default_seed_source_draws_two_independent_63_bit_seeds(
    make_service: ProviderFactory,
    service_mod: Any,
    fake: Any,
    repo: SpyRepository,
    db_path: Path,
    level: Any,
    monkeypatch: pytest.MonkeyPatch,
):
    bits: list[int] = []
    values = iter([ENGINE_SEED, NARRATIVE_SEED])

    def fake_randbits(k: int) -> int:
        bits.append(k)
        return next(values)

    monkeypatch.setattr(service_mod.secrets, "randbits", fake_randbits)
    game_id = await make_service(seed_source=None).create_game(level)
    assert bits == [SEED_BITS, SEED_BITS]  # two separate draws, not one derived from the other
    assert repo.saved[0]["seed"] == ENGINE_SEED  # 1st draw: private engine seed
    assert fake.calls[0].seed == NARRATIVE_SEED  # 2nd draw: narrative seed
    stored = query_one(db_path, "SELECT seed FROM case_solution WHERE game_id = ?", (game_id,))
    assert stored == ENGINE_SEED


@pytest.mark.anyio
async def test_rf01_ac30_default_seed_source_yields_distinct_seeds_for_engine_and_narrative(
    make_service: ProviderFactory, fake: Any, repo: SpyRepository, level: Any
):
    await make_service(seed_source=None).create_game(level)
    engine_seed = repo.saved[0]["seed"]
    narrative_seed = fake.calls[0].seed  # attempt 0: narrative_seed + 0
    assert engine_seed != narrative_seed
    assert 0 <= engine_seed < 2**SEED_BITS
    assert 0 <= narrative_seed < 2**SEED_BITS


@pytest.mark.anyio
async def test_rf01_ac14_provider_only_receives_narrative_seed_plus_attempt(
    make_service: ProviderFactory, fake: Any, repo: SpyRepository, db_path: Path, level: Any
):
    fake.push_broken_json()
    fake.push_broken_json()
    fake.push_valid()
    game_id = await make_service().create_game(level)
    received = [call.seed for call in fake.calls]
    assert received == [NARRATIVE_SEED, NARRATIVE_SEED + 1, NARRATIVE_SEED + 2]
    assert [call.attempt for call in fake.calls] == [0, 1, 2]
    assert ENGINE_SEED not in received
    assert repo.saved[0]["seed"] == ENGINE_SEED
    stored = query_one(db_path, "SELECT seed FROM case_solution WHERE game_id = ?", (game_id,))
    assert stored == ENGINE_SEED


@pytest.mark.anyio
async def test_rf01_ac14_narrative_request_contains_no_seed(
    make_service: ProviderFactory, fake: Any, level: Any
):
    fake.push_broken_json()
    fake.push_valid()
    await make_service().create_game(level)
    assert len(fake.calls) == 2
    for call in fake.calls:
        dumped = call.request.model_dump_json()
        assert_absent(dumped, seed_strings(ENGINE_SEED, NARRATIVE_SEED))


@pytest.mark.anyio
@pytest.mark.parametrize("log_level", [logging.INFO, logging.DEBUG], ids=["info", "debug"])
async def test_rf01_ac14_logs_never_contain_seeds_or_private_values(
    log_level: int,
    caplog: pytest.LogCaptureFixture,
    make_service: ProviderFactory,
    real_engine: Any,
    policy_mod: Any,
    fake: Any,
    level: Any,
):
    caplog.set_level(log_level)
    fake.push_broken_json()  # first game: one failed attempt, then a valid one
    fake.push_valid()
    await make_service().create_game(level)
    for _ in range(3):  # second game: definitive narrative failure
        fake.push_broken_json()
    failing = make_service(seed_source=SeedFeed(OTHER_ENGINE_SEED, OTHER_NARRATIVE_SEED))
    with pytest.raises(policy_mod.GenerationFailed):
        await failing.create_game(level)

    forbidden = seed_strings(ENGINE_SEED, NARRATIVE_SEED, OTHER_ENGINE_SEED, OTHER_NARRATIVE_SEED)
    for seed in (ENGINE_SEED, OTHER_ENGINE_SEED):
        forbidden += private_values(real_engine.generate(level=level, seed=seed))
    assert_absent(caplog.text, forbidden)
    for record in caplog.records:
        assert_absent(record.getMessage(), forbidden)


@pytest.mark.anyio
@pytest.mark.parametrize("error_name", ["AiUnavailable", "AiProviderError"])
async def test_rf01_ac14_logs_never_contain_the_text_of_provider_exceptions(
    error_name: str,
    caplog: pytest.LogCaptureFixture,
    make_service: ProviderFactory,
    ports: Any,
    fake: Any,
    level: Any,
):
    caplog.set_level(logging.DEBUG)
    fake.push_error(getattr(ports, error_name)(MARKER))
    fake.push_error(getattr(ports, error_name)(MARKER))
    fake.push_error(getattr(ports, error_name)(MARKER))
    await make_service(fallback_enabled=True).create_game(level)  # falls back to templates
    assert caplog.records
    assert MARKER not in caplog.text


# ---------------------------------------------------------------------------
# reads: get_case / inspect_location / list_evidence (R-12, R-13, R-14)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_rf06_unknown_game_raises_game_not_found_in_every_read(
    make_service: ProviderFactory, service_mod: Any
):
    service = make_service()
    unknown = str(uuid.uuid4())
    with pytest.raises(service_mod.GameNotFound):
        await service.get_case(unknown)
    with pytest.raises(service_mod.GameNotFound):
        await service.inspect_location(unknown, str(uuid.uuid4()))
    with pytest.raises(service_mod.GameNotFound):
        await service.list_evidence(unknown)


@pytest.mark.anyio
async def test_rf06_unknown_location_raises_location_not_found_and_records_nothing(
    make_service: ProviderFactory, service_mod: Any, db_path: Path, level: Any
):
    service = make_service()
    game_id = await service.create_game(level)
    with pytest.raises(service_mod.LocationNotFound):
        await service.inspect_location(game_id, str(uuid.uuid4()))
    assert count_rows(db_path, "location_inspections") == 0
    assert await service.list_evidence(game_id) == []


@pytest.mark.anyio
async def test_rf06_a_location_of_another_game_raises_location_not_found(
    make_service: ProviderFactory, service_mod: Any, db_path: Path, level: Any
):
    seeds = SeedFeed(ENGINE_SEED, NARRATIVE_SEED, OTHER_ENGINE_SEED, OTHER_NARRATIVE_SEED)
    service = make_service(seed_source=seeds)
    game_a = await service.create_game(level)
    game_b = await service.create_game(level)
    foreign_location = (await service.get_case(game_b))["locations"][0]["id"]
    with pytest.raises(service_mod.LocationNotFound):
        await service.inspect_location(game_a, foreign_location)
    assert count_rows(db_path, "location_inspections") == 0


@pytest.mark.anyio
async def test_rf06_ac13_ac27_inspection_reveals_only_its_evidence_and_is_idempotent(
    make_service: ProviderFactory, real_engine: Any, level: Any
):
    service = make_service()
    game_id = await service.create_game(level)
    case = real_engine.generate(level=level, seed=ENGINE_SEED)
    locations = (await service.get_case(game_id))["locations"]
    assert await service.list_evidence(game_id) == []

    expected = sum(1 for e in case.evidence if e.location_key == case.locations[0].key)
    first = await service.inspect_location(game_id, locations[0]["id"])
    again = await service.inspect_location(game_id, locations[0]["id"])
    assert len(first) == expected
    assert again == first
    assert {item["location_id"] for item in first} == {locations[0]["id"]}
    discovered = await service.list_evidence(game_id)
    assert [item["id"] for item in discovered] == [item["id"] for item in first]

    after = (await service.get_case(game_id))["locations"]
    assert [location["inspected"] for location in after] == [True, False, False, False]

    for location in locations[1:]:
        await service.inspect_location(game_id, location["id"])
    assert len(await service.list_evidence(game_id)) == EVIDENCE_COUNT


@pytest.mark.anyio
async def test_d19_ac38_ac16_llm_case_with_rewritten_texts_keeps_exact_canonical_evidence(
    make_service: ProviderFactory, fake: Any, repo: SpyRepository, real_engine: Any, level: Any
):
    case = real_engine.generate(level=level, seed=ENGINE_SEED)
    renderer = importlib.import_module("app.domain.templates").TemplateRenderer()
    data = renderer.render(case).model_dump()
    suffix = " Todo y cada detalle se ve limpio y en orden."
    for group in ("locations", "suspects"):
        for entry in data[group]:
            entry["text"] += suffix
    fake.push_content(json.dumps(data, ensure_ascii=False))
    service = make_service()
    game_id = await service.create_game(level)

    approved = repo.saved[0]["approved"]
    assert approved.origin == "llm"
    assert all(text.endswith(suffix) for _, text in approved.texts.locations)  # draft was used
    assert tuple(approved.texts.evidence) == tuple((f.key, f.base_text) for f in case.evidence)
    assert approved.facts == case
    assert await service.list_evidence(game_id) == []  # nothing before inspecting

    served: list[str] = []
    for location in (await service.get_case(game_id))["locations"]:
        found = await service.inspect_location(game_id, location["id"])
        served += [e["text"] for e in found]
    assert sorted(served) == sorted(f.base_text for f in case.evidence)
    assert len(served) == len(set(served)) == EVIDENCE_COUNT
    listed = [e["text"] for e in await service.list_evidence(game_id)]
    assert listed == served


# ---------------------------------------------------------------------------
# SystemClock (infra) and FakeAiProvider(when_empty=...)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_rf01_system_clock_is_monotonic_and_sleeps_for_real():
    clock_mod = importlib.import_module("app.infra.system_clock")
    clock = clock_mod.SystemClock()
    before = clock.monotonic()
    await clock.sleep(0.05)
    after = clock.monotonic()
    assert after - before >= 0.04


@pytest.fixture
def narrative_request(make_case: Callable[[int], Any]) -> Any:
    writer = importlib.import_module("app.agents.case_writer")
    return writer.build_narrative_request(make_case(11))


@pytest.mark.anyio
async def test_rf01_ac4_fake_when_empty_valid_answers_with_a_valid_draft(
    fake: Any, narrative_request: Any
):
    contracts = importlib.import_module("contracts.narrative")
    result = await fake.narrate_case(narrative_request, timeout_s=10.0, attempt=0, seed=1)
    draft = contracts.NarrativeDraft.model_validate_json(result.content)
    assert draft.victim == narrative_request.victim.base
    assert len(fake.calls) == 1


@pytest.mark.anyio
async def test_rf01_ac4_fake_when_empty_unavailable_raises_ai_unavailable(
    clock: FakeClock, ports: Any, narrative_request: Any
):
    module = importlib.import_module("app.ai.fake_provider")
    provider = module.FakeAiProvider(clock=clock, when_empty="unavailable")
    with pytest.raises(ports.AiUnavailable):
        await provider.narrate_case(narrative_request, timeout_s=10.0, attempt=0, seed=1)
    assert len(provider.calls) == 1


@pytest.mark.anyio
@pytest.mark.parametrize("explicit", [True, False], ids=["explicit", "default"])
async def test_rf01_ac4_fake_when_empty_error_keeps_the_provider_error_behaviour(
    explicit: bool, clock: FakeClock, ports: Any, narrative_request: Any
):
    module = importlib.import_module("app.ai.fake_provider")
    kwargs: dict[str, Any] = {"when_empty": "error"} if explicit else {}
    provider = module.FakeAiProvider(clock=clock, **kwargs)
    with pytest.raises(ports.AiProviderError):
        await provider.narrate_case(narrative_request, timeout_s=10.0, attempt=0, seed=1)


@pytest.mark.anyio
async def test_rf01_ac4_fake_scripted_results_take_priority_over_when_empty(
    clock: FakeClock, ports: Any, narrative_request: Any
):
    module = importlib.import_module("app.ai.fake_provider")
    provider = module.FakeAiProvider(clock=clock, when_empty="valid")
    provider.push_error(ports.AiProviderError())
    with pytest.raises(ports.AiProviderError):
        await provider.narrate_case(narrative_request, timeout_s=10.0, attempt=0, seed=1)
    result = await provider.narrate_case(narrative_request, timeout_s=10.0, attempt=1, seed=2)
    assert result.content


def test_rf01_ac4_fake_when_empty_is_keyword_only(clock: FakeClock):
    module = importlib.import_module("app.ai.fake_provider")
    with pytest.raises(TypeError):
        module.FakeAiProvider(clock, "valid")
