"""Authorized input of the Evaluator (slice 3, plan 2.1 "Recibe" / "Nunca recibe").

`build_evaluator_input` is the only frontier of what the Evaluator receives: a pure function over
the evaluation basis, the validated accusation and the deterministic evaluation. The result block
is copied from the given `Evaluation` (P-1), never recomputed. It carries names and texts only:
no ids, keys, seeds, private suspect data, uncited evidence or conversation. The reasoning is
data and appears only in `accusation.reasoning`.
"""

from __future__ import annotations

from app.domain.accusation import AccusationInput, EvaluationBasis
from app.domain.catalogs import easy_v1
from app.domain.models import Frozen
from app.domain.revelation import InconsistentCaseData, reveal
from app.domain.scoring import MAX_PERTINENT, POINTS_PER_EVIDENCE, Evaluation

_MOTIVE_TEXTS = {motive.id: motive.text for motive in easy_v1.MOTIVES}


class EvaluatorCase(Frozen):
    title: str
    victim_name: str
    item_name: str
    discovery_time: str
    suspects: tuple[str, ...]
    locations: tuple[str, ...]


class EvaluatorSolution(Frozen):
    culprit_name: str
    method: str
    motive: str
    timeline: tuple[str, ...]


class EvaluatorEvidence(Frozen):
    text: str
    pertinent: bool


class EvaluatorAccusation(Frozen):
    accused_name: str
    motive: str
    cited_evidence: tuple[EvaluatorEvidence, ...]
    reasoning: str


class EvaluatorResult(Frozen):
    verdict: str
    culprit_correct: bool
    motive_correct: bool
    pertinent_cited: int
    pertinent_total: int
    score: int


class EvaluatorInput(Frozen):
    case: EvaluatorCase
    solution: EvaluatorSolution
    accusation: EvaluatorAccusation
    result: EvaluatorResult


def _clock(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def build_evaluator_input(
    basis: EvaluationBasis, accusation: AccusationInput, evaluation: Evaluation
) -> EvaluatorInput:
    """Everything the Evaluator may receive; raises `InconsistentCaseData` on an unknown id."""
    solution = reveal(basis)
    names = {suspect.id: suspect.name for suspect in basis.suspects}
    evidence = {item.id: item for item in basis.evidence}
    accused = names.get(accusation.suspect_id)
    motive = _MOTIVE_TEXTS.get(accusation.motive_id)
    if accused is None or motive is None:
        raise InconsistentCaseData("accusation refers to an unknown suspect or motive")
    cited = []
    for evidence_id in dict.fromkeys(accusation.evidence_ids):
        item = evidence.get(evidence_id)
        if item is None:
            raise InconsistentCaseData("accusation cites an unknown evidence")
        cited.append(EvaluatorEvidence(text=item.text, pertinent=item.pertinent))
    return EvaluatorInput(
        case=EvaluatorCase(
            title=basis.title,
            victim_name=basis.victim_name,
            item_name=basis.item_name,
            discovery_time=_clock(basis.discovery_minute),
            suspects=tuple(suspect.name for suspect in basis.suspects),
            locations=tuple(location.name for location in basis.locations),
        ),
        solution=EvaluatorSolution(
            culprit_name=solution.culprit_name,
            method=solution.method,
            motive=solution.motive,
            timeline=solution.timeline,
        ),
        accusation=EvaluatorAccusation(
            accused_name=accused,
            motive=motive,
            cited_evidence=tuple(cited),
            reasoning=accusation.reasoning,
        ),
        result=EvaluatorResult(
            verdict=evaluation.verdict,
            culprit_correct=evaluation.culprit_correct,
            motive_correct=evaluation.motive_correct,
            pertinent_cited=evaluation.evidence_points // POINTS_PER_EVIDENCE,
            pertinent_total=MAX_PERTINENT,
            score=evaluation.score,
        ),
    )
