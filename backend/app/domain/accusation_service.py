"""Accusation service (slice 3): close the game once and read its result.

Spec refs: S3-R-5..7, 9, 10, 13..27; S3-BR-1, 10; plan sections 4 and 5.

`submit` follows plan section 4: validate (step 1), take the shared inference gate (no queue),
check that the game is still open, read the private basis, validate against the game (step 2),
evaluate and save atomically (step 5). Only then, still holding the gate, the optional feedback
writer is asked for the feedback (step 6, P-5) under a hard limit; an approved text is saved,
and ANY failure leaves the accusation untouched and shows the deterministic minimal text, which
is calculated on every read and never stored (S3-D-8, P-4).

`get_result` checks the closing BEFORE it reads the solution and never calls an AI.

Logs carry only the game id and durations: never the reasoning, the solution, the feedback or
the text of an exception (S3-R-27).
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime
from functools import partial
from typing import Any, Literal, Protocol

import anyio.to_thread

from app.domain.accusation import (
    MINIMAL_FEEDBACK_NOTICE,
    AccusationInput,
    BasisEvidence,
    EvaluationBasis,
    GameClosed,
    GameNotClosed,
    InvalidAccusation,
    validate_accusation,
)
from app.domain.catalogs import easy_v1
from app.domain.evaluator_input import build_evaluator_input
from app.domain.feedback_policy import FeedbackPolicy
from app.domain.feedback_validator import FeedbackValidator
from app.domain.game_service import (
    GameNotFound,
    GenerationGate,
    GenerationInProgress,
    random_seed,
)
from app.domain.interrogation_service import InferenceInProgress
from app.domain.models import Frozen
from app.domain.ports import AccusationConflict, AccusationRepository, Clock, FeedbackWriter
from app.domain.revelation import Revelation, minimal_feedback, reveal
from app.domain.scoring import Evaluation, evaluate
from contracts.accusation import FEEDBACK_PROMPT_VERSION

__all__ = [
    "AccusationResult",
    "AccusationService",
    "GameClosed",
    "GameNotClosed",
    "GameNotFound",
    "InferenceInProgress",
    "InvalidAccusation",
]

logger = logging.getLogger(__name__)

_MOTIVE_LABELS = {motive.id: motive.text for motive in easy_v1.MOTIVES}


class _Repository(AccusationRepository, Protocol):
    """The accusation port plus the public read that tells an unknown game from an open one."""

    def get_public_case(self, game_id: str) -> dict[str, Any] | None: ...


class AccusationResult(Frozen):
    """Everything the API needs to show the closed game (no clock, no random data)."""

    accusation: AccusationInput
    evaluation: Evaluation
    accused_name: str
    motive_label: str
    pertinent_evidence: tuple[BasisEvidence, ...]
    not_pertinent_evidence: tuple[BasisEvidence, ...]
    feedback_source: Literal["llm", "fallback"]
    feedback_text: str
    feedback_notice: str | None
    revelation: Revelation


class AccusationService:
    """Closes the game and, when a feedback writer is given, asks the AI for the feedback."""

    HARD_LIMIT_S = FeedbackPolicy.DEADLINE_S - FeedbackPolicy.QUIESCE_S

    def __init__(
        self,
        *,
        repository: _Repository,
        gate: GenerationGate,
        feedback_writer: FeedbackWriter | None = None,
        clock: Clock | None = None,
        validator: FeedbackValidator | None = None,
        seed_source: Callable[[], int] = random_seed,
        hard_limit_s: float = HARD_LIMIT_S,
    ) -> None:
        if feedback_writer is not None and clock is None:
            raise ValueError("a feedback writer needs a clock")
        self._repository = repository
        self._gate = gate
        self._policy = (
            None
            if feedback_writer is None or clock is None
            else FeedbackPolicy(writer=feedback_writer, clock=clock, validator=validator)
        )
        self._seed_source = seed_source
        self._hard_limit_s = hard_limit_s

    async def submit(self, game_id: str, raw: AccusationInput) -> AccusationResult:
        accusation = validate_accusation(raw)
        try:
            async with self._gate.hold():
                return await self._close(game_id, accusation)
        except GenerationInProgress:
            raise InferenceInProgress from None

    async def get_result(self, game_id: str) -> AccusationResult:
        saved = await self._in_thread(self._repository.get_accusation, game_id)
        if saved is None:
            public = await self._in_thread(self._repository.get_public_case, game_id)
            raise GameNotFound if public is None else GameNotClosed
        basis = await self._in_thread(self._repository.load_evaluation_basis, game_id)
        if basis is None:
            raise GameNotFound
        stored = await self._in_thread(self._repository.get_feedback, game_id)
        return self._compose(basis, saved.accusation, saved.evaluation, stored)

    async def _close(self, game_id: str, accusation: AccusationInput) -> AccusationResult:
        started = time.perf_counter()
        if await self._in_thread(self._repository.get_accusation, game_id) is not None:
            raise GameClosed
        basis = await self._in_thread(self._repository.load_evaluation_basis, game_id)
        if basis is None:
            raise GameNotFound
        accusation = validate_accusation(accusation, basis)
        evaluation = evaluate(basis, accusation)
        try:
            await self._in_thread(
                self._repository.save_accusation,
                game_id,
                accusation,
                evaluation,
                datetime.now(UTC).isoformat(),
            )
        except AccusationConflict:
            raise GameClosed from None
        logger.info(
            "game closed: game_id=%s duration=%.2fs", game_id, time.perf_counter() - started
        )
        feedback = await self._feedback(game_id, basis, accusation, evaluation)
        return self._compose(basis, accusation, evaluation, feedback)

    async def _feedback(
        self,
        game_id: str,
        basis: EvaluationBasis,
        accusation: AccusationInput,
        evaluation: Evaluation,
    ) -> str | None:
        """The approved and saved feedback, or None (the minimal one is used). Never raises.

        Called only after the accusation was committed (P-5) and while the gate is held. A
        failure never touches the accusation (P-4); logs carry the exception type only.
        """
        if self._policy is None:
            return None
        started = time.perf_counter()
        try:
            evaluator_input = build_evaluator_input(basis, accusation, evaluation)
            async with asyncio.timeout(self._hard_limit_s):
                outcome = await self._policy.run(evaluator_input, seed=self._seed_source())
            text = outcome.text
            if text is None:
                logger.warning(
                    "feedback exhausted: game_id=%s attempts=%d", game_id, outcome.attempts
                )
                return None
            await self._in_thread(
                self._repository.save_feedback,
                game_id,
                text,
                FEEDBACK_PROMPT_VERSION,
                datetime.now(UTC).isoformat(),
            )
        except Exception as exc:
            logger.warning(
                "feedback failed: game_id=%s type=%s duration=%.2fs",
                game_id,
                type(exc).__name__,
                time.perf_counter() - started,
            )
            return None
        logger.info(
            "feedback saved: game_id=%s attempts=%d duration=%.2fs",
            game_id,
            outcome.attempts,
            time.perf_counter() - started,
        )
        return text

    @staticmethod
    def _compose(
        basis: EvaluationBasis,
        accusation: AccusationInput,
        evaluation: Evaluation,
        stored_feedback: str | None,
    ) -> AccusationResult:
        by_id = {item.id: item for item in basis.evidence}
        accused = next(s.name for s in basis.suspects if s.id == accusation.suspect_id)
        if stored_feedback is None:
            source: Literal["llm", "fallback"] = "fallback"
            text = minimal_feedback(basis, accusation, evaluation)
            notice: str | None = MINIMAL_FEEDBACK_NOTICE
        else:
            source, text, notice = "llm", stored_feedback, None
        return AccusationResult(
            accusation=accusation,
            evaluation=evaluation,
            accused_name=accused,
            motive_label=_MOTIVE_LABELS[accusation.motive_id],
            pertinent_evidence=tuple(by_id[i] for i in evaluation.pertinent_ids),
            not_pertinent_evidence=tuple(by_id[i] for i in evaluation.not_pertinent_ids),
            feedback_source=source,
            feedback_text=text,
            feedback_notice=notice,
            revelation=reveal(basis),
        )

    @staticmethod
    async def _in_thread(function: Callable[..., Any], *args: Any) -> Any:
        return await anyio.to_thread.run_sync(partial(function, *args))
