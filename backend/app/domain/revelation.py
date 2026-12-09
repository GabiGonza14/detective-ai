"""Revelation of the solution and minimal feedback (slice 3, plan 3.3, decisions Q-5, S3-D-8).

Pure domain: fixed templates, no AI. Canonical keys are resolved to public names; one that does
not resolve makes the case unreadable (`InconsistentCaseData`).
"""

from __future__ import annotations

from app.domain.accusation import AccusationInput, EvaluationBasis
from app.domain.models import EventKind, Frozen
from app.domain.scoring import (
    CULPRIT_POINTS,
    MAX_PERTINENT,
    MOTIVE_POINTS,
    POINTS_PER_EVIDENCE,
    Evaluation,
)

_DASH = "—"
_ACTOR_KINDS = frozenset({EventKind.ARRIVE, EventKind.THEFT, EventKind.LEAVE, EventKind.STAY})


class InconsistentCaseData(RuntimeError):
    """Stored case data cannot be resolved (mapped to 500 INTERNAL_ERROR in the API)."""


class Revelation(Frozen):
    culprit_name: str
    method: str
    motive: str
    theft_time: str
    timeline: tuple[str, ...]


def _clock(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def reveal(basis: EvaluationBasis) -> Revelation:
    """Readable solution of the game; raises `InconsistentCaseData` on an unresolved key."""
    people = {suspect.key: suspect.name for suspect in basis.suspects}
    places = {location.key: location.name for location in basis.locations}
    culprit = next((s.name for s in basis.suspects if s.id == basis.culprit_id), None)
    if culprit is None:
        raise InconsistentCaseData("culprit is not a suspect of the case")
    lines: list[str] = []
    theft_time: str | None = None
    for event in basis.timeline:
        place = places.get(event.location_key)
        if place is None:
            raise InconsistentCaseData("event refers to an unresolved location")
        who = _resolve_actor(people, event.actor_key, event.kind)
        time = _clock(event.minute)
        lines.append(f"{time} {_DASH} {_describe(event.kind, who, place, basis.item_name)}")
        if event.kind is EventKind.THEFT:
            theft_time = time
    if theft_time is None:
        raise InconsistentCaseData("timeline has no theft")
    return Revelation(
        culprit_name=culprit,
        method=basis.method_text,
        motive=basis.motive_text,
        theft_time=theft_time,
        timeline=tuple(lines),
    )


def _resolve_actor(people: dict[str, str], actor_key: str | None, kind: EventKind) -> str | None:
    if actor_key is None:
        if kind in _ACTOR_KINDS:
            raise InconsistentCaseData("event has no actor")
        return None
    name = people.get(actor_key)
    if name is None:
        raise InconsistentCaseData("event refers to an unresolved suspect")
    return name


def _describe(kind: EventKind, who: str | None, place: str, item: str) -> str:
    match kind:
        case EventKind.ARRIVE:
            return f"{who} llega a {place}."
        case EventKind.THEFT:
            return f"{who} roba {item} en {place}."
        case EventKind.LEAVE:
            return f"{who} sale de {place}."
        case EventKind.STAY:
            return f"{who} está en {place}."
        case EventKind.DISCOVERY:
            return f"Se descubre el robo en {place}."


def minimal_feedback(
    basis: EvaluationBasis, accusation: AccusationInput, evaluation: Evaluation
) -> str:
    """Fixed deterministic text with the verdict, score and breakdown (no AI, no case data)."""
    culprit = "correcto" if evaluation.culprit_correct else "incorrecto"
    motive = "correcto" if evaluation.motive_correct else "incorrecto"
    lines = [
        f"{evaluation.verdict}. Puntuación: {evaluation.score}/100.",
        f"Culpable: {culprit} ({evaluation.culprit_points}/{CULPRIT_POINTS}).",
        f"Motivo: {motive} ({evaluation.motive_points}/{MOTIVE_POINTS}).",
        f"Evidencias pertinentes: {len(evaluation.pertinent_ids)} de {MAX_PERTINENT} "
        f"({evaluation.evidence_points}/{POINTS_PER_EVIDENCE * MAX_PERTINENT}).",
    ]
    if evaluation.not_pertinent_ids:
        lines.append(
            f"Evidencias que no sustentan la acusación: {len(evaluation.not_pertinent_ids)}."
        )
    lines.append("Revisa la solución revelada para comparar tu razonamiento con los hechos.")
    return "\n".join(lines)
