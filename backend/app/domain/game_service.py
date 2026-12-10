"""Game service: generation of a case (facts + narrative + persistence) and public reads.

Spec refs: R-1..R-3, R-10, R-14, R-16, R-18, R-19, R-21, R-22; AC-2, AC-3, AC-15, AC-20,
AC-28, AC-30, AC-35, AC-36; plan sections 2, 2.1, 5.1 and 11.

The service depends only on ports. Seeds, facts, texts and exception messages never reach
the logs (D10): only game id, origin, attempts and durations.
"""

from __future__ import annotations

import asyncio
import logging
import secrets
import time
from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import asynccontextmanager
from functools import partial
from typing import Any, Literal

import anyio.to_thread

from app.domain.accusation import GameClosed
from app.domain.generation_policy import GenerationPolicy, GenerationTimeout
from app.domain.levels import IMPLEMENTED_LEVELS
from app.domain.models import ApprovedCase, CanonicalCase, Level
from app.domain.ports import CaseRepository, Clock, FactsEngine, NarrativeWriter
from contracts.narrative import NarrativeDraft

logger = logging.getLogger(__name__)

SEED_BITS = 63


class GenerationInProgress(Exception):
    """Another generation holds the lock (R-16)."""


class GameNotFound(Exception):
    """The game does not exist."""


class LevelNotAvailable(Exception):
    """The level exists but cannot be created yet."""


class LocationNotFound(Exception):
    """The location does not belong to the game."""


def random_seed() -> int:
    """Non-negative 63-bit seed from the OS entropy source."""
    return secrets.randbits(SEED_BITS)


class GenerationGate:
    """Single generation at a time: a second holder is rejected, never queued."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()

    def locked(self) -> bool:
        return self._lock.locked()

    @asynccontextmanager
    async def hold(self) -> AsyncIterator[None]:
        if self._lock.locked():
            raise GenerationInProgress
        await self._lock.acquire()  # free lock: acquired without suspending
        try:
            yield
        finally:
            self._lock.release()


class _CountingWriter:
    """Counts the writer calls: the persisted `attempts` (AC-36)."""

    def __init__(self, inner: NarrativeWriter) -> None:
        self._inner = inner
        self.calls = 0

    async def narrate(
        self,
        case: CanonicalCase,
        *,
        narrative_seed: int,
        attempt: int,
        timeout_s: float,
        feedback: Sequence[str] = (),
    ) -> NarrativeDraft:
        self.calls += 1
        return await self._inner.narrate(
            case,
            narrative_seed=narrative_seed,
            attempt=attempt,
            timeout_s=timeout_s,
            feedback=feedback,
        )


class GameService:
    HARD_LIMIT_S = GenerationPolicy.DEADLINE_S - GenerationPolicy.QUIESCE_S

    def __init__(
        self,
        *,
        engine: FactsEngine,
        writer: NarrativeWriter,
        repository: CaseRepository,
        clock: Clock,
        fallback_enabled: bool = False,
        seed_source: Callable[[], int] = random_seed,
        narrative_origin: Literal["llm", "template"] = "llm",
        model_id: str | None = None,
        gate: GenerationGate | None = None,
        hard_limit_s: float = HARD_LIMIT_S,
    ) -> None:
        self._engine = engine
        self._writer = writer
        self._repository = repository
        self._clock = clock
        self._fallback_enabled = fallback_enabled
        self._seed_source = seed_source
        self._narrative_origin = narrative_origin
        self._model_id = model_id
        self._gate = gate or GenerationGate()
        self._hard_limit_s = hard_limit_s

    # ------------------------------------------------------------------ create
    async def create_game(self, level: Level) -> str:
        if level not in IMPLEMENTED_LEVELS:  # defense in depth, before taking the gate
            raise LevelNotAvailable
        async with self._gate.hold():
            started = time.perf_counter()
            engine_seed = self._seed_source()
            narrative_seed = self._seed_source()
            writer = _CountingWriter(self._writer)
            limit = asyncio.timeout(self._hard_limit_s)
            try:
                async with limit:
                    approved = await self._approve(level, engine_seed, narrative_seed, writer)
            except TimeoutError:
                if not limit.expired():
                    raise
                logger.warning(
                    "generation hit the hard limit: attempts=%d duration=%.1fs",
                    writer.calls,
                    time.perf_counter() - started,
                )
                raise GenerationTimeout from None
            # Saved outside the hard limit: an approved case is never discarded (RESERVE_S).
            game_id = await self._save(approved, engine_seed, writer.calls)
            logger.info(
                "game created: game_id=%s origin=%s attempts=%d duration=%.2fs",
                game_id,
                approved.origin,
                writer.calls,
                time.perf_counter() - started,
            )
            return game_id

    async def _approve(
        self, level: Level, engine_seed: int, narrative_seed: int, writer: _CountingWriter
    ) -> ApprovedCase:
        case = self._engine.generate(level=level, seed=engine_seed)
        policy = GenerationPolicy(
            writer=writer, clock=self._clock, fallback_enabled=self._fallback_enabled
        )
        approved = await policy.generate(case, narrative_seed=narrative_seed)
        if self._narrative_origin == "template" and approved.origin != "template":
            # Same `facts` object is kept (AC-3); only the origin label changes.
            approved = approved.model_copy(update={"origin": self._narrative_origin})
        return approved

    async def _save(self, approved: ApprovedCase, engine_seed: int, attempts: int) -> str:
        return await anyio.to_thread.run_sync(
            partial(
                self._repository.save_new_case,
                approved,
                seed=engine_seed,
                model_id=self._model_id,
                attempts=attempts,
            )
        )

    # ------------------------------------------------------------------- reads
    async def get_case(self, game_id: str) -> dict[str, Any]:
        public = await anyio.to_thread.run_sync(self._repository.get_public_case, game_id)
        if public is None:
            raise GameNotFound
        return public

    async def list_games(self) -> list[dict[str, Any]]:
        """Summaries of the saved games, newest first. No gate and no AI (S4-R-11)."""
        return await anyio.to_thread.run_sync(self._repository.list_games)

    async def inspect_location(self, game_id: str, location_id: str) -> list[dict[str, Any]]:
        public = await self.get_case(game_id)
        if location_id not in {location["id"] for location in public["locations"]}:
            raise LocationNotFound
        if public["closed"]:
            raise GameClosed
        return await anyio.to_thread.run_sync(
            self._repository.inspect_location, game_id, location_id
        )

    async def list_evidence(self, game_id: str) -> list[dict[str, Any]]:
        await self.get_case(game_id)
        return await anyio.to_thread.run_sync(
            self._repository.list_discovered_evidence, game_id
        )
