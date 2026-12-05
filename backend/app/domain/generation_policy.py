"""Generation policy: plan section 11 (deadline, attempts, feedback and fallback).

Spec refs: R-5, R-10, R-15, R-17, R-21, R-22; BR-5, BR-10, BR-14; AC-4, AC-15, AC-20..AC-23,
AC-35, AC-36.

The policy depends only on ports and on injected collaborators: the case writer is any
`NarrativeWriter` and the time comes from the injected `Clock`. It does not own the
concurrency lock nor the real `asyncio.timeout` (those belong to `GameService`).

Logs (D10) carry only attempt numbers, rule codes, slot ids and durations: never facts,
solution, texts, seeds or the text of an exception.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

from pydantic import ValidationError

from app.domain.coherence import CoherenceValidator
from app.domain.merge import merge_narrative
from app.domain.models import ApprovedCase, CanonicalCase
from app.domain.narrative_validator import NarrativeValidator, NarrativeViolation
from app.domain.ports import AiProviderError, AiTimeout, AiUnavailable, Clock, NarrativeWriter
from app.domain.templates import TemplateRenderer
from contracts.narrative import NarrativeDraft

logger = logging.getLogger(__name__)


class FailureKind(StrEnum):
    """Why a generation failed for good (compares equal to its string value)."""

    FACTS = "facts"
    NARRATIVE = "narrative"


class _Reason(StrEnum):
    """Why one attempt failed."""

    INVALID = "invalid"
    TIMEOUT = "timeout"
    UNAVAILABLE = "unavailable"


_INVALID = _Reason.INVALID
_TIMEOUT = _Reason.TIMEOUT
_UNAVAILABLE = _Reason.UNAVAILABLE
_SCHEMA_FEEDBACK = ("output: N-1",)  # invalid JSON or schema: rule N-1 (R-5, a)
MAX_FEEDBACK_ENTRIES = 12


class GenerationFailed(Exception):
    """The case cannot be generated: `kind` is "facts" (R-21) or "narrative" (R-22)."""

    def __init__(self, kind: FailureKind) -> None:
        super().__init__(kind)
        self.kind = kind


class GenerationTimeout(Exception):
    """The total deadline (or the time of the last attempt) ran out (R-15)."""


@dataclass(frozen=True)
class _Run:
    case: CanonicalCase
    narrative_seed: int
    started: float


@dataclass(frozen=True)
class _Failure:
    reason: _Reason
    feedback: tuple[str, ...] = ()


def _feedback_of(violations: Iterable[NarrativeViolation]) -> tuple[str, ...]:
    """Entries "slot: code" (short, no private data) for the next attempt."""
    entries = dict.fromkeys(f"{v.slot}: {v.code}" if v.slot else v.code for v in violations)
    return tuple(entries)[:MAX_FEEDBACK_ENTRIES]


class GenerationPolicy:
    """Validates the facts, asks for a narrative and retries within the deadline."""

    DEADLINE_S = 300
    MAX_ATTEMPTS = 3
    RESERVE_S = 5
    QUIESCE_S = 5
    MIN_ATTEMPT_S = 60

    def __init__(
        self,
        *,
        writer: NarrativeWriter,
        clock: Clock,
        fallback_enabled: bool = False,
        narrative_validator: NarrativeValidator | None = None,
        coherence: CoherenceValidator | None = None,
        renderer: TemplateRenderer | None = None,
    ) -> None:
        self._writer = writer
        self._clock = clock
        self._fallback_enabled = fallback_enabled
        self._validator = narrative_validator or NarrativeValidator()
        self._coherence = coherence or CoherenceValidator()
        self._renderer = renderer or TemplateRenderer()

    async def generate(self, case: CanonicalCase, *, narrative_seed: int) -> ApprovedCase:
        run = _Run(case, narrative_seed, self._clock.monotonic())
        self._require_valid_facts(case)
        failure = _Failure(_INVALID)
        for attempt in range(self.MAX_ATTEMPTS):
            timeout_s = self._attempt_timeout(run)
            if attempt > 0 and timeout_s < self.MIN_ATTEMPT_S:
                break
            outcome = await self._attempt(run, attempt, timeout_s, failure.feedback)
            if isinstance(outcome, ApprovedCase):
                return outcome
            failure = outcome
            self._log_failure(run, attempt, failure)
            if failure.reason == _UNAVAILABLE:
                break
        return self._conclude(case, failure)

    # -- facts ---------------------------------------------------------------
    def _require_valid_facts(self, case: CanonicalCase) -> None:
        result = self._coherence.validate(case)
        if not result.ok:
            codes = sorted({v.code for v in result.violations})
            logger.error("canonical facts rejected: codes=%s", codes)
            raise GenerationFailed(FailureKind.FACTS)

    # -- one attempt -----------------------------------------------------------
    def _elapsed(self, run: _Run) -> float:
        return self._clock.monotonic() - run.started

    def _attempt_timeout(self, run: _Run) -> float:
        remaining = self.DEADLINE_S - self._elapsed(run)
        return remaining - self.RESERVE_S - self.QUIESCE_S

    async def _attempt(
        self, run: _Run, attempt: int, timeout_s: float, feedback: tuple[str, ...]
    ) -> ApprovedCase | _Failure:
        draft = await self._narrate(run, attempt, timeout_s, feedback)
        if isinstance(draft, _Failure):
            return draft
        result = self._validator.validate(run.case, draft)
        if result.ok:
            return merge_narrative(run.case, draft, origin="llm")
        return _Failure(_INVALID, _feedback_of(result.violations))

    async def _narrate(
        self, run: _Run, attempt: int, timeout_s: float, feedback: tuple[str, ...]
    ) -> NarrativeDraft | _Failure:
        """Call the writer; enforce the hard limit, discarding any late result."""
        try:
            result: NarrativeDraft | _Failure = await self._writer.narrate(
                run.case,
                narrative_seed=run.narrative_seed,
                attempt=attempt,
                timeout_s=timeout_s,
                feedback=feedback,
            )
        except AiUnavailable:
            result = _Failure(_UNAVAILABLE)
        except AiTimeout:
            result = _Failure(_TIMEOUT, feedback)
        except ValidationError:
            result = _Failure(_INVALID, _SCHEMA_FEEDBACK)
        except AiProviderError:
            result = _Failure(_INVALID, feedback)
        self._enforce_hard_limit(run)
        return result

    def _enforce_hard_limit(self, run: _Run) -> None:
        elapsed = self._elapsed(run)
        if elapsed > self.DEADLINE_S - self.QUIESCE_S:
            logger.warning("generation passed the hard limit: elapsed=%.1fs", elapsed)
            raise GenerationTimeout

    def _log_failure(self, run: _Run, attempt: int, failure: _Failure) -> None:
        logger.info(
            "narrative attempt %d failed: reason=%s feedback=%s elapsed=%.1fs",
            attempt,
            failure.reason,
            list(failure.feedback),
            self._elapsed(run),
        )

    # -- end of the attempts -----------------------------------------------------
    def _conclude(self, case: CanonicalCase, failure: _Failure) -> ApprovedCase:
        if failure.reason == _TIMEOUT:
            raise GenerationTimeout
        if self._fallback_enabled:
            return self._fallback(case)
        if failure.reason == _UNAVAILABLE:
            raise AiUnavailable
        raise GenerationFailed(FailureKind.NARRATIVE)

    def _fallback(self, case: CanonicalCase) -> ApprovedCase:
        """Template texts that pass through the same narrative validator (BR-10)."""
        draft = self._renderer.render(case)
        result = self._validator.validate(case, draft)
        if not result.ok:
            codes = sorted({v.code for v in result.violations})
            logger.error("template fallback rejected: codes=%s", codes)
            raise GenerationFailed(FailureKind.NARRATIVE)
        logger.info("narrative fallback: template texts approved")
        return merge_narrative(case, draft, origin="template")
