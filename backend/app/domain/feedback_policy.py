"""Feedback policy: plan section 4 of slice 3 (shared budget, attempts, fallback).

Spec refs: S3-R-13..15, 27; S3-AC-9..12, 16, 27; decisions P-1, P-4, S3-D-5.

It reuses the generic `RetryCore` of the suspect policy with the same constants. The 60 s are ONE
budget shared by the attempts; the seed of attempt `n` is `seed + n`; the input is the same in
every attempt. Unlike `ReplyPolicy`, exhaustion is not an error: the outcome has `text=None` and
the caller shows the minimal feedback. `AiUnavailable` and `InvalidFeedbackRequestError`
propagate untouched (no retry can fix them).

Logs (S3-R-27) carry only the attempt number, the F-n codes, the reason and the duration.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from app.domain.evaluator_input import EvaluatorInput
from app.domain.feedback_validator import FeedbackValidator, feedback_for
from app.domain.ports import Clock
from app.domain.reply_policy import AttemptCall, Failure, FailureReason, RetryCore
from contracts.accusation import AccusationFeedbackDraft


class _Attempt(Protocol):
    """What the policy needs of the evaluator: one attempt (the writer port, structurally).

    Only the closing service of the accusation names the writer port (P-5): the policy sees it
    through this structural type.
    """

    async def write(
        self,
        evaluator_input: EvaluatorInput,
        *,
        attempt: int,
        timeout_s: float,
        seed: int,
        feedback: Sequence[str] = (),
    ) -> AccusationFeedbackDraft: ...


# Schema failure of the draft: fixed sentence, no output of the model is echoed.
SCHEMA_FEEDBACK = (
    "La respuesta no tuvo el formato esperado. Devuelve únicamente el objeto JSON "
    "con el campo feedback y el texto de la retroalimentación.",
)


@dataclass(frozen=True)
class FeedbackOutcome:
    """The approved text (trimmed) or `None` when the attempts or the budget ran out."""

    text: str | None
    attempts: int


class FeedbackPolicy:
    """Asks the evaluator for the feedback and retries within the shared budget."""

    DEADLINE_S = 60
    MAX_ATTEMPTS = 3
    QUIESCE_S = 5
    RESERVE_S = 2
    MIN_ATTEMPT_S = 10

    def __init__(
        self,
        *,
        writer: _Attempt,
        clock: Clock,
        validator: FeedbackValidator | None = None,
    ) -> None:
        self._writer = writer
        self._clock = clock
        self._validator = validator or FeedbackValidator()

    async def run(self, evaluator_input: EvaluatorInput, *, seed: int) -> FeedbackOutcome:
        core = RetryCore(
            clock=self._clock,
            deadline_s=self.DEADLINE_S,
            max_attempts=self.MAX_ATTEMPTS,
            quiesce_s=self.QUIESCE_S,
            reserve_s=self.RESERVE_S,
            min_attempt_s=self.MIN_ATTEMPT_S,
            label="feedback",
            schema_feedback=SCHEMA_FEEDBACK,
        )

        async def produce(call: AttemptCall) -> AccusationFeedbackDraft:
            return await self._writer.write(
                evaluator_input,
                attempt=call.attempt,
                timeout_s=call.timeout_s,
                seed=call.seed,
                feedback=call.feedback,
            )

        def check(draft: AccusationFeedbackDraft) -> str | Failure:
            text = draft.feedback.strip()
            codes = self._validator.validate(evaluator_input, text)
            if codes:
                return Failure(FailureReason.INVALID, feedback_for(codes, length=len(text)), codes)
            return text

        def on_exhausted(_failure: Failure) -> str | None:
            return None

        result = await core.run(produce, check, seed=seed, on_exhausted=on_exhausted)
        return FeedbackOutcome(result.value, result.attempts)
