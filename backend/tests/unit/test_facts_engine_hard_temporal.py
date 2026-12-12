"""Red (B4, Issue #50): the declared franja of the Hard suspects must not betray the culprit.

DEFECT: the culprit draws its franja with `_draw_culprit_alibi` while the innocents (honest and
liars) use `(arrive - U(5,30), leave + U(5,30))`. Reading only the testimonies, the longest
franja among the three non-honest suspects points to the culprit in ~80 % of the cases.

PLANNED FIX (Hard only): the five suspects draw their franja with the same mechanism; for the
innocents that franja is also their exculpatory window.

Two seed sets are used: the original 0..999 and an independent one, 20000..20999.

Red seen on 12/12/2026: groups 1, 2 and 3 failed (17 tests; e.g. KS of the duration D = 0.59,
frequency-table accuracy 0.80); group 4 passed. Green with S4-D-23; the Hard hash in
`test_facts_engine_hard.py` was re-pinned after verifying it. Medium has the same defect and is
NOT required here (pending, independent fix). The KS samples pool the two liars of each case,
which share the discovery: they are not fully independent, which can only make a test fail
spuriously, never pass falsely.

Independent reading: only `_hard_engine_helpers` (no import of `coherence`).
"""

from __future__ import annotations

import math
from bisect import bisect_right
from collections import Counter
from typing import Any

import _hard_engine_helpers as h
import pytest

from app.domain.catalogs import easy_v1
from app.domain.facts_engine import CaseFactsEngine
from app.domain.models import CanonicalCase, EventKind, Level

ORIGINAL_SEEDS = range(1000)
INDEPENDENT_SEEDS = range(20000, 21000)
SET_NAMES = ("original", "independent")
KS_C = 1.949
BLOCK = 15
MAX_ACCURACY = 0.40
MAX_ENDING_GAP = 0.05
TOLERANCE = 0.06


@pytest.fixture(scope="module")
def original_cases() -> list[CanonicalCase]:
    engine = CaseFactsEngine(catalog=easy_v1)
    return [engine.generate(level=Level.HARD, seed=seed) for seed in ORIGINAL_SEEDS]


@pytest.fixture(scope="module")
def independent_cases() -> list[CanonicalCase]:
    engine = CaseFactsEngine(catalog=easy_v1)
    return [engine.generate(level=Level.HARD, seed=seed) for seed in INDEPENDENT_SEEDS]


def _cases(request: pytest.FixtureRequest, name: str) -> list[CanonicalCase]:
    return request.getfixturevalue(f"{name}_cases")


# ---------------------------------------------------------------------------
# Independent reading of the declared franja
# ---------------------------------------------------------------------------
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


def _non_honest_keys(case: CanonicalCase) -> list[str]:
    """The three suspects that do not form the mutual, consistent pair (the honest ones)."""
    people = h.by_key(case)
    companion = {k: next(iter(h.companions_of(case, k))) for k in people}
    pairs = [
        (a, b)
        for a, b in companion.items()
        if a < b
        and companion[b] == a
        and people[a].private.declared_alibi.location_key
        == people[b].private.declared_alibi.location_key
    ]
    assert len(pairs) == 1, pairs
    return [k for k in people if k not in pairs[0]]


# ---------------------------------------------------------------------------
# 1. Common mechanism: the same support for the five suspects
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("name", SET_NAMES)
def test_b4_the_five_suspects_declare_a_franja_with_the_culprit_support(
    request: pytest.FixtureRequest, name: str
) -> None:
    for index, case in enumerate(_cases(request, name)):
        theft = h.theft_minute(case)
        for key in h.by_key(case):
            start, end = _band(case, key)
            before, after = theft - start, end - theft
            assert 20 <= before <= 60, (name, index, key, before)
            assert 10 <= after <= 60, (name, index, key, after)
            assert abs(after - before) >= 30, (name, index, key, before, after)


@pytest.mark.parametrize("name", SET_NAMES)
def test_b4_the_declared_franja_of_each_innocent_is_its_exculpatory_window(
    request: pytest.FixtureRequest, name: str
) -> None:
    for case in _cases(request, name):
        for s in case.suspects:
            key = s.public.key
            if key == case.solution.culprit_key:
                continue
            (proof,) = h.exculpatory_for(case, key)
            assert s.private.declared_alibi.interval == proof.interval, (name, key)


