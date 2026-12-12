"""S4-T16 (Red; B4, Issue #50): tests of the Hard facts engine (`facts-engine-4`, `hard-v1`).

Spec refs: S4-R-15, S4-R-16, S4-R-32, S4-R-34, S4-R-35, S4-R-36, S4-BR-10, S4-BR-12;
S4-AC-16, S4-AC-18, S4-AC-35, S4-AC-39, S4-AC-40; plan 6.1, 6.3, 6.6 and 6.7.

ASSUMED API (fixed by plan 6.3)

    from app.domain import facts_engine
    facts_engine.HARD_ENGINE_VERSION == "facts-engine-4"
    CaseFactsEngine(*, catalog, medium_catalog=medium_v1, hard_catalog=hard_v1)
    CaseFactsEngine(catalog=easy_v1).generate(level=Level.HARD, seed=n) -> CanonicalCase

Red seen before the Green: `generate(level=Level.HARD, ...)` raised `ValueError`. After the
Green the orchestrator measured the SHA-256 of the 1.000 Hard seeds (Python 3.13.3) and pinned
it in `HARD_FACTS_SHA256`.

Regression of Easy and Medium is NOT duplicated here. It is pinned by
`test_facts_engine_medium.py` (Easy, fdc034c2...8406) and `test_facts_engine_medium_hash.py`
(Medium, 1efbbdd9...7afe55).

AC-39 is checked with `_hard_engine_helpers` (no import of `coherence` for the uniqueness
check): subjects are read from the evidence text and contrasted with `subject_key`. The
validator is used only in the test that asserts it approves the 1.000 cases and in the one that
rejects a centered alibi.
"""

from __future__ import annotations

import asyncio
import hashlib
from collections import Counter
from typing import Any

import _hard_engine_helpers as h
import pytest

from app.domain import facts_engine as engine_module
from app.domain.catalogs import easy_v1, hard_v1
from app.domain.coherence import CoherenceValidator
from app.domain.facts_engine import CaseFactsEngine
from app.domain.generation_policy import FailureKind, GenerationFailed, GenerationPolicy
from app.domain.models import (
    CanonicalCase,
    EventKind,
    EvidenceKind,
    Interval,
    Level,
    Stance,
    normalize_text,
)

SEEDS = range(1000)
DETERMINISM_SEEDS = (0, 1, 7, 42, 99, 123, 500, 998, 999)
# Sustituido el 12/12/2026, Issue #52, versión anterior (facts-engine-4).
HARD_FACTS_SUPERSEDED_SHA256 = "96a828e093fd0acab81b1068a7230f59680867fea0db90808439fc4562a485de"
# Fijado el 12/12/2026 (Issue #52) tras la auditoria con semillas reservadas 60000..60999.
HARD_FACTS_SHA256 = "a105ce1a1b225a91944f97c01d563511990f48e6913721f8a03f89baa99139ed"
TOLERANCE = 0.06
MAX_ALIBI_CHARS = 140
MAX_FACT_CHARS = 120
ALL_EVASIVE_COMBINATIONS = {
    ("culprit", "honest"),
    ("culprit", "liar"),
    ("honest", "honest"),
    ("honest", "liar"),
    ("liar", "liar"),
}


@pytest.fixture(scope="module")
def hard_cases() -> list[CanonicalCase]:
    engine = CaseFactsEngine(catalog=easy_v1)
    return [engine.generate(level=Level.HARD, seed=seed) for seed in SEEDS]


@pytest.fixture(scope="module")
def hard_results(hard_cases: list[CanonicalCase]) -> list:
    validator = CoherenceValidator()
    return [validator.validate(case) for case in hard_cases]


def _places(case: CanonicalCase) -> dict[str, list[Any]]:
    grouped: dict[str, list[Any]] = {loc.key: [] for loc in case.locations}
    for e in case.evidence:
        grouped[e.location_key].append(e)
    return grouped


