"""S4-T1 (Red): `Level` with the three levels and `app/domain/levels.py`.

Spec refs: S4-R-19, S4-R-22, S4-BR-11; S4-AC-21, S4-AC-24b; plan 4.1; decisions S4-D-6, Q-4.

ASSUMED API (the plan fixes the names; the other fields of the rules are NOT tested here)

`app/domain/models.py`
    class Level(StrEnum): EASY = "easy"; MEDIUM = "medium"; HARD = "hard"

`app/domain/levels.py` (new)
    class LevelRules                    frozen; the field read by these tests is `hint_limit: int`
                                        (the other parameters of plan 4.1 are free for B3/B4)
    LEVEL_RULES: Mapping[Level, LevelRules]     one entry per `Level`, read-only mapping
    IMPLEMENTED_LEVELS: frozenset[Level]        `frozenset({Level.EASY})` in B1+B2

The hint limit is 3 / 1 / 0 (Easy / Medium / Hard; S4-BR-11). `GET /api/levels`,
`LEVEL_NOT_AVAILABLE` and `INVALID_LEVEL` (S4-AC-21) are covered by the API tests of S4-T6.
"""

from __future__ import annotations

from typing import Any

import _interrogation_helpers as helpers
import pytest

from app.domain.models import Level

MODULE = "app.domain.levels"


@pytest.fixture
def levels() -> Any:
    return helpers.load(MODULE)


def need(module: Any, name: str) -> Any:
    if not hasattr(module, name):
        pytest.fail(f"{module.__name__}.{name} does not exist yet (Red phase)", pytrace=False)
    return getattr(module, name)


# ---------------------------------------------------------------------------
# Level
# ---------------------------------------------------------------------------
def test_s4_ac21_level_has_easy_medium_and_hard_in_that_order() -> None:
    assert [member.name for member in Level] == ["EASY", "MEDIUM", "HARD"]
    assert [member.value for member in Level] == ["easy", "medium", "hard"]


@pytest.mark.parametrize("value", ["easy", "medium", "hard"])
def test_s4_ac21_each_level_is_built_from_its_value(value: str) -> None:
    assert Level(value).value == value
    assert Level(value) == value  # StrEnum: the value is also the string


@pytest.mark.parametrize("value", ["", "Easy", "EASY", "expert", "normal", "1", "medio"])
def test_s4_ac21_a_value_that_is_not_a_level_is_rejected(value: str) -> None:
    with pytest.raises(ValueError):
        Level(value)


# ---------------------------------------------------------------------------
# LEVEL_RULES
# ---------------------------------------------------------------------------
def test_s4_ac24b_there_is_one_rule_per_level(levels: Any) -> None:
    rules = need(levels, "LEVEL_RULES")
    assert set(rules) == set(Level)
    assert len(rules) == 3


@pytest.mark.parametrize(
    ("level", "limit"),
    [(Level.EASY, 3), (Level.MEDIUM, 1), (Level.HARD, 0)],
)
def test_s4_ac24b_the_hint_limit_of_each_level(levels: Any, level: Level, limit: int) -> None:
    value = need(levels, "LEVEL_RULES")[level].hint_limit
    assert value == limit
    assert isinstance(value, int)
    assert not isinstance(value, bool)


def test_s4_ac24b_the_hard_level_has_no_hints_and_the_limit_never_grows_with_difficulty(
    levels: Any,
) -> None:
    rules = need(levels, "LEVEL_RULES")
    limits = [rules[level].hint_limit for level in (Level.EASY, Level.MEDIUM, Level.HARD)]
    assert limits == sorted(limits, reverse=True)
    assert rules[Level.HARD].hint_limit == 0


def test_s4_ac24b_the_rules_are_frozen(levels: Any) -> None:
    rules = need(levels, "LEVEL_RULES")
    for level in Level:
        before = rules[level].hint_limit
        with pytest.raises((AttributeError, TypeError, ValueError)):
            rules[level].hint_limit = before + 1
        assert rules[level].hint_limit == before


def test_s4_ac24b_the_table_is_read_only(levels: Any) -> None:
    rules = need(levels, "LEVEL_RULES")
    with pytest.raises(TypeError):
        rules[Level.EASY] = rules[Level.HARD]
    with pytest.raises(TypeError):
        del rules[Level.EASY]
    assert set(rules) == set(Level)
    assert rules[Level.EASY].hint_limit == 3
    assert not hasattr(rules, "clear")  # not a dict


# ---------------------------------------------------------------------------
# IMPLEMENTED_LEVELS
# ---------------------------------------------------------------------------
def test_s4_ac21_easy_medium_and_hard_are_implemented_in_b4(levels: Any) -> None:
    implemented = need(levels, "IMPLEMENTED_LEVELS")
    assert isinstance(implemented, frozenset)
    assert implemented == frozenset({Level.EASY, Level.MEDIUM, Level.HARD})


@pytest.mark.parametrize("level", list(Level))
def test_s4_ac21_every_level_is_implemented_in_b4(levels: Any, level: Level) -> None:
    assert level in need(levels, "IMPLEMENTED_LEVELS")


def test_s4_ac21_a_simulated_unimplemented_level_is_not_in_the_set(
    levels: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Coverage kept from B3 (`hard` not implemented): a level absent from the set is rejected."""
    monkeypatch.setattr(levels, "IMPLEMENTED_LEVELS", frozenset({Level.EASY, Level.MEDIUM}))
    assert Level.HARD not in levels.IMPLEMENTED_LEVELS
    assert levels.IMPLEMENTED_LEVELS <= set(levels.LEVEL_RULES)


def test_s4_ac21_every_implemented_level_has_rules(levels: Any) -> None:
    assert need(levels, "IMPLEMENTED_LEVELS") <= set(need(levels, "LEVEL_RULES"))
