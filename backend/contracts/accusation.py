"""Contract of the `accusation_feedback` boundary (slice 3, plan section 2.2).

Pydantic models shared by the backend and the MCP gateway. This module must not import `app.*`.
The request carries the readable solution, the accusation and the deterministic result, all as
names and texts. It never carries seeds, ids, canonical keys, private suspect data, uncited
evidence or any conversation. The reasoning of the player is data and travels only in
`accusation.reasoning`. The draft is only a text: the schema checks type and extra keys;
emptiness and length are rules of the feedback validator (F-1).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool

from contracts.suspect import MAX_FEEDBACK
from contracts.suspect import serialize_request_data as _serialize_data

FEEDBACK_PROMPT_VERSION = "accusation_feedback.v1"
MAX_REASONING_CHARS = 1000
MAX_FEEDBACK_CHARS = 1200
MAX_CITED_EVIDENCE = 5
MAX_SUSPECTS = 5
MAX_LOCATIONS = 4
MAX_TIMELINE_LINES = 8
MAX_PERTINENT_CITED = 3
MAX_SCORE = 100


class _Strict(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class FeedbackLimits(_Strict):
    """Maximum length of the feedback."""

    feedback: int = MAX_FEEDBACK_CHARS


class CaseFacts(_Strict):
    title: str
    victim_name: str
    item_name: str
    discovery_time: str
    suspects: list[str] = Field(max_length=MAX_SUSPECTS)
    locations: list[str] = Field(max_length=MAX_LOCATIONS)


class SolutionFacts(_Strict):
    culprit_name: str
    method: str
    motive: str
    timeline: list[str] = Field(max_length=MAX_TIMELINE_LINES)


class CitedEvidence(_Strict):
    text: str
    pertinent: StrictBool


class AccusationFacts(_Strict):
    accused_name: str
    motive: str
    cited_evidence: list[CitedEvidence] = Field(min_length=1, max_length=MAX_CITED_EVIDENCE)
    reasoning: str = Field(min_length=1, max_length=MAX_REASONING_CHARS)


class ResultFacts(_Strict):
    verdict: Literal["Caso resuelto", "Caso no resuelto"]
    culprit_correct: StrictBool
    motive_correct: StrictBool
    pertinent_cited: int = Field(ge=0, le=MAX_PERTINENT_CITED)
    pertinent_total: int
    score: int = Field(ge=0, le=MAX_SCORE)


class AccusationFeedbackRequest(_Strict):
    """Input of `accusation_feedback`: the data the Evaluator is authorized to receive."""

    prompt_version: str = FEEDBACK_PROMPT_VERSION
    language: str = "es"
    case: CaseFacts
    solution: SolutionFacts
    accusation: AccusationFacts
    result: ResultFacts
    limits: FeedbackLimits = FeedbackLimits()
    feedback: list[str] | None = Field(default=None, max_length=MAX_FEEDBACK)


class AccusationFeedbackDraft(_Strict):
    """Output of `accusation_feedback`: only the text (length is validator rule F-1)."""

    feedback: str


def serialize_request_data(request: AccusationFeedbackRequest) -> str:
    """The data block of the prompt, with the same escape of `<` and `>` as `suspect_reply`."""
    return _serialize_data(request)


def request_data_chars(request: AccusationFeedbackRequest) -> int:
    """Characters of the data block exactly as the gateway sends it."""
    return len(serialize_request_data(request))
