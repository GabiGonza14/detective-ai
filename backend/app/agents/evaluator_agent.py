"""Evaluator agent (slice 3): authorized input -> parsed feedback draft.

The agent is stateless and has no tools. It builds the request only from the given
`EvaluatorInput` (the authorization frontier); the reasoning of the player is data and travels
only in `accusation.reasoning`. Validation of the text is up to the `FeedbackValidator`.
"""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import ValidationError

from app.domain.evaluator_input import EvaluatorInput
from app.domain.ports import AiProvider
from contracts.accusation import (
    AccusationFacts,
    AccusationFeedbackDraft,
    AccusationFeedbackRequest,
    CaseFacts,
    CitedEvidence,
    ResultFacts,
    SolutionFacts,
)


def _build_request(
    evaluator_input: EvaluatorInput, feedback: Sequence[str]
) -> AccusationFeedbackRequest:
    case = evaluator_input.case
    solution = evaluator_input.solution
    accusation = evaluator_input.accusation
    result = evaluator_input.result
    return AccusationFeedbackRequest(
        case=CaseFacts(
            title=case.title,
            victim_name=case.victim_name,
            item_name=case.item_name,
            discovery_time=case.discovery_time,
            suspects=list(case.suspects),
            locations=list(case.locations),
        ),
        solution=SolutionFacts(
            culprit_name=solution.culprit_name,
            method=solution.method,
            motive=solution.motive,
            timeline=list(solution.timeline),
        ),
        accusation=AccusationFacts(
            accused_name=accusation.accused_name,
            motive=accusation.motive,
            cited_evidence=[
                CitedEvidence(text=item.text, pertinent=item.pertinent)
                for item in accusation.cited_evidence
            ],
            reasoning=accusation.reasoning,
        ),
        result=ResultFacts(
            verdict=result.verdict,
            culprit_correct=result.culprit_correct,
            motive_correct=result.motive_correct,
            pertinent_cited=result.pertinent_cited,
            pertinent_total=result.pertinent_total,
            score=result.score,
        ),
        feedback=list(feedback) or None,
    )


class InvalidFeedbackRequestError(Exception):
    """The request could not be built from internal data: no new attempt can fix it."""


class EvaluatorAgent:
    """One feedback attempt: request -> provider -> parsed (not yet validated) draft."""

    def __init__(self, *, provider: AiProvider) -> None:
        self._provider = provider

    async def write(
        self,
        evaluator_input: EvaluatorInput,
        *,
        attempt: int,
        timeout_s: float,
        seed: int,
        feedback: Sequence[str] = (),
    ) -> AccusationFeedbackDraft:
        """Raise `pydantic.ValidationError` when the answer is not a valid draft.

        Raise `InvalidFeedbackRequestError` when the internal data cannot build the request.
        """
        try:
            request = _build_request(evaluator_input, feedback)
        except ValidationError:
            raise InvalidFeedbackRequestError from None
        result = await self._provider.accusation_feedback(
            request, timeout_s=timeout_s, attempt=attempt, seed=seed
        )
        return AccusationFeedbackDraft.model_validate_json(result.content)
