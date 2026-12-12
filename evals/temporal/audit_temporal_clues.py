"""Issue #52 audit: no temporal clue in the declared alibi spans (S4-AC-42, S4-AC-43, S4-AC-45).

Deterministic: generates cases with `CaseFactsEngine` (no model, no network). It trains a
frequency table on seeds 0..999 and evaluates it on the RESERVED seeds 60000..60999, which
the implementation was never tuned on. Run from `backend/`:

    .venv/Scripts/python ../evals/temporal/audit_temporal_clues.py

Criteria approved by the director (12/12/2026): two-sample KS with alpha = 0.001 and an
accuracy <= chance + 0.07, with the chance of the analysed set (1/n). A non-significant
result does not prove that the distributions are equal.

"Remaining candidates after legitimate deductions": in Easy and Medium no testimony clears
a suspect, so they are all suspects; in Hard the honest pair that vouches for each other is
removed. Exit code 1 if any check fails.
"""

from __future__ import annotations

import collections
import importlib
import itertools
import math
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "backend"
sys.path[:0] = [str(BACKEND), str(BACKEND / "tests" / "unit")]

# Loaded after the path is set; the test helpers are independent of the validator.
h = importlib.import_module("_hard_engine_helpers")
Level = importlib.import_module("app.domain.models").Level
ENGINE = importlib.import_module("app.domain.facts_engine").CaseFactsEngine(
    catalog=importlib.import_module("app.domain.catalogs.easy_v1")
)
VALIDATOR = importlib.import_module("app.domain.coherence").CoherenceValidator()
TRAIN, AUDIT = range(1000), range(60000, 61000)
FEATS = ["duration", "start_disc", "end_disc", "mid_disc", "start_theft", "end_theft"]
OBSERVABLE = FEATS[:4]  # what a player can relate to the discovery hour
MARGIN, KS_C, BUCKET = 0.07, 1.949, 15


def features(case, suspect) -> dict[str, float]:
    iv = suspect.private.declared_alibi.interval
    disc, theft = case.discovery_minute, h.theft_minute(case)
    return {
        "duration": iv.end - iv.start,
        "start_disc": iv.start - disc,
        "end_disc": iv.end - disc,
        "mid_disc": (iv.start + iv.end) / 2 - disc,
        "start_theft": iv.start - theft,
        "end_theft": iv.end - theft,
    }


def honest_pair(case) -> set[str]:
    by_key = {s.public.key: s for s in case.suspects}
    for a, b in itertools.combinations(by_key, 2):
        same_place = (
            by_key[a].private.declared_alibi.location_key
            == by_key[b].private.declared_alibi.location_key
        )
        if same_place and h.companions_of(case, a) - {a} == {b} and h.companions_of(
            case, b
        ) - {b} == {a}:
            return {a, b}
    return set()


def rows(level, seeds: range, remaining: bool) -> list[list[tuple[dict, bool]]]:
    out = []
    for seed in seeds:
        case = ENGINE.generate(level=level, seed=seed)
        cleared = honest_pair(case) if remaining else set()
        out.append(
            [
                (features(case, s), s.public.key == case.solution.culprit_key)
                for s in case.suspects
                if s.public.key not in cleared
            ]
        )
    return out


def ks(a: list[float], b: list[float]) -> tuple[float, float]:
    a, b = sorted(a), sorted(b)
    i = j = 0
    d = 0.0
    for v in sorted(set(a + b)):
        while i < len(a) and a[i] <= v:
            i += 1
        while j < len(b) and b[j] <= v:
            j += 1
        d = max(d, abs(i / len(a) - j / len(b)))
    return d, KS_C * math.sqrt((len(a) + len(b)) / (len(a) * len(b)))


def hit_rate(test, score) -> float:
    hits = 0.0
    for row in test:
        scores = [score(f) for f, _ in row]
        best = max(scores)
        tops = [g for (_, g), s in zip(row, scores, strict=True) if s == best]
        hits += sum(tops) / len(tops)
    return hits / len(test)


def table_acc(train, test, names: list[str]) -> float:
    def key(f):
        return tuple(int(f[n] // BUCKET) for n in names)

    stats = collections.defaultdict(lambda: [0, 0])
    for row in train:
        for f, guilty in row:
            stats[key(f)][0] += guilty
            stats[key(f)][1] += 1
    return hit_rate(test, lambda f: (stats[key(f)][0] + 1) / (stats[key(f)][1] + 2))


def audit_group(level, remaining: bool, failures: list) -> None:
    train, test = rows(level, TRAIN, remaining), rows(level, AUDIT, remaining)
    n = len(test[0])
    chance = 1 / n
    limit = chance + MARGIN
    tag = f"{level.value} {'remaining' if remaining else 'all'}"
    print(f"== {tag} (n={n}, chance={chance:.3f}, limit={limit:.3f})")
    culprit = [f for r in test for f, g in r if g]
    others = [f for r in test for f, g in r if not g]
    for name in FEATS:
        d, crit = ks([f[name] for f in culprit], [f[name] for f in others])
        print(f"   KS {name:12s} D={d:.3f} crit={crit:.3f} {'OK' if d < crit else 'FAIL'}")
        if d >= crit:
            failures.append((tag, f"KS {name}", round(d, 3)))
    after_c = sum(f["end_disc"] > 0 for f in culprit) / len(culprit)
    after_o = sum(f["end_disc"] > 0 for f in others) / len(others)
    print(f"   ends after discovery: culprit {after_c:.3f} others {after_o:.3f}")
    accs = {name: table_acc(train, test, [name]) for name in FEATS}
    for k in (2, 3):
        for combo in itertools.combinations(OBSERVABLE, k):
            accs["+".join(combo)] = table_acc(train, test, list(combo))
    accs["all observable"] = table_acc(train, test, OBSERVABLE)
    accs["rule longest"] = hit_rate(test, lambda f: f["duration"])
    accs["rule latest end"] = hit_rate(test, lambda f: f["end_disc"])
    accs["rule earliest start"] = hit_rate(test, lambda f: -f["start_disc"])
    best = max(accs.items(), key=lambda kv: kv[1])
    over = {k: round(v, 3) for k, v in accs.items() if v > limit}
    print(f"   {len(accs)} table/rule checks; max {best[0]} = {best[1]:.3f}; over: {over or 'none'}")
    failures += [(tag, k, v) for k, v in over.items()]


def audit_level_rules(level, failures: list) -> None:
    leaks = rejected = unique = 0
    for seed in AUDIT:
        case = ENGINE.generate(level=level, seed=seed)
        arrive, leave = h.crime_window(case)
        secret = {arrive, leave, h.theft_minute(case)}
        spans = [s.private.declared_alibi.interval for s in case.suspects]
        leaks += any(iv.start in secret or iv.end in secret for iv in spans)
        rejected += not VALIDATOR.validate(case).ok
        unique += h.compatible_with_the_crime(case) == {case.solution.culprit_key}
    print(f"   AC-13 leaks {leaks}/1000; validator rejections {rejected}; unique {unique}/1000")
    if leaks or rejected or unique != len(AUDIT):
        failures.append((level.value, "AC-13/validator/uniqueness", (leaks, rejected, unique)))


def main() -> int:
    failures: list = []
    plan = ((Level.EASY, [False]), (Level.MEDIUM, [False]), (Level.HARD, [False, True]))
    for level, groups in plan:
        for remaining in groups:
            audit_group(level, remaining, failures)
        audit_level_rules(level, failures)
    print(f"\nFAILURES: {failures or 'none'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