# ---------------------------------------------------------------------------
# 2. Same distributions for the culprit and for the liars (two-sample KS by hand)
# ---------------------------------------------------------------------------
def _ks_statistic(first: list[int], second: list[int]) -> float:
    a, b = sorted(first), sorted(second)
    return max(
        abs(bisect_right(a, x) / len(a) - bisect_right(b, x) / len(b)) for x in set(a) | set(b)
    )


def _ks_critical(n: int, m: int) -> float:
    return KS_C * math.sqrt((n + m) / (n * m))


def _culprit_and_liar_samples(cases: list[CanonicalCase], feature: str) -> tuple[list, list]:
    culprit, liars = [], []
    for case in cases:
        culprit.append(_features(case, case.solution.culprit_key)[feature])
        liars.extend(_features(case, s.public.key)[feature] for s in h.liars_of(case))
    return culprit, liars


@pytest.mark.parametrize("name", SET_NAMES)
@pytest.mark.parametrize(
    "feature",
    [
        "duration",
        "start_minus_discovery",
        "end_minus_discovery",
        "mid_minus_discovery",
        "start_minus_theft",
        "end_minus_theft",
    ],
)
def test_b4_the_culprit_and_the_liars_share_the_distribution_of_each_temporal_feature(
    request: pytest.FixtureRequest, name: str, feature: str
) -> None:
    culprit, liars = _culprit_and_liar_samples(_cases(request, name), feature)
    d = _ks_statistic(culprit, liars)
    critical = _ks_critical(len(culprit), len(liars))
    assert d < critical, (name, feature, d, critical)


@pytest.mark.parametrize("name", SET_NAMES)
def test_b4_the_share_of_franjas_ending_after_the_discovery_is_alike_for_culprit_and_liars(
    request: pytest.FixtureRequest, name: str
) -> None:
    culprit, liars = _culprit_and_liar_samples(_cases(request, name), "end_minus_discovery")
    gap = abs(sum(v > 0 for v in culprit) / len(culprit) - sum(v > 0 for v in liars) / len(liars))
    assert gap < MAX_ENDING_GAP, (name, gap)


# ---------------------------------------------------------------------------
# 3. No systematic advantage from the temporal traits seen in the testimonies
# ---------------------------------------------------------------------------
def _trait(case: CanonicalCase, key: str) -> tuple[int, int, int]:
    f = _features(case, key)
    return (
        f["duration"] // BLOCK,
        f["start_minus_discovery"] // BLOCK,
        f["end_minus_discovery"] // BLOCK,
    )


def _train(cases: list[CanonicalCase]) -> tuple[Counter, Counter]:
    culprit: Counter = Counter()
    others: Counter = Counter()
    for case in cases:
        for key in _non_honest_keys(case):
            target = culprit if key == case.solution.culprit_key else others
            target[_trait(case, key)] += 1
    return culprit, others


def _credit(scores: dict[str, float], culprit: str) -> float:
    best = max(scores.values())
    top = [k for k, v in scores.items() if math.isclose(v, best)]
    return 1 / len(top) if culprit in top else 0.0


def _table_accuracy(train: list[CanonicalCase], test: list[CanonicalCase]) -> float:
    culprit, others = _train(train)
    n_culprit, n_others = sum(culprit.values()), sum(others.values())
    buckets = len(set(culprit) | set(others)) + 1
    total = 0.0
    for case in test:
        scores = {}
        for key in _non_honest_keys(case):
            t = _trait(case, key)
            p_culprit = (culprit[t] + 1) / (n_culprit + buckets)
            p_other = (others[t] + 1) / (n_others + buckets)
            scores[key] = p_culprit / p_other
        total += _credit(scores, case.solution.culprit_key)
    return total / len(test)


def _longest_rule_accuracy(cases: list[CanonicalCase]) -> float:
    total = 0.0
    for case in cases:
        scores = {k: float(_features(case, k)["duration"]) for k in _non_honest_keys(case)}
        total += _credit(scores, case.solution.culprit_key)
    return total / len(cases)


