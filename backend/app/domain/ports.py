"""Domain ports: abstractions implemented by other layers (plan sections 1, 10 and 11).

The domain depends only on these protocols, never on a concrete AI provider.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from app.domain.models import CanonicalCase
from contracts.narrative import NarrativeDraft, NarrativeRequest


class AiError(Exception):
    """Base class of the AI infrastructure errors (messages never carry provider text)."""


class AiUnavailable(AiError):
    """The AI provider cannot be reached or its session cannot be recreated."""


class AiTimeout(AiError):
    """An attempt did not answer within its time budget."""


class AiProviderError(AiError):
    """The provider answered with an error."""


@dataclass(frozen=True)
class NarrativeResult:
    """Raw provider answer: the content is untrusted until parsed and validated."""

    content: str
    meta: Mapping[str, Any] = field(default_factory=dict)


class Clock(Protocol):
    """Injectable monotonic clock with a cooperative sleep."""

    def monotonic(self) -> float: ...

    async def sleep(self, seconds: float) -> None: ...


class AiProvider(Protocol):
    """Port to the AI layer. `seed` is the narrative seed (plan section 5.1)."""

    async def narrate_case(
        self, request: NarrativeRequest, *, timeout_s: float, attempt: int, seed: int
    ) -> NarrativeResult: ...


class NarrativeWriter(Protocol):
    """Port to the case writer agent: one attempt that returns a parsed draft."""

    async def narrate(
        self,
        case: CanonicalCase,
        *,
        narrative_seed: int,
        attempt: int,
        timeout_s: float,
        feedback: Sequence[str] = (),
    ) -> NarrativeDraft: ...
