"""Hint service: list and request the hints of a game (slice 4, plan section 4.3).

Spec refs: S4-R-21..R-29, R-30; S4-BR-4, BR-5, BR-11; S4-NFR-1, NFR-4, NFR-7; S4-AC-23..30, 32.

No AI, no generation lock and no private read: the hint is chosen from the public progress only.
Order of the checks (the first failing one wins and nothing is written): game, closed, limit of the
level, `select_hint`, then one write. An own lock serializes the requests of this process and the
database (primary key of the index, closing trigger) is the second barrier. Logs carry the game id
and the operation, never the text of a hint.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, Protocol

import anyio.to_thread

from app.domain.accusation import GameClosed
from app.domain.game_service import GameNotFound
from app.domain.hints import (
    HintProgress,
    LocationProgress,
    SuspectProgress,
    select_hint,
)
from app.domain.levels import LEVEL_RULES
from app.domain.models import Level
from app.domain.ports import HintRepository, HintSlotTaken

__all__ = [
    "GameClosed",
    "GameNotFound",
    "HintLimitReached",
    "HintService",
    "NoUsefulHint",
]

logger = logging.getLogger(__name__)


class HintLimitReached(Exception):
    """The game has used every hint its level allows."""


class NoUsefulHint(Exception):
    """There is nothing new to say right now."""


class _Repository(HintRepository, Protocol):
    """What the service needs: the hints, the public case and the turns per suspect."""

    def get_public_case(self, game_id: str) -> dict[str, Any] | None: ...

    def list_turns(self, game_id: str, suspect_id: str) -> tuple[Any, ...]: ...


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()


class HintService:
    def __init__(
        self, *, repository: _Repository, now: Callable[[], str] | None = None
    ) -> None:
        self._repository = repository
        self._now = now or _utc_now
        self._lock = asyncio.Lock()

    async def list_hints(self, game_id: str) -> dict[str, Any]:
        public = await self._require_game(game_id)
        used = await anyio.to_thread.run_sync(self._repository.list_hints, game_id)
        limit = _limit(public)
        return {
            "hints": [{"index": row["index"], "text": row["text"]} for row in used],
            "limit": limit,
            "remaining": max(limit - len(used), 0),
        }

    async def request(self, game_id: str) -> dict[str, Any]:
        async with self._lock:
            public = await self._require_game(game_id)
            if public["closed"]:
                raise GameClosed
            used = await anyio.to_thread.run_sync(self._repository.list_hints, game_id)
            limit = _limit(public)
            if len(used) >= limit:
                raise HintLimitReached
            progress = await self._progress(game_id, public)
            hint = select_hint(progress, {row["key"] for row in used})
            if hint is None:
                raise NoUsefulHint
            index = len(used)
            try:
                await anyio.to_thread.run_sync(
                    self._repository.append_hint, game_id, index, hint.key, hint.text, self._now()
                )
            except HintSlotTaken:
                raise HintLimitReached from None
            logger.info("hint given: game_id=%s", game_id)
            return {"index": index, "text": hint.text, "remaining": limit - index - 1}

    async def _require_game(self, game_id: str) -> dict[str, Any]:
        public = await anyio.to_thread.run_sync(self._repository.get_public_case, game_id)
        if public is None:
            raise GameNotFound
        return public

    async def _progress(self, game_id: str, public: dict[str, Any]) -> HintProgress:
        suspects = []
        for suspect in public["suspects"]:
            turns = await anyio.to_thread.run_sync(
                self._repository.list_turns, game_id, suspect["id"]
            )
            suspects.append(
                SuspectProgress(id=suspect["id"], name=suspect["name"], turns=len(turns))
            )
        locations = tuple(
            LocationProgress(id=loc["id"], name=loc["name"], inspected=bool(loc["inspected"]))
            for loc in public["locations"]
        )
        return HintProgress(locations=locations, suspects=tuple(suspects))


def _limit(public: dict[str, Any]) -> int:
    return LEVEL_RULES[Level(public["level"])].hint_limit
