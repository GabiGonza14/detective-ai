"""S4-T9 / S4-T0' regression of Easy and S4-T11 (Red) tests of the Medium facts engine.

Spec refs: S4-R-15, S4-R-32, S4-R-33, S4-BR-12; S4-AC-16, S4-AC-18, S4-AC-35, S4-AC-38;
plan 5.1, 5.2, 5.3 and 5.6 (decision of the director, 10/12/2026, Issue #48: Easy keeps
`facts-engine-2` and `easy-v2`; only Medium stores `facts-engine-3` and `medium-v1`).

ASSUMED API (fixed by plan 5.2)

    from app.domain.facts_engine import CaseFactsEngine, ENGINE_VERSION, MEDIUM_ENGINE_VERSION
    CaseFactsEngine(*, catalog, medium_catalog=medium_v1)
    CaseFactsEngine(catalog=easy_v1).generate(level=Level.MEDIUM, seed=n) -> CanonicalCase

Easy part (GREEN today, must stay green): changing the model, the catalogs or the engine for
Medium must not change a single byte of the Easy facts for seeds 0..999. The hash was measured by
the orchestrator on `main` 61adff3 with Python 3.13.3 and includes `catalog_version` and
`engine_version` of every case. It fails if `CanonicalCase` gains, loses or reorders a serialized
field, if an Easy default changes or if the sequence of `rng` draws of Easy changes. If the failure
is intended (a new field), the hash is NOT updated by the developer: it is a decision of the
director.

Medium part (RED until S4-T11): 1.000 seeds generated once per module. The uniqueness-of-solution
checks (S4-AC-38) and the displacement checks (S4-AC-35) are computed here from the raw facts, with
no call to `CoherenceValidator`, so they do not depend on the code under test.
"""

from __future__ import annotations

import asyncio
import hashlib
from typing import Any

import pytest

from app.domain.catalogs import easy_v1, medium_v1
from app.domain.coherence import CoherenceValidator
from app.domain.facts_engine import ENGINE_VERSION, CaseFactsEngine
from app.domain.generation_policy import FailureKind, GenerationFailed, GenerationPolicy
from app.domain.models import (
    CanonicalCase,
    EventKind,
    EvidenceKind,
    Interval,
    Level,
    Stance,
)

SEEDS = range(1000)
# Sustituido el 12/12/2026, Issue #52, versión anterior (facts-engine-2, franja centrada).
EASY_FACTS_SUPERSEDED_SHA256 = "fdc034c23fad7442762a9ce18004f98611268633e55690d00ab5e5465d588406"
# Fijado el 12/12/2026 (Issue #52) tras la auditoria con semillas reservadas 60000..60999.
EASY_FACTS_SHA256 = "98250bdaa5c4a3b9aed89863a7eb5c18be36402f9d3fe416285b99dbf58ae7a5"
DETERMINISM_SEEDS = (0, 1, 7, 42, 99, 123, 500, 998, 999)
SECRET_POOL = frozenset(
    t.text for t in (*easy_v1.SECRET_TEMPLATES, *medium_v1.EXTRA_SECRET_TEMPLATES)
)
EXTRA_SECRETS = frozenset(t.text for t in medium_v1.EXTRA_SECRET_TEMPLATES)


@pytest.fixture(scope="module")
def easy_cases() -> list:
    engine = CaseFactsEngine(catalog=easy_v1)
    return [engine.generate(level=Level.EASY, seed=seed) for seed in SEEDS]


def test_s4_ac18_the_facts_of_easy_for_1000_seeds_are_unchanged(easy_cases: list) -> None:
    payload = "\n".join(case.model_dump_json() for case in easy_cases)
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    assert digest == EASY_FACTS_SHA256


def test_s4_ac18_easy_keeps_its_engine_and_catalog_versions(easy_cases: list) -> None:
    assert ENGINE_VERSION == "facts-engine-5"  # Issue #52 (was facts-engine-2)
    assert easy_v1.CATALOG_VERSION == "easy-v2"
    assert {case.engine_version for case in easy_cases} == {"facts-engine-5"}
    assert {case.catalog_version for case in easy_cases} == {"easy-v2"}


