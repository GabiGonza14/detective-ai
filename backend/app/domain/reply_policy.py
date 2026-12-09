"""Reply policy: plan section 4 of slice 2 (shared budget, attempts, feedback).

Spec refs: S2-AC-9, 10, 14, 17..20, 32, 33, 35; plan sections 2.4, 3 and 4.

The policy depends only on ports and on the validator: the responder is any
`SuspectResponder` and the time comes from the injected `Clock`. The 60 s of the turn are
ONE budget shared by the attempts: a retry never restarts the clock. The seed of attempt
`n` is `turn_seed + n`; the player message is the same in every attempt.

The retry loop lives in the generic `RetryCore` (S3-D-5): `ReplyPolicy` raises when the
attempts run out; a later `FeedbackPolicy` will return a fallback instead.

Logs (S2-R-28) carry only the attempt number, the S-n codes, the reason and the duration:
never texts, context, suspect id, seeds or the text of an exception.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from enum import StrEnum

from pydantic import ValidationError

from app.domain.interrogation import InterrogationDossier, SuspectContext, Turn
from app.domain.ports import AiProviderError, AiTimeout, Clock, SuspectResponder
from app.domain.reply_validator import SuspectReplyValidator, feedback_for

logger = logging.getLogger(__name__)

SCHEMA_CODE = "S-0"
# Schema failure of the draft: fixed sentence, no output of the model is echoed.
SCHEMA_FEEDBACK = (
    "La respuesta no tuvo el formato esperado. Devuelve únicamente el objeto JSON "
    "con el campo reply y el texto de tu respuesta.",
)


class FailureReason(StrEnum):
    """Why one attempt failed."""

    INVALID = "invalid"
    TIMEOUT = "timeout"
    PROVIDER = "provider"


class ReplyFailed(Exception):
    """The last attempt was an invalid reply or a provider error."""


class ReplyTimeout(Exception):
    """The last failure was a timeout or the hard limit of the turn was passed."""


@dataclass(frozen=True)
class ApprovedReply:
    """A validated reply and the number of attempts used (1-based)."""

    text: str
    attempts: int


@dataclass(frozen=True)
class Failure:
    """One failed attempt: the reason, the feedback for the next one and the S-n codes."""

    reason: FailureReason
    feedback: tuple[str, ...] = ()
    codes: tuple[str, ...] = ()


@dataclass(frozen=True)
class AttemptCall:
    """What one attempt receives: its number (0-based), time budget, seed and feedback."""

    attempt: int
    timeout_s: float
    seed: int
    feedback: tuple[str, ...]


@dataclass(frozen=True)
class RetryResult[R]:
    """Value of the run (approved, or whatever `on_exhausted` returned) and attempts made."""

    value: R
    attempts: int


class _HardLimitPassed(Exception):
    """Internal: a result arrived after the hard limit of the turn."""


class RetryCore:
    """Generic retry loop over ONE shared time budget (reused by reply and feedback policies).

    `AiUnavailable` is not caught: it propagates with no retry. `AiTimeout`, a schema
    `ValidationError` and `AiProviderError` are classified as a `Failure` and retried while
    the budget allows. When the attempts or the budget run out (or the hard limit is passed),
    `on_exhausted(last_failure)` decides: raise (reply) or return a fallback.
    """

    def __init__(
        self,
        *,
        clock: Clock,
        deadline_s: float,
        max_attempts: int,
        quiesce_s: float,
        reserve_s: float,
        min_attempt_s: float,
        label: str = "reply",
        schema_feedback: tuple[str, ...] = SCHEMA_FEEDBACK,
    ) -> None:
        self._schema_feedback = schema_feedback
        self._clock = clock
        self._deadline_s = deadline_s
        self._max_attempts = max_attempts
        self._quiesce_s = quiesce_s
        self._reserve_s = reserve_s
        self._min_attempt_s = min_attempt_s
        self._label = label

    async def run[D, R](
        self,
        produce: Callable[[AttemptCall], Awaitable[D]],
        check: Callable[[D], R | Failure],
        *,
        seed: int,
        on_exhausted: Callable[[Failure], R],
    ) -> RetryResult[R]:
        """Attempt `n` uses seed `seed + n`; a retry never restarts the clock."""
        started = self._clock.monotonic()
        failure = Failure(FailureReason.INVALID)
        attempts = 0
        try:
            for attempt in range(self._max_attempts):
                timeout_s = self._attempt_timeout(started)
                if attempt > 0 and timeout_s < self._min_attempt_s:
                    break
                attempts = attempt + 1
                call = AttemptCall(attempt, timeout_s, seed + attempt, failure.feedback)
                outcome = await self._attempt(produce, check, started, call)
                if not isinstance(outcome, Failure):
                    return RetryResult(outcome, attempts)
                failure = outcome
                self._log_failure(started, attempt, failure)
        except _HardLimitPassed:
            failure = Failure(FailureReason.TIMEOUT)
        return RetryResult(on_exhausted(failure), attempts)

    def _elapsed(self, started: float) -> float:
        return self._clock.monotonic() - started

    def _attempt_timeout(self, started: float) -> float:
        remaining = self._deadline_s - self._elapsed(started)
        return remaining - self._reserve_s - self._quiesce_s

    async def _attempt[D, R](
        self,
        produce: Callable[[AttemptCall], Awaitable[D]],
        check: Callable[[D], R | Failure],
        started: float,
        call: AttemptCall,
    ) -> R | Failure:
        """One call; a result after the hard limit is discarded."""
        try:
            draft = await produce(call)
        except AiTimeout:
            return self._failed(started, Failure(FailureReason.TIMEOUT, call.feedback))
        except ValidationError:
            schema = Failure(FailureReason.INVALID, self._schema_feedback, (SCHEMA_CODE,))
            return self._failed(started, schema)
        except AiProviderError:
            return self._failed(started, Failure(FailureReason.PROVIDER, call.feedback))
        self._enforce_hard_limit(started)
        return check(draft)

    def _failed(self, started: float, failure: Failure) -> Failure:
        self._enforce_hard_limit(started)
        return failure

    def _enforce_hard_limit(self, started: float) -> None:
        elapsed = self._elapsed(started)
        if elapsed > self._deadline_s - self._quiesce_s:
            logger.warning("%s passed the hard limit: elapsed=%.1fs", self._label, elapsed)
            raise _HardLimitPassed

    def _log_failure(self, started: float, attempt: int, failure: Failure) -> None:
        logger.info(
            "%s attempt %d failed: reason=%s codes=%s elapsed=%.1fs",
            self._label,
            attempt + 1,
            failure.reason,
            list(failure.codes),
            self._elapsed(started),
        )


class ReplyPolicy:
    """Asks the suspect for a reply and retries within the shared turn budget."""

    TURN_DEADLINE_S = 60
    MAX_ATTEMPTS = 3
    QUIESCE_S = 5
    RESERVE_S = 2
    MIN_ATTEMPT_S = 10

    def __init__(
        self,
        *,
        responder: SuspectResponder,
        clock: Clock,
        validator: SuspectReplyValidator | None = None,
    ) -> None:
        self._responder = responder
        self._clock = clock
        self._validator = validator or SuspectReplyValidator()

    async def run(
        self,
        dossier: InterrogationDossier,
        suspect_id: str,
        context: SuspectContext,
        history: Sequence[Turn],
        message: str,
        *,
        turn_seed: int,
    ) -> ApprovedReply:
        core = RetryCore(
            clock=self._clock,
            deadline_s=self.TURN_DEADLINE_S,
            max_attempts=self.MAX_ATTEMPTS,
            quiesce_s=self.QUIESCE_S,
            reserve_s=self.RESERVE_S,
            min_attempt_s=self.MIN_ATTEMPT_S,
        )

        async def produce(call: AttemptCall) -> str:
            draft = await self._responder.reply(
                context,
                history,
                message,
                attempt=call.attempt,
                timeout_s=call.timeout_s,
                seed=call.seed,
                feedback=call.feedback,
            )
            return draft.reply.strip()

        def check(text: str) -> str | Failure:
            codes = self._validator.validate(
                dossier, suspect_id, text, history=history, question=message
            )
            if codes:
                return Failure(FailureReason.INVALID, feedback_for(codes, length=len(text)), codes)
            return text

        def on_exhausted(failure: Failure) -> str:
            if failure.reason == FailureReason.TIMEOUT:
                raise ReplyTimeout
            raise ReplyFailed

        result = await core.run(produce, check, seed=turn_seed, on_exhausted=on_exhausted)
        return ApprovedReply(result.value, result.attempts)
