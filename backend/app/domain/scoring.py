"""Deterministic evaluation of an accusation (slice 3, plan 3.2, decisions S3-D-4, P-1, P-2).

Pure: it never uses the reasoning, a clock, randomness or any AI. The same basis and accusation
always give the same `Evaluation`.
"""

from __future__ import annotations

from app.domain.accusation import AccusationInput, EvaluationBasis
from app.domain.models import Frozen

SCORING_VERSION = "s3-score-1"
CULPRIT_POINTS = 40
MOTIVE_POINTS = 30
POINTS_PER_EVIDENCE = 10
MAX_PERTINENT = 3
VERDICT_SOLVED = "Caso resuelto"
VERDICT_UNSOLVED = "Caso no resuelto"


class Evaluation(Frozen):
    culprit_correct: bool
    motive_correct: bool
    culprit_points: int
    motive_points: int
    evidence_points: int
    score: int
    verdict: str
    pertinent_ids: tuple[str, ...]
    not_pertinent_ids: tuple[str, ...]
    scoring_version: str


class SavedAccusation(Frozen):
    """What the repository reads back for a closed game."""

    accusation: AccusationInput
    evaluation: Evaluation
    created_at: str


def evaluate(basis: EvaluationBasis, accusation: AccusationInput) -> Evaluation:
    """Score `accusation` against the solution held in `basis` (does not validate)."""
    pertinent_by_id = {item.id: item.pertinent for item in basis.evidence}
    cited = tuple(dict.fromkeys(accusation.evidence_ids))
    pertinent = tuple(item for item in cited if pertinent_by_id.get(item, False))
    not_pertinent = tuple(item for item in cited if item not in pertinent)
    culprit_correct = accusation.suspect_id == basis.culprit_id
    motive_correct = accusation.motive_id == basis.motive_id
    culprit_points = CULPRIT_POINTS if culprit_correct else 0
    motive_points = MOTIVE_POINTS if motive_correct else 0
    evidence_points = POINTS_PER_EVIDENCE * min(len(pertinent), MAX_PERTINENT)
    return Evaluation(
        culprit_correct=culprit_correct,
        motive_correct=motive_correct,
        culprit_points=culprit_points,
        motive_points=motive_points,
        evidence_points=evidence_points,
        score=culprit_points + motive_points + evidence_points,
        verdict=VERDICT_SOLVED if culprit_correct else VERDICT_UNSOLVED,
        pertinent_ids=pertinent,
        not_pertinent_ids=not_pertinent,
        scoring_version=SCORING_VERSION,
    )
