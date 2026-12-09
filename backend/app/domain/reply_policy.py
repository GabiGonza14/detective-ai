"""Reply policy: plan section 4 of slice 2 (shared budget, attempts, feedback).

Spec refs: S2-AC-9, 10, 14, 17..20, 32, 33, 35; plan sections 2.4, 3 and 4.

The policy depends only on ports and on the validator: the responder is any
`SuspectResponder` and the time comes from the injected `Clock`. The 60 s of the turn are
ONE budget shared by the attempts: a retry never restarts the clock. The seed of attempt
`n` is `turn_seed + n`; the player message is the same in every attempt.

Logs (S2-R-28) carry only the attempt number, the S-n codes, the reason and the duration:
never texts, context, suspect id, seeds or the text of an exception.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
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


class _Reason(StrEnum):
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
class _Failure:
    reason: _Reason
    feedback: tuple[str, ...] = ()
    codes: tuple[str, ...] = ()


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
        started = self._clock.monotonic()
        failure = _Failure(_Reason.INVALID)
        for attempt in range(self.MAX_ATTEMPTS):
            timeout_s = self._attempt_timeout(started)
            if attempt > 0 and timeout_s < self.MIN_ATTEMPT_S:
                break
            outcome = await self._attempt(
                dossier,
                suspect_id,
                (context, history, message),
                started,
                (attempt, timeout_s, turn_seed + attempt),
                failure.feedback,
            )
            if isinstance(outcome, str):
                return ApprovedReply(outcome, attempt + 1)
            failure = outcome
            self._log_failure(started, attempt, failure)
        if failure.reason == _Reason.TIMEOUT:
            raise ReplyTimeout
        raise ReplyFailed

    def _elapsed(self, started: float) -> float:
        return self._clock.monotonic() - started

    def _attempt_timeout(self, started: float) -> float:
        remaining = self.TURN_DEADLINE_S - self._elapsed(started)
        return remaining - self.RESERVE_S - self.QUIESCE_S

    async def _attempt(
        self,
        dossier: InterrogationDossier,
        suspect_id: str,
        turn: tuple[SuspectContext, Sequence[Turn], str],
        started: float,
        call: tuple[int, float, int],
        feedback: tuple[str, ...],
    ) -> str | _Failure:
        """One responder call; a result after the hard limit is discarded."""
        context, history, message = turn
        attempt, timeout_s, seed = call
        failure: _Failure | None = None
        text = ""
        try:
            draft = await self._responder.reply(
                context,
                history,
                message,
                attempt=attempt,
                timeout_s=timeout_s,
                seed=seed,
                feedback=feedback,
            )
            text = draft.reply.strip()
        except AiTimeout:
            failure = _Failure(_Reason.TIMEOUT, feedback)
        except ValidationError:
            failure = _Failure(_Reason.INVALID, SCHEMA_FEEDBACK, (SCHEMA_CODE,))
        except AiProviderError:
            failure = _Failure(_Reason.PROVIDER, feedback)
        self._enforce_hard_limit(started)
        if failure is not None:
            return failure
        codes = self._validator.validate(
            dossier, suspect_id, text, history=history, question=message
        )
        if codes:
            return _Failure(_Reason.INVALID, feedback_for(codes, length=len(text)), codes)
        return text

    def _enforce_hard_limit(self, started: float) -> None:
        elapsed = self._elapsed(started)
        if elapsed > self.TURN_DEADLINE_S - self.QUIESCE_S:
            logger.warning("reply passed the hard limit: elapsed=%.1fs", elapsed)
            raise ReplyTimeout

    def _log_failure(self, started: float, attempt: int, failure: _Failure) -> None:
        logger.info(
            "reply attempt %d failed: reason=%s codes=%s elapsed=%.1fs",
            attempt + 1,
            failure.reason,
            list(failure.codes),
            self._elapsed(started),
        )