def _proof_of(case: CanonicalCase, key: str) -> Any:
    found = h.exculpatory_for(case, key)
    assert len(found) == 1, (key, found)
    return found[0]


# ---------------------------------------------------------------------------
# S4-AC-18 / S4-R-16: versions and determinism
# ---------------------------------------------------------------------------
def test_s4_ac18_hard_stores_its_own_engine_and_catalog_versions(
    hard_cases: list[CanonicalCase],
) -> None:
    assert getattr(engine_module, "HARD_ENGINE_VERSION", None) == "facts-engine-7"
    assert hard_v1.CATALOG_VERSION == "hard-v1"
    assert {c.engine_version for c in hard_cases} == {"facts-engine-7"}  # was -4 (Issue #52)
    assert {c.catalog_version for c in hard_cases} == {"hard-v1"}
    assert {c.level for c in hard_cases} == {Level.HARD}
    assert engine_module.ENGINE_VERSION == "facts-engine-5"


@pytest.mark.parametrize("seed", DETERMINISM_SEEDS)
def test_s4_ac18_the_same_seed_and_level_give_the_same_hard_case(seed: int) -> None:
    first = CaseFactsEngine(catalog=easy_v1).generate(level=Level.HARD, seed=seed)
    second = CaseFactsEngine(catalog=easy_v1).generate(level=Level.HARD, seed=seed)
    assert first == second
    assert first.model_dump_json() == second.model_dump_json()


def test_s4_ac18_the_module_cases_match_a_fresh_generation_and_seeds_differ(
    hard_cases: list[CanonicalCase],
) -> None:
    engine = CaseFactsEngine(catalog=easy_v1)
    for seed in DETERMINISM_SEEDS:
        assert engine.generate(level=Level.HARD, seed=seed) == hard_cases[seed]
    assert len({c.model_dump_json() for c in hard_cases}) > 900


def test_s4_ac18_an_explicit_hard_catalog_changes_no_level() -> None:
    plain = CaseFactsEngine(catalog=easy_v1)
    explicit = CaseFactsEngine(catalog=easy_v1, hard_catalog=hard_v1)
    for level in (Level.EASY, Level.MEDIUM, Level.HARD):
        for seed in DETERMINISM_SEEDS:
            assert explicit.generate(level=level, seed=seed) == plain.generate(
                level=level, seed=seed
            )


def test_s4_ac18_the_facts_of_hard_for_1000_seeds_match_the_pinned_hash(
    hard_cases: list[CanonicalCase],
) -> None:
    """HARD_FACTS_SHA256 was measured after the Green of S4-D-23 (12/12/2026)."""
    payload = "\n".join(case.model_dump_json() for case in hard_cases)
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    assert digest == HARD_FACTS_SHA256


# ---------------------------------------------------------------------------
# S4-AC-16: parameters of spec section 6
# ---------------------------------------------------------------------------
def test_s4_ac16_hard_has_five_suspects_with_distinct_trades_and_four_places(
    hard_cases: list[CanonicalCase],
) -> None:
    for seed, case in enumerate(hard_cases):
        assert len(case.suspects) == 5, seed
        assert len(case.locations) == 4, seed
        keys = [s.public.key for s in case.suspects]
        assert len(set(keys)) == 5, seed
        assert case.solution.culprit_key in keys, seed
        assert len({normalize_text(s.public.role) for s in case.suspects}) == 5, seed
        assert len({s.public.name for s in case.suspects}) == 5, seed
        assert case.victim.name not in {s.public.name for s in case.suspects}, seed


def test_s4_ac16_hard_has_eight_evidence_items_two_per_place(
    hard_cases: list[CanonicalCase],
) -> None:
    for seed, case in enumerate(hard_cases):
        assert len(case.evidence) == 8, seed
        assert len({e.key for e in case.evidence}) == 8, seed
        assert {len(v) for v in _places(case).values()} == {2}, seed


