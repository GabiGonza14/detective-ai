"""S4-T9 (Red): model changes for Medium (variable suspects by level, NEUTRAL, DISTRACTOR).

Spec refs: S4-R-14, S4-R-15 (Medium parameters); S4-AC-16; plan 5.1 (revised 10/12/2026,
Issue #48); decision S4-D-7.

ASSUMED API (fixed by plan 5.1)

`app/domain/models.py`
    CanonicalCase.suspects: tuple[Suspect, ...]       (variable length)
    CanonicalCase._check_integrity                    len(suspects) == LEVEL_RULES[level].suspects,
                                                      with a DEFERRED import of `app.domain.levels`
                                                      inside the method (levels imports models)
    Stance.NEUTRAL = "neutral"
    EvidenceKind.DISTRACTOR = "distractor"

The count is checked at construction: Easy with 2 or 4 suspects and Medium with 3 or 5 must raise
`ValidationError`. `test_models.py` and `test_coherence.py` are NOT edited: they keep asserting that
Easy with 2 or 4 suspects fails when built (plan 5.1), and they stay green.

Every "must fail" case keeps every evidence/timeline reference valid, so the only reason for the
failure is the suspect count (each case is paired with the same data at its right count).
"""

from __future__ import annotations

import ast
import dataclasses
import inspect
import typing
from types import MappingProxyType
from typing import Any

import pytest
from pydantic import ValidationError

from app.domain import levels
from app.domain.models import Level


def need(obj: Any, name: str) -> Any:
    if not hasattr(obj, name):
        pytest.fail(f"{obj.__name__}.{name} does not exist yet (Red phase)", pytrace=False)
    return getattr(obj, name)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _extra_suspect(m: Any, key: str, name: str, role: str) -> Any:
    return m.Suspect(
        public=m.SuspectPublic(
            key=key,
            name=name,
            role=role,
            base_description=f"{name} trabaja en la galeria desde hace varios anos.",
        ),
        private=m.SuspectPrivate(
            cooperative=True,
            declared_alibi=m.AlibiClaim(
                location_key="loc_hall",
                interval=m.Interval(start=410, end=480),
                base_text="Dice que estuvo en el vestibulo principal.",
            ),
            whereabouts=(("loc_hall", m.Interval(start=410, end=480)),),
            secret=f"{name} oculta un asunto personal sin relacion con el robo.",
            authorized_facts=("Estuvo en el vestibulo principal.",),
        ),
    )


def case_kwargs_for(build: Any, level: Any, n: int) -> dict[str, Any]:
    """Kwargs of a case with `n` suspects and `level`; every reference stays valid.

    The first three suspects are the builder's (Ana, the culprit, Bruno, Carla); Dario and Elena
    are added for 4 and 5. Evidence whose subject is not among the first `n` suspects is
    re-pointed to Bruno, so a failure can only come from the suspect count.
    """
    m = build.m
    kw = build.case_kwargs()
    pool = (
        *kw["suspects"],
        _extra_suspect(m, "s_dario", "Dario Vega", "chofer"),
        _extra_suspect(m, "s_elena", "Elena Rojas", "archivista"),
    )
    chosen = pool[:n]
    keys = {s.public.key for s in chosen}
    kw["level"] = level
    kw["suspects"] = chosen
    kw["evidence"] = tuple(
        e if e.subject_key in keys else e.model_copy(update={"subject_key": "s_bruno"})
        for e in kw["evidence"]
    )
    return kw


# ---------------------------------------------------------------------------
# Stance.NEUTRAL, EvidenceKind.DISTRACTOR
# ---------------------------------------------------------------------------
def test_s4_ac16_stance_has_neutral_and_keeps_the_existing_members(models: Any) -> None:
    neutral = need(models.Stance, "NEUTRAL")
    assert neutral.value == "neutral"
    assert {"incriminating", "exculpatory"} <= {s.value for s in models.Stance}


def test_s4_ac16_evidence_kind_has_distractor_and_keeps_the_existing_members(models: Any) -> None:
    distractor = need(models.EvidenceKind, "DISTRACTOR")
    assert distractor.value == "distractor"
    assert {"presence", "method_trace", "motive", "alibi_proof"} <= {
        k.value for k in models.EvidenceKind
    }


def test_s4_ac16_a_neutral_distractor_evidence_item_can_be_built(models: Any) -> None:
    fact = models.EvidenceFact(
        key="e7",
        kind=need(models.EvidenceKind, "DISTRACTOR"),
        template_id="distractor_notice",
        location_key="loc_garden",
        subject_key="s_bruno",
        stance=need(models.Stance, "NEUTRAL"),
        directness="direct",
        minute=None,
        interval=None,
        mentions=("Bruno Salcedo",),
        base_text="En el jardin interior cuelga un aviso firmado por Bruno Salcedo.",
    )
    assert fact.stance == "neutral"
    assert fact.kind == "distractor"
    with pytest.raises(ValidationError):
        fact.stance = models.Stance.INCRIMINATING  # still frozen


