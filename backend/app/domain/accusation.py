"""Accusation domain (slice 3): models and `validate_accusation` (plan 3.1, S3-R-21).

`AccusationInput` carries no constraints on purpose: `validate_accusation` is the one that rejects.
`EvaluationBasis` is the private view of one game that the evaluation needs. It holds no seed, no
method id and no suspect-private data.
"""

from __future__ import annotations

from app.domain.catalogs import easy_v1
from app.domain.interrogation import normalize_player_text
from app.domain.models import EventKind, Frozen

MAX_REASONING_CHARS = 1000
MAX_CITED_EVIDENCE = 5

MINIMAL_FEEDBACK_NOTICE = (
    "No se pudo obtener la retroalimentación de la IA. "
    "Se muestra un resumen automático de tu resultado."
)

_MOTIVE_IDS =frozenset(motive.id for motive in easy_v1.MOTIVES)


class InvalidAccusation(Exception):
    """The accusation is not acceptable. Never carries the rejected text or identifiers."""


class GameClosed(Exception):
    """The game already has an accusation: it is read-only."""


class GameNotClosed(Exception):
    """The result was requested for a game that has no accusation yet."""


class AccusationInput(Frozen):
    suspect_id: str
    motive_id: str
    evidence_ids: tuple[str, ...]
    reasoning: str


class BasisSuspect(Frozen):
    id: str
    key: str
    name: str


class BasisLocation(Frozen):
    id: str
    key: str
    name: str


class BasisEvidence(Frozen):
    id: str
    location_id: str
    text: str
    pertinent: bool
    discovered: bool


class BasisEvent(Frozen):
    minute: int
    kind: EventKind
    actor_key: str | None
    location_key: str


class EvaluationBasis(Frozen):
    """Private data of a game needed to evaluate an accusation (never sent to the frontend)."""

    title: str
    discovery_minute: int
    victim_name: str
    item_name: str
    suspects: tuple[BasisSuspect, ...]
    locations: tuple[BasisLocation, ...]
    evidence: tuple[BasisEvidence, ...]
    culprit_id: str
    motive_id: str
    method_text: str
    motive_text: str
    timeline: tuple[BasisEvent, ...]


def validate_accusation(
    accusation: AccusationInput, basis: EvaluationBasis | None = None
) -> AccusationInput:
    """Return the accusation with the reasoning normalized, or raise `InvalidAccusation`.

    Step 1 (no `basis`): catalog motive, 1..5 distinct evidences, reasoning 1..1000 characters.
    Step 2 (`basis`): also the accused is a suspect of the game and every cited evidence belongs
    to it and is already discovered.
    """
    if accusation.motive_id not in _MOTIVE_IDS:
        raise InvalidAccusation("motive is not in the catalog")
    cited = accusation.evidence_ids
    if not 1 <= len(cited) <= MAX_CITED_EVIDENCE:
        raise InvalidAccusation("evidence count is out of range")
    if len(set(cited)) != len(cited):
        raise InvalidAccusation("evidence is duplicated")
    try:
        reasoning = normalize_player_text(accusation.reasoning, MAX_REASONING_CHARS)
    except ValueError:
        raise InvalidAccusation("reasoning is not acceptable") from None
    if basis is not None:
        if accusation.suspect_id not in {suspect.id for suspect in basis.suspects}:
            raise InvalidAccusation("accused is not a suspect of the game")
        discovered = {item.id for item in basis.evidence if item.discovered}
        if any(evidence_id not in discovered for evidence_id in cited):
            raise InvalidAccusation("evidence is unknown or not discovered")
    return accusation.model_copy(update={"reasoning": reasoning})
