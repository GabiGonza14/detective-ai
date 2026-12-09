"""Helpers of the accusation tests (slice 3, S3-T1..S3-T3).

They build, from an engine-generated `CanonicalCase`, the `EvaluationBasis` that
`SqliteCaseRepository.load_evaluation_basis` must return, and the accusations the tests send.
The expected shape of the models lives in the docstrings of `test_scoring.py` and
`test_accusation_input.py`. Production modules are loaded lazily (a missing one is a clear Red).

Identifiers: the unit tests use deterministic UUIDs (`make_ids`); the repository tests pass the
random UUIDs that SQLite assigned, with the same `SimpleNamespace(suspects, locations, evidence)`
shape (canonical key -> public id).
"""

from __future__ import annotations

import functools
import uuid
from collections.abc import Iterable
from types import SimpleNamespace
from typing import Any

from _interrogation_helpers import generate_case, load

from app.domain.catalogs import easy_v1
from app.domain.models import Stance

_NAMESPACE = uuid.UUID("0d1f7a52-3c1e-4d0b-9a55-7e9f4c2b8a31")
REASONING = "La cámara me lo muestra en el lugar del robo y su coartada no encaja."
SOLVED = "Caso resuelto"
UNSOLVED = "Caso no resuelto"


@functools.cache
def unit_case(seed: int) -> Any:
    return generate_case(seed)


def make_ids(case: Any) -> SimpleNamespace:
    """Deterministic public ids per canonical key (distinct per case)."""
    prefix = case.model_dump_json() + "|"

    def _id(kind: str, key: str) -> str:
        return str(uuid.uuid5(_NAMESPACE, f"{prefix}{kind}|{key}"))

    return SimpleNamespace(
        suspects={s.public.key: _id("suspect", s.public.key) for s in case.suspects},
        locations={loc.key: _id("location", loc.key) for loc in case.locations},
        evidence={e.key: _id("evidence", e.key) for e in case.evidence},
    )


def is_pertinent(case: Any, evidence: Any) -> bool:
    return evidence.stance is Stance.INCRIMINATING and evidence.subject_key == (
        case.solution.culprit_key
    )


def pertinent_keys(case: Any) -> list[str]:
    return [e.key for e in case.evidence if is_pertinent(case, e)]


def other_keys(case: Any) -> list[str]:
    """Evidence keys that do not support the real culprit (exculpatory ones)."""
    return [e.key for e in case.evidence if not is_pertinent(case, e)]


def innocent_keys(case: Any) -> list[str]:
    return [s.public.key for s in case.suspects if s.public.key != case.solution.culprit_key]


def wrong_motive_id(case: Any) -> str:
    return next(m.id for m in easy_v1.MOTIVES if m.id != case.solution.motive_id)


def expected_basis(case: Any, ids: Any, inspected: Iterable[str] | None = None) -> Any:
    """`EvaluationBasis` of `case`; `inspected` = location keys (None = every location)."""
    domain = load("app.domain.accusation")
    solution = case.solution
    seen = {loc.key for loc in case.locations} if inspected is None else set(inspected)
    return domain.EvaluationBasis(
        title=case.title,
        discovery_minute=case.discovery_minute,
        victim_name=case.victim.name,
        item_name=case.stolen_item.name,
        suspects=tuple(
            domain.BasisSuspect(id=ids.suspects[s.public.key], key=s.public.key, name=s.public.name)
            for s in case.suspects
        ),
        locations=tuple(
            domain.BasisLocation(id=ids.locations[loc.key], key=loc.key, name=loc.name)
            for loc in case.locations
        ),
        evidence=tuple(
            domain.BasisEvidence(
                id=ids.evidence[e.key],
                location_id=ids.locations[e.location_key],
                text=e.base_text,
                pertinent=is_pertinent(case, e),
                discovered=e.location_key in seen,
            )
            for e in case.evidence
        ),
        culprit_id=ids.suspects[solution.culprit_key],
        motive_id=solution.motive_id,
        method_text=solution.method_text,
        motive_text=solution.motive_text,
        timeline=tuple(
            domain.BasisEvent(
                minute=event.minute,
                kind=event.kind,
                actor_key=event.actor_key,
                location_key=event.location_key,
            )
            for event in solution.timeline.events
        ),
    )


def make_accusation(
    case: Any,
    ids: Any,
    *,
    accused: str | None = None,
    motive_id: str | None = None,
    evidence: Iterable[str] | None = None,
    reasoning: str = REASONING,
) -> Any:
    """`AccusationInput`; defaults: the culprit, the real motive and the 3 pertinent evidences."""
    domain = load("app.domain.accusation")
    keys = pertinent_keys(case) if evidence is None else list(evidence)
    return domain.AccusationInput(
        suspect_id=ids.suspects[accused or case.solution.culprit_key],
        motive_id=motive_id or case.solution.motive_id,
        evidence_ids=tuple(ids.evidence[key] for key in keys),
        reasoning=reasoning,
    )
