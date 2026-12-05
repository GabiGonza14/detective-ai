# ruff: noqa: E501
"""Red-phase tests for `app.domain.facts_engine.CaseFactsEngine` (task T4).

Spec refs: R-2, R-3, R-19; BR-1, BR-6, BR-8, BR-13; AC-2, AC-3, AC-18, AC-19,
AC-30, AC-33, AC-37 (plan sections 3, 3.1, 5 and 7.1; NFR-6 evidence).

ASSUMED API (to be implemented by the developer; documented for the director):

    from app.domain.facts_engine import CaseFactsEngine, ENGINE_VERSION
    from app.domain.catalogs import easy_v1

    engine = CaseFactsEngine(catalog=easy_v1)            # keyword `catalog`, a module
    case = engine.generate(level=Level.EASY, seed=42)    # -> CanonicalCase (frozen)

    ENGINE_VERSION: str, non-empty; case.engine_version == ENGINE_VERSION.
    case.catalog_version == easy_v1.CATALOG_VERSION.
    A level other than Level.EASY -> ValueError (the only "controlled error" asserted;
    a subclass of ValueError is fine). The tests pass raw values ("hard", None) because
    `Level` only has EASY.

Data contract the engine must honour (taken from plan section 3 and the catalog):

  * `setting_id` is a `Scenario.id` of the catalog; locations are 4 `PlaceTemplate`
    of that scenario (name and base_description copied from the catalog);
    `stolen_item.name` is one `StolenObject.name` of the scenario; roles come from
    `Scenario.roles`; person names (victim and suspects) come from `PERSON_NAMES`.
  * `solution.method_id` / `motive_id` are catalog ids and the texts are the catalog
    texts; the scene place id is among the method's `compatible_place_ids`.
  * Timeline (t = real theft minute): ARRIVE of the culprit at the scene in
    t-[10..20], THEFT in t, LEAVE in t+[5..10], STAY of every innocent at their own
    place with minute in [t-45, t+45], DISCOVERY (actor None) in t+[45..120] and
    <= 1439. W = [ARRIVE, LEAVE].
  * Culprit's declared alibi: motive place, interval [t-30, t+30] (false, BR-8).
    Innocents declare the truth: their own place, which is where their single
    exculpatory evidence is.
  * Public order of suspects and locations is alphabetical (by name).

Tests that loop over seeds 0..999 share one module-scoped generation. They stay in
the normal suite (no marker, no skip). Run with `-s` to see the NFR-6 summaries.

Red-phase note: `app.domain.facts_engine` does not exist yet, so every test fails
with ModuleNotFoundError (lazy `importlib`) until the developer creates it.
"""

from __future__ import annotations

import hashlib
import importlib
import json
import random
import re
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from pydantic import ValidationError

from app.domain.catalogs import easy_v1
from app.domain.coherence import CoherenceValidator
from app.domain.models import CanonicalCase, EventKind, EvidenceKind, Level, Stance

N_SEEDS = 1000
SEEDS = range(N_SEEDS)
THEFT_GRID_START = 19 * 60  # 19:00
THEFT_GRID_END = 22 * 60  # 22:00
LAST_MINUTE = 23 * 60 + 59
KIND_FOR_TEMPLATE_KIND = {
    "presence": EvidenceKind.PRESENCE,
    "method_trace": EvidenceKind.METHOD_TRACE,
    "motive": EvidenceKind.MOTIVE,
    "exculpatory": EvidenceKind.ALIBI_PROOF,
}


# ---------------------------------------------------------------------------
# fixtures and helpers
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def engine_module() -> Any:
    return importlib.import_module("app.domain.facts_engine")


@pytest.fixture
def engine(engine_module: Any) -> Any:
    return engine_module.CaseFactsEngine(catalog=easy_v1)


@pytest.fixture(scope="module")
def cases(engine_module: Any) -> list[tuple[int, CanonicalCase]]:
    """Seeds 0..999 generated once and shared by every loop test of the module."""
    eng = engine_module.CaseFactsEngine(catalog=easy_v1)
    return [(seed, eng.generate(level=Level.EASY, seed=seed)) for seed in SEEDS]


def failing_seeds(
    cases: list[tuple[int, CanonicalCase]], predicate: Callable[[CanonicalCase], bool]
) -> list[int]:
    return [seed for seed, case in cases if not predicate(case)]


def assert_all(
    cases: list[tuple[int, CanonicalCase]], predicate: Callable[[CanonicalCase], bool], what: str
) -> None:
    bad = failing_seeds(cases, predicate)
    assert not bad, f"{what}: {len(bad)}/{len(cases)} seeds fail, first: {bad[:10]}"