def test_s4_ac18_easy_cases_keep_three_suspects_and_five_evidence_items(easy_cases: list) -> None:
    assert {len(case.suspects) for case in easy_cases} == {3}
    assert {len(case.evidence) for case in easy_cases} == {5}
    assert {case.level for case in easy_cases} == {Level.EASY}


# ---------------------------------------------------------------------------
# S4-T11: fixtures and helpers (Medium)
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def medium_cases() -> list[CanonicalCase]:
    engine = CaseFactsEngine(catalog=easy_v1)
    return [engine.generate(level=Level.MEDIUM, seed=seed) for seed in SEEDS]


@pytest.fixture(scope="module")
def medium_results(medium_cases: list[CanonicalCase]) -> list:
    validator = CoherenceValidator()
    return [validator.validate(case) for case in medium_cases]


def theft_of(case: CanonicalCase) -> int:
    return next(e.minute for e in case.solution.timeline.events if e.kind == EventKind.THEFT)


def window_of(case: CanonicalCase) -> tuple[int, int]:
    """Crime window `[arrive, leave]` of the culprit, read from the canonical timeline."""
    culprit = case.solution.culprit_key
    arrive = next(
        e.minute
        for e in case.solution.timeline.events
        if e.kind == EventKind.ARRIVE and e.actor_key == culprit
    )
    leave = next(
        e.minute
        for e in case.solution.timeline.events
        if e.kind == EventKind.LEAVE and e.actor_key == culprit
    )
    return arrive, leave


def suspects_by_key(case: CanonicalCase) -> dict[str, Any]:
    return {s.public.key: s for s in case.suspects}


def innocents_of(case: CanonicalCase) -> list[Any]:
    return [s for s in case.suspects if s.public.key != case.solution.culprit_key]


def exculpatory_of(case: CanonicalCase, key: str) -> Any:
    found = [e for e in case.evidence if e.stance == Stance.EXCULPATORY and e.subject_key == key]
    assert len(found) == 1, (key, found)
    return found[0]


def liars_of(case: CanonicalCase) -> list[Any]:
    """Innocents whose declared place is not among the places of their `whereabouts`."""
    return [
        s
        for s in innocents_of(case)
        if s.private.declared_alibi.location_key not in {p for p, _ in s.private.whereabouts}
    ]


def place_text(case: CanonicalCase, location_key: str) -> str:
    scenario = next(s for s in easy_v1.SCENARIOS if s.id == case.setting_id)
    return next(p.in_text for p in scenario.places if p.id == location_key)