def test_s4_ac16_hard_has_three_incriminating_four_exculpatory_and_one_neutral_distractor(
    hard_cases: list[CanonicalCase],
) -> None:
    for seed, case in enumerate(hard_cases):
        culprit = case.solution.culprit_key
        stances = Counter(e.stance for e in case.evidence)
        assert stances == {Stance.INCRIMINATING: 3, Stance.EXCULPATORY: 4, Stance.NEUTRAL: 1}, seed
        assert {e.subject_key for e in case.evidence if e.stance == Stance.INCRIMINATING} == {
            culprit
        }, seed
        innocents = {s.public.key for s in case.suspects} - {culprit}
        assert sorted(
            e.subject_key for e in case.evidence if e.stance == Stance.EXCULPATORY
        ) == sorted(innocents), seed
        (distractor,) = [e for e in case.evidence if e.kind == EvidenceKind.DISTRACTOR]
        assert distractor.stance == Stance.NEUTRAL, seed
        assert distractor.minute is None and distractor.interval is None, seed


def test_s4_ac16_hard_evidence_layout_follows_the_plan(
    hard_cases: list[CanonicalCase],
) -> None:
    for seed, case in enumerate(hard_cases):
        culprit = case.solution.culprit_key
        liars, honest = h.liars_of(case), h.honest_of(case)
        assert len(liars) == 2 and len(honest) == 2, seed
        places = _places(case)
        assert case.motive_location_key != case.scene_key, seed

        scene = {(e.kind, e.subject_key) for e in places[case.scene_key]}
        assert scene == {
            (EvidenceKind.PRESENCE, culprit),
            (EvidenceKind.METHOD_TRACE, culprit),
        }, seed

        (liar_m,) = [s for s in liars if h.real_places(s) == {case.motive_location_key}]
        motive = {(e.kind, e.subject_key) for e in places[case.motive_location_key]}
        assert motive == {
            (EvidenceKind.MOTIVE, culprit),
            (EvidenceKind.ALIBI_PROOF, liar_m.public.key),
        }, seed

        (liar_b,) = [s for s in liars if s is not liar_m]
        (place_a,) = {next(iter(h.real_places(s))) for s in honest}
        (place_b,) = h.real_places(liar_b)
        assert len({case.scene_key, case.motive_location_key, place_a, place_b}) == 4, seed
        assert {(e.kind, e.subject_key) for e in places[place_a]} == {
            (EvidenceKind.ALIBI_PROOF, s.public.key) for s in honest
        }, seed
        at_b = places[place_b]
        assert {e.kind for e in at_b} == {EvidenceKind.ALIBI_PROOF, EvidenceKind.DISTRACTOR}, seed
        (proof_b,) = [e for e in at_b if e.kind == EvidenceKind.ALIBI_PROOF]
        assert proof_b.subject_key == liar_b.public.key, seed


def test_s4_ac16_the_distractor_subject_varies_over_the_three_kinds_of_suspect(
    hard_cases: list[CanonicalCase],
) -> None:
    kinds = set()
    for case in hard_cases:
        (distractor,) = [e for e in case.evidence if e.kind == EvidenceKind.DISTRACTOR]
        kinds.add(h.kind_of_suspect(case, distractor.subject_key))
    assert kinds == {"culprit", "liar", "honest"}


def test_s4_ac16_the_timeline_has_eight_events_three_plus_four_plus_one(
    hard_cases: list[CanonicalCase],
) -> None:
    for seed, case in enumerate(hard_cases):
        culprit = case.solution.culprit_key
        events = case.solution.timeline.events
        assert len(events) == 8, seed
        assert Counter(e.kind for e in events) == {
            EventKind.ARRIVE: 1,
            EventKind.THEFT: 1,
            EventKind.LEAVE: 1,
            EventKind.STAY: 4,
            EventKind.DISCOVERY: 1,
        }, seed
        stays = {e.actor_key: e.location_key for e in events if e.kind == EventKind.STAY}
        people = h.by_key(case)
        assert set(stays) == set(people) - {culprit}, seed
        for key, place in stays.items():
            assert h.real_places(people[key]) == {place}, seed
        assert {e.actor_key for e in events if e.kind != EventKind.STAY} <= {culprit, None}, seed