# ---------------------------------------------------------------------------
# suspects: variable length, count per LEVEL_RULES[level]
# ---------------------------------------------------------------------------
def test_s4_ac16_suspects_annotation_is_a_variable_length_tuple(models: Any) -> None:
    annotation = models.CanonicalCase.model_fields["suspects"].annotation
    assert typing.get_origin(annotation) is tuple
    args = typing.get_args(annotation)
    assert len(args) == 2
    assert args[1] is Ellipsis, f"expected tuple[Suspect, ...], got {annotation}"


@pytest.mark.parametrize("level", list(Level), ids=lambda lv: lv.value)
@pytest.mark.parametrize("n", [2, 3, 4, 5])
def test_s4_ac16_the_suspect_count_must_match_the_rules_of_the_level(
    build: Any, models: Any, level: Any, n: int
) -> None:
    kw = case_kwargs_for(build, level, n)
    if n == levels.LEVEL_RULES[level].suspects:
        case = models.CanonicalCase(**kw)
        assert len(case.suspects) == n
        assert case.level == level
    else:
        with pytest.raises(ValidationError):
            models.CanonicalCase(**kw)


def test_s4_ac16_easy_with_two_or_four_suspects_fails_and_with_three_builds(
    build: Any, models: Any
) -> None:
    for n in (2, 4):
        with pytest.raises(ValidationError):
            models.CanonicalCase(**case_kwargs_for(build, Level.EASY, n))
    assert len(models.CanonicalCase(**case_kwargs_for(build, Level.EASY, 3)).suspects) == 3


def test_s4_ac16_medium_with_four_suspects_builds_and_with_three_or_five_fails(
    build: Any, models: Any
) -> None:
    case = models.CanonicalCase(**case_kwargs_for(build, Level.MEDIUM, 4))
    assert len(case.suspects) == 4
    assert case.level == Level.MEDIUM
    for n in (3, 5):
        with pytest.raises(ValidationError):
            models.CanonicalCase(**case_kwargs_for(build, Level.MEDIUM, n))


def test_s4_ac16_the_model_reads_the_count_from_level_rules_not_from_a_constant(
    build: Any, models: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    rules = levels.LEVEL_RULES
    patched = MappingProxyType(
        {
            **rules,
            Level.EASY: dataclasses.replace(rules[Level.EASY], suspects=4),
        }
    )
    monkeypatch.setattr(levels, "LEVEL_RULES", patched)
    assert len(models.CanonicalCase(**case_kwargs_for(build, Level.EASY, 4)).suspects) == 4
    with pytest.raises(ValidationError):
        models.CanonicalCase(**case_kwargs_for(build, Level.EASY, 3))


def test_s4_ac16_a_medium_case_with_four_suspects_survives_a_json_round_trip(
    build: Any, models: Any
) -> None:
    case = models.CanonicalCase(**case_kwargs_for(build, Level.MEDIUM, 4))
    again = models.CanonicalCase.model_validate_json(case.model_dump_json())
    assert again == case
    assert len(again.suspects) == 4
    with pytest.raises(ValidationError):
        case.suspects = case.suspects[:3]  # deep immutability is kept


def test_s4_ac16_the_public_view_of_a_medium_case_lists_the_four_suspects_without_private_data(
    build: Any, models: Any
) -> None:
    case = models.CanonicalCase(**case_kwargs_for(build, Level.MEDIUM, 4))
    view = case.public_view()
    assert [s.name for s in view.suspects] == [s.public.name for s in case.suspects]
    assert len(view.suspects) == 4
    dumped = view.model_dump_json()
    for suspect in case.suspects:
        assert suspect.private.secret not in dumped
        assert suspect.private.declared_alibi.base_text not in dumped


def test_s4_ac16_models_does_not_import_levels_at_module_level(models: Any) -> None:
    """`levels` imports `models`: the import in `_check_integrity` must be deferred (plan 5.1)."""
    tree = ast.parse(inspect.getsource(models))
    for node in tree.body:
        if isinstance(node, ast.ImportFrom):
            assert node.module != "app.domain.levels", "module-level import creates a cycle"
            assert not (
                node.module == "app.domain" and any(a.name == "levels" for a in node.names)
            )
        elif isinstance(node, ast.Import):
            assert all(a.name != "app.domain.levels" for a in node.names)