def event(case: CanonicalCase, kind: EventKind) -> Any:
    found = [e for e in case.solution.timeline.events if e.kind == kind]
    assert len(found) == 1, f"expected exactly one {kind} event, got {len(found)}"
    return found[0]


def culprit(case: CanonicalCase) -> Any:
    return next(s for s in case.suspects if s.public.key == case.solution.culprit_key)


def innocents(case: CanonicalCase) -> list[Any]:
    return [s for s in case.suspects if s.public.key != case.solution.culprit_key]


def theft_minute(case: CanonicalCase) -> int:
    return event(case, EventKind.THEFT).minute


def crime_window(case: CanonicalCase) -> tuple[int, int]:
    return event(case, EventKind.ARRIVE).minute, event(case, EventKind.LEAVE).minute


def evidence_of(case: CanonicalCase, kind: EvidenceKind) -> list[Any]:
    return [e for e in case.evidence if e.kind == kind]


def scenario_of(case: CanonicalCase) -> Any:
    return next(s for s in easy_v1.SCENARIOS if s.id == case.setting_id)


def sort_key(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text.casefold())
    return "".join(c for c in decomposed if unicodedata.category(c) != "Mn")


def public_texts(case: CanonicalCase) -> Iterator[str]:
    yield case.title
    yield case.victim.name
    yield case.victim.relation
    yield case.victim.base_description
    yield case.stolen_item.name
    yield case.stolen_item.base_description
    for loc in case.locations:
        yield loc.name
        yield loc.base_description
    for s in case.suspects:
        yield s.public.name
        yield s.public.role
        yield s.public.base_description
    for e in case.evidence:
        yield e.base_text


def internal_keys(case: CanonicalCase) -> list[str]:
    return [
        *(loc.key for loc in case.locations),
        *(s.public.key for s in case.suspects),
        *(e.key for e in case.evidence),
    ]


# ---------------------------------------------------------------------------
# API surface, level and controlled errors
# ---------------------------------------------------------------------------
def test_rf01_r3_engine_version_constant_is_stamped_on_the_case(engine_module, engine):
    assert isinstance(engine_module.ENGINE_VERSION, str)
    assert engine_module.ENGINE_VERSION.strip()
    case = engine.generate(level=Level.EASY, seed=1)
    assert isinstance(case, CanonicalCase)
    assert case.engine_version == engine_module.ENGINE_VERSION
    assert case.catalog_version == easy_v1.CATALOG_VERSION
    assert case.level == Level.EASY


@pytest.mark.parametrize("bad_level", ["hard", "medium", "", None])
def test_rf01_r2_level_other_than_easy_is_a_controlled_error(engine, bad_level):
    with pytest.raises(ValueError):
        engine.generate(level=bad_level, seed=1)


# ---------------------------------------------------------------------------
# AC-30 / R-19: reproducibility, injected seed, no global state
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("seed", [0, 1, 7, 999, 2**31, 10**12])
def test_rf01_ac30_same_seed_gives_identical_case(engine, seed):
    first = engine.generate(level=Level.EASY, seed=seed)
    second = engine.generate(level=Level.EASY, seed=seed)
    assert first == second
    assert first.model_dump() == second.model_dump()
    assert first.model_dump_json() == second.model_dump_json()


# Golden de reproducibilidad (AC-30, R-19): SHA-256 del JSON canonico de cada caso.
# Valido para Python 3.13, catalogo easy-v1 y motor facts-engine-1. Prueba de
# caracterizacion: detecta cambios de hechos tras un refactor. Regenerar solo con
# aprobacion del director si cambia la version del catalogo o del motor.
# Regenerado (05/12/2026, aprobado por el director): semillas 0 y 500 tras corregir
# la descripcion de "Pasillo de Carga"; solo cambia ese texto (LOG-014).
GOLDEN_CASE_SHA256 = {
    0: "7298891efb37024d528a97aa4d864e729dd5765ada333c593e68395969477601",
    1: "84de6d2d4c50a04fd3ed4fb95c8d231dccb47328f7bcc9d747d11afd05c3ab48",
    2: "1bd4dd3d3e5e47ea4565541ddf00596b3c191958b850bb972b36802d8501f799",
    3: "06df2d25b4b8a0dd656736362d3a8df49076a29ed585a7e4aaa200194581bfd3",
    7: "7c9866f76d194469dfe8b1501e5a0c16bf7269d29eaccb68c1fbc9ed1d79df0d",
    42: "9ecf0f70c2cc7433807aa9b865c259c3690a047ce508d07d9decc756e0ad2f77",
    99: "77db29421f08173a3135c6c3f7e435d7542bf7f9b275e2dcd5e342387af05295",
    123: "526a29e75bbfa7bada3e51623df61b244c33af436351a502c200e22674e64dde",
    500: "df640a44dc2deb4dc49cbcaa08c08c1c6bbee92a9095185c28fe275f76129424",
    999: "bc989f83cb4b1ec63bb0c2ffcf4438b3620b1b1ea59fa3a85f92fba3a0afc78e",
}