def test_s4_ac16_the_coherence_validator_approves_1000_hard_cases(
    hard_results: list,
) -> None:
    failed = {i: [v.code for v in r.violations] for i, r in enumerate(hard_results) if not r.ok}
    assert failed == {}


# ---------------------------------------------------------------------------
# S4-AC-16: indirect evidence (exactly 2, identified by trade only)
# ---------------------------------------------------------------------------
def test_s4_ac16_exactly_two_indirect_items_the_trace_and_one_exculpatory(
    hard_cases: list[CanonicalCase],
) -> None:
    role_template_ids = {t.id for t in hard_v1.EXCULPATORY_ROLE_TEMPLATES}
    for seed, case in enumerate(hard_cases):
        indirect = [e for e in case.evidence if e.directness == "indirect"]
        assert len(indirect) == 2, seed
        assert {(e.kind, e.stance) for e in indirect} == {
            (EvidenceKind.METHOD_TRACE, Stance.INCRIMINATING),
            (EvidenceKind.ALIBI_PROOF, Stance.EXCULPATORY),
        }, seed
        trace = next(e for e in indirect if e.kind == EvidenceKind.METHOD_TRACE)
        proof = next(e for e in indirect if e.kind == EvidenceKind.ALIBI_PROOF)
        assert trace.subject_key == case.solution.culprit_key, seed
        assert proof.subject_key != case.solution.culprit_key, seed
        assert proof.template_id in role_template_ids, seed
        assert {e.directness for e in case.evidence if e not in indirect} == {"direct"}, seed


def test_s4_ac16_each_indirect_item_names_nobody_and_its_trade_identifies_one_suspect(
    hard_cases: list[CanonicalCase],
) -> None:
    for seed, case in enumerate(hard_cases):
        name_words = {
            word for s in case.suspects for word in normalize_text(s.public.name).split()
        }
        for e in (x for x in case.evidence if x.directness == "indirect"):
            assert e.mentions == (), (seed, e.key)
            assert h.named_keys(case, e.base_text) == set(), (seed, e.key)
            words = set(normalize_text(e.base_text).replace(".", " ").replace(",", " ").split())
            assert not words & name_words, (seed, e.key)
            assert h.identified_keys(case, e.base_text) == {e.subject_key}, (seed, e.key)


def test_s4_ac16_the_indirect_exculpatory_subject_is_drawn_among_honest_and_liars(
    hard_cases: list[CanonicalCase],
) -> None:
    kinds = set()
    for case in hard_cases:
        proof = next(
            e
            for e in case.evidence
            if e.directness == "indirect" and e.stance == Stance.EXCULPATORY
        )
        kinds.add(h.kind_of_suspect(case, proof.subject_key))
    assert kinds == {"liar", "honest"}


# ---------------------------------------------------------------------------
# S4-R-36 / S4-AC-16: two evasive suspects, independent of guilt
# ---------------------------------------------------------------------------
def test_s4_r36_exactly_two_suspects_are_evasive(hard_cases: list[CanonicalCase]) -> None:
    for seed, case in enumerate(hard_cases):
        assert sum(not s.private.cooperative for s in case.suspects) == 2, seed


def test_s4_r36_the_evasive_pair_covers_every_combination_of_guilt_and_lie(
    hard_cases: list[CanonicalCase],
) -> None:
    combinations = set()
    culprit_evasive = culprit_cooperative = 0
    for case in hard_cases:
        evasive = [s.public.key for s in case.suspects if not s.private.cooperative]
        combinations.add(tuple(sorted(h.kind_of_suspect(case, k) for k in evasive)))
        if case.solution.culprit_key in evasive:
            culprit_evasive += 1
        else:
            culprit_cooperative += 1
    assert combinations == ALL_EVASIVE_COMBINATIONS
    assert culprit_evasive > 0 and culprit_cooperative > 0


