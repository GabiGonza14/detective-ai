"""Helpers of the Medium-level interrogation and evaluation tests (S4-T12).

Medium cases come from `CaseFactsEngine(catalog=easy_v1).generate(level=Level.MEDIUM, seed=n)`:
4 suspects, exactly one innocent liar whose declared place differs from the place of his real
`whereabouts` (S4-R-33), and 8 evidence items (2 of them neutral distractors).
"""

from __future__ import annotations

import functools
from typing import Any

import _accusation_helpers as h
import _feedback_helpers as fh
import _interrogation_helpers as helpers

from app.domain.catalogs import easy_v1
from app.domain.facts_engine import CaseFactsEngine
from app.domain.models import Level, Stance
from app.domain.scoring import evaluate

MEDIUM_SEEDS = tuple(range(1000))


@functools.cache
def medium_case(seed: int) -> Any:
    return CaseFactsEngine(catalog=easy_v1).generate(level=Level.MEDIUM, seed=seed)


@functools.cache
def medium_dossier(seed: int) -> Any:
    return helpers.dossier_from_canonical(medium_case(seed))


def real_place_keys(suspect: Any) -> set[str]:
    return {key for key, _ in suspect.private.whereabouts}


def liar_of(case: Any) -> Any:
    """The only innocent whose declared place is not the place of his real whereabouts."""
    found = [
        s
        for s in case.suspects
        if s.public.key != case.solution.culprit_key
        and s.private.declared_alibi.location_key not in real_place_keys(s)
    ]
    assert len(found) == 1, f"a Medium case must have exactly one liar, got {len(found)}"
    return found[0]


def honest_innocents_of(case: Any) -> list[Any]:
    liar = liar_of(case)
    return [
        s
        for s in case.suspects
        if s.public.key not in (case.solution.culprit_key, liar.public.key)
    ]


def distractor_keys(case: Any) -> list[str]:
    return [e.key for e in case.evidence if e.stance is Stance.NEUTRAL]


def medium_scenario(
    seed: int,
    *,
    culprit_ok: bool = True,
    motive_ok: bool = True,
    evidence: list[str] | None = None,
    variant: int = 0,
) -> fh.Scenario:
    """Accusation scenario over a Medium case (same shape as `_feedback_helpers.make_scenario`).

    `evidence` (canonical keys) defaults to the pertinent evidences of the case. A wrong
    accusation points to one of the 3 innocents (`variant % 3`).
    """
    case = medium_case(seed)
    ids = h.make_ids(case)
    basis = h.expected_basis(case, ids)
    keys = h.pertinent_keys(case) if evidence is None else list(evidence)
    accusation = h.make_accusation(
        case,
        ids,
        accused=None if culprit_ok else h.innocent_keys(case)[variant % 3],
        motive_id=case.solution.motive_id if motive_ok else h.wrong_motive_id(case),
        evidence=keys,
    )
    return fh.Scenario(seed, case, ids, basis, accusation, evaluate(basis, accusation))
