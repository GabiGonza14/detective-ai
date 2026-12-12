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
  * Culprit's declared alibi: motive place, interval [t-before, t+after] (false, BR-8) with
    before in [20, 60], after in [10, 60] and |after-before| >= 30 (Issue #52, 12/12/2026;
    it was [t-30, t+30]). Innocents declare the truth with the same mechanism: their own
    place and a franja that is also the window of their single exculpatory evidence.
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
from types import SimpleNamespace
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


GENDER_OF = dict(easy_v1.PERSON_GENDERS)


def role_label(form: str) -> str:
    """Public role of a catalog form: no leading article, capitalized first letter."""
    bare = form.split(" ", 1)[1]
    return bare[0].upper() + bare[1:]


def form_for(forms: Any, gender: str) -> str:
    return forms.masculine if gender == "m" else forms.feminine


def allowed_roles(scenario: Any) -> set[str]:
    return {
        role_label(f) for r in scenario.roles for f in (r.forms.masculine, r.forms.feminine)
    }


def role_template_for(scenario: Any, suspect_name: str, public_role: str) -> Any:
    """The catalog RoleTemplate whose form for the suspect's gender gives `public_role`."""
    gender = GENDER_OF[suspect_name]
    found = [
        r for r in scenario.roles if role_label(form_for(r.forms, gender)) == public_role
    ]
    return found[0] if len(found) == 1 else None


def render_predicate(engine_module: Any, scenario: Any, template: Any, public_role: str) -> str:
    return template.predicate.format(
        role=public_role.lower(),
        scenario=scenario.in_text,
        of_scenario=engine_module.with_de(scenario.in_text),
    )


GUEST_ROLES = {"Cliente habitual", "Clienta habitual", "Amigo de la familia", "Amiga de la familia"}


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
    assert engine_module.ENGINE_VERSION == "facts-engine-5"  # Issue #52 (was facts-engine-2)
    case = engine.generate(level=Level.EASY, seed=1)
    assert isinstance(case, CanonicalCase)
    assert case.engine_version == engine_module.ENGINE_VERSION
    assert case.catalog_version == easy_v1.CATALOG_VERSION
    assert case.level == Level.EASY


@pytest.mark.parametrize("bad_level", ["", None])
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
# Valido para Python 3.13, catalogo easy-v2 y motor facts-engine-2. Prueba de
# caracterizacion: detecta cambios de hechos tras un refactor. Regenerar solo con
# aprobacion del director si cambia la version del catalogo o del motor.
# Regenerado (05/12/2026, aprobado por el director): semillas 0 y 500 tras corregir
# la descripcion de "Pasillo de Carga"; solo cambia ese texto (LOG-014).
# Regenerado (05/12/2026, aprobado por el director, Issue #20, LOG-015): las 10
# semillas con easy-v2 / facts-engine-2. Solo cambian textos gramaticales y las
# versiones; comparacion campo a campo de 1.000 semillas sin cambios de hechos.
# Sustituido el 12/12/2026, Issue #52, versión anterior (facts-engine-2, franja centrada).
GOLDEN_CASE_SUPERSEDED_SHA256 = {
    0: "85c3cc361fe570d0f9d802f354d5c97ffa5a3224ea55ff01020b44bdf5f055e4",
    1: "db2a816acd7f905484555a4eb620c8cd0125aaa33492342dbb1beaf497388fcc",
    2: "607ea9f7756f2c25bbbfdadfc5ad723e118c063cd59eb986bda0dd62e09ec057",
    3: "7e007816501f779e808d8e5ab94906e4f2e2e3f664d0bdfc1a0ec16bbd7487e1",
    7: "dfaef5d0237f3b914473a012fef47126daaf3b7ac4fa8f4bb83628b377d56323",
    42: "29b1ce9986e83f4c69356ddca4558d398e0542e36c2ae3adf14b62b91e90312e",
    99: "ca21cec74fb8aef35ec3f783ee410b635c8791749cc101cb8dfc1534e40919df",
    123: "e11a79018ecb52820e52b3359fb646c4fd73efa96cea5c4d0689edeb8f6c5879",
    500: "70aff56d39249cd3ee2bdeb6b38479255295922962c419d5bdb7e711771fc0d3",
    999: "cee74ebfdacd3c59439c70ca1d82de4975b54f506d4ccad523ef463e9c609447",
}