# ---------------------------------------------------------------------------
# S4-R-34 / S4-BR-10: two lying innocents
# ---------------------------------------------------------------------------
def test_s4_r34_there_are_exactly_two_lying_innocents_and_never_the_culprit(
    hard_cases: list[CanonicalCase],
) -> None:
    for seed, case in enumerate(hard_cases):
        liars = h.liars_of(case)
        assert len(liars) == 2, seed
        assert case.solution.culprit_key not in {s.public.key for s in liars}, seed


def test_s4_r34_the_liars_are_really_at_the_motive_place_and_at_the_remaining_one(
    hard_cases: list[CanonicalCase],
) -> None:
    for seed, case in enumerate(hard_cases):
        real = [next(iter(h.real_places(s))) for s in h.liars_of(case)]
        assert case.motive_location_key in real, seed
        assert len(set(real)) == 2, seed
        for s in h.liars_of(case):
            assert len(s.private.whereabouts) == 1, seed
            assert case.scene_key not in h.real_places(s), seed


def test_s4_r34_a_the_interval_declared_by_a_liar_is_that_of_his_exculpatory_evidence(
    hard_cases: list[CanonicalCase],
) -> None:
    for seed, case in enumerate(hard_cases):
        for s in h.liars_of(case):
            proof = _proof_of(case, s.public.key)
            assert s.private.declared_alibi.interval == proof.interval, seed
            assert s.private.whereabouts[0][1] == proof.interval, seed
            assert h.real_places(s) == {proof.location_key}, seed


def test_s4_r34_b_c_a_liar_never_declares_the_scene_and_does_not_reveal_the_theft_hour(
    hard_cases: list[CanonicalCase],
) -> None:
    for seed, case in enumerate(hard_cases):
        theft = h.theft_minute(case)
        for s in h.liars_of(case):
            claim = s.private.declared_alibi
            assert claim.location_key != case.scene_key, seed
            assert claim.location_key in {loc.key for loc in case.locations}, seed
            assert theft not in (claim.interval.start, claim.interval.end), seed
            assert h.clock(theft) not in claim.base_text, seed
            assert h.clock(theft) not in s.private.authorized_facts[1], seed


def test_s4_r34_d_a_liar_may_declare_the_motive_place_in_some_seed(
    hard_cases: list[CanonicalCase],
) -> None:
    assert any(
        s.private.declared_alibi.location_key == c.motive_location_key
        for c in hard_cases
        for s in h.liars_of(c)
    )


def test_s4_br10_the_liars_declared_places_vary_across_seeds(
    hard_cases: list[CanonicalCase],
) -> None:
    declared_kinds = set()
    for case in hard_cases:
        for s in h.liars_of(case):
            declared = s.private.declared_alibi.location_key
            declared_kinds.add(declared == case.motive_location_key)
    assert declared_kinds == {True, False}


# ---------------------------------------------------------------------------
# S4-R-32 / S4-AC-35: alibi of the culprit displaced from the theft minute (V-q8)
# ---------------------------------------------------------------------------
def _displacement(case: CanonicalCase) -> float:
    claim = h.by_key(case)[case.solution.culprit_key].private.declared_alibi
    return (claim.interval.start + claim.interval.end) / 2 - h.theft_minute(case)


def test_s4_ac35_the_culprit_alibi_is_displaced_at_least_15_minutes_from_the_theft(
    hard_cases: list[CanonicalCase],
) -> None:
    for seed, case in enumerate(hard_cases):
        assert abs(_displacement(case)) >= 15, seed


def test_s4_ac35_the_culprit_alibi_covers_the_window_and_neither_end_is_the_theft(
    hard_cases: list[CanonicalCase],
) -> None:
    for seed, case in enumerate(hard_cases):
        theft = h.theft_minute(case)
        arrive, leave = h.crime_window(case)
        claim = h.by_key(case)[case.solution.culprit_key].private.declared_alibi
        assert claim.interval.start <= arrive and claim.interval.end >= leave, seed
        assert theft not in (claim.interval.start, claim.interval.end), seed
        assert claim.location_key != case.scene_key, seed


