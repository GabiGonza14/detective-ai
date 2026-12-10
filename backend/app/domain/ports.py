"""Domain ports: abstractions implemented by other layers (plan sections 1, 10 and 11).

The domain depends only on these protocols, never on a concrete AI provider.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from app.domain.accusation import AccusationInput, EvaluationBasis
from app.domain.evaluator_input import EvaluatorInput
from app.domain.interrogation import InterrogationDossier, SuspectContext, Turn
from app.domain.models import ApprovedCase, CanonicalCase, Level
from app.domain.scoring import Evaluation, SavedAccusation
from contracts.accusation import AccusationFeedbackDraft, AccusationFeedbackRequest
from contracts.narrative import NarrativeDraft, NarrativeRequest
from contracts.suspect import SuspectReplyDraft, SuspectReplyRequest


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

    async def suspect_reply(
        self, request: SuspectReplyRequest, *, timeout_s: float, attempt: int, seed: int
    ) -> NarrativeResult: ...

    async def accusation_feedback(
        self, request: AccusationFeedbackRequest, *, timeout_s: float, attempt: int, seed: int
    ) -> NarrativeResult: ...


class FactsEngine(Protocol):
    """Port to the deterministic facts engine (seed -> canonical case)."""

    def generate(self, *, level: Level, seed: int) -> CanonicalCase: ...


class CaseRepository(Protocol):
    """Synchronous persistence port; `GameService` calls it from a worker thread."""

    def save_new_case(
        self, approved: ApprovedCase, *, seed: int, model_id: str | None, attempts: int
    ) -> str: ...

    def get_public_case(self, game_id: str) -> dict[str, Any] | None: ...

    def inspect_location(self, game_id: str, location_id: str) -> list[dict[str, Any]]: ...

    def list_discovered_evidence(self, game_id: str) -> list[dict[str, Any]]: ...

    def list_games(self) -> list[dict[str, Any]]: ...


class NoteRepository(Protocol):
    """Synchronous persistence port of the notes; called from a worker thread."""

    def list_notes(self, game_id: str) -> list[dict[str, Any]]: ...

    def add_note(self, game_id: str, text: str, created_at: str) -> dict[str, Any]: ...

    def update_note(
        self, game_id: str, note_id: str, text: str, updated_at: str
    ) -> dict[str, Any] | None: ...

    def delete_note(self, game_id: str, note_id: str) -> bool: ...


class HintRepository(Protocol):
    """Synchronous persistence port of the hints used; called from a worker thread."""

    def list_hints(self, game_id: str) -> list[dict[str, Any]]: ...

    def append_hint(
        self, game_id: str, index: int, key: str, text: str, created_at: str
    ) -> None: ...


class HintSlotTaken(Exception):
    """The index or the key of a hint is already taken in that game."""


class TurnConflict(Exception):
    """The (game, suspect, turn index) slot of an interrogation turn is already taken."""


class InterrogationRepository(Protocol):
    """Synchronous persistence port of the interrogation; called from a worker thread."""

    def load_interrogation_dossier(self, game_id: str) -> InterrogationDossier | None: ...

    def list_turns(self, game_id: str, suspect_id: str) -> tuple[Turn, ...]: ...

    def append_turn(
        self,
        game_id: str,
        suspect_id: str,
        expected_index: int,
        player_message: str,
        suspect_reply: str,
        created_at: str,
    ) -> None: ...


class AccusationConflict(Exception):
    """The game already has an accusation (one per game; the game is closed)."""


class AccusationRepository(Protocol):
    """Synchronous persistence port of the accusation; called from a worker thread."""

    def save_accusation(
        self,
        game_id: str,
        accusation: AccusationInput,
        evaluation: Evaluation,
        created_at: str,
    ) -> None: ...

    def get_accusation(self, game_id: str) -> SavedAccusation | None: ...

    def save_feedback(
        self, game_id: str, text: str, prompt_version: str, created_at: str
    ) -> None: ...

    def get_feedback(self, game_id: str) -> str | None: ...

    def load_evaluation_basis(self, game_id: str) -> EvaluationBasis | None: ...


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


class SuspectResponder(Protocol):
    """Port to the suspect agent: one attempt that returns a parsed (unvalidated) reply."""

    async def reply(
        self,
        context: SuspectContext,
        history: Sequence[Turn],
        message: str,
        *,
        attempt: int,
        timeout_s: float,
        seed: int,
        feedback: Sequence[str] = (),
    ) -> SuspectReplyDraft: ...


class FeedbackWriter(Protocol):
    """Port to the evaluator agent: one attempt that returns a parsed (unvalidated) draft."""

    async def write(
        self,
        evaluator_input: EvaluatorInput,
        *,
        attempt: int,
        timeout_s: float,
        seed: int,
        feedback: Sequence[str] = (),
    ) -> AccusationFeedbackDraft: ...