# Regenerado el 12/12/2026 (Issue #52, facts-engine-5) tras la auditoria con semillas
# reservadas; los valores anteriores quedan arriba como sustituidos.
GOLDEN_CASE_SHA256 = {
    0: "3c9af4921458d0f8f1fe6841ab8ad749c6462fc6851e942d03cea877eafc5aa1",
    1: "6f6a9de824bbe3c29136095c9fd9154151557502d5c013e0ab32c3d190938c39",
    2: "5e395fe154eae9833a6a048011c70b2ed4a36d1f3d1b2ce231d7f3a03d1a89f5",
    3: "8ad09531350fb76aa8e585327014196bf6ba1b14a00a1fa6484e4bcb40aa61cf",
    7: "dab0a7d63ddbf31297bd0ed793263350f8ace16ab213c7e079690ee2b41fecc0",
    42: "bd1651ed8526161c73f7878f46d619e3427b4a83334c5c18aa1ee25eb2006633",
    99: "c2c030372aee25914d163ed365a0a12d3985ce082eead28f2eaa091b9c2b31fd",
    123: "7cd53a49a3702b93c3908d3240178376c89621045c08539592a4796ac6ab1e3e",
    500: "c566d8e5cd120a41b5c4b45bf2fa5af45e64919646029f142fd7edeeb40e6fc9",
    999: "6d18f6fe95f7f911aae7f4ff4791488a804b9908aa140b86f28c7678bea54475",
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
        # Contrato nuevo (Issue #20): `scenario.roles` son RoleTemplate; el rol publico es
        # una forma de genero sin articulo y con mayuscula inicial.
        scenario = scenario_of(c)
        names = [c.victim.name, *(s.public.name for s in c.suspects)]
        roles = [s.public.role for s in c.suspects]
        return (
            len(set(names)) == 4
            and set(names) <= set(easy_v1.PERSON_NAMES)
            and len(set(roles)) == 3
            and set(roles) <= allowed_roles(scenario)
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
        # Contrato nuevo (Issue #20): `victim_relation` es un Forms; la relacion publica
        # es la forma del genero de la victima (ver tests de genero mas abajo).
        scenario = scenario_of(c)
        return (
            c.victim.relation
            in {scenario.victim_relation.masculine, scenario.victim_relation.feminine}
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
        before, after = t - alibi.interval.start, alibi.interval.end - t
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
            and 20 <= before <= 60
            and 10 <= after <= 60
            and abs(after - before) >= 30
            and contradicted
        )

    assert_all(
        cases,
        ok,
        "culprit declares the motive place on a franja [t-before, t+after] of the common "
        "support (Issue #52) and presence evidence contradicts it",
    )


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


# ---------------------------------------------------------------------------
# Issue #20 (acceptance defects): gender agreement and grammar of public texts
# ---------------------------------------------------------------------------
def clock(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def test_gender_issue20_both_genders_occur_among_victims_and_suspects(cases):
    victims = {GENDER_OF[c.victim.name] for _, c in cases}
    suspects = {GENDER_OF[s.public.name] for _, c in cases for s in c.suspects}
    assert victims == {"f", "m"}
    assert suspects == {"f", "m"}


def test_gender_issue20_victim_relation_agrees_with_the_gender_of_the_victim(cases):
    def ok(c: CanonicalCase) -> bool:
        forms = scenario_of(c).victim_relation
        return c.victim.relation == form_for(forms, GENDER_OF[c.victim.name])

    assert_all(cases, ok, "victim.relation must be the form of the victim's gender (PERSON_GENDERS)")


def test_gender_issue20_victim_description_uses_name_relation_and_item(engine_module, cases):
    def ok(c: CanonicalCase) -> bool:
        expected = (
            f"{c.victim.name}, {c.victim.relation}, denunció la desaparición "
            + engine_module.with_de(c.stolen_item.name)
            + "."
        )
        return c.victim.base_description == expected

    assert_all(cases, ok, "victim description must be '<name>, <relation>, denunció la desaparición <de objeto>.'")


def test_gender_issue20_stolen_item_description_names_the_scenario_with_its_article(cases):
    def ok(c: CanonicalCase) -> bool:
        expected = (
            f"Pieza valiosa conservada en {scenario_of(c).in_text}, cuya desaparición "
            "motivó la denuncia."
        )
        return c.stolen_item.base_description == expected

    assert_all(cases, ok, "item description must use Scenario.in_text")


def test_gender_issue20_suspect_role_is_the_form_of_the_suspects_gender(cases):
    def ok(c: CanonicalCase) -> bool:
        scenario = scenario_of(c)
        return all(
            role_template_for(scenario, s.public.name, s.public.role) is not None
            and s.public.role == s.public.role.strip()
            and s.public.role[0].isupper()
            and not s.public.role.startswith(("El ", "La "))
            for s in c.suspects
        )

    assert_all(cases, ok, "role must be a catalog form for the suspect's gender, capitalized, no article")


def test_gender_issue20_suspect_description_and_facts_follow_the_role_predicate(
    engine_module, cases
):
    def ok(c: CanonicalCase) -> bool:
        scenario = scenario_of(c)
        for s in c.suspects:
            template = role_template_for(scenario, s.public.name, s.public.role)
            if template is None:
                return False
            predicate = render_predicate(engine_module, scenario, template, s.public.role)
            facts = s.private.authorized_facts
            if s.public.base_description != f"{s.public.name} {predicate}.":
                return False
            if facts[0] != predicate[0].upper() + predicate[1:] + ".":
                return False
            if facts[2] != f"Conoce a {c.victim.name}, {c.victim.relation}.":
                return False
        return True

    assert_all(cases, ok, "description = '<name> <predicate>.'; facts[0] capitalized predicate; facts[2] uses the relation")


def _alibi_place_in_text(c: CanonicalCase, location_key: str) -> str:
    return next(p.in_text for p in scenario_of(c).places if p.id == location_key)


def _expected_alibi_texts(in_text: str, start: str, end: str, gender: str) -> set[str]:
    calm = "tranquilo" if gender == "m" else "tranquila"
    return {
        f"Estuve en {in_text} entre las {start} y las {end}, sin moverme de allí.",
        f"Me encontraba en {in_text} ocupándome de mis tareas entre las {start} y las {end}.",
        f"Pasé ese rato en {in_text}, {calm}, entre las {start} y las {end}.",
    }


def test_issue20_alibi_fact_uses_place_in_text(cases):
    def ok(c: CanonicalCase) -> bool:
        for s in c.suspects:
            alibi = s.private.declared_alibi
            expected = (
                f"Declara haber estado en {_alibi_place_in_text(c, alibi.location_key)} entre las "
                f"{clock(alibi.interval.start)} y las {clock(alibi.interval.end)}."
            )
            if s.private.authorized_facts[1] != expected:
                return False
        return True

    assert_all(cases, ok, "authorized_facts[1] must use PlaceTemplate.in_text")


def test_issue20_alibi_text_has_no_bare_catalog_name_and_contains_place_and_hours(cases):
    def ok(c: CanonicalCase) -> bool:
        names = [loc.name for loc in c.locations]
        bare = re.compile(r"\ben (?:" + "|".join(map(re.escape, names)) + ")")
        for s in c.suspects:
            alibi = s.private.declared_alibi
            text = alibi.base_text
            if bare.search(text):
                return False
            if _alibi_place_in_text(c, alibi.location_key) not in text:
                return False
            if clock(alibi.interval.start) not in text or clock(alibi.interval.end) not in text:
                return False
        return True

    assert_all(cases, ok, "alibi base_text: no 'en <Catalog Name>', must carry in_text and both hours")


def test_issue20_alibi_text_calm_word_agrees_with_the_suspects_gender(cases):
    seen = {"m": 0, "f": 0}
    bad = []
    for seed, c in cases:
        for s in c.suspects:
            text = s.private.declared_alibi.base_text
            if "tranquil" not in text:
                continue
            gender = GENDER_OF[s.public.name]
            seen[gender] += 1
            wrong = "tranquilo" if gender == "f" else "tranquila"
            right = "tranquila" if gender == "f" else "tranquilo"
            if wrong in text or right not in text:
                bad.append((seed, s.public.name, text))
    print(f"\n[#20] calm alibis seen: {seen}")
    assert seen["m"] > 0 and seen["f"] > 0, seen
    assert not bad, bad[:3]


def test_issue20_alibi_text_is_exactly_one_of_the_three_expected_texts(cases):
    def ok(c: CanonicalCase) -> bool:
        for s in c.suspects:
            alibi = s.private.declared_alibi
            expected = _expected_alibi_texts(
                _alibi_place_in_text(c, alibi.location_key),
                clock(alibi.interval.start),
                clock(alibi.interval.end),
                GENDER_OF[s.public.name],
            )
            if alibi.base_text not in expected:
                return False
        return True

    assert_all(cases, ok, "alibi base_text must be one of the 3 grammatical texts")


def test_gender_issue20_guest_roles_never_use_works_as(cases):
    seen = 0
    offenders = []
    for seed, c in cases:
        for s in c.suspects:
            if s.public.role in GUEST_ROLES:
                seen += 1
                text = s.public.base_description
                facts = s.private.authorized_facts
                if "trabaja como" in text or "Trabaja como" in facts[0]:
                    offenders.append((seed, text))
    print(f"\n[#20] guest-role suspects seen: {seen}")
    assert seen > 0, "no guest role (cliente habitual / amigo de la familia) in 1000 seeds"
    assert not offenders, offenders[:3]


def test_gender_issue20_guest_roles_use_the_catalog_predicates(engine_module, cases):
    offenders = []
    for seed, c in cases:
        scenario = scenario_of(c)
        for s in c.suspects:
            if s.public.role in {"Cliente habitual", "Clienta habitual"}:
                expected = f"{s.public.name} es {s.public.role.lower()} " + engine_module.with_de(
                    scenario.in_text
                ) + "."
                if s.public.base_description != expected:
                    offenders.append((seed, s.public.base_description))
    assert not offenders, offenders[:3]


def test_gender_issue20_public_texts_have_no_bare_place_or_scenario_after_de_en(cases):
    def ok(c: CanonicalCase) -> bool:
        names = [loc.name for loc in c.locations] + [scenario_of(c).name]
        pattern = re.compile(
            r"(?<!\w)(?:[Dd]e|[Ee]n|[Cc]erca de|[Aa]) (?:" + "|".join(map(re.escape, names)) + ")"
        )
        return not any(pattern.search(text) for text in public_texts(c))

    assert_all(cases, ok, "no 'de/en/En/Cerca de <Catalog Name>' without article in any public text")


@pytest.mark.parametrize("fragment", ["en Museo", "en Mansión", "en Hotel", "en Casa de"])
def test_gender_issue20_public_texts_never_contain_scenario_without_article(cases, fragment):
    bad = [
        (seed, text)
        for seed, c in cases
        for text in public_texts(c)
        if re.search(rf"(?<!\w){re.escape(fragment)}", text)
    ]
    assert not bad, f"{len(bad)} public texts contain {fragment!r}, first: {bad[:3]}"


def test_gender_issue20_public_texts_have_no_doubled_articles(cases):
    pattern = re.compile(r"(?<!\w)(?:el|la|los|las) (?:el|la|los|las)(?!\w)", re.IGNORECASE)
    bad = [(seed, t) for seed, c in cases for t in public_texts(c) if pattern.search(t)]
    assert not bad, f"{len(bad)} public texts have doubled articles, first: {bad[:3]}"


def test_gender_issue20_motive_evidence_has_no_masculine_pronoun_or_self_reference(cases):
    bad = []
    for seed, c in cases:
        for e in evidence_of(c, EvidenceKind.MOTIVE):
            low = f" {e.base_text.casefold()} "
            if " lo " in low or "el propio sospechoso" in low:
                bad.append((seed, e.base_text))
    assert not bad, f"{len(bad)} motive evidences, first: {bad[:3]}"


def test_gender_issue20_unfair_dismissal_evidence_says_who_suffered_it(cases):
    seen = 0
    bad = []
    for seed, c in cases:
        if c.solution.motive_id != "unfair_dismissal":
            continue
        seen += 1
        for e in evidence_of(c, EvidenceKind.MOTIVE):
            if "había sufrido" not in e.base_text:
                bad.append((seed, e.base_text))
    assert seen > 0
    assert not bad, bad[:3]


# ---------------------------------------------------------------------------
# Issue #20: structural invariance (seeds 0-199) against an independent oracle.
#
# The golden hashes only hold digests, so field-by-field facts cannot be taken from
# them. This oracle re-implements, in the test, the order and number of `random`
# calls of the pre-change engine (text-independent). Hidden facts and structure must
# stay equal while only texts change. These tests pass today and must stay green.
# ---------------------------------------------------------------------------
INVARIANCE_SEEDS = range(200)
GRID_START = 19 * 60
INCRIMINATING, EXCULPATORY = Stance.INCRIMINATING, Stance.EXCULPATORY


def reference_facts(seed: int) -> SimpleNamespace:
    cat = easy_v1
    rng = random.Random(seed)
    scenario = rng.choice(cat.SCENARIOS)
    item = rng.choice(scenario.objects)
    names = rng.sample(cat.PERSON_NAMES, 4)
    role_picks = rng.sample(range(len(scenario.roles)), 3)
    culprit_index = rng.randrange(3)
    method = rng.choice(cat.METHODS)
    motive = rng.choice(cat.MOTIVES)
    scene_id = rng.choice(method.compatible_place_ids)
    remaining = [p.id for p in scenario.places if p.id != scene_id]
    motive_place_id, *innocent_places = rng.sample(remaining, 3)
    places = {p.id: p for p in scenario.places}
    draws = [
        {"name": names[1 + i], "role_index": role_picks[i], "culprit": i == culprit_index}
        for i in range(3)
    ]
    spare = iter(innocent_places)
    for d in draws:
        d["place"] = motive_place_id if d["culprit"] else next(spare)
    draws.sort(key=lambda d: sort_key(d["name"]))
    for position, d in enumerate(draws, start=1):
        d["key"] = f"s{position}"
    culprit_key = next(d["key"] for d in draws if d["culprit"])

    theft = GRID_START + 15 * rng.randrange(13)
    arrive = theft - rng.randint(10, 20)
    leave = theft + rng.randint(5, 10)
    discovery = theft + rng.randint(45, min(120, LAST_MINUTE - theft))
    events = [
        (arrive, EventKind.ARRIVE, culprit_key, scene_id),
        (theft, EventKind.THEFT, culprit_key, scene_id),
        (leave, EventKind.LEAVE, culprit_key, scene_id),
    ]
    for d in draws:
        if not d["culprit"]:
            events.append((rng.randint(theft - 45, theft + 45), EventKind.STAY, d["key"], d["place"]))
    events.append((discovery, EventKind.DISCOVERY, None, scene_id))
    events.sort(key=lambda e: e[0])

    presence_minute = rng.randint(arrive, leave)
    specs = [
        ("presence", scene_id, culprit_key, INCRIMINATING, presence_minute, (arrive, leave)),
        ("method_trace", scene_id, culprit_key, INCRIMINATING, None, None),
        ("motive", motive_place_id, culprit_key, INCRIMINATING, None, None),
    ]
    # Issue #52: every suspect declares a franja drawn with the same mechanism. ASSUMED ORDER
    # (as in Medium and Hard): the culprit's franja first, then the innocents' in draw order.
    # If the developer picks another order, this oracle is aligned by the orchestrator.
    draw_franja = importlib.import_module("app.domain.facts_engine")._draw_culprit_alibi
    culprit_franja = draw_franja(rng, theft, arrive=arrive, leave=leave)  # AC-13 filter
    cover: dict[str, tuple[int, int]] = {}
    for d in draws:
        if not d["culprit"]:
            cover[d["key"]] = draw_franja(rng, theft, arrive=arrive, leave=leave)
            specs.append(("exculpatory", d["place"], d["key"], EXCULPATORY, None, cover[d["key"]]))
    by_key = {d["key"]: d for d in draws}
    items = []
    for kind, place, subject, stance, minute, window in specs:
        template = rng.choice([t for t in cat.EVIDENCE_TEMPLATES if t.kind == kind])
        interval = None
        if kind == "presence" and "{end}" not in template.text:
            pass
        elif window is not None:
            interval = window
        items.append(
            {
                "kind": KIND_FOR_TEMPLATE_KIND[kind],
                "template_id": template.id,
                "location_key": place,
                "subject_key": subject,
                "stance": stance,
                "minute": minute,
                "interval": interval,
                "mentions": (by_key[subject]["name"],) if "{suspect}" in template.text else (),
            }
        )
    rng.shuffle(items)

    secrets = rng.sample(cat.SECRET_TEMPLATES, 3)
    suspects = []
    for d, secret in zip(draws, secrets, strict=True):
        if d["culprit"]:
            alibi = culprit_franja
            whereabouts = ((scene_id, (arrive, leave)),)
        else:
            alibi = cover[d["key"]]
            whereabouts = ((d["place"], alibi),)
        template = rng.choice(cat.ALIBI_TEMPLATES)
        # Issue #20: {place} is PlaceTemplate.in_text; {calm} agrees with the gender.
        text = template.text.format(
            place=places[d["place"]].in_text,
            start=clock(alibi[0]),
            end=clock(alibi[1]),
            calm="tranquilo" if dict(cat.PERSON_GENDERS)[d["name"]] == "m" else "tranquila",
        )
        suspects.append(
            {
                "key": d["key"],
                "name": d["name"],
                "role_index": d["role_index"],
                "alibi": (d["place"], alibi, text),
                "whereabouts": whereabouts,
                "secret": secret.text,
            }
        )
    used = [scene_id, motive_place_id, *innocent_places]
    return SimpleNamespace(
        scenario=scenario,
        item=item,
        victim=names[0],
        method=method,
        motive=motive,
        scene_id=scene_id,
        motive_place_id=motive_place_id,
        culprit_key=culprit_key,
        discovery=discovery,
        events=events,
        items=items,
        suspects=suspects,
        locations=sorted((places[i] for i in used), key=lambda p: sort_key(p.name)),
    )


@pytest.fixture(scope="module")
def references() -> dict[int, SimpleNamespace]:
    return {seed: reference_facts(seed) for seed in INVARIANCE_SEEDS}


def _invariance_selection(c: CanonicalCase, r: SimpleNamespace) -> bool:
    return (
        c.setting_id == r.scenario.id
        and c.stolen_item.name == r.item.name
        and c.victim.name == r.victim
        and [s.public.name for s in c.suspects] == [s["name"] for s in r.suspects]
        and [s.public.key for s in c.suspects] == [s["key"] for s in r.suspects]
        and c.scene_key == r.scene_id
        and c.motive_location_key == r.motive_place_id
        and c.title == "Robo " + (
            "del " + r.item.name[3:] if r.item.name.startswith("el ") else "de " + r.item.name
        )
        and c.discovery_minute == r.discovery
        and [(loc.key, loc.name, loc.base_description) for loc in c.locations]
        == [(p.id, p.name, p.base_description) for p in r.locations]
    )


def _invariance_solution(c: CanonicalCase, r: SimpleNamespace) -> bool:
    sol = c.solution
    return (
        sol.culprit_key == r.culprit_key
        and sol.method_id == r.method.id
        and sol.method_text == r.method.text
        and sol.motive_id == r.motive.id
        and sol.motive_text == r.motive.text
    )


def _invariance_timeline(c: CanonicalCase, r: SimpleNamespace) -> bool:
    got = [
        (e.seq, e.minute, e.kind, e.actor_key, e.location_key) for e in c.solution.timeline.events
    ]
    expected = [(i, m, k, a, loc) for i, (m, k, a, loc) in enumerate(r.events)]
    return got == expected


def _invariance_alibis(c: CanonicalCase, r: SimpleNamespace) -> bool:
    for s, ref in zip(c.suspects, r.suspects, strict=True):
        alibi = s.private.declared_alibi
        place, interval, text = ref["alibi"]
        if (alibi.location_key, (alibi.interval.start, alibi.interval.end), alibi.base_text) != (
            place,
            interval,
            text,
        ):
            return False
        if tuple((loc, (iv.start, iv.end)) for loc, iv in s.private.whereabouts) != ref["whereabouts"]:
            return False
        if s.private.secret != ref["secret"]:
            return False
    return True


def _invariance_evidence(c: CanonicalCase, r: SimpleNamespace) -> bool:
    got = [
        {
            "kind": e.kind,
            "template_id": e.template_id,
            "location_key": e.location_key,
            "subject_key": e.subject_key,
            "stance": e.stance,
            "minute": e.minute,
            "interval": None if e.interval is None else (e.interval.start, e.interval.end),
            "mentions": tuple(e.mentions),
        }
        for e in c.evidence
    ]
    return got == r.items and [e.key for e in c.evidence] == [f"e{i}" for i in range(1, 6)]


def _invariance_role_picks(c: CanonicalCase, r: SimpleNamespace) -> bool:
    """Same RoleTemplate index per suspect; only the public form depends on the gender."""
    for s, ref in zip(c.suspects, r.suspects, strict=True):
        forms = r.scenario.roles[ref["role_index"]].forms
        if s.public.role != role_label(form_for(forms, GENDER_OF[ref["name"]])):
            return False
    return True


@pytest.mark.parametrize(
    "check",
    [
        pytest.param(_invariance_selection, id="selection-title-locations-names"),
        pytest.param(_invariance_solution, id="culprit-method-motive"),
        pytest.param(_invariance_timeline, id="timeline"),
        pytest.param(_invariance_alibis, id="alibis-whereabouts-secrets"),
        pytest.param(_invariance_evidence, id="evidence-structure"),
    ],
)
def test_issue20_invariance_facts_do_not_depend_on_text_changes(cases, references, check):
    bad = [seed for seed, c in cases if seed in references and not check(c, references[seed])]
    assert len(references) == 200
    assert not bad, f"{check.__name__}: {len(bad)}/200 seeds differ from the oracle, first: {bad[:10]}"


def test_issue20_invariance_selected_role_templates_are_the_same_as_before(cases, references):
    bad = [
        seed for seed, c in cases if seed in references and not _invariance_role_picks(c, references[seed])
    ]
    assert not bad, f"role selection differs from the oracle in {len(bad)} seeds, first: {bad[:10]}"