def test_s4_ac35_the_displacement_takes_both_signs_and_at_least_three_distinct_values(
    hard_cases: list[CanonicalCase],
) -> None:
    values = {_displacement(case) for case in hard_cases}
    assert any(v > 0 for v in values)
    assert any(v < 0 for v in values)
    assert len(values) >= 3


def test_s4_ac35_the_culprit_is_really_at_the_scene_during_the_window(
    hard_cases: list[CanonicalCase],
) -> None:
    for seed, case in enumerate(hard_cases):
        culprit = h.by_key(case)[case.solution.culprit_key]
        arrive, leave = h.crime_window(case)
        assert culprit.private.whereabouts == (
            (case.scene_key, Interval(start=arrive, end=leave)),
        ), seed


class _NeverCalledWriter:
    def __init__(self) -> None:
        self.calls = 0

    async def narrate(self, case: Any, **kwargs: Any) -> Any:
        self.calls += 1
        raise AssertionError("the AI must not be called when the facts are rejected")


class _ZeroClock:
    def monotonic(self) -> float:
        return 0.0


def _with_centered_culprit_alibi(case: CanonicalCase) -> CanonicalCase:
    theft = h.theft_minute(case)
    suspects = []
    for s in case.suspects:
        if s.public.key == case.solution.culprit_key:
            claim = s.private.declared_alibi.model_copy(
                update={"interval": Interval(start=theft - 30, end=theft + 30)}
            )
            private = s.private.model_copy(update={"declared_alibi": claim})
            s = s.model_copy(update={"private": private})
        suspects.append(s)
    return case.model_copy(update={"suspects": tuple(suspects)})


def test_s4_ac35_a_hard_case_with_a_centered_alibi_fails_as_r21_without_calling_the_ai(
    hard_cases: list[CanonicalCase],
) -> None:
    centered = _with_centered_culprit_alibi(hard_cases[0])
    assert "V-q8" in {v.code for v in CoherenceValidator().validate(centered).violations}

    writer = _NeverCalledWriter()
    policy = GenerationPolicy(writer=writer, clock=_ZeroClock())  # type: ignore[arg-type]
    with pytest.raises(GenerationFailed) as raised:
        asyncio.run(policy.generate(centered, narrative_seed=1))
    assert raised.value.kind == FailureKind.FACTS
    assert writer.calls == 0


# ---------------------------------------------------------------------------
# S4-R-35 / S4-AC-40 (a)-(c): companions, per seed
# ---------------------------------------------------------------------------
def test_s4_ac40_a_the_five_suspects_name_another_suspect_by_public_name(
    hard_cases: list[CanonicalCase],
) -> None:
    for seed, case in enumerate(hard_cases):
        for key, s in h.by_key(case).items():
            named = h.companions_of(case, key)
            assert len(named) == 1 and key not in named, (seed, key, named)
            assert h.named_keys(case, s.private.authorized_facts[1]) == named, (seed, key)


def test_s4_ac40_a_the_alibi_text_and_the_authorized_fact_carry_declared_place_and_slot(
    hard_cases: list[CanonicalCase],
) -> None:
    for seed, case in enumerate(hard_cases):
        people = h.by_key(case)
        for key, s in people.items():
            claim = s.private.declared_alibi
            (other,) = h.companions_of(case, key)
            place = h.place_in_text(case, claim.location_key)
            start, end = h.clock(claim.interval.start), h.clock(claim.interval.end)
            assert h.has_phrase(claim.base_text, place), (seed, key)
            assert start in claim.base_text and end in claim.base_text, (seed, key)
            assert s.private.authorized_facts[1] == (
                f"Declara haber estado en {place} con {people[other].public.name} "
                f"entre las {start} y las {end}."
            ), (seed, key)


