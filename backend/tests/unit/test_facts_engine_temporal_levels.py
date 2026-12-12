"""Red (Issue #52): the declared franja must not betray the culprit in Easy and Medium.

DEFECT: Easy and Medium declare the culprit's franja centered on the theft (Easy) or displaced
(Medium) while the innocents use `(arrive - U(5,30), leave + U(5,30))`, so the testimonies alone
point to the culprit.

APPROVED FIX (12/12/2026, director): every suspect of every level declares a franja with
`_draw_culprit_alibi(rng, theft)` = [theft - before, theft + after], before in [20, 60], after in
[10, 60], |after - before| >= 30. The franja of an innocent is its exculpatory window. Versions:
EASY facts-engine-5, MEDIUM facts-engine-6, HARD facts-engine-7. Catalogs unchanged.

Seed sets: 0..999 and 20000..20999. 60000..60999 is RESERVED for the audit: never used here.

Chance level: Easy n = 3 and Medium n = 4 candidates. "Candidates left after the legitimate
deductions from the testimonies" = ALL the suspects in Easy and Medium (the deductions that
exist in Hard, the honest pair, do not exist here), so the chance is 1/n of the whole set.

Independent reading: only `_hard_engine_helpers` (no import of `coherence` in the franja tests;
the validator is imported only by the group "uniqueness and validator").
"""

from __future__ import annotations

import math
from bisect import bisect_right
from collections import Counter

import _hard_engine_helpers as h
import pytest

from app.domain.catalogs import easy_v1
from app.domain.coherence import CoherenceValidator
from app.domain.facts_engine import CaseFactsEngine
from app.domain.models import CanonicalCase, EventKind, Level

ORIGINAL_SEEDS = range(1000)
INDEPENDENT_SEEDS = range(20000, 21000)
SEED_SETS = {"original": ORIGINAL_SEEDS, "independent": INDEPENDENT_SEEDS}
SET_NAMES = tuple(SEED_SETS)
KS_C = 1.949
BLOCK = 15
MARGIN = 0.07
MAX_ENDING_GAP = 0.05
SIZE = {Level.EASY: 3, Level.MEDIUM: 4}
FEATURES = (
    "duration",
    "start_minus_discovery",
    "end_minus_discovery",
    "mid_minus_discovery",
    "start_minus_theft",
    "end_minus_theft",
)
EXPECTED_VERSION = {
    Level.EASY: "facts-engine-5",
    Level.MEDIUM: "facts-engine-6",
    Level.HARD: "facts-engine-7",
}
LEVEL_IDS = [Level.EASY, Level.MEDIUM]
ALL_LEVELS = [Level.EASY, Level.MEDIUM, Level.HARD]
AC13_SEEDS = 100


@pytest.fixture(scope="module")
def generated() -> dict[tuple[Level, str], list[CanonicalCase]]:
    """Lazy cache of the generated sets, one per (level, seed set), alive for the module."""
    return {}


def _cases(generated: dict, level: Level, name: str) -> list[CanonicalCase]:
    key = (level, name)
    if key not in generated:
        engine = CaseFactsEngine(catalog=easy_v1)
        generated[key] = [engine.generate(level=level, seed=s) for s in SEED_SETS[name]]
    return generated[key]


def _discovery_minute(case: CanonicalCase) -> int:
    found = [e.minute for e in case.solution.timeline.events if e.kind == EventKind.DISCOVERY]
    assert len(found) == 1 and found[0] is not None
    return found[0]


def _band(case: CanonicalCase, key: str) -> tuple[int, int]:
    interval = h.by_key(case)[key].private.declared_alibi.interval
    return interval.start, interval.end


def _features(case: CanonicalCase, key: str) -> dict[str, int]:
    start, end = _band(case, key)
    theft, found = h.theft_minute(case), _discovery_minute(case)
    return {
        "duration": end - start,
        "start_minus_discovery": start - found,
        "end_minus_discovery": end - found,
        "mid_minus_discovery": (start + end) // 2 - found,
        "start_minus_theft": start - theft,
        "end_minus_theft": end - theft,
    }


def _innocents(case: CanonicalCase) -> list[str]:
    return [k for k in h.by_key(case) if k != case.solution.culprit_key]