@pytest.mark.parametrize("seed", sorted(GOLDEN_CASE_SHA256))
def test_rf01_ac30_golden_hash_of_generated_case_is_unchanged(engine, seed):
    """Non-regression golden: a refactor of `generate` must not change the facts."""
    case = engine.generate(level=Level.EASY, seed=seed)
    digest = hashlib.sha256(case.model_dump_json().encode("utf-8")).hexdigest()
    assert digest == GOLDEN_CASE_SHA256[seed]


def test_rf01_ac30_seed_is_not_part_of_the_case(engine):
    seed = 987654321
    case = engine.generate(level=Level.EASY, seed=seed)
    assert "seed" not in CanonicalCase.model_fields
    assert str(seed) not in case.model_dump_json()


def test_rf01_ac30_different_seeds_produce_variety(engine):
    dumps = {engine.generate(level=Level.EASY, seed=s).model_dump_json() for s in range(100)}
    assert len(dumps) > 1, "all seeds produced the same case"
    assert len(dumps) == 100, f"only {len(dumps)} distinct cases in 100 seeds"


def test_rf01_r19_two_engine_instances_with_the_same_seed_agree(engine_module):
    a = engine_module.CaseFactsEngine(catalog=easy_v1)
    b = engine_module.CaseFactsEngine(catalog=easy_v1)
    first = a.generate(level=Level.EASY, seed=5)
    other = b.generate(level=Level.EASY, seed=7)  # interleaved call on another instance
    again = a.generate(level=Level.EASY, seed=5)
    assert first == again == b.generate(level=Level.EASY, seed=5)
    assert other != first


def test_rf01_r19_engine_does_not_use_the_global_random_state(engine):
    random.seed(1)
    first = engine.generate(level=Level.EASY, seed=5)
    random.seed(999)
    second = engine.generate(level=Level.EASY, seed=5)
    assert first == second, "result depends on the global random state"

    state = random.getstate()
    engine.generate(level=Level.EASY, seed=11)
    assert random.getstate() == state, "the engine consumed the global random state"


def test_rf01_br1_generated_case_is_frozen(engine):
    case = engine.generate(level=Level.EASY, seed=3)
    with pytest.raises((ValidationError, TypeError)):
        case.title = "otro titulo"  # type: ignore[misc]
    with pytest.raises((ValidationError, TypeError)):
        case.solution.culprit_key = case.suspects[0].public.key  # type: ignore[misc]


def test_rf01_ac3_generated_case_survives_a_model_round_trip(engine):
    for seed in range(50):
        case = engine.generate(level=Level.EASY, seed=seed)
        assert CanonicalCase.model_validate(case.model_dump()) == case


# ---------------------------------------------------------------------------
# NFR-6 / AC-2, AC-18, AC-19, AC-37: 1000 seeds pass CoherenceValidator
# ---------------------------------------------------------------------------
def test_rf01_nfr6_seeds_0_to_999_pass_coherence_validator(cases):
    validator = CoherenceValidator()
    valid = 0
    by_code: Counter[str] = Counter()
    failing: list[int] = []
    for seed, case in cases:
        result = validator.validate(case)
        if result.ok:
            valid += 1
        else:
            failing.append(seed)
            by_code.update(v.code for v in result.violations)
    print(f"\n[NFR-6] valid cases: {valid}/{len(cases)} (rules checked: V-b..V-k, V-ded, V-loc)")
    print(f"[NFR-6] violations by code: {dict(sorted(by_code.items())) or 'none'}")
    assert len(cases) == N_SEEDS
    assert valid == N_SEEDS, (
        f"{N_SEEDS - valid} seeds fail the validator, first: {failing[:10]}, by code: {dict(by_code)}"
    )