def test_s4_ac40_b_the_two_honest_innocents_were_together_and_name_each_other(
    hard_cases: list[CanonicalCase],
) -> None:
    for seed, case in enumerate(hard_cases):
        first, second = h.honest_of(case)
        a, b = first.public.key, second.public.key
        assert h.companions_of(case, a) == {b}, seed
        assert h.companions_of(case, b) == {a}, seed
        place_a = first.private.declared_alibi.location_key
        assert second.private.declared_alibi.location_key == place_a, seed
        for s in (first, second):
            proof = _proof_of(case, s.public.key)
            assert h.real_places(s) == {place_a}, seed
            assert proof.location_key == place_a, seed
            assert s.private.declared_alibi.interval == proof.interval, seed
            assert s.private.whereabouts[0][1] == proof.interval, seed
        assert place_a not in (case.scene_key, case.motive_location_key), seed


def test_s4_ac40_c_the_culprit_and_each_liar_declare_a_place_other_than_their_companions(
    hard_cases: list[CanonicalCase],
) -> None:
    for seed, case in enumerate(hard_cases):
        people = h.by_key(case)
        liars = [s.public.key for s in h.liars_of(case)]
        for key in (case.solution.culprit_key, *liars):
            (other,) = h.companions_of(case, key)
            mine = people[key].private.declared_alibi
            theirs = people[other].private.declared_alibi
            assert mine.location_key != theirs.location_key, (seed, key)
            assert mine.interval.start < theirs.interval.end, (seed, key)
            assert theirs.interval.start < mine.interval.end, (seed, key)


def test_s4_ac40_c_there_is_at_least_one_contradictory_pair(
    hard_cases: list[CanonicalCase],
) -> None:
    for seed, case in enumerate(hard_cases):
        assert h.contradictory_pairs(case) >= 1, seed


# ---------------------------------------------------------------------------
# S4-AC-40 (d): no structural association separates the culprit from the liars
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def naming(hard_cases: list[CanonicalCase]) -> dict[str, Any]:
    stats: dict[str, Any] = {
        "culprit_honest": [],
        "liar_honest": [],
        "culprit_times": [],
        "liar_times": [],
        "culprit_companion_kinds": set(),
        "liar_companion_kinds": set(),
    }
    for case in hard_cases:
        companion = {key: next(iter(h.companions_of(case, key))) for key in h.by_key(case)}
        times = Counter(companion.values())
        culprit = case.solution.culprit_key
        stats["culprit_times"].append(times[culprit])
        kind = h.kind_of_suspect(case, companion[culprit])
        stats["culprit_companion_kinds"].add(kind)
        stats["culprit_honest"].append(kind == "honest")
        for s in h.liars_of(case):
            stats["liar_times"].append(times[s.public.key])
            kind = h.kind_of_suspect(case, companion[s.public.key])
            stats["liar_companion_kinds"].add(kind)
            stats["liar_honest"].append(kind == "honest")
    return stats


def test_s4_ac40_d_the_companion_of_the_non_honest_is_drawn_among_honest_and_not_honest(
    naming: dict[str, Any],
) -> None:
    assert naming["culprit_companion_kinds"] == {"honest", "liar"}
    assert naming["liar_companion_kinds"] == {"honest", "culprit", "liar"}


def test_s4_ac40_d_no_role_is_exclusively_nameable(naming: dict[str, Any]) -> None:
    assert max(naming["culprit_times"]) > 0, "the culprit is named in some seed"
    assert min(naming["culprit_times"]) == 0, "the culprit is also unnamed in some seed"
    assert max(naming["liar_times"]) > 0 and min(naming["liar_times"]) == 0


def test_s4_ac40_d_honest_innocents_are_always_named_by_each_other(
    hard_cases: list[CanonicalCase],
) -> None:
    for case in hard_cases:
        for s in h.honest_of(case):
            assert any(
                s.public.key in h.companions_of(case, other) for other in h.by_key(case)
            )


def _mean(values: list) -> float:
    return sum(values) / len(values)