def test_b4_a_frequency_table_trained_on_the_original_seeds_does_not_find_the_culprit(
    original_cases: list[CanonicalCase], independent_cases: list[CanonicalCase]
) -> None:
    accuracy = _table_accuracy(original_cases, independent_cases)
    assert accuracy <= MAX_ACCURACY, accuracy


def test_i52_combined_temporal_traits_do_not_beat_chance_plus_margin(
    original_cases: list[CanonicalCase], independent_cases: list[CanonicalCase]
) -> None:
    """Issue #52: all the traits together (blocks of 15 min, midpoint included).

    Chance 1/3 among the 3 non-honest suspects (the honest pair is legitimately deduced) and
    1/5 among the whole set of 5.
    """
    names = tuple(_features(original_cases[0], original_cases[0].solution.culprit_key))
    for label, pick, chance in (
        ("three_non_honest", _non_honest_keys, 1 / 3),
        ("all_five", lambda case: list(h.by_key(case)), 1 / 5),
    ):
        culprit: Counter = Counter()
        others: Counter = Counter()
        for case in original_cases:
            for key in pick(case):
                target = culprit if key == case.solution.culprit_key else others
                target[tuple(_features(case, key)[n] // BLOCK for n in names)] += 1
        n_c, n_o = sum(culprit.values()), sum(others.values())
        buckets = len(set(culprit) | set(others)) + 1
        total = 0.0
        for case in independent_cases:
            scores = {}
            for key in pick(case):
                t = tuple(_features(case, key)[n] // BLOCK for n in names)
                p_culprit = (culprit[t] + 1) / (n_c + buckets)
                p_other = (others[t] + 1) / (n_o + buckets)
                scores[key] = p_culprit / p_other
            total += _credit(scores, case.solution.culprit_key)
        accuracy = total / len(independent_cases)
        assert accuracy <= chance + 0.07, (label, accuracy, chance)


@pytest.mark.parametrize("name", SET_NAMES)
def test_b4_the_longest_franja_rule_does_not_find_the_culprit(
    request: pytest.FixtureRequest, name: str
) -> None:
    accuracy = _longest_rule_accuracy(_cases(request, name))
    assert accuracy <= MAX_ACCURACY, (name, accuracy)


# ---------------------------------------------------------------------------
# 4. Non-regression, extended to the independent set only
# ---------------------------------------------------------------------------
def test_b4_the_solution_is_unique_in_the_independent_seeds(
    independent_cases: list[CanonicalCase],
) -> None:
    for index, case in enumerate(independent_cases):
        assert h.compatible_with_the_crime(case) == {case.solution.culprit_key}, index


def _companion_stats(cases: list[CanonicalCase]) -> dict[str, list[Any]]:
    stats: dict[str, list[Any]] = {
        "culprit_honest": [],
        "liar_honest": [],
        "culprit_times": [],
        "liar_times": [],
    }
    for case in cases:
        companion = {k: next(iter(h.companions_of(case, k))) for k in h.by_key(case)}
        times = Counter(companion.values())
        culprit = case.solution.culprit_key
        stats["culprit_times"].append(times[culprit])
        stats["culprit_honest"].append(h.kind_of_suspect(case, companion[culprit]) == "honest")
        for s in h.liars_of(case):
            stats["liar_times"].append(times[s.public.key])
            kind = h.kind_of_suspect(case, companion[s.public.key])
            stats["liar_honest"].append(kind == "honest")
    return stats


def _mean(values: list[Any]) -> float:
    return sum(values) / len(values)


def test_b4_the_companion_is_not_associated_with_guilt_in_the_independent_seeds(
    independent_cases: list[CanonicalCase],
) -> None:
    stats = _companion_stats(independent_cases)
    kind_gap = abs(_mean(stats["culprit_honest"]) - _mean(stats["liar_honest"]))
    times_gap = abs(_mean(stats["culprit_times"]) - _mean(stats["liar_times"]))
    assert kind_gap <= TOLERANCE, kind_gap
    assert times_gap <= TOLERANCE, times_gap