def clock(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def culprit_displacement(case: CanonicalCase) -> float:
    claim = suspects_by_key(case)[case.solution.culprit_key].private.declared_alibi
    return (claim.interval.start + claim.interval.end) / 2 - theft_of(case)


# ---------------------------------------------------------------------------
# S4-AC-16 / S4-R-15: parameters of Medium (spec section 6)
# ---------------------------------------------------------------------------
def test_s4_ac16_medium_has_four_suspects_four_places_and_eight_evidence_items(
    medium_cases: list[CanonicalCase],
) -> None:
    assert {c.level for c in medium_cases} == {Level.MEDIUM}
    assert {len(c.suspects) for c in medium_cases} == {4}
    assert {len(c.locations) for c in medium_cases} == {4}
    assert {len(c.evidence) for c in medium_cases} == {8}
    for case in medium_cases:
        assert len({s.public.key for s in case.suspects}) == 4
        assert len({s.public.name for s in case.suspects}) == 4
        assert len({e.key for e in case.evidence}) == 8
        assert case.solution.culprit_key in {s.public.key for s in case.suspects}


def test_s4_ac16_medium_evidence_distribution_is_three_three_and_two_distractors(
    medium_cases: list[CanonicalCase],
) -> None:
    for case in medium_cases:
        culprit = case.solution.culprit_key
        incriminating = [e for e in case.evidence if e.stance == Stance.INCRIMINATING]
        exculpatory = [e for e in case.evidence if e.stance == Stance.EXCULPATORY]
        neutral = [e for e in case.evidence if e.stance == Stance.NEUTRAL]
        assert (len(incriminating), len(exculpatory), len(neutral)) == (3, 3, 2)
        assert {e.subject_key for e in incriminating} == {culprit}
        assert sorted(e.kind for e in incriminating) == sorted(
            [EvidenceKind.PRESENCE, EvidenceKind.METHOD_TRACE, EvidenceKind.MOTIVE]
        )
        innocents = {s.public.key for s in innocents_of(case)}
        assert sorted(e.subject_key for e in exculpatory) == sorted(innocents)
        assert {e.kind for e in exculpatory} == {EvidenceKind.ALIBI_PROOF}
        assert {e.kind for e in neutral} == {EvidenceKind.DISTRACTOR}


def test_s4_ac16_medium_distractors_are_neutral_timeless_and_in_the_two_remaining_places(
    medium_cases: list[CanonicalCase],
) -> None:
    for case in medium_cases:
        distractors = [e for e in case.evidence if e.kind == EvidenceKind.DISTRACTOR]
        assert len(distractors) == 2
        names = {s.public.key: s.public.name for s in case.suspects}
        for e in distractors:
            assert e.stance == Stance.NEUTRAL
            assert e.minute is None
            assert e.interval is None
            assert e.subject_key in names
            assert e.mentions == (names[e.subject_key],)
            assert names[e.subject_key] in e.base_text
        assert {e.template_id for e in distractors} <= {
            t.id for t in medium_v1.DISTRACTOR_TEMPLATES
        }
        assert len({e.template_id for e in distractors}) == 2
        remaining = {loc.key for loc in case.locations} - {
            case.scene_key,
            case.motive_location_key,
        }
        assert len(remaining) == 2
        assert {e.location_key for e in distractors} == remaining


def test_s4_ac16_medium_places_hold_two_evidence_items_each(
    medium_cases: list[CanonicalCase],
) -> None:
    for case in medium_cases:
        per_place: dict[str, list[EvidenceKind]] = {}
        for e in case.evidence:
            per_place.setdefault(e.location_key, []).append(e.kind)
        assert {len(v) for v in per_place.values()} == {2}
        assert len(per_place) == 4
        assert sorted(per_place[case.scene_key]) == sorted(
            [EvidenceKind.PRESENCE, EvidenceKind.METHOD_TRACE]
        )
        assert sorted(per_place[case.motive_location_key]) == sorted(
            [EvidenceKind.MOTIVE, EvidenceKind.ALIBI_PROOF]
        )


def test_s4_ac16_all_medium_suspects_are_cooperative_and_all_evidence_is_direct(
    medium_cases: list[CanonicalCase],
) -> None:
    for case in medium_cases:
        assert all(s.private.cooperative for s in case.suspects)
        assert all(e.directness == "direct" for e in case.evidence)


def test_s4_ac18_medium_stores_its_own_engine_and_catalog_versions(
    medium_cases: list[CanonicalCase],
) -> None:
    import app.domain.facts_engine as engine_module

    assert getattr(engine_module, "MEDIUM_ENGINE_VERSION", None) == "facts-engine-6"
    assert medium_v1.CATALOG_VERSION == "medium-v1"
    assert {c.engine_version for c in medium_cases} == {"facts-engine-6"}  # was -3 (Issue #52)
    assert {c.catalog_version for c in medium_cases} == {"medium-v1"}
    assert ENGINE_VERSION == "facts-engine-5"


def test_s4_ac16_the_coherence_validator_approves_1000_medium_cases(
    medium_results: list,
) -> None:
    failed = {i: [v.code for v in r.violations] for i, r in enumerate(medium_results) if not r.ok}
    assert failed == {}


# ---------------------------------------------------------------------------
# S4-R-33 / S4-AC-17: exactly one lying innocent
# ---------------------------------------------------------------------------
def test_s4_r33_there_is_exactly_one_lying_innocent_and_never_the_culprit(
    medium_cases: list[CanonicalCase],
) -> None:
    for case in medium_cases:
        liars = liars_of(case)
        assert len(liars) == 1
        assert liars[0].public.key != case.solution.culprit_key


def test_s4_r33_a_the_liar_declares_exactly_the_interval_of_his_exculpatory_evidence(
    medium_cases: list[CanonicalCase],
) -> None:
    for case in medium_cases:
        liar = liars_of(case)[0]
        proof = exculpatory_of(case, liar.public.key)
        assert proof.interval is not None
        assert liar.private.declared_alibi.interval == proof.interval


def test_s4_r33_b_the_liar_never_declares_the_scene_nor_his_real_place(
    medium_cases: list[CanonicalCase],
) -> None:
    for case in medium_cases:
        liar = liars_of(case)[0]
        declared = liar.private.declared_alibi.location_key
        real_places = {p for p, _ in liar.private.whereabouts}
        assert declared != case.scene_key
        assert declared not in real_places
        assert declared in {loc.key for loc in case.locations}
        assert len(liar.private.whereabouts) == 1
        proof = exculpatory_of(case, liar.public.key)
        assert real_places == {proof.location_key}
        assert proof.location_key != case.scene_key


def test_s4_r33_d_the_liar_may_declare_the_motive_place_in_at_least_one_seed(
    medium_cases: list[CanonicalCase],
) -> None:
    assert any(
        liars_of(c)[0].private.declared_alibi.location_key == c.motive_location_key
        for c in medium_cases
    )


def test_s4_r33_the_liar_may_be_any_of_the_innocents_and_declares_varied_places(
    medium_cases: list[CanonicalCase],
) -> None:
    positions = {
        sorted(s.public.key for s in innocents_of(c)).index(liars_of(c)[0].public.key)
        for c in medium_cases
    }
    assert positions == {0, 1, 2}


def test_s4_r33_the_declared_place_is_used_in_the_alibi_text_and_in_authorized_facts(
    medium_cases: list[CanonicalCase],
) -> None:
    for case in medium_cases:
        liar = liars_of(case)[0]
        declared = place_text(case, liar.private.declared_alibi.location_key)
        real = place_text(case, liar.private.whereabouts[0][0])
        interval = liar.private.declared_alibi.interval
        assert declared in liar.private.declared_alibi.base_text
        assert clock(interval.start) in liar.private.declared_alibi.base_text
        assert clock(interval.end) in liar.private.declared_alibi.base_text
        fact = liar.private.authorized_facts[1]
        assert fact.startswith(f"Declara haber estado en {declared} entre las ")
        assert clock(interval.start) in fact
        assert clock(interval.end) in fact
        if real not in declared and declared not in real:
            assert real not in liar.private.declared_alibi.base_text
            assert real not in fact


def test_s4_r33_whereabouts_of_the_liar_keep_his_real_place_and_the_cover_interval(
    medium_cases: list[CanonicalCase],
) -> None:
    for case in medium_cases:
        liar = liars_of(case)[0]
        proof = exculpatory_of(case, liar.public.key)
        assert liar.private.whereabouts == ((proof.location_key, proof.interval),)


def test_s4_r33_honest_innocents_declare_their_real_place_and_their_exculpatory_interval(
    medium_cases: list[CanonicalCase],
) -> None:
    for case in medium_cases:
        liar_key = liars_of(case)[0].public.key
        honest = [s for s in innocents_of(case) if s.public.key != liar_key]
        assert len(honest) == 2
        for s in honest:
            proof = exculpatory_of(case, s.public.key)
            assert s.private.declared_alibi.location_key == proof.location_key
            assert s.private.declared_alibi.interval == proof.interval
            assert s.private.whereabouts == ((proof.location_key, proof.interval),)


def test_s4_r33_the_three_innocents_are_in_three_distinct_places_other_than_the_scene(
    medium_cases: list[CanonicalCase],
) -> None:
    for case in medium_cases:
        real = [s.private.whereabouts[0][0] for s in innocents_of(case)]
        assert len(set(real)) == 3
        assert case.scene_key not in real
        assert set(real) == {loc.key for loc in case.locations} - {case.scene_key}


# ---------------------------------------------------------------------------
# S4-AC-38: unique solution, asserted from the raw facts (no validator)
# ---------------------------------------------------------------------------
def _suspects_with_contradicted_alibi_at_the_scene(case: CanonicalCase) -> set[str]:
    """Suspects with incriminating presence at the scene inside the window whose declared
    alibi (elsewhere) covers that minute: the only ones the evidence can convict."""
    arrive, leave = window_of(case)
    found = set()
    for e in case.evidence:
        if (
            e.kind == EvidenceKind.PRESENCE
            and e.stance == Stance.INCRIMINATING
            and e.location_key == case.scene_key
            and e.minute is not None
            and arrive <= e.minute <= leave
        ):
            claim = suspects_by_key(case)[e.subject_key].private.declared_alibi
            if (
                claim.location_key != case.scene_key
                and claim.interval.start <= e.minute <= claim.interval.end
            ):
                found.add(e.subject_key)
    return found


def test_s4_ac38_only_the_culprit_has_incriminating_presence_and_a_contradicted_alibi(
    medium_cases: list[CanonicalCase],
) -> None:
    for case in medium_cases:
        assert _suspects_with_contradicted_alibi_at_the_scene(case) == {case.solution.culprit_key}


def test_s4_ac38_every_innocent_is_cleared_outside_the_scene_over_the_whole_window(
    medium_cases: list[CanonicalCase],
) -> None:
    for case in medium_cases:
        arrive, leave = window_of(case)
        for s in innocents_of(case):
            proof = exculpatory_of(case, s.public.key)
            assert proof.location_key != case.scene_key
            assert proof.interval is not None
            assert proof.interval.start <= arrive
            assert proof.interval.end >= leave


def test_s4_ac38_the_only_timed_evidence_about_the_liar_is_the_one_that_clears_him(
    medium_cases: list[CanonicalCase],
) -> None:
    for case in medium_cases:
        liar = liars_of(case)[0]
        proof = exculpatory_of(case, liar.public.key)
        about_him = [
            e
            for e in case.evidence
            if e.subject_key == liar.public.key
            and (e.minute is not None or e.interval is not None)
        ]
        assert about_him == [proof]
        assert not any(
            e.stance == Stance.INCRIMINATING and e.subject_key == liar.public.key
            for e in case.evidence
        )
        assert not any(
            e.kind == EvidenceKind.DISTRACTOR and e.location_key == case.scene_key
            for e in case.evidence
        )


# ---------------------------------------------------------------------------
# S4-AC-35 / S4-R-32: alibi of the culprit displaced from the theft minute
# ---------------------------------------------------------------------------
def test_s4_ac35_the_culprit_alibi_midpoint_is_at_least_15_minutes_from_the_theft(
    medium_cases: list[CanonicalCase],
) -> None:
    for case in medium_cases:
        assert abs(culprit_displacement(case)) >= 15


def test_s4_ac35_neither_end_of_the_culprit_alibi_is_the_theft_minute(
    medium_cases: list[CanonicalCase],
) -> None:
    for case in medium_cases:
        theft = theft_of(case)
        interval = suspects_by_key(case)[case.solution.culprit_key].private.declared_alibi.interval
        assert interval.start != theft
        assert interval.end != theft


def test_s4_ac35_the_culprit_alibi_covers_the_crime_window_and_keeps_the_planned_bounds(
    medium_cases: list[CanonicalCase],
) -> None:
    for case in medium_cases:
        theft = theft_of(case)
        arrive, leave = window_of(case)
        interval = suspects_by_key(case)[case.solution.culprit_key].private.declared_alibi.interval
        assert interval.start <= arrive
        assert interval.end >= leave
        assert 20 <= theft - interval.start <= 60
        assert 10 <= interval.end - theft <= 60


def test_s4_ac35_the_displacement_takes_both_signs_and_at_least_three_distinct_values(
    medium_cases: list[CanonicalCase],
) -> None:
    values = {culprit_displacement(case) for case in medium_cases}
    assert any(v > 0 for v in values)
    assert any(v < 0 for v in values)
    assert len(values) >= 3


def test_s4_ac35_the_culprit_declares_a_place_other_than_the_scene(
    medium_cases: list[CanonicalCase],
) -> None:
    for case in medium_cases:
        culprit = suspects_by_key(case)[case.solution.culprit_key]
        assert culprit.private.declared_alibi.location_key != case.scene_key
        assert culprit.private.whereabouts[0][0] == case.scene_key


# ---------------------------------------------------------------------------
# S4-AC-18: determinism
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("seed", DETERMINISM_SEEDS)
def test_s4_ac18_the_same_seed_and_level_give_the_same_medium_case(seed: int) -> None:
    first = CaseFactsEngine(catalog=easy_v1).generate(level=Level.MEDIUM, seed=seed)
    second = CaseFactsEngine(catalog=easy_v1).generate(level=Level.MEDIUM, seed=seed)
    assert first == second
    assert first.model_dump_json() == second.model_dump_json()


def test_s4_ac18_the_module_cases_match_a_fresh_generation_and_seeds_differ(
    medium_cases: list[CanonicalCase],
) -> None:
    engine = CaseFactsEngine(catalog=easy_v1)
    for seed in DETERMINISM_SEEDS:
        assert engine.generate(level=Level.MEDIUM, seed=seed) == medium_cases[seed]
    assert len({c.model_dump_json() for c in medium_cases}) > 900


def test_s4_ac18_an_explicit_medium_catalog_does_not_change_easy() -> None:
    plain = CaseFactsEngine(catalog=easy_v1)
    explicit = CaseFactsEngine(catalog=easy_v1, medium_catalog=medium_v1)
    for seed in DETERMINISM_SEEDS:
        assert explicit.generate(level=Level.EASY, seed=seed) == plain.generate(
            level=Level.EASY, seed=seed
        )


@pytest.mark.parametrize("bad_level", [Level.HARD, "hard"])
def test_s4_ac18_hard_now_generates_a_hard_case_with_its_own_versions(bad_level: Any) -> None:
    case = CaseFactsEngine(catalog=easy_v1).generate(level=bad_level, seed=1)
    assert case.engine_version == "facts-engine-7"  # Issue #52 (was facts-engine-4)
    assert case.catalog_version == "hard-v1"


# ---------------------------------------------------------------------------
# S4-BR-12: secrets from the 8 templates (Easy pool + Medium extras)
# ---------------------------------------------------------------------------
def test_s4_br12_the_four_secrets_of_a_case_are_distinct_and_from_the_eight_templates(
    medium_cases: list[CanonicalCase],
) -> None:
    assert len(SECRET_POOL) == 8
    for case in medium_cases:
        secrets = [s.private.secret for s in case.suspects]
        assert len(set(secrets)) == 4
        assert set(secrets) <= SECRET_POOL


def test_s4_br12_the_new_secrets_are_used_by_the_engine(
    medium_cases: list[CanonicalCase],
) -> None:
    used = {s.private.secret for c in medium_cases for s in c.suspects}
    assert used & EXTRA_SECRETS
    assert used == SECRET_POOL


# ---------------------------------------------------------------------------
# S4-AC-35 item 2 (plan 5.3): a centered alibi is not persisted (fails as R-21)
# ---------------------------------------------------------------------------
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
    theft = theft_of(case)
    culprit = case.solution.culprit_key
    suspects = []
    for s in case.suspects:
        if s.public.key == culprit:
            claim = s.private.declared_alibi.model_copy(
                update={"interval": Interval(start=theft - 30, end=theft + 30)}
            )
            private = s.private.model_copy(update={"declared_alibi": claim})
            s = s.model_copy(update={"private": private})
        suspects.append(s)
    return case.model_copy(update={"suspects": tuple(suspects)})


def test_s4_ac35_a_medium_case_with_a_centered_alibi_fails_as_r21_without_calling_the_ai(
    medium_cases: list[CanonicalCase],
) -> None:
    centered = _with_centered_culprit_alibi(medium_cases[0])
    assert "V-q8" in {v.code for v in CoherenceValidator().validate(centered).violations}

    writer = _NeverCalledWriter()
    policy = GenerationPolicy(writer=writer, clock=_ZeroClock())  # type: ignore[arg-type]
    with pytest.raises(GenerationFailed) as raised:
        asyncio.run(policy.generate(centered, narrative_seed=1))
    assert raised.value.kind == FailureKind.FACTS
    assert writer.calls == 0