# ---------------------------------------------------------------------------
# R-3: title and discovery minute fixed by the engine
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("el manuscrito iluminado", "del manuscrito iluminado"),
        ("el maletín de cuero", "del maletín de cuero"),
        ("la pintura antigua", "de la pintura antigua"),
        ("los documentos secretos", "de los documentos secretos"),
        ("las monedas antiguas", "de las monedas antiguas"),
        ("relicario de plata", "de relicario de plata"),
        ("elefante de marfil", "de elefante de marfil"),
        ("la escultura de bronce «El Viajero»", "de la escultura de bronce «El Viajero»"),
        ("collar de el abuelo", "de collar de el abuelo"),
    ],
)
def test_rf01_r3_with_de_contracts_only_the_leading_masculine_article(
    engine_module, name, expected
):
    assert engine_module.with_de(name) == expected


def test_rf01_r3_title_is_robo_plus_with_de_of_stolen_item_name(engine_module, cases):
    with_de = engine_module.with_de
    assert_all(
        cases,
        lambda c: c.title == "Robo " + with_de(c.stolen_item.name),
        "title must be 'Robo ' + with_de(stolen_item.name)",
    )


def test_rf01_r3_victim_description_reports_disappearance_with_with_de(engine_module, cases):
    with_de = engine_module.with_de
    assert_all(
        cases,
        lambda c: "la desaparición " + with_de(c.stolen_item.name) in c.victim.base_description,
        "victim description must contain 'la desaparición ' + with_de(stolen_item.name)",
    )


def test_rf01_r3_no_public_text_has_de_el_or_a_el_across_seeds(cases):
    pattern = re.compile(r"(?<!\w)(?:de|a) el(?!\w)")
    bad = [
        (seed, text)
        for seed, c in cases
        for text in public_texts(c)
        if pattern.search(text)
    ]
    assert not bad, f"{len(bad)} public texts contain 'de el'/'a el', first: {bad[:3]}"


def test_rf01_r3_titles_cover_both_del_and_de_la_forms(cases):
    titles = [c.title for _, c in cases]
    assert any(t.startswith("Robo del ") for t in titles), "no title starts with 'Robo del '"
    assert any(t.startswith("Robo de la ") for t in titles), "no title starts with 'Robo de la '"


def test_rf01_ac33_discovery_minute_matches_discovery_event_and_follows_theft(cases):
    def ok(c: CanonicalCase) -> bool:
        discovery = event(c, EventKind.DISCOVERY)
        return (
            c.discovery_minute == discovery.minute
            and discovery.minute > theft_minute(c)
            and discovery.minute <= LAST_MINUTE
            and discovery.actor_key is None
        )

    assert_all(cases, ok, "discovery_minute must equal the DISCOVERY event, be > THEFT and <= 23:59")


def test_rf01_ac33_theft_minute_is_on_the_15_minute_grid_between_1900_and_2200(cases):
    def ok(c: CanonicalCase) -> bool:
        t = theft_minute(c)
        return THEFT_GRID_START <= t <= THEFT_GRID_END and (t - THEFT_GRID_START) % 15 == 0

    assert_all(cases, ok, "THEFT must be on a 15-minute grid in [19:00, 22:00]")


def test_rf01_ac33_theft_grid_is_fully_exercised_across_seeds(cases):
    minutes = {theft_minute(c) for _, c in cases}
    print(f"\n[NFR-6] distinct theft minutes: {len(minutes)} of 13 possible")
    assert len(minutes) > 1
    assert minutes <= set(range(THEFT_GRID_START, THEFT_GRID_END + 1, 15))


def test_rf01_ac33_discovery_is_45_to_120_minutes_after_theft(cases):
    def ok(c: CanonicalCase) -> bool:
        return 45 <= event(c, EventKind.DISCOVERY).minute - theft_minute(c) <= 120

    assert_all(cases, ok, "DISCOVERY must be in t+[45..120]")


def test_rf01_br8_timeline_shape_follows_the_plan(cases):
    def ok(c: CanonicalCase) -> bool:
        t = theft_minute(c)
        thief = c.solution.culprit_key
        arrive, leave, theft = (event(c, k) for k in (EventKind.ARRIVE, EventKind.LEAVE, EventKind.THEFT))
        scene_ok = all(
            e.actor_key == thief and e.location_key == c.scene_key for e in (arrive, leave, theft)
        )
        return (
            scene_ok
            and t - 20 <= arrive.minute <= t - 10
            and t + 5 <= leave.minute <= t + 10
        )

    assert_all(cases, ok, "ARRIVE in t-[10..20], LEAVE in t+[5..10], all at the scene by the culprit")