# ---------------------------------------------------------------------------
# a. Common support; the franja of an innocent is its exculpatory window
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("name", SET_NAMES)
@pytest.mark.parametrize("level", LEVEL_IDS)
def test_i52_every_suspect_declares_a_franja_with_the_common_support(
    generated: dict, level: Level, name: str
) -> None:
    for index, case in enumerate(_cases(generated, level, name)):
        theft = h.theft_minute(case)
        for key in h.by_key(case):
            start, end = _band(case, key)
            before, after = theft - start, end - theft
            assert 20 <= before <= 60, (level, name, index, key, before)
            assert 10 <= after <= 60, (level, name, index, key, after)
            assert abs(after - before) >= 30, (level, name, index, key, before, after)


@pytest.mark.parametrize("name", SET_NAMES)
@pytest.mark.parametrize("level", LEVEL_IDS)
def test_i52_the_franja_of_each_innocent_is_its_exculpatory_window(
    generated: dict, level: Level, name: str
) -> None:
    for case in _cases(generated, level, name):
        for s in case.suspects:
            key = s.public.key
            if key == case.solution.culprit_key:
                continue
            (proof,) = h.exculpatory_for(case, key)
            assert s.private.declared_alibi.interval == proof.interval, (level, name, key)


# ---------------------------------------------------------------------------
# b. Same distributions: culprit against innocents (two-sample KS by hand, alpha = 0.001)
# ---------------------------------------------------------------------------
def _ks_statistic(first: list[int], second: list[int]) -> float:
    a, b = sorted(first), sorted(second)
    return max(
        abs(bisect_right(a, x) / len(a) - bisect_right(b, x) / len(b)) for x in set(a) | set(b)
    )


def _samples(cases: list[CanonicalCase], feature: str) -> tuple[list[int], list[int]]:
    culprit, innocents = [], []
    for case in cases:
        culprit.append(_features(case, case.solution.culprit_key)[feature])
        innocents.extend(_features(case, k)[feature] for k in _innocents(case))
    return culprit, innocents


@pytest.mark.parametrize("name", SET_NAMES)
@pytest.mark.parametrize("level", LEVEL_IDS)
@pytest.mark.parametrize("feature", FEATURES)
def test_i52_culprit_and_innocents_share_the_distribution_of_each_temporal_feature(
    generated: dict, level: Level, name: str, feature: str
) -> None:
    culprit, innocents = _samples(_cases(generated, level, name), feature)
    n, m = len(culprit), len(innocents)
    critical = KS_C * math.sqrt((n + m) / (n * m))
    d = _ks_statistic(culprit, innocents)
    assert d < critical, (level, name, feature, d, critical)


@pytest.mark.parametrize("name", SET_NAMES)
@pytest.mark.parametrize("level", LEVEL_IDS)
def test_i52_the_share_of_franjas_ending_after_the_discovery_is_alike(
    generated: dict, level: Level, name: str
) -> None:
    culprit, innocents = _samples(_cases(generated, level, name), "end_minus_discovery")
    gap = abs(
        sum(v > 0 for v in culprit) / len(culprit) - sum(v > 0 for v in innocents) / len(innocents)
    )
    assert gap < MAX_ENDING_GAP, (level, name, gap)


