"""S4-T14 (Red, B4): model and rules of the Hard level.

Spec refs: S4-R-34..R-36, S4-BR-12; S4-AC-16, S4-AC-17, S4-AC-18; decisions S4-D-15, S4-D-21;
plan 6.1 (rule 2) and 6.2.

ASSUMED API (fixed by plan 6.2; no new name is invented)

`app/domain/models.py`
    EvidenceFact.directness: Literal["direct", "indirect"]
`app/domain/levels.py`
    LEVEL_RULES[Level.HARD] = LevelRules(suspects=5, evidence=8, distractors=1, min_indirect=2,
        min_evasive=2, min_innocent_false_alibis=2, min_contradictory_pairs=1, hint_limit=0)
    (the field names are the ones that `LevelRules` already has; they are not renamed)

Which of these tests are Red today (against `main` dd6a021):
- RED: `directness` accepts "indirect"; `LEVEL_RULES[HARD]` has 8 evidence items and 1 distractor.
- GREEN from the start (characterization, they must stay green): the suspect count by level (the
  model already reads `LEVEL_RULES[level].suspects` and Hard already has 5), the unchanged rules
  of Easy and Medium and the `"direct"` default of the evidence.
"""

from __future__ import annotations

import dataclasses
import typing
from typing import Any

import _hard_helpers as helpers
import pytest
from pydantic import ValidationError

from app.domain import levels
from app.domain.models import Level

EXPECTED_HARD = {
    "suspects": 5,
    "evidence": 8,
    "distractors": 1,
    "min_indirect": 2,
    "min_evasive": 2,
    "min_innocent_false_alibis": 2,
    "min_contradictory_pairs": 1,
    "hint_limit": 0,
}
EXPECTED_MEDIUM = {
    "suspects": 4,
    "evidence": 8,
    "distractors": 2,
    "min_indirect": 0,
    "min_evasive": 0,
    "min_innocent_false_alibis": 1,
    "min_contradictory_pairs": 0,
    "hint_limit": 1,
}
EXPECTED_EASY = {
    "suspects": 3,
    "evidence": 5,
    "distractors": 0,
    "min_indirect": 0,
    "min_evasive": 0,
    "min_innocent_false_alibis": 0,
    "min_contradictory_pairs": 0,
    "hint_limit": 3,
}


# ---------------------------------------------------------------------------
# EvidenceFact.directness (S4-D-15)
# ---------------------------------------------------------------------------
def test_s4_ac17_directness_is_a_literal_of_direct_and_indirect(models: Any) -> None:
    annotation = models.EvidenceFact.model_fields["directness"].annotation
    assert typing.get_origin(annotation) is typing.Literal
    assert set(typing.get_args(annotation)) == {"direct", "indirect"}


def test_s4_ac17_an_indirect_evidence_item_can_be_built_without_mentions(
    build: Any, models: Any
) -> None:
    data = build.evidence()[0].model_dump()
    data.update(directness="indirect", mentions=())
    fact = models.EvidenceFact(**data)
    assert fact.directness == "indirect"
    assert fact.mentions == ()
    with pytest.raises(ValidationError):
        fact.directness = "direct"  # still frozen


@pytest.mark.parametrize("value", ["", "Indirect", "INDIRECT", "other", "indirecta"])
def test_s4_ac17_a_directness_that_is_not_listed_is_rejected(
    build: Any, models: Any, value: str
) -> None:
    data = build.evidence()[0].model_dump()
    data["directness"] = value
    with pytest.raises(ValidationError):
        models.EvidenceFact(**data)


def test_s4_ac18_the_serialized_evidence_of_easy_and_medium_keeps_direct(
    build: Any,
) -> None:
    """Plan 6.1 rule 2: widening the literal does not change what Easy and Medium serialize."""
    dumped = build.case().model_dump_json()
    assert '"directness":"direct"' in dumped
    assert '"directness":"indirect"' not in dumped


# ---------------------------------------------------------------------------
# LEVEL_RULES[HARD] (S4-D-21) and the rules of the other levels intact
# ---------------------------------------------------------------------------
def _as_dict(rules: Any) -> dict[str, int]:
    return {f.name: getattr(rules, f.name) for f in dataclasses.fields(rules)}


def test_s4_r34_hard_rules_are_the_ones_of_the_plan() -> None:
    assert _as_dict(levels.LEVEL_RULES[Level.HARD]) == EXPECTED_HARD


@pytest.mark.parametrize(
    ("field", "value"),
    sorted(EXPECTED_HARD.items()),
    ids=lambda x: str(x),
)
def test_s4_r34_each_hard_parameter(field: str, value: int) -> None:
    got = getattr(levels.LEVEL_RULES[Level.HARD], field)
    assert got == value
    assert isinstance(got, int) and not isinstance(got, bool)


def test_s4_ac18_medium_and_easy_rules_are_unchanged() -> None:
    assert _as_dict(levels.LEVEL_RULES[Level.MEDIUM]) == EXPECTED_MEDIUM
    assert _as_dict(levels.LEVEL_RULES[Level.EASY]) == EXPECTED_EASY


def test_s4_ac18_the_rules_have_exactly_the_known_fields() -> None:
    """The plan forbids renaming (plan 6.2): the field set stays the one of Medium."""
    assert {f.name for f in dataclasses.fields(levels.LevelRules)} == set(EXPECTED_HARD)


# ---------------------------------------------------------------------------
# suspects per level: Hard needs exactly 5
# ---------------------------------------------------------------------------
def test_s4_r34_a_hard_case_with_five_suspects_builds(build: Any, models: Any) -> None:
    case = models.CanonicalCase(**helpers.case_kwargs_for(build, Level.HARD, 5))
    assert case.level == Level.HARD
    assert len(case.suspects) == 5
    again = models.CanonicalCase.model_validate_json(case.model_dump_json())
    assert again == case


@pytest.mark.parametrize("n", [3, 4, 6])
def test_s4_r34_a_hard_case_with_another_number_of_suspects_is_rejected(
    build: Any, models: Any, n: int
) -> None:
    with pytest.raises(ValidationError):
        models.CanonicalCase(**helpers.case_kwargs_for(build, Level.HARD, n))


@pytest.mark.parametrize("level", [Level.EASY, Level.MEDIUM], ids=lambda lv: lv.value)
def test_s4_r34_five_suspects_are_rejected_in_easy_and_medium(
    build: Any, models: Any, level: Level
) -> None:
    with pytest.raises(ValidationError):
        models.CanonicalCase(**helpers.case_kwargs_for(build, level, 5))


def test_s4_r34_the_public_view_of_a_hard_case_lists_five_suspects_without_private_data(
    build: Any, models: Any
) -> None:
    case = models.CanonicalCase(**helpers.case_kwargs_for(build, Level.HARD, 5))
    view = case.public_view()
    assert [s.name for s in view.suspects] == [s.public.name for s in case.suspects]
    dumped = view.model_dump_json()
    for suspect in case.suspects:
        assert suspect.private.secret not in dumped
        assert suspect.private.declared_alibi.base_text not in dumped