def test_rf01_br6_each_innocent_has_a_stay_event_at_their_own_place(cases):
    def ok(c: CanonicalCase) -> bool:
        t = theft_minute(c)
        stays = [e for e in c.solution.timeline.events if e.kind == EventKind.STAY]
        if any(e.actor_key == c.solution.culprit_key for e in stays):
            return False
        for innocent in innocents(c):
            own = [e for e in stays if e.actor_key == innocent.public.key]
            place = innocent.private.declared_alibi.location_key
            if not own or any(e.location_key != place or not t - 45 <= e.minute <= t + 45 for e in own):
                return False
        return True

    assert_all(cases, ok, "innocents need STAY events at their own place within t+-45")


# ---------------------------------------------------------------------------
# AC-2 / BR-2 / BR-3: suspects and culprit
# ---------------------------------------------------------------------------
def test_rf01_ac2_three_suspects_with_one_culprit_among_them(cases):
    def ok(c: CanonicalCase) -> bool:
        keys = [s.public.key for s in c.suspects]
        return len(c.suspects) == 3 and len(set(keys)) == 3 and c.solution.culprit_key in keys

    assert_all(cases, ok, "3 distinct suspects and a culprit among them")


def test_rf01_ac2_names_and_roles_are_distinct_and_come_from_the_catalog(cases):
    def ok(c: CanonicalCase) -> bool:
        scenario = scenario_of(c)
        names = [c.victim.name, *(s.public.name for s in c.suspects)]
        roles = [s.public.role for s in c.suspects]
        return (
            len(set(names)) == 4
            and set(names) <= set(easy_v1.PERSON_NAMES)
            and len(set(roles)) == 3
            and set(roles) <= set(scenario.roles)
        )

    assert_all(cases, ok, "victim and suspect names distinct (from the pool); roles distinct (from the scenario)")


def test_rf01_ac2_all_suspects_are_cooperative_and_evidence_is_direct(cases):
    def ok(c: CanonicalCase) -> bool:
        return all(s.private.cooperative for s in c.suspects) and all(
            e.directness == "direct" for e in c.evidence
        )

    assert_all(cases, ok, "all suspects cooperative, all evidence direct (BR-2)")


def test_rf01_r3_victim_item_and_setting_come_from_the_catalog(cases):
    def ok(c: CanonicalCase) -> bool:
        scenario = scenario_of(c)
        return (
            c.victim.relation == scenario.victim_relation
            and c.stolen_item.name in {o.name for o in scenario.objects}
        )

    assert_all(cases, ok, "victim relation and stolen object must belong to the chosen scenario")


def test_rf01_r3_method_and_motive_are_catalog_entries_with_catalog_text(cases):
    methods = {m.id: m for m in easy_v1.METHODS}
    motives = {m.id: m for m in easy_v1.MOTIVES}

    def ok(c: CanonicalCase) -> bool:
        sol = c.solution
        return (
            sol.method_id in methods
            and sol.motive_id in motives
            and sol.method_text == methods[sol.method_id].text
            and sol.motive_text == motives[sol.motive_id].text
        )

    assert_all(cases, ok, "method/motive ids and texts must be those of easy-v1")


# ---------------------------------------------------------------------------
# AC-37 / BR-13: 4 locations, 5 evidences, 2/1/1/1
# ---------------------------------------------------------------------------
def test_rf01_ac37_four_distinct_locations_taken_from_the_scenario(cases):
    def ok(c: CanonicalCase) -> bool:
        templates = {p.name: p for p in scenario_of(c).places}
        keys = [loc.key for loc in c.locations]
        return (
            len(c.locations) == 4
            and len(set(keys)) == 4
            and all(
                loc.name in templates and loc.base_description == templates[loc.name].base_description
                for loc in c.locations
            )
            and c.scene_key in keys
            and c.motive_location_key in keys
            and c.scene_key != c.motive_location_key
        )

    assert_all(cases, ok, "4 distinct catalog places with catalog descriptions")


def test_rf01_ac37_five_evidences_distributed_2_1_1_1(cases):
    def ok(c: CanonicalCase) -> bool:
        if len(c.evidence) != 5:
            return False
        per_location = Counter(e.location_key for e in c.evidence)
        keys = {loc.key for loc in c.locations}
        return (
            set(per_location) == keys
            and sorted(per_location.values()) == [1, 1, 1, 2]
            and per_location[c.scene_key] == 2
            and per_location[c.motive_location_key] == 1
        )

    assert_all(cases, ok, "5 evidences, one place with 2 (the scene) and three with 1")