# ---------------------------------------------------------------------------
# c. No advantage: frequency table trained on 0..999 and evaluated on 20000..20999
# ---------------------------------------------------------------------------
def _trait(case: CanonicalCase, key: str, names: tuple[str, ...]) -> tuple[int, ...]:
    f = _features(case, key)
    return tuple(f[n] // BLOCK for n in names)


def _credit(scores: dict[str, float], culprit: str) -> float:
    best = max(scores.values())
    top = [k for k, v in scores.items() if math.isclose(v, best)]
    return 1 / len(top) if culprit in top else 0.0


def _table_accuracy(
    train: list[CanonicalCase], test: list[CanonicalCase], names: tuple[str, ...]
) -> float:
    culprit: Counter = Counter()
    others: Counter = Counter()
    for case in train:
        for key in h.by_key(case):
            target = culprit if key == case.solution.culprit_key else others
            target[_trait(case, key, names)] += 1
    n_culprit, n_others = sum(culprit.values()), sum(others.values())
    buckets = len(set(culprit) | set(others)) + 1
    total = 0.0
    for case in test:
        scores = {}
        for key in h.by_key(case):
            t = _trait(case, key, names)
            p_culprit = (culprit[t] + 1) / (n_culprit + buckets)
            p_other = (others[t] + 1) / (n_others + buckets)
            scores[key] = p_culprit / p_other
        total += _credit(scores, case.solution.culprit_key)
    return total / len(test)


@pytest.mark.parametrize("level", LEVEL_IDS)
@pytest.mark.parametrize("feature", FEATURES)
def test_i52_a_table_on_a_single_temporal_trait_does_not_find_the_culprit(
    generated: dict, level: Level, feature: str
) -> None:
    train = _cases(generated, level, "original")
    test = _cases(generated, level, "independent")
    accuracy = _table_accuracy(train, test, (feature,))
    assert accuracy <= 1 / SIZE[level] + MARGIN, (level, feature, accuracy)


@pytest.mark.parametrize("level", LEVEL_IDS)
def test_i52_a_table_on_all_the_temporal_traits_together_does_not_find_the_culprit(
    generated: dict, level: Level
) -> None:
    train = _cases(generated, level, "original")
    test = _cases(generated, level, "independent")
    accuracy = _table_accuracy(train, test, FEATURES)
    assert accuracy <= 1 / SIZE[level] + MARGIN, (level, accuracy)


def _rule_accuracy(cases: list[CanonicalCase], rule: str) -> float:
    total = 0.0
    for case in cases:
        durations = {k: float(_features(case, k)["duration"]) for k in h.by_key(case)}
        if rule == "longest":
            scores = durations
        else:  # "the only franja of 60 min": guess it if unique, else any suspect
            exact = [k for k, v in durations.items() if v == 60]
            scores = {k: 1.0 if (k in exact or len(exact) != 1) else 0.0 for k in durations}
        total += _credit(scores, case.solution.culprit_key)
    return total / len(cases)


@pytest.mark.parametrize("name", SET_NAMES)
@pytest.mark.parametrize("rule", ["longest", "only_60"])
@pytest.mark.parametrize("level", LEVEL_IDS)
def test_i52_the_duration_rules_do_not_find_the_culprit(
    generated: dict, level: Level, rule: str, name: str
) -> None:
    accuracy = _rule_accuracy(_cases(generated, level, name), rule)
    assert accuracy <= 1 / SIZE[level] + MARGIN, (level, rule, name, accuracy)


# ---------------------------------------------------------------------------
# d. Unique solution (independent reading) and validator green
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("name", SET_NAMES)
@pytest.mark.parametrize("level", LEVEL_IDS)
def test_i52_the_solution_stays_unique_and_the_validator_approves(
    generated: dict, level: Level, name: str
) -> None:
    validator = CoherenceValidator()
    for index, case in enumerate(_cases(generated, level, name)):
        assert h.compatible_with_the_crime(case) == {case.solution.culprit_key}, (level, index)
        result = validator.validate(case)
        assert result.ok and result.violations == (), (level, name, index, result.violations)


# ---------------------------------------------------------------------------
# Versions and AC-13 (no extreme of a franja reveals the arrival, leaving or theft)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("level", ALL_LEVELS)
def test_i52_each_level_stores_its_new_engine_version(generated: dict, level: Level) -> None:
    cases = _cases(generated, level, "original")[:50]
    assert {c.engine_version for c in cases} == {EXPECTED_VERSION[level]}
    assert {c.catalog_version for c in cases} == {
        {Level.EASY: "easy-v2", Level.MEDIUM: "medium-v1", Level.HARD: "hard-v1"}[level]
    }


@pytest.mark.parametrize("name", SET_NAMES)
@pytest.mark.parametrize("level", ALL_LEVELS)
def test_i52_ac13_no_franja_extreme_equals_the_arrival_leaving_or_theft(
    generated: dict, level: Level, name: str
) -> None:
    for index, case in enumerate(_cases(generated, level, name)):
        arrive, leave = h.crime_window(case)
        secret = {arrive, leave, h.theft_minute(case)}
        for key in h.by_key(case):
            assert not set(_band(case, key)) & secret, (level, name, index, key)


@pytest.mark.parametrize("level", ALL_LEVELS)
def test_i52_ac13_the_secret_hours_never_appear_as_hhmm_in_any_declared_text(
    generated: dict, level: Level
) -> None:
    """Texts of the alibi and the secret of every suspect (the full context is in the group
    of `test_suspect_context.py`)."""
    for index, case in enumerate(_cases(generated, level, "original")[:AC13_SEEDS]):
        arrive, leave = h.crime_window(case)
        labels = {h.clock(m) for m in (arrive, leave, h.theft_minute(case))}
        for s in case.suspects:
            text = f"{s.private.declared_alibi.base_text} {s.private.secret}"
            assert not {c for c in labels if c in text}, (level, index, s.public.key)
