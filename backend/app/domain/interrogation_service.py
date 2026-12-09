"""Interrogation service (slice 2): one suspect turn at a time, one atomic row per turn.

Spec refs: S2-AC-2, 5, 16, 19..25, 29, 31, 33..35; plan sections 4 and 5.

`send_message` follows plan section 4: validate, load the dossier, take the shared inference
gate (no queue), check the 20 turn limit, run the `ReplyPolicy` under the hard limit and save
the turn (inside the gate, outside the limit). Every failure leaves 0 new rows.

Logs carry only the game id, counters and durations: never texts, context, suspect id, seeds
or the text of an exception (S2-R-28).
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime
from functools import partial
from typing import Any, Protocol

import anyio.to_thread

from app.domain.accusation import GameClosed
from app.domain.game_service import GenerationGate, GenerationInProgress, random_seed
from app.domain.interrogation import (
    InterrogationDossier,
    Turn,
    build_suspect_context,
    history_window,
    validate_player_message,
)
from app.domain.models import Frozen
from app.domain.ports import (
    AiUnavailable,
    Clock,
    InterrogationRepository,
    SuspectResponder,
    TurnConflict,
)
from app.domain.reply_policy import ApprovedReply, ReplyFailed, ReplyPolicy, ReplyTimeout
from app.domain.reply_validator import SuspectReplyValidator
from app.domain.scoring import SavedAccusation

__all__ = [
    "TURN_LIMIT",
    "Conversation",
    "InferenceInProgress",
    "InterrogationService",
    "ReplyFailed",
    "ReplyTimeout",
    "SuspectNotFound",
    "SuspectUnavailable",
    "TurnConflict",
    "TurnLimitReached",
]

logger = logging.getLogger(__name__)

TURN_LIMIT = 20


class SuspectNotFound(Exception):
    """The game does not exist or the suspect does not belong to it."""


class TurnLimitReached(Exception):
    """The conversation with this suspect already has `TURN_LIMIT` turns."""


class InferenceInProgress(Exception):
    """Another inference (a turn or a generation) holds the shared gate."""


class SuspectUnavailable(Exception):
    """The AI provider cannot be reached (translation of `AiUnavailable`)."""


class _TurnRepository(InterrogationRepository, Protocol):
    """The interrogation port plus the one read that tells whether the game is closed."""

    def get_accusation(self, game_id: str) -> SavedAccusation | None: ...


class Conversation(Frozen):
    """The turns of one suspect in one game, in order."""

    turns: tuple[Turn, ...]
    turn_limit: int = TURN_LIMIT

    @property
    def turns_remaining(self) -> int:
        return self.turn_limit - len(self.turns)


class InterrogationService:
    HARD_LIMIT_S = ReplyPolicy.TURN_DEADLINE_S - ReplyPolicy.QUIESCE_S

    def __init__(
        self,
        *,
        repository: _TurnRepository,
        responder: SuspectResponder,
        gate: GenerationGate,
        clock: Clock,
        validator: SuspectReplyValidator | None = None,
        seed_source: Callable[[], int] = random_seed,
        hard_limit_s: float = HARD_LIMIT_S,
    ) -> None:
        self._repository = repository
        self._gate = gate
        self._policy = ReplyPolicy(responder=responder, clock=clock, validator=validator)
        self._seed_source = seed_source
        self._hard_limit_s = hard_limit_s

    async def get_conversation(self, game_id: str, suspect_id: str) -> Conversation:
        await self._load_dossier(game_id, suspect_id)
        turns = await self._in_thread(self._repository.list_turns, game_id, suspect_id)
        return Conversation(turns=turns)

    async def send_message(
        self, game_id: str, suspect_id: str, raw_message: str
    ) -> tuple[Turn, int]:
        message = validate_player_message(raw_message)
        dossier = await self._load_dossier(game_id, suspect_id)
        try:
            async with self._gate.hold():
                return await self._take_turn(dossier, game_id, suspect_id, message)
        except GenerationInProgress:
            raise InferenceInProgress from None

    async def _take_turn(
        self, dossier: InterrogationDossier, game_id: str, suspect_id: str, message: str
    ) -> tuple[Turn, int]:
        started = time.perf_counter()
        # Inside the gate: an accusation holds it while it closes the game, so no turn slips in.
        if await self._in_thread(self._repository.get_accusation, game_id) is not None:
            raise GameClosed
        turns = await self._in_thread(self._repository.list_turns, game_id, suspect_id)
        if len(turns) >= TURN_LIMIT:
            raise TurnLimitReached
        reply = await self._approve(dossier, game_id, suspect_id, turns, message, started)
        turn = Turn(index=len(turns), player_message=message, suspect_reply=reply.text)
        # Saved outside the hard limit: an approved reply is never discarded.
        await self._in_thread(
            self._repository.append_turn,
            game_id,
            suspect_id,
            turn.index,
            message,
            reply.text,
            datetime.now(UTC).isoformat(),
        )
        logger.info(
            "turn completed: game_id=%s attempts=%d duration=%.2fs",
            game_id,
            reply.attempts,
            time.perf_counter() - started,
        )
        return turn, TURN_LIMIT - turn.index - 1

    async def _approve(
        self,
        dossier: InterrogationDossier,
        game_id: str,
        suspect_id: str,
        turns: tuple[Turn, ...],
        message: str,
        started: float,
    ) -> ApprovedReply:
        context = build_suspect_context(dossier, suspect_id)
        limit = asyncio.timeout(self._hard_limit_s)
        try:
            async with limit:
                return await self._policy.run(
                    dossier,
                    suspect_id,
                    context,
                    history_window(turns),
                    message,
                    turn_seed=self._seed_source(),
                )
        except TimeoutError:
            if not limit.expired():
                raise
            logger.warning(
                "turn hit the hard limit: game_id=%s duration=%.1fs",
                game_id,
                time.perf_counter() - started,
            )
            raise ReplyTimeout from None
        except AiUnavailable:
            logger.warning("suspect unavailable: game_id=%s", game_id)
            raise SuspectUnavailable from None

    async def _load_dossier(self, game_id: str, suspect_id: str) -> InterrogationDossier:
        dossier = await self._in_thread(self._repository.load_interrogation_dossier, game_id)
        if dossier is None or all(s.id != suspect_id for s in dossier.suspects):
            raise SuspectNotFound
        return dossier

    @staticmethod
    async def _in_thread(function: Callable[..., Any], *args: Any) -> Any:
        return await anyio.to_thread.run_sync(partial(function, *args))