def test_rf01_ac37_scene_holds_presence_and_trace_and_motive_place_holds_the_motive(cases):
    def ok(c: CanonicalCase) -> bool:
        at_scene = sorted(str(e.kind) for e in c.evidence if e.location_key == c.scene_key)
        at_motive = [e for e in c.evidence if e.location_key == c.motive_location_key]
        return (
            at_scene == sorted([str(EvidenceKind.PRESENCE), str(EvidenceKind.METHOD_TRACE)])
            and len(at_motive) == 1
            and at_motive[0].kind == EvidenceKind.MOTIVE
        )

    assert_all(cases, ok, "scene: presence + method trace; motive place: motive")


def test_rf01_ac18_three_incriminating_for_the_culprit_and_one_exculpatory_per_innocent(cases):
    def ok(c: CanonicalCase) -> bool:
        thief = c.solution.culprit_key
        incriminating = [e for e in c.evidence if e.stance == Stance.INCRIMINATING]
        exculpatory = Counter(e.subject_key for e in c.evidence if e.stance == Stance.EXCULPATORY)
        return (
            sorted(str(e.kind) for e in incriminating)
            == sorted(str(k) for k in (EvidenceKind.PRESENCE, EvidenceKind.METHOD_TRACE, EvidenceKind.MOTIVE))
            and all(e.subject_key == thief for e in incriminating)
            and exculpatory == Counter(s.public.key for s in innocents(c))
            and all(e.kind == EvidenceKind.ALIBI_PROOF for e in c.evidence if e.stance == Stance.EXCULPATORY)
        )

    assert_all(cases, ok, "3 incriminating (presence, trace, motive) + 1 exculpatory per innocent")


def test_rf01_ac18_evidence_templates_exist_in_the_catalog_with_matching_kind(cases):
    templates = {t.id: t for t in easy_v1.EVIDENCE_TEMPLATES}

    def ok(c: CanonicalCase) -> bool:
        return all(
            e.template_id in templates and KIND_FOR_TEMPLATE_KIND[templates[e.template_id].kind] == e.kind
            for e in c.evidence
        )

    assert_all(cases, ok, "evidence template ids must exist in the catalog and match the evidence kind")


def test_rf01_br6_each_innocent_is_cleared_over_the_whole_window_away_from_the_scene(cases):
    def ok(c: CanonicalCase) -> bool:
        start, end = crime_window(c)
        for innocent in innocents(c):
            own = [
                e for e in c.evidence
                if e.stance == Stance.EXCULPATORY and e.subject_key == innocent.public.key
            ]
            if len(own) != 1:
                return False
            ev = own[0]
            if ev.interval is None or not (ev.interval.start <= start and ev.interval.end >= end):
                return False
            if ev.location_key in (c.scene_key, c.motive_location_key):
                return False
        return True

    assert_all(cases, ok, "exculpatory interval must cover W in a place that is neither the scene nor the motive place")


def test_rf01_br6_method_trace_points_to_the_culprit_role_without_naming_the_author(cases):
    def ok(c: CanonicalCase) -> bool:
        thief = culprit(c)
        trace = evidence_of(c, EvidenceKind.METHOD_TRACE)
        if len(trace) != 1:
            return False
        text = trace[0].base_text.casefold()
        other_roles = [s.public.role.casefold() for s in innocents(c)]
        return (
            thief.public.role.casefold() in text
            and thief.public.name.casefold() not in text
            and not any(role in text for role in other_roles)
        )

    assert_all(cases, ok, "trace text names the culprit's role, never their name nor an innocent's role")


def test_rf01_br6_presence_evidence_is_inside_the_crime_window_at_the_scene(cases):
    def ok(c: CanonicalCase) -> bool:
        start, end = crime_window(c)
        presence = evidence_of(c, EvidenceKind.PRESENCE)
        return (
            len(presence) == 1
            and presence[0].subject_key == c.solution.culprit_key
            and presence[0].location_key == c.scene_key
            and presence[0].minute is not None
            and start <= presence[0].minute <= end
        )

    assert_all(cases, ok, "presence of the culprit at the scene with minute in W")