def test_s4_ac40_d_the_kind_of_companion_is_distributed_alike_for_culprit_and_liars(
    naming: dict[str, Any],
) -> None:
    gap = abs(_mean(naming["culprit_honest"]) - _mean(naming["liar_honest"]))
    assert gap <= TOLERANCE, gap


def test_s4_ac40_d_the_number_of_times_named_is_distributed_alike_for_culprit_and_liars(
    naming: dict[str, Any],
) -> None:
    gap = abs(_mean(naming["culprit_times"]) - _mean(naming["liar_times"]))
    assert gap <= TOLERANCE, gap


# ---------------------------------------------------------------------------
# S4-AC-39: unique solution, checked independently of the validator
# ---------------------------------------------------------------------------
def test_s4_ac39_the_subject_of_each_non_distractor_item_is_read_from_its_text(
    hard_cases: list[CanonicalCase],
) -> None:
    for seed, case in enumerate(hard_cases):
        for e in case.evidence:
            if e.kind == EvidenceKind.DISTRACTOR:
                continue
            assert h.identified_keys(case, e.base_text) == {e.subject_key}, (seed, e.key)


def test_s4_ac39_only_the_culprit_is_compatible_with_all_the_public_evidence(
    hard_cases: list[CanonicalCase],
) -> None:
    for seed, case in enumerate(hard_cases):
        assert h.compatible_with_the_crime(case) == {case.solution.culprit_key}, seed


def test_s4_ac39_each_innocent_is_cleared_by_an_exculpatory_item_over_the_whole_window(
    hard_cases: list[CanonicalCase],
) -> None:
    for seed, case in enumerate(hard_cases):
        arrive, leave = h.crime_window(case)
        minute = h.presence_minute(case)
        assert arrive <= minute <= leave, seed
        for s in case.suspects:
            key = s.public.key
            if key == case.solution.culprit_key:
                assert not h.clears_by_text(case, key, minute), seed
                continue
            assert h.clears_by_text(case, key, minute), (seed, key)
            proof = _proof_of(case, key)
            assert proof.location_key != case.scene_key, (seed, key)
            assert proof.interval.start <= arrive and proof.interval.end >= leave, (seed, key)
            assert not h.linked_by_text(case, key), (seed, key)


def test_s4_ac39_the_liars_are_cleared_by_their_evidence_not_by_their_declaration(
    hard_cases: list[CanonicalCase],
) -> None:
    for seed, case in enumerate(hard_cases):
        minute = h.presence_minute(case)
        for s in h.liars_of(case):
            key = s.public.key
            claim = s.private.declared_alibi
            proof = _proof_of(case, key)
            assert h.clears_by_text(case, key, minute), (seed, key)
            assert proof.location_key != claim.location_key, (seed, key)
            assert proof.location_key in h.real_places(s), (seed, key)


def test_s4_ac39_the_culprit_declared_alibi_is_contradicted_by_the_presence(
    hard_cases: list[CanonicalCase],
) -> None:
    for seed, case in enumerate(hard_cases):
        claim = h.by_key(case)[case.solution.culprit_key].private.declared_alibi
        minute = h.presence_minute(case)
        assert claim.location_key != case.scene_key, seed
        assert claim.interval.start <= minute <= claim.interval.end, seed


# ---------------------------------------------------------------------------
# Plan 6.6: bounds of the worst-case context are derived from the engine
# ---------------------------------------------------------------------------
def test_s4_t17_bounds_the_alibi_text_is_at_most_140_chars_and_each_fact_at_most_120(
    hard_cases: list[CanonicalCase],
) -> None:
    for seed, case in enumerate(hard_cases):
        for s in case.suspects:
            alibi = s.private.declared_alibi.base_text
            assert len(alibi) <= MAX_ALIBI_CHARS, (seed, s.public.key)
            for fact in s.private.authorized_facts:
                assert len(fact) <= MAX_FACT_CHARS, (seed, s.public.key, fact)
