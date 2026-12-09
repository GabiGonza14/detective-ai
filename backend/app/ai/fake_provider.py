"""Scripted `AiProvider` for unit tests, the API tests and `AI_PROVIDER=fake` (plan section 10).

Results are consumed in FIFO order. A delay only advances the injected clock: nothing
waits for real. No network, no model.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Literal

from app.domain.ports import AiProviderError, AiTimeout, AiUnavailable, Clock, NarrativeResult
from contracts.accusation import AccusationFeedbackDraft, AccusationFeedbackRequest
from contracts.narrative import NarrativeDraft, NarrativeRequest, SlotText
from contracts.suspect import SuspectReplyDraft, SuspectReplyRequest

BROKEN_JSON = '{"victim": "texto cortado", '
FAKE_FOLLOW_UP_REPLY = "Ya le conté todo lo que sé."


@dataclass(frozen=True)
class FakeCall:
    """One recorded call to `narrate_case`."""

    request: NarrativeRequest
    timeout_s: float
    attempt: int
    seed: int


@dataclass(frozen=True)
class FakeReplyCall:
    """One recorded call to `suspect_reply`."""

    request: SuspectReplyRequest
    timeout_s: float
    attempt: int
    seed: int


@dataclass(frozen=True)
class FakeFeedbackCall:
    """One recorded call to `accusation_feedback`."""

    request: AccusationFeedbackRequest
    timeout_s: float
    attempt: int
    seed: int


@dataclass(frozen=True)
class _Scripted:
    content: str | None  # None: the base texts of the request, as the template renderer does
    error: Exception | None
    delay_s: float


class _VirtualClock:
    """Default clock: time only moves when `sleep` is called, without waiting."""

    def __init__(self) -> None:
        self._now = 0.0

    def monotonic(self) -> float:
        return self._now

    async def sleep(self, seconds: float) -> None:
        # `async` is required by the `Clock` port (awaited by GenerationPolicy);
        # the virtual clock advances instantly, so there is nothing to await.
        self._now += seconds


def _base_draft_json(request: NarrativeRequest) -> str:
    """JSON of the draft that only repeats the base texts of `request`."""
    draft = NarrativeDraft(
        victim=request.victim.base,
        item=request.item.base,
        locations=[SlotText(slot=e.slot, text=e.base) for e in request.locations],
        suspects=[SlotText(slot=e.slot, text=e.base) for e in request.suspects],
    )
    return draft.model_dump_json()


def _alibi_reply_json(request: SuspectReplyRequest) -> str:
    """JSON of the default reply: the declared alibi statement on the first turn, then a short
    fixed phrase (fewer than 8 words, so rule S-10 never judges it as a repetition)."""
    text = FAKE_FOLLOW_UP_REPLY if request.history else request.me.declared_alibi.statement
    return SuspectReplyDraft(reply=text).model_dump_json()


def _feedback_json(request: AccusationFeedbackRequest) -> str:
    """JSON of the default feedback: plain Spanish built only from fields of the request.

    It states the verdict, the culprit, the motive and the score exactly as the result block
    says, and mentions only the victim, the culprit and the discovery hour of the case.
    """
    result = request.result
    culprit = request.solution.culprit_name
    sentences = [
        f"{result.verdict}.",
        (
            f"Acertaste el culpable: {culprit}."
            if result.culprit_correct
            else f"No acertaste el culpable: era {culprit}."
        ),
        "Acertaste el motivo." if result.motive_correct else "No acertaste el motivo.",
        f"El robo a {request.case.victim_name} se descubrió a las {request.case.discovery_time}.",
        f"Tu puntuación total es {result.score}/100.",
        "Compara tus evidencias y tu razonamiento con la solución.",
    ]
    return AccusationFeedbackDraft(feedback=" ".join(sentences)).model_dump_json()


class FakeAiProvider:
    """Implements `AiProvider` with a queue of scripted results."""

    def __init__(
        self,
        clock: Clock | None = None,
        *,
        when_empty: Literal["error", "valid", "unavailable"] = "error",
    ) -> None:
        self._clock: Clock = clock if clock is not None else _VirtualClock()
        self._when_empty = when_empty
        self._queue: deque[_Scripted] = deque()
        self.calls: list[FakeCall] = []
        self._replies: deque[_Scripted] = deque()
        self.reply_calls: list[FakeReplyCall] = []
        self._feedbacks: deque[_Scripted] = deque()
        self.feedback_calls: list[FakeFeedbackCall] = []

    def push_valid(self, *, delay_s: float = 0.0) -> None:
        """Queue a valid draft made of the base texts of the request."""
        self._queue.append(_Scripted(None, None, delay_s))

    def push_content(self, content: str, *, delay_s: float = 0.0) -> None:
        """Queue an arbitrary raw content."""
        self._queue.append(_Scripted(content, None, delay_s))

    def push_broken_json(self, *, delay_s: float = 0.0) -> None:
        """Queue a content that is not valid JSON."""
        self._queue.append(_Scripted(BROKEN_JSON, None, delay_s))

    def push_error(self, exc: Exception, *, delay_s: float = 0.0) -> None:
        """Queue an exception to raise (for example `AiUnavailable()`)."""
        self._queue.append(_Scripted(None, exc, delay_s))

    async def narrate_case(
        self, request: NarrativeRequest, *, timeout_s: float, attempt: int, seed: int
    ) -> NarrativeResult:
        self.calls.append(FakeCall(request, timeout_s, attempt, seed))
        if not self._queue:
            if self._when_empty == "unavailable":
                raise AiUnavailable
            if self._when_empty == "error":
                raise AiProviderError("fake provider has no scripted result")
            return NarrativeResult(content=_base_draft_json(request), meta={})
        scripted = self._queue.popleft()
        if scripted.delay_s > timeout_s:
            await self._clock.sleep(timeout_s)
            raise AiTimeout
        await self._clock.sleep(scripted.delay_s)
        if scripted.error is not None:
            raise scripted.error
        content = scripted.content if scripted.content is not None else _base_draft_json(request)
        return NarrativeResult(content=content, meta={})

    def push_reply(self, content_or_error: str | Exception, *, delay_s: float = 0.0) -> None:
        """Queue a raw `suspect_reply` content, or an exception to raise."""
        if isinstance(content_or_error, Exception):
            self._replies.append(_Scripted(None, content_or_error, delay_s))
        else:
            self._replies.append(_Scripted(content_or_error, None, delay_s))

    async def suspect_reply(
        self, request: SuspectReplyRequest, *, timeout_s: float, attempt: int, seed: int
    ) -> NarrativeResult:
        self.reply_calls.append(FakeReplyCall(request, timeout_s, attempt, seed))
        if not self._replies:
            if self._when_empty == "unavailable":
                raise AiUnavailable
            if self._when_empty == "error":
                raise AiProviderError("fake provider has no scripted reply")
            return NarrativeResult(content=_alibi_reply_json(request), meta={})
        scripted = self._replies.popleft()
        if scripted.delay_s > timeout_s:
            await self._clock.sleep(timeout_s)
            raise AiTimeout
        await self._clock.sleep(scripted.delay_s)
        if scripted.error is not None:
            raise scripted.error
        content = scripted.content if scripted.content is not None else ""
        return NarrativeResult(content=content, meta={})

    def push_feedback(self, content_or_error: str | Exception, *, delay_s: float = 0.0) -> None:
        """Queue a raw `accusation_feedback` content, or an exception to raise."""
        if isinstance(content_or_error, Exception):
            self._feedbacks.append(_Scripted(None, content_or_error, delay_s))
        else:
            self._feedbacks.append(_Scripted(content_or_error, None, delay_s))

    async def accusation_feedback(
        self, request: AccusationFeedbackRequest, *, timeout_s: float, attempt: int, seed: int
    ) -> NarrativeResult:
        self.feedback_calls.append(FakeFeedbackCall(request, timeout_s, attempt, seed))
        if not self._feedbacks:
            if self._when_empty == "unavailable":
                raise AiUnavailable
            if self._when_empty == "error":
                raise AiProviderError("fake provider has no scripted feedback")
            return NarrativeResult(content=_feedback_json(request), meta={})
        scripted = self._feedbacks.popleft()
        if scripted.delay_s > timeout_s:
            await self._clock.sleep(timeout_s)
            raise AiTimeout
        await self._clock.sleep(scripted.delay_s)
        if scripted.error is not None:
            raise scripted.error
        content = scripted.content if scripted.content is not None else ""
        return NarrativeResult(content=content, meta={})