# ---------------------------------------------------------------------------
# AC-19 / BR-8: culprit's false but verifiable alibi
# ---------------------------------------------------------------------------
def test_rf01_ac19_culprit_alibi_is_false_and_contradicted_by_evidence(cases):
    def ok(c: CanonicalCase) -> bool:
        t = theft_minute(c)
        alibi = culprit(c).private.declared_alibi
        contradicted = any(
            e.kind == EvidenceKind.PRESENCE
            and e.subject_key == c.solution.culprit_key
            and e.minute is not None
            and e.location_key != alibi.location_key
            and alibi.interval.start <= e.minute <= alibi.interval.end
            for e in c.evidence
        )
        return (
            alibi.location_key == c.motive_location_key
            and alibi.location_key != c.scene_key
            and alibi.interval.start == t - 30
            and alibi.interval.end == t + 30
            and contradicted
        )

    assert_all(cases, ok, "culprit declares the motive place on [t-30, t+30] and presence evidence contradicts it")


def test_rf01_ac19_culprit_whereabouts_include_the_scene_during_the_crime_window(cases):
    def ok(c: CanonicalCase) -> bool:
        start, end = crime_window(c)
        return any(
            loc == c.scene_key and iv.start <= start and iv.end >= end
            for loc, iv in culprit(c).private.whereabouts
        )

    assert_all(cases, ok, "culprit whereabouts must cover W at the scene (the real story)")


def test_rf01_br8_innocents_declare_the_truth(cases):
    def ok(c: CanonicalCase) -> bool:
        places = []
        for innocent in innocents(c):
            alibi = innocent.private.declared_alibi
            evidence = next(
                e for e in c.evidence
                if e.stance == Stance.EXCULPATORY and e.subject_key == innocent.public.key
            )
            if alibi.location_key != evidence.location_key:
                return False
            if alibi.location_key not in {loc for loc, _ in innocent.private.whereabouts}:
                return False
            places.append(alibi.location_key)
        return len(set(places)) == 2

    assert_all(cases, ok, "innocent alibi place = place of their exculpatory evidence, distinct per innocent")


# ---------------------------------------------------------------------------
# Public order, uniform culprit and variety
# ---------------------------------------------------------------------------
def test_rf01_r3_public_order_of_suspects_and_locations_is_alphabetical(cases):
    def ok(c: CanonicalCase) -> bool:
        suspect_names = [s.public.name for s in c.suspects]
        location_names = [loc.name for loc in c.locations]
        return suspect_names == sorted(suspect_names, key=sort_key) and location_names == sorted(
            location_names, key=sort_key
        )

    assert_all(cases, ok, "suspects and locations must be listed alphabetically by name")


def test_rf01_br3_culprit_is_roughly_uniform_over_the_three_alphabetical_positions(cases):
    positions = Counter(
        next(i for i, s in enumerate(c.suspects) if s.public.key == c.solution.culprit_key)
        for _, c in cases
    )
    shares = {pos: positions[pos] / len(cases) for pos in range(3)}
    print(f"\n[NFR-6] culprit position shares: { {k: round(v, 3) for k, v in shares.items()} }")
    assert all(0.25 <= share <= 0.42 for share in shares.values()), shares


def test_rf01_nfr6_variety_metric_is_reported(cases):
    combos = {
        (
            c.setting_id,
            c.stolen_item.name,
            c.solution.method_id,
            c.solution.motive_id,
            culprit(c).public.role,
        )
        for _, c in cases
    }
    scenarios = {c.setting_id for _, c in cases}
    print(
        f"\n[NFR-6] variety: {len(combos)} distinct (scenario, item, method, motive, culprit role) "
        f"combinations in {len(cases)} seeds; {len(scenarios)} scenarios"
    )
    assert len(combos) > 1


# ---------------------------------------------------------------------------
# AC-33 / AC-34 / BR-7: public texts carry no internal identifiers
# ---------------------------------------------------------------------------
def test_rf01_br7_no_internal_key_appears_in_any_public_text_or_evidence(cases):
    def ok(c: CanonicalCase) -> bool:
        keys = internal_keys(c)
        if any(not key.strip() for key in keys):
            return False
        patterns = [re.compile(rf"(?<!\w){re.escape(key)}(?!\w)", re.IGNORECASE) for key in keys]
        return not any(p.search(text) for text in public_texts(c) for p in patterns)

    assert_all(cases, ok, "no location/suspect/evidence key inside any public base text")


def test_rf01_br7_public_texts_have_no_catalog_ids_with_underscores(cases):
    snake = re.compile(r"\b[a-z]+(?:_[a-z0-9]+)+\b", re.IGNORECASE)

    def ok(c: CanonicalCase) -> bool:
        return not any(snake.search(text) for text in public_texts(c))

    assert_all(cases, ok, "no snake_case identifier (template, place or evidence ids) in public texts")


