"""S4-T3 (Red): `GameService.list_games` and the level in the public case.

Spec refs: S4-R-7, S4-R-8, S4-R-11; S4-AC-7, 8, 13, 37; plan 3.3. New file instead of extending
`test_game_service.py`: its `SpyRepository` double only forwards the S1 methods, and changing it
would edit an existing test.

ASSUMED API (the plan fixes `list_games`; the shape of each entry is declared in
`tests/integration/test_notes_repository.py` and repeated here)

`app/domain/game_service.py` (existing) gains

    async GameService.list_games() -> list[dict]
        # `repository.list_games()` as it is: one dict per saved game, newest first, with the keys
        # "game_id", "title", "level", "created_at", "closed", "verdict", "score", "hints_used"
        # (`verdict` and `score` are None for an open game). It takes NO gate and calls NO AI:
        # it answers while a generation or an inference holds the gate (S4-R-11). The repository
        # runs in a worker thread, never in the event loop thread.

`GameService.get_case(game_id)` returns the public case with the additive key "level".
"""

from __future__ import annotations

import asyncio
import json
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import _s4_helpers as s4
import pytest

from app.agents.case_writer import CaseWriter
from app.ai.fake_provider import FakeAiProvider
from app.domain.catalogs import easy_v1
from app.domain.facts_engine import CaseFactsEngine
from app.domain.game_service import GameService, GenerationGate
from app.domain.models import Level
from app.infra.sqlite_repository import SqliteCaseRepository

STAMPS = ("2026-12-10T10:00:01+00:00", "2026-12-10T10:00:02+00:00", "2026-12-10T10:00:03+00:00")
LIST_KEYS = {"game_id", "title", "level", "created_at", "closed", "verdict", "score", "hints_used"}