def test_rf01_br7_internal_keys_are_unique_and_do_not_reveal_the_culprit(cases):
    def ok(c: CanonicalCase) -> bool:
        keys = internal_keys(c)
        return len(set(keys)) == len(keys) and not any("culprit" in k.casefold() for k in keys)

    assert_all(cases, ok, "keys unique across locations, suspects and evidence; none says 'culprit'")


def test_rf01_ac34_location_descriptions_carry_no_person_names_or_hours(cases):
    def ok(c: CanonicalCase) -> bool:
        names = {c.victim.name, *(s.public.name for s in c.suspects)}
        return all(
            not any(n.casefold() in loc.base_description.casefold() for n in names)
            and not re.search(r"\d{1,2}:\d{2}", loc.base_description)
            for loc in c.locations
        )

    assert_all(cases, ok, "location descriptions carry no person names or hours")


# ---------------------------------------------------------------------------
# Authorized context (plan 3 step 8; CLAUDE.md section 10)
# ---------------------------------------------------------------------------
def test_rf01_br1_each_suspect_has_at_least_four_authorized_facts(cases):
    def ok(c: CanonicalCase) -> bool:
        return all(
            len(s.private.authorized_facts) >= 4
            and all(fact.strip() for fact in s.private.authorized_facts)
            and len(set(s.private.authorized_facts)) == len(s.private.authorized_facts)
            for s in c.suspects
        )

    assert_all(cases, ok, ">= 4 distinct non-blank authorized facts per suspect")


def test_rf01_br1_authorized_facts_do_not_leak_the_solution_or_other_suspects_secrets(cases):
    def ok(c: CanonicalCase) -> bool:
        sol = c.solution
        for s in c.suspects:
            others_secrets = [o.private.secret for o in c.suspects if o is not s]
            for fact in s.private.authorized_facts:
                low = fact.casefold()
                if sol.method_text.casefold() in low or sol.motive_text.casefold() in low:
                    return False
                if any(secret.casefold() in low for secret in others_secrets):
                    return False
                if "culpable" in low:
                    return False
        return True

    assert_all(cases, ok, "authorized facts must not contain solution texts, 'culpable' or others' secrets")


def test_rf01_br1_every_suspect_has_a_private_secret_and_a_real_alibi_text(cases):
    def ok(c: CanonicalCase) -> bool:
        return all(
            s.private.secret.strip() and s.private.declared_alibi.base_text.strip() for s in c.suspects
        )

    assert_all(cases, ok, "secret and declared alibi text must be non-blank")


# ---------------------------------------------------------------------------
# Public projection sanity on generated cases (AC-33)
# ---------------------------------------------------------------------------
def test_rf01_ac33_public_view_exposes_discovery_minute_but_not_the_theft_minute(cases):
    def ok(c: CanonicalCase) -> bool:
        view = c.public_view()
        payload = json.dumps(view.model_dump(), ensure_ascii=False)
        t = theft_minute(c)
        return (
            view.discovery_minute == c.discovery_minute
            and view.title == c.title
            and t != c.discovery_minute
            and c.solution.method_text not in payload
            and c.solution.motive_text not in payload
            and c.solution.culprit_key not in payload
        )

    assert_all(cases, ok, "public view keeps discovery minute and hides the solution")


def _hhmm_variants(minute: int) -> tuple[str, ...]:
    h, m = divmod(minute, 60)
    return (f"{h:02d}:{m:02d}", f"{h}:{m:02d}", f"{h:02d}h{m:02d}", f"{h}h{m:02d}")


def test_rf01_ac33_public_view_payload_never_contains_the_real_theft_minute(cases):
    """The theft minute (as a number or as HH:MM) must not appear in the public payload.

    The only time the public view may carry is `discovery_minute`; the bare integer
    check ignores that field by value, so it is excluded explicitly.
    """

    def ok(c: CanonicalCase) -> bool:
        t = theft_minute(c)
        payload = c.public_view().model_dump()
        payload_wo_discovery = {k: v for k, v in payload.items() if k != "discovery_minute"}
        text = json.dumps(payload_wo_discovery, ensure_ascii=False)
        as_number = re.search(rf"(?<!\d){t}(?!\d)", text) is not None
        as_clock = any(v in text for v in _hhmm_variants(t))
        discovery_is_not_theft = payload["discovery_minute"] != t
        return not as_number and not as_clock and discovery_is_not_theft

    assert_all(cases, ok, "the real theft minute (number or HH:MM) leaks into the public payload")