# ---------------------------------------------------------------------------
# test doubles
# ---------------------------------------------------------------------------
class FakeClock:
    """Deterministic `Clock`: `sleep` advances time instantly."""

    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def monotonic(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.now += seconds


class SpyRepository:
    """Delegates to the real SQLite repository; records the calls and their threads."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.calls: list[str] = []
        self.threads: dict[str, set[int]] = {}

    def __getattr__(self, name: str) -> Any:
        target = getattr(self._inner, name)
        if not callable(target):
            return target

        def _recorded(*args: Any, **kwargs: Any) -> Any:
            self.calls.append(name)
            self.threads.setdefault(name, set()).add(threading.get_ident())
            return target(*args, **kwargs)

        return _recorded


class BlockingFake(FakeAiProvider):
    """A Fake whose narration waits for `release` (a generation in progress)."""

    def __init__(self, clock: FakeClock) -> None:
        super().__init__(clock=clock, when_empty="valid")
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def narrate_case(
        self, request: Any, *, timeout_s: float, attempt: int, seed: int
    ) -> Any:
        self.entered.set()
        await self.release.wait()
        return await super().narrate_case(
            request, timeout_s=timeout_s, attempt=attempt, seed=seed
        )


# ---------------------------------------------------------------------------
# fixtures
# ---------------------------------------------------------------------------
@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "game_service_list.sqlite3"


@pytest.fixture
def real(db_path: Path) -> SqliteCaseRepository:
    return SqliteCaseRepository(str(db_path))


@pytest.fixture
def repo(real: SqliteCaseRepository) -> SpyRepository:
    return SpyRepository(real)


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def fake(clock: FakeClock) -> FakeAiProvider:
    return FakeAiProvider(clock=clock, when_empty="valid")


@pytest.fixture
def gate() -> GenerationGate:
    return GenerationGate()


@pytest.fixture
def make_games(repo: SpyRepository, clock: FakeClock, gate: GenerationGate) -> Any:
    def _make(provider: FakeAiProvider) -> GameService:
        return GameService(
            engine=CaseFactsEngine(catalog=easy_v1),
            writer=CaseWriter(provider=provider),
            repository=repo,
            clock=clock,
            gate=gate,
        )

    return _make


@pytest.fixture
def games(make_games: Any, fake: FakeAiProvider) -> GameService:
    return make_games(fake)


def _entry(game: SimpleNamespace, created_at: str, **overrides: Any) -> dict[str, Any]:
    entry = {
        "game_id": game.id,
        "title": game.case.title,
        "level": "easy",
        "created_at": created_at,
        "closed": False,
        "verdict": None,
        "score": None,
        "hints_used": 0,
    }
    return {**entry, **overrides}


# ---------------------------------------------------------------------------
# the list (S4-AC-7, 8)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac7_without_games_the_list_is_empty(games: GameService) -> None:
    assert await games.list_games() == []


@pytest.mark.anyio
async def test_s4_ac7_the_list_gives_the_saved_games_newest_first(
    games: GameService, real: SqliteCaseRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    stamps = iter(STAMPS)
    monkeypatch.setattr(s4.repo_module(), "_now", lambda: next(stamps))
    first = s4.new_game(real, s4.SEEDS[0])
    second = s4.new_game(real, s4.SEEDS[1])
    third = s4.new_game(real, s4.SEEDS[2])
    s4.close_game(real, second)

    listed = await games.list_games()

    assert listed == [
        _entry(third, STAMPS[2]),
        _entry(second, STAMPS[1], closed=True, verdict="Caso resuelto", score=100),
        _entry(first, STAMPS[0]),
    ]


@pytest.mark.anyio
async def test_s4_ac7_a_game_created_by_the_service_shows_up_open_with_level_easy(
    games: GameService,
) -> None:
    game_id = await games.create_game(Level.EASY)

    (entry,) = await games.list_games()

    assert set(entry) == LIST_KEYS
    assert entry["game_id"] == game_id
    assert entry["title"] == (await games.get_case(game_id))["title"]
    assert entry["level"] == "easy"
    assert (entry["closed"], entry["verdict"], entry["score"], entry["hints_used"]) == (
        False,
        None,
        None,
        0,
    )


@pytest.mark.anyio
async def test_s4_ac8_the_list_exposes_no_solution_and_no_result_of_an_open_game(
    games: GameService, real: SqliteCaseRepository
) -> None:
    open_game = s4.new_game(real, s4.SEEDS[0])
    closed = s4.new_game(real, s4.SEEDS[1])
    s4.close_game(real, closed, reasoning="RAZONAMIENTO-S4-5521 la cámara lo muestra.")

    listed = await games.list_games()
    dumped = json.dumps(listed, ensure_ascii=False)

    assert {entry["game_id"] for entry in listed} == {open_game.id, closed.id}
    open_entry = next(e for e in listed if e["game_id"] == open_game.id)
    assert (open_entry["verdict"], open_entry["score"]) == (None, None)
    forbidden = ["RAZONAMIENTO-S4-5521"]
    for item in (open_game, closed):
        solution = item.case.solution
        forbidden += [solution.method_text, solution.motive_text, solution.method_id]
        forbidden += [solution.motive_id]
        forbidden += [s.private.secret for s in item.case.suspects]
        forbidden += [s.private.declared_alibi.base_text for s in item.case.suspects]
        forbidden += list(item.ids.suspects.values()) + list(item.ids.evidence.values())
    for value in forbidden:
        assert value not in dumped, value


@pytest.mark.anyio
async def test_s4_ac37_the_public_case_carries_the_level(
    games: GameService, real: SqliteCaseRepository
) -> None:
    game = s4.new_game(real, s4.SEEDS[0])

    assert (await games.get_case(game.id))["level"] == "easy"


@pytest.mark.anyio
async def test_s4_ac7_listing_changes_nothing(
    games: GameService, real: SqliteCaseRepository, db_path: Path
) -> None:
    game = s4.new_game(real, s4.SEEDS[0])
    s4.close_game(real, s4.new_game(real, s4.SEEDS[1]))
    tables = (*s4.S1_TABLES, *s4.S2_TABLES, *s4.V3_TABLES, *s4.V4_TABLES)
    before = s4.snapshot(db_path, tables)

    first = await games.list_games()
    second = await games.list_games()

    assert first == second
    assert s4.snapshot(db_path, tables) == before
    assert game.id in {entry["game_id"] for entry in first}


# ---------------------------------------------------------------------------
# no gate, no AI (S4-AC-13, S4-R-11)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac13_the_list_answers_at_once_while_the_gate_is_taken(
    games: GameService, real: SqliteCaseRepository, gate: GenerationGate
) -> None:
    game = s4.new_game(real, s4.SEEDS[0])
    expected = await games.list_games()

    async with gate.hold():
        started = time.perf_counter()
        listed = await asyncio.wait_for(games.list_games(), timeout=5)
        assert time.perf_counter() - started < 1
        assert gate.locked() is True  # the list neither took nor released the gate

    assert listed == expected
    assert [entry["game_id"] for entry in listed] == [game.id]


@pytest.mark.anyio
async def test_s4_ac13_the_list_answers_while_a_generation_is_in_progress(
    make_games: Any, clock: FakeClock, gate: GenerationGate, real: SqliteCaseRepository
) -> None:
    existing = s4.new_game(real, s4.SEEDS[0])
    blocking = BlockingFake(clock)
    slow = make_games(blocking)
    creation = asyncio.create_task(slow.create_game(Level.EASY))
    await asyncio.wait_for(blocking.entered.wait(), timeout=5)
    assert gate.locked() is True

    started = time.perf_counter()
    during = await asyncio.wait_for(slow.list_games(), timeout=5)

    assert time.perf_counter() - started < 1
    assert [entry["game_id"] for entry in during] == [existing.id]  # the new game is not saved yet
    assert gate.locked() is True
    blocking.release.set()
    new_id = await asyncio.wait_for(creation, timeout=10)
    after = await slow.list_games()
    assert [entry["game_id"] for entry in after] == [new_id, existing.id]
    assert gate.locked() is False


@pytest.mark.anyio
async def test_s4_ac13_listing_never_calls_the_ai_provider(
    games: GameService, fake: FakeAiProvider, real: SqliteCaseRepository
) -> None:
    s4.new_game(real, s4.SEEDS[0])
    calls = (len(fake.calls), len(fake.reply_calls), len(fake.feedback_calls))

    await games.list_games()
    await games.list_games()

    assert (len(fake.calls), len(fake.reply_calls), len(fake.feedback_calls)) == calls == (0, 0, 0)


@pytest.mark.anyio
async def test_s4_ac13_the_repository_is_read_in_a_worker_thread(
    games: GameService, repo: SpyRepository, real: SqliteCaseRepository
) -> None:
    s4.new_game(real, s4.SEEDS[0])

    await games.list_games()

    assert "list_games" in repo.calls
    assert threading.get_ident() not in repo.threads["list_games"]


@pytest.mark.anyio
async def test_s4_ac13_a_failing_read_propagates_and_leaves_the_gate_alone(
    make_games: Any, fake: FakeAiProvider, gate: GenerationGate, repo: SpyRepository
) -> None:
    class Broken:
        def list_games(self) -> list[dict[str, Any]]:
            raise RuntimeError("boom")

    service = GameService(
        engine=CaseFactsEngine(catalog=easy_v1),
        writer=CaseWriter(provider=fake),
        repository=Broken(),  # type: ignore[arg-type]
        clock=FakeClock(),
        gate=gate,
    )

    with pytest.raises(RuntimeError):
        await service.list_games()

    assert gate.locked() is False
