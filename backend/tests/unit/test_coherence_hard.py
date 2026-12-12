"""S4-T15 (Red): `CoherenceValidator` rules of the Hard level (B4, Issue #50).

Spec refs: S4-R-15, S4-R-33..R-36, S4-BR-10, S4-BR-12; S4-AC-17 (Hard list), S4-AC-39, S4-AC-40;
plan 6.4 (rules V-f, V-i'', V-ind, V-t and the generic V-h, V-dis, V-fa, V-q8, V-k, V-ded).

ASSUMED API (fixed by plan 6.4; same entry point as test_coherence.py)

    CoherenceValidator().validate(case) -> CoherenceResult(ok, violations: tuple[Violation, ...])
    Violation.code: the existing codes plus "V-ind" and "V-t" (new, only in Hard).

    V-f   Hard: 5 distinct suspects, the culprit among them, 5 distinct normalized roles and
          exactly `min_evasive` (2) with cooperative = False. Easy and Medium keep "all
          cooperative" and "all direct".
    V-i'' Hard: scene = {presence, trace}; motive place = {motive, exculpatory}; of the other two
          places one = {exculpatory, exculpatory} whose subjects are the 2 honest innocents and
          the other = {exculpatory, distractor}. Reported under the existing code "V-i".
    V-h / V-dis / V-fa / V-q8 / V-k / V-ded: generic, read `LEVEL_RULES[HARD]` (8 evidence, 1
          distractor, exactly 2 lying innocents).
    V-ind exactly `min_indirect` (2) "indirect" evidence: the method trace (subject = culprit) and
          one exculpatory (subject = an innocent, template of `hard_v1.EXCULPATORY_ROLE_TEMPLATES`).
          Each one has `mentions = ()`, no token of a suspect name, the normalized role of its
          subject and no other role of the case. The other 6 are "direct".
    V-t   Companion = the only OTHER suspect whose full public name appears in
          `declared_alibi.base_text` (and in `authorized_facts[1]`). (a) the 5 name exactly one,
          never themselves; (b) the 2 honest innocents (non-culprit whose declared place is among
          their whereabouts) declare the same place, which holds their 2 exculpatory items, and
          name each other; (c) the culprit and each liar declare a place different from their
          companion's; (d) contradictory pairs >= `min_contradictory_pairs` (1).

Each negative asserts first that the un-mutated hand-built case is approved. That keeps the
tests honest in Red: today every Hard case is flagged V-f ("easy or medium"), so a negative that
only looked for V-f would pass for the wrong reason.

The hand-built case lives in `_hard_cases.py` (layout in its docstring); mutations are applied
with `model_copy` / `model_construct`, so the validator must not rely on construction.
"""

from __future__ import annotations

import re
from typing import Any

import _hard_cases as hc
import pytest
import test_coherence_levels as medium_tests

from app.domain.catalogs import hard_v1, medium_v1

CODE_RE = re.compile(r"^V-(b|c|d|e|f|h|i|j|k|ded|loc|dis|fa|q8|ind|t)$")
PEOPLE = hc.PEOPLE


def name_of(key: str) -> str:
    return PEOPLE[key][0]


@pytest.fixture
def validate() -> Any:
    from app.domain.coherence import CoherenceValidator

    return CoherenceValidator().validate


def codes_of(result: Any) -> set[str]:
    return {v.code for v in result.violations}


def assert_rejected(validate: Any, build: Any, mutator: Any, *codes: str) -> None:
    baseline = validate(hc.hard_case(build))
    assert baseline.violations == (), (
        f"the valid hand-built Hard case is not approved: {sorted(codes_of(baseline))}"
    )
    result = validate(hc.hard_case(build, mutator))
    assert result.ok is False, f"expected {codes}, got a passing result"
    missing = [c for c in codes if c not in codes_of(result)]
    assert not missing, f"missing {missing}, got {sorted(codes_of(result))}"


def assert_approved(validate: Any, build: Any, mutator: Any = None) -> None:
    result = validate(hc.hard_case(build, mutator))
    assert result.violations == (), sorted(codes_of(result))
    assert result.ok is True


# ---------------------------------------------------------------------------
# the valid hand-built case
# ---------------------------------------------------------------------------
def test_s4_ac17_a_valid_hand_built_hard_case_is_approved(build: Any, validate: Any) -> None:
    case = hc.hard_case(build, strict=True)  # built through the model (needs S4-T14)
    result = validate(case)
    assert result.violations == ()
    assert result.ok is True


def test_s4_ac17_validation_of_a_hard_case_is_deterministic_and_does_not_mutate_it(
    build: Any, validate: Any
) -> None:
    case = hc.hard_case(build, lambda m, kw: hc.ev(kw, "e8", minute=430))
    snapshot = case.model_dump()
    first, second = validate(case), validate(case)
    assert [(v.code, v.message) for v in first.violations] == [
        (v.code, v.message) for v in second.violations
    ]
    assert first.violations
    assert case.model_dump() == snapshot


def test_s4_ac17_the_hand_built_case_has_the_hard_parameters(build: Any) -> None:
    """Guard of the helper (it does not depend on the validator)."""
    from app.domain.levels import LEVEL_RULES

    case = hc.hard_case(build, strict=True)
    rules = LEVEL_RULES[case.level]
    assert (len(case.suspects), len(case.locations), len(case.evidence)) == (5, 4, 8)
    assert rules.suspects == 5 and rules.evidence == 8 and rules.distractors == 1
    assert sum(e.kind == "distractor" for e in case.evidence) == rules.distractors
    assert sum(e.directness == "indirect" for e in case.evidence) == rules.min_indirect == 2
    assert sum(not s.private.cooperative for s in case.suspects) == rules.min_evasive == 2
    assert len({s.public.role for s in case.suspects}) == 5
    per_place = sorted(
        sum(e.location_key == loc.key for e in case.evidence) for loc in case.locations
    )
    assert per_place == [2, 2, 2, 2]
    assert len(case.solution.timeline.events) == 8
    liars = [
        s.public.key
        for s in case.suspects
        if s.public.key != case.solution.culprit_key
        and s.private.declared_alibi.location_key not in {p for p, _ in s.private.whereabouts}
    ]
    assert sorted(liars) == sorted(hc.LIARS) and len(liars) == rules.min_innocent_false_alibis


def test_s4_ac40_the_hand_built_case_has_the_companion_structure_of_the_plan(build: Any) -> None:
    """Guard of the helper: companions read from the public names only (S4-R-35)."""
    case = hc.hard_case(build, strict=True)
    names = {s.public.key: s.public.name for s in case.suspects}
    companion = {}
    for s in case.suspects:
        text = s.private.declared_alibi.base_text
        named = [k for k, n in names.items() if k != s.public.key and n in text]
        assert len(named) == 1, s.public.key
        assert s.private.authorized_facts[1].count(names[named[0]]) == 1
        companion[s.public.key] = named[0]
    declared = {s.public.key: s.private.declared_alibi.location_key for s in case.suspects}
    assert companion["s_bruno"] == "s_carla" and companion["s_carla"] == "s_bruno"
    assert declared["s_bruno"] == declared["s_carla"] == hc.PLACE_A
    contradictory = [
        k for k in ("s_ana", "s_dario", "s_elena") if declared[k] != declared[companion[k]]
    ]
    assert len(contradictory) == 3


def test_s4_ac17_result_codes_are_well_formed_and_messages_do_not_leak_private_texts(
    build: Any, validate: Any
) -> None:
    for name, (mutator, _) in ALL_NEGATIVES.items():
        case = hc.hard_case(build, mutator)
        result = validate(case)
        assert result.ok is False, name
        private_texts = [s.private.secret for s in case.suspects]
        private_texts += [s.private.declared_alibi.base_text for s in case.suspects]
        private_texts += [f for s in case.suspects for f in s.private.authorized_facts]
        private_texts += [case.solution.method_text, case.solution.motive_text]
        for violation in result.violations:
            assert CODE_RE.match(violation.code), (name, violation.code)
            assert violation.message.strip(), name
            assert not any(text in violation.message for text in private_texts), name
            assert str(hc.THEFT) not in violation.message, name
            assert hc.hhmm(hc.THEFT) not in violation.message, name


# ---------------------------------------------------------------------------
# V-f: suspects, trades and evasive suspects (S4-R-36)
# ---------------------------------------------------------------------------
def _four_suspects(m: Any, kw: dict[str, Any]) -> None:
    kw["suspects"] = kw["suspects"][:4]


def _six_suspects(m: Any, kw: dict[str, Any]) -> None:
    kw["suspects"] = (*kw["suspects"], hc.extra_suspect(m, kw))


def _role(key: str, role: str) -> Any:
    return lambda m, kw: hc.edit_suspect(kw, key, public={"role": role})


def _unknown_culprit(m: Any, kw: dict[str, Any]) -> None:
    kw["solution"] = kw["solution"].model_copy(update={"culprit_key": "s_zoe"})


def _duplicated_key(m: Any, kw: dict[str, Any]) -> None:
    hc.edit_suspect(kw, "s_elena", public={"key": "s_dario"})


def _evasive(*keys: str) -> Any:
    return lambda m, kw: hc.set_evasive(kw, keys)


V_F: dict[str, tuple[Any, tuple[str, ...]]] = {
    "four_suspects": (_four_suspects, ("V-f",)),
    "six_suspects": (_six_suspects, ("V-f",)),
    "repeated_trade_between_innocents": (_role("s_elena", "guardia de sala"), ("V-f",)),
    "repeated_trade_ignoring_case_and_accents": (
        _role("s_elena", "Guardía de Sala"),
        ("V-f",),
    ),
    "innocent_with_the_trade_of_the_culprit": (
        _role("s_dario", "restauradora de obras"),
        ("V-f", "V-ded"),
    ),
    "culprit_not_a_suspect": (_unknown_culprit, ("V-f",)),
    "duplicated_suspect_key": (_duplicated_key, ("V-f",)),
    "no_evasive_suspect": (_evasive(), ("V-f",)),
    "one_evasive_suspect": (_evasive("s_ana"), ("V-f",)),
    "three_evasive_suspects": (_evasive("s_ana", "s_elena", "s_bruno"), ("V-f",)),
    "all_evasive_suspects": (_evasive(*PEOPLE), ("V-f",)),
}


@pytest.mark.parametrize("name", list(V_F))
def test_s4_ac17_a_hard_case_that_breaks_v_f_is_rejected(
    build: Any, validate: Any, name: str
) -> None:
    mutator, codes = V_F[name]
    assert_rejected(validate, build, mutator, *codes)


@pytest.mark.parametrize(
    "evasive",
    [("s_ana", "s_bruno"), ("s_bruno", "s_carla"), ("s_dario", "s_elena"), ("s_carla", "s_dario")],
)
def test_s4_ac17_the_two_evasive_suspects_may_be_any_of_the_five(
    build: Any, validate: Any, evasive: tuple[str, ...]
) -> None:
    """S4-R-36: drawn independently of guilt (culprit included or not)."""
    assert_approved(validate, build, _evasive(*evasive))


@pytest.mark.parametrize("level", ["easy", "medium"])
def test_s4_ac17_a_hard_case_labelled_with_another_level_is_rejected(
    build: Any, validate: Any, level: str
) -> None:
    assert_rejected(
        validate, build, lambda m, kw: kw.update(level=m.Level(level)), "V-f"
    )


# ---------------------------------------------------------------------------
# V-i'': the 2/2/2/2 layout and the honest pair
# ---------------------------------------------------------------------------
def _move(key: str, place: str) -> Any:
    return lambda m, kw: hc.ev(kw, key, location_key=place)


def _honest_pair_separated(m: Any, kw: dict[str, Any]) -> None:
    """Valid shape ({exc, exc} + {exc, distractor}) but the pair holds Carla and the liar."""
    hc.ev(kw, "e7", location_key=hc.PLACE_B)
    hc.ev(kw, "e8", location_key=hc.PLACE_A)


def _honest_pair_with_a_liar(m: Any, kw: dict[str, Any]) -> None:
    """Valid shape again, with Bruno and the liar Elena together in the garden."""
    hc.ev(kw, "e5", location_key=hc.PLACE_A)
    hc.ev(kw, "e7", location_key=hc.PLACE_B)


def _trace_in_the_motive_place(m: Any, kw: dict[str, Any]) -> None:
    hc.ev(kw, "e2", location_key=hc.MOTIVE)


V_I: dict[str, tuple[Any, tuple[str, ...]]] = {
    "distractor_in_the_scene": (_move("e8", hc.SCENE), ("V-i",)),
    "distractor_in_the_motive_place": (_move("e8", hc.MOTIVE), ("V-i",)),
    "exculpatory_moved_out_of_the_motive_place": (_move("e6", hc.PLACE_A), ("V-i",)),
    "motive_moved_out_of_the_motive_place": (_move("e3", hc.PLACE_A), ("V-i",)),
    "trace_moved_to_the_motive_place": (_trace_in_the_motive_place, ("V-i",)),
    "three_items_in_the_scene": (_move("e4", hc.SCENE), ("V-i",)),
    "three_items_in_the_storage": (_move("e7", hc.PLACE_B), ("V-i",)),
    "evidence_in_an_unknown_place": (_move("e8", "loc_unknown"), ("V-i",)),
    "honest_pair_separated": (_honest_pair_separated, ("V-i",)),
    "honest_pair_replaced_by_a_liar": (_honest_pair_with_a_liar, ("V-i",)),
}


@pytest.mark.parametrize("name", list(V_I))
def test_s4_ac17_a_hard_case_that_breaks_the_2_2_2_2_layout_is_rejected(
    build: Any, validate: Any, name: str
) -> None:
    mutator, codes = V_I[name]
    assert_rejected(validate, build, mutator, *codes)


def test_s4_ac17_the_pair_may_sit_in_either_of_the_two_other_places(
    build: Any, validate: Any
) -> None:
    """The honest pair is identified by its subjects, not by a fixed place."""

    def mutate(m: Any, kw: dict[str, Any]) -> None:
        for key in ("s_bruno", "s_carla"):
            hc.set_whereabouts(m, kw, key, hc.PLACE_B)
            hc.set_alibi(m, kw, key, place=hc.PLACE_B)
        hc.set_whereabouts(m, kw, "s_elena", hc.PLACE_A)
        hc.ev(kw, "e4", location_key=hc.PLACE_B)
        hc.ev(kw, "e7", location_key=hc.PLACE_B)
        hc.ev(kw, "e5", location_key=hc.PLACE_A)
        hc.ev(kw, "e8", location_key=hc.PLACE_A)
        hc.set_alibi(m, kw, "s_dario", place=hc.PLACE_A)
        hc.set_alibi(m, kw, "s_elena", place=hc.MOTIVE)
        hc.set_alibi(m, kw, "s_ana", place=hc.PLACE_A)

    result = validate(hc.hard_case(build, mutate))
    assert "V-i" not in codes_of(result)
    assert "V-t" not in codes_of(result)


# ---------------------------------------------------------------------------
# V-h / V-dis: evidence count, stances and the single distractor
# ---------------------------------------------------------------------------
def _seven_items(m: Any, kw: dict[str, Any]) -> None:
    hc.drop(kw, "e8")


def _second_distractor(m: Any, kw: dict[str, Any]) -> None:
    extra = hc.make_fact(
        m, "e9", m.EvidenceKind.DISTRACTOR, "distractor_notice", hc.PLACE_A, "s_elena",
        stance=m.Stance.NEUTRAL,
        base_text=hc.distractor_text("distractor_notice", hc.PLACE_A, "s_elena"),
    )
    kw["evidence"] = (*kw["evidence"], extra)


def _extra_incriminating(m: Any, kw: dict[str, Any]) -> None:
    hc.ev(
        kw, "e8", kind=m.EvidenceKind.PRESENCE, template_id="presence_camera",
        stance=m.Stance.INCRIMINATING, subject_key="s_ana", minute=440,
        mentions=(name_of("s_ana"),),
        base_text="La camara del jardin interior registro a Ana Beltran.",
    )


def _two_exculpatory_for_one_innocent(m: Any, kw: dict[str, Any]) -> None:
    hc.ev(
        kw, "e8", kind=m.EvidenceKind.ALIBI_PROOF, template_id="exculpatory_camera",
        stance=m.Stance.EXCULPATORY, subject_key="s_bruno", interval=m.Interval(start=420, end=480),
        base_text="La camara del almacen muestra a Bruno Salcedo alli entre las 07:00 y las 08:00.",
    )


def _no_motive(m: Any, kw: dict[str, Any]) -> None:
    hc.drop(kw, "e3")


def _incriminating_on_an_innocent(m: Any, kw: dict[str, Any]) -> None:
    hc.ev(kw, "e3", subject_key="s_dario")


V_H: dict[str, tuple[Any, tuple[str, ...]]] = {
    "seven_items_and_no_distractor": (_seven_items, ("V-h", "V-dis")),
    "nine_items_and_two_distractors": (_second_distractor, ("V-h", "V-dis")),
    "extra_incriminating_item": (_extra_incriminating, ("V-h",)),
    "two_exculpatory_items_for_one_innocent": (_two_exculpatory_for_one_innocent, ("V-h",)),
    "no_motive_item": (_no_motive, ("V-h",)),
    "incriminating_item_on_an_innocent": (_incriminating_on_an_innocent, ("V-h", "V-ded")),
}


@pytest.mark.parametrize("name", list(V_H))
def test_s4_ac17_a_hard_case_that_breaks_the_evidence_rules_is_rejected(
    build: Any, validate: Any, name: str
) -> None:
    mutator, codes = V_H[name]
    assert_rejected(validate, build, mutator, *codes)


def _distractor_from(template_id: str, text: str) -> Any:
    return lambda m, kw: hc.ev(kw, "e8", template_id=template_id, base_text=text)


def _distractor_text(text: str) -> Any:
    return lambda m, kw: hc.ev(kw, "e8", base_text=text)


PLACE = "En el almacen de restauracion"
DISTRACTOR_TEXT_DEFECTS: dict[str, str] = {
    "clock_hour": f"{PLACE} hay una planta que cuida Bruno Salcedo desde las 21:30.",
    "bare_hour": f"{PLACE} hay una planta que cuida Bruno Salcedo desde las 9.",
    "keyword_lock": f"{PLACE} hay una nota de Bruno Salcedo sobre una cerradura.",
    "keyword_debt": f"{PLACE} hay una nota de Bruno Salcedo sobre una deuda.",
    "keyword_blackmail": f"{PLACE} hay una nota de Bruno Salcedo sobre un chantaje.",
    "keyword_alarm": f"{PLACE} hay una nota de Bruno Salcedo sobre la alarma.",
    "authorship_culprit": f"{PLACE} hay una nota que dice que Bruno Salcedo es el culpable.",
    "authorship_verb": f"{PLACE} se dice que Bruno Salcedo robo la pieza.",
    "evidence_term": f"{PLACE} hay una huella junto a la planta de Bruno Salcedo.",
}


@pytest.mark.parametrize("name", list(DISTRACTOR_TEXT_DEFECTS))
def test_s4_ac17_a_hard_distractor_text_with_a_forbidden_element_is_rejected_by_v_dis(
    build: Any, validate: Any, name: str
) -> None:
    assert_rejected(validate, build, _distractor_text(DISTRACTOR_TEXT_DEFECTS[name]), "V-dis")


@pytest.mark.parametrize("stance", ["exculpatory", "incriminating"])
def test_s4_ac17_a_hard_distractor_that_exculpates_or_incriminates_is_rejected(
    build: Any, validate: Any, stance: str
) -> None:
    def mutate(m: Any, kw: dict[str, Any]) -> None:
        hc.ev(kw, "e8", stance=m.Stance(stance))

    assert_rejected(validate, build, mutate, "V-dis")


def test_s4_ac17_a_hard_distractor_with_a_minute_is_rejected(build: Any, validate: Any) -> None:
    assert_rejected(validate, build, lambda m, kw: hc.ev(kw, "e8", minute=430), "V-dis")


def test_s4_ac17_a_hard_distractor_with_an_interval_is_rejected(build: Any, validate: Any) -> None:
    def mutate(m: Any, kw: dict[str, Any]) -> None:
        hc.ev(kw, "e8", interval=m.Interval(start=410, end=420))

    assert_rejected(validate, build, mutate, "V-dis")


@pytest.mark.parametrize(
    "template_id", ["distractor_unknown", "presence_camera", "exculpatory_log", ""]
)
def test_s4_ac17_a_hard_distractor_from_a_foreign_template_is_rejected(
    build: Any, validate: Any, template_id: str
) -> None:
    assert_rejected(
        validate, build, lambda m, kw: hc.ev(kw, "e8", template_id=template_id), "V-dis"
    )


@pytest.mark.parametrize("subject", list(PEOPLE))
def test_s4_ac17_the_single_distractor_may_have_any_of_the_five_suspects_as_subject(
    build: Any, validate: Any, subject: str
) -> None:
    """Plan 6.3: the subject of the distractor is drawn among the 5 (no hour, neutral)."""

    def mutate(m: Any, kw: dict[str, Any]) -> None:
        hc.ev(
            kw, "e8", subject_key=subject, mentions=(name_of(subject),),
            base_text=hc.distractor_text("distractor_plant", hc.PLACE_B, subject),
        )

    assert_approved(validate, build, mutate)


def test_s4_ac17_each_approved_distractor_template_is_accepted_in_the_hard_case(
    build: Any, validate: Any
) -> None:
    for template in medium_v1.DISTRACTOR_TEMPLATES:
        text = hc.distractor_text(template.id, hc.PLACE_B, "s_bruno")
        assert_approved(validate, build, _distractor_from(template.id, text))


# ---------------------------------------------------------------------------
# V-ind: exactly 2 indirect items identified only by the trade
# ---------------------------------------------------------------------------
CULPRIT_TRADE = PEOPLE["s_ana"][2]
TRACE_OPEN = "En el suelo del despacho de la directora quedaron virutas metalicas de una ganzua"
INNOCENT_TRADE = PEOPLE["s_bruno"][2]
TRACE_TEXTS = {
    "with_the_full_name": f"{TRACE_OPEN}, herramienta de Ana Beltran, {CULPRIT_TRADE}.",
    "with_the_first_name": f"{TRACE_OPEN}, herramienta propia de {CULPRIT_TRADE} y de Ana.",
    "without_any_trade": f"{TRACE_OPEN}.",
    "with_the_trade_of_an_innocent": f"{TRACE_OPEN}, herramienta propia de {INNOCENT_TRADE}.",
    "with_two_trades": (
        f"{TRACE_OPEN}, herramienta propia de {CULPRIT_TRADE} y de {INNOCENT_TRADE}."
    ),
}


def _trace(text: str) -> Any:
    return lambda m, kw: hc.ev(kw, "e2", base_text=text)


def _directness(key: str, value: str) -> Any:
    return lambda m, kw: hc.ev(kw, key, directness=value)


def _role_exculpatory(subject: str, template: str = "exculpatory_role_witness") -> str:
    return hc.role_exculpatory_text(template, subject, hc.PLACE_A, (410, 470))


def _carla_trade_followed_by(name: str) -> Any:
    """The indirect exculpatory keeps Carla's trade and adds her name (full or first)."""
    trade = PEOPLE["s_carla"][2]
    text = _role_exculpatory("s_carla").replace(trade, f"{trade} {name}")
    return lambda m, kw: hc.ev(kw, "e7", base_text=text)


def _all_direct(m: Any, kw: dict[str, Any]) -> None:
    hc.ev(kw, "e2", directness="direct")
    hc.ev(kw, "e7", directness="direct")


def _trace_on_an_innocent(m: Any, kw: dict[str, Any]) -> None:
    hc.ev(
        kw, "e2", subject_key="s_bruno",
        base_text=f"{TRACE_OPEN}, herramienta propia de {INNOCENT_TRADE}.",
    )


def _exculpatory_on_the_culprit(m: Any, kw: dict[str, Any]) -> None:
    hc.ev(kw, "e7", subject_key="s_ana", base_text=_role_exculpatory("s_ana"))


V_IND: dict[str, tuple[Any, tuple[str, ...]]] = {
    "no_indirect_item": (_all_direct, ("V-ind",)),
    "only_the_trace_is_indirect": (_directness("e7", "direct"), ("V-ind",)),
    "only_the_exculpatory_is_indirect": (_directness("e2", "direct"), ("V-ind",)),
    "three_indirect_items": (_directness("e4", "indirect"), ("V-ind",)),
    "indirect_trace_names_the_culprit": (_trace(TRACE_TEXTS["with_the_full_name"]), ("V-ind",)),
    "indirect_trace_has_the_first_name": (_trace(TRACE_TEXTS["with_the_first_name"]), ("V-ind",)),
    "indirect_trace_without_the_trade": (_trace(TRACE_TEXTS["without_any_trade"]), ("V-ind",)),
    "indirect_trace_with_the_trade_of_an_innocent": (
        _trace(TRACE_TEXTS["with_the_trade_of_an_innocent"]),
        ("V-ind",),
    ),
    "indirect_trace_with_two_trades": (_trace(TRACE_TEXTS["with_two_trades"]), ("V-ind",)),
    "indirect_trace_identifying_an_innocent": (_trace_on_an_innocent, ("V-ind",)),
    "indirect_trace_with_mentions": (
        lambda m, kw: hc.ev(kw, "e2", mentions=(name_of("s_ana"),)),
        ("V-ind",),
    ),
    "indirect_exculpatory_with_mentions": (
        lambda m, kw: hc.ev(kw, "e7", mentions=(name_of("s_carla"),)),
        ("V-ind",),
    ),
    "indirect_exculpatory_names_the_subject": (
        _carla_trade_followed_by("Carla Quispe"),
        ("V-ind",),
    ),
    "indirect_exculpatory_with_the_first_name": (_carla_trade_followed_by("Carla"), ("V-ind",)),
    "indirect_exculpatory_with_the_trade_of_another": (
        lambda m, kw: hc.ev(kw, "e7", base_text=_role_exculpatory("s_dario")),
        ("V-ind",),
    ),
    "indirect_exculpatory_without_any_trade": (
        lambda m, kw: hc.ev(
            kw, "e7",
            base_text="Varias personas vieron que alguien estuvo en el jardin interior de "
            "forma continua entre las 06:50 y las 07:50.",
        ),
        ("V-ind",),
    ),
    "indirect_exculpatory_on_the_culprit": (_exculpatory_on_the_culprit, ("V-ind",)),
    "indirect_exculpatory_from_a_foreign_template": (
        lambda m, kw: hc.ev(kw, "e7", template_id="exculpatory_witness"),
        ("V-ind",),
    ),
}


@pytest.mark.parametrize("name", list(V_IND))
def test_s4_ac17_a_hard_case_that_breaks_the_indirect_rules_is_rejected_by_v_ind(
    build: Any, validate: Any, name: str
) -> None:
    mutator, codes = V_IND[name]
    assert_rejected(validate, build, mutator, *codes)


@pytest.mark.parametrize("template", [t.id for t in hard_v1.EXCULPATORY_ROLE_TEMPLATES])
@pytest.mark.parametrize("subject", ["s_bruno", "s_carla", "s_dario", "s_elena"])
def test_s4_ac17_the_indirect_exculpatory_may_clear_any_of_the_four_innocents(
    build: Any, validate: Any, subject: str, template: str
) -> None:
    """Plan 6.3: the subject is drawn among the 4; each approved template is accepted."""

    def mutate(m: Any, kw: dict[str, Any]) -> None:
        key = hc.EXCULPATORY_OF[subject]
        new = hc.make_exculpatory(m, key, template, subject, indirect=True)
        carla = hc.make_exculpatory(m, "e7", "exculpatory_witness", "s_carla")
        kw["evidence"] = tuple(
            new if e.key == key else carla if e.key == "e7" else e for e in kw["evidence"]
        )

    assert_approved(validate, build, mutate)


# ---------------------------------------------------------------------------
# V-fa: exactly 2 lying innocents (S4-R-34)
# ---------------------------------------------------------------------------
def _alibi(key: str, **fields: Any) -> Any:
    return lambda m, kw: hc.set_alibi(m, kw, key, **fields)


def _span(key: str, start: int, end: int) -> Any:
    return lambda m, kw: hc.set_span(m, kw, key, start, end)


V_FA: dict[str, tuple[Any, tuple[str, ...]]] = {
    "one_liar": (_alibi("s_dario", place=hc.MOTIVE), ("V-fa",)),
    "three_liars": (_alibi("s_bruno", place=hc.PLACE_B), ("V-fa",)),
    "liar_declares_the_scene": (_alibi("s_dario", place=hc.SCENE), ("V-fa",)),
    "second_liar_declares_the_scene": (_alibi("s_elena", place=hc.SCENE), ("V-fa",)),
    "liar_interval_differs_from_the_exculpatory": (_alibi("s_dario", start=410), ("V-fa",)),
    "liar_interval_wider_than_the_exculpatory": (_alibi("s_dario", end=480), ("V-fa",)),
    "liar_interval_ends_at_the_theft": (_span("s_dario", 415, hc.THEFT), ("V-fa",)),
    "liar_interval_starts_at_the_theft": (_span("s_elena", hc.THEFT, 470), ("V-fa",)),
    "honest_interval_differs_from_the_exculpatory": (_alibi("s_bruno", start=430), ("V-fa",)),
    "liar_exculpatory_at_the_declared_place": (_move("e6", hc.PLACE_B), ("V-fa",)),
}


@pytest.mark.parametrize("name", list(V_FA))
def test_s4_ac17_a_hard_case_that_breaks_the_lying_innocent_rules_is_rejected(
    build: Any, validate: Any, name: str
) -> None:
    mutator, codes = V_FA[name]
    assert_rejected(validate, build, mutator, *codes)


# ---------------------------------------------------------------------------
# V-t: companion, honest pair and contradictory testimonies (S4-R-35)
# ---------------------------------------------------------------------------
def _companion(key: str, companion: str | None) -> Any:
    return lambda m, kw: hc.set_alibi(m, kw, key, companion=companion)


def _fact_names_another(m: Any, kw: dict[str, Any]) -> None:
    private = hc.get_suspect(kw, "s_bruno").private
    other = hc.alibi_texts(hc.PLACE_A, name_of("s_dario"), 420, 480)[1]
    hc.edit_suspect(
        kw, "s_bruno", private={"authorized_facts": (private.authorized_facts[0], other)}
    )


def _honest_pair_in_different_places(m: Any, kw: dict[str, Any]) -> None:
    hc.set_whereabouts(m, kw, "s_carla", hc.PLACE_A, hc.MOTIVE)
    hc.set_alibi(m, kw, "s_carla", place=hc.MOTIVE)


def _no_contradictory_pair(m: Any, kw: dict[str, Any]) -> None:
    """Ana (garden, with Elena), Elena and Dario (both garden, with Bruno): all agree."""
    hc.set_alibi(m, kw, "s_dario", place=hc.PLACE_A)
    hc.set_alibi(m, kw, "s_elena", place=hc.PLACE_A, companion=name_of("s_bruno"))


V_T: dict[str, tuple[Any, tuple[str, ...]]] = {
    "honest_without_companion": (_companion("s_bruno", None), ("V-t",)),
    "culprit_without_companion": (_companion("s_ana", None), ("V-t",)),
    "liar_without_companion": (_companion("s_dario", None), ("V-t",)),
    "honest_names_himself": (_companion("s_bruno", name_of("s_bruno")), ("V-t",)),
    "culprit_names_himself": (_companion("s_ana", name_of("s_ana")), ("V-t",)),
    "liar_names_himself": (_companion("s_elena", name_of("s_elena")), ("V-t",)),
    "liar_names_a_non_suspect": (_companion("s_elena", hc.NON_SUSPECT), ("V-t",)),
    "honest_names_a_non_suspect": (_companion("s_carla", hc.NON_SUSPECT), ("V-t",)),
    "companion_by_first_name_only": (_companion("s_bruno", "Carla"), ("V-t",)),
    "two_companions": (
        _companion("s_bruno", f"{name_of('s_carla')} y {name_of('s_dario')}"),
        ("V-t",),
    ),
    "authorized_fact_names_another_companion": (_fact_names_another, ("V-t",)),
    "honest_pair_not_mutual": (_companion("s_bruno", name_of("s_dario")), ("V-t",)),
    "honest_pair_in_different_places": (_honest_pair_in_different_places, ("V-t",)),
    "culprit_in_the_place_of_his_companion": (_alibi("s_ana", place=hc.MOTIVE), ("V-t",)),
    "dario_in_the_place_of_his_companion": (_alibi("s_dario", place=hc.PLACE_A), ("V-t",)),
    "elena_in_the_place_of_her_companion": (
        _alibi("s_elena", place=hc.PLACE_A, companion=name_of("s_bruno")),
        ("V-t",),
    ),
    "no_contradictory_pair_at_all": (_no_contradictory_pair, ("V-t",)),
}


@pytest.mark.parametrize("name", list(V_T))
def test_s4_ac17_a_hard_case_that_breaks_the_companion_rules_is_rejected_by_v_t(
    build: Any, validate: Any, name: str
) -> None:
    mutator, codes = V_T[name]
    assert_rejected(validate, build, mutator, *codes)


def _pick_place(companions_place: str) -> str:
    return next(p for p in (hc.MOTIVE, hc.PLACE_A, hc.PLACE_B) if p != companions_place)


@pytest.mark.parametrize("companion", ["s_bruno", "s_carla", "s_dario", "s_elena"])
def test_s4_ac40_the_culprit_may_name_any_other_suspect_if_the_places_differ(
    build: Any, validate: Any, companion: str
) -> None:
    place = _pick_place(hc.DECLARED[companion][0])
    assert_approved(
        validate, build, _alibi("s_ana", place=place, companion=name_of(companion))
    )


@pytest.mark.parametrize("companion", ["s_ana", "s_bruno", "s_carla"])
def test_s4_ac40_a_liar_may_name_any_other_suspect_if_the_places_differ(
    build: Any, validate: Any, companion: str
) -> None:
    """Dario (real place: motive) declares the storage, which differs from the others'."""
    assert hc.DECLARED[companion][0] != hc.PLACE_B
    assert_approved(validate, build, _alibi("s_dario", companion=name_of(companion)))


@pytest.mark.parametrize("companion", ["s_bruno", "s_carla", "s_dario"])
def test_s4_ac40_the_second_liar_may_name_any_other_suspect_if_the_places_differ(
    build: Any, validate: Any, companion: str
) -> None:
    """Elena (real place: storage) declares the motive place (Ana is left out: she names Elena,
    and a mutual pair of dishonest suspects is not generated, though not forbidden here)."""
    assert hc.DECLARED[companion][0] != hc.MOTIVE
    assert_approved(validate, build, _alibi("s_elena", companion=name_of(companion)))


# ---------------------------------------------------------------------------
# V-q8 (S4-AC-35): the culprit's alibi is displaced, in Hard too
# ---------------------------------------------------------------------------
REJECTED_ALIBIS = {
    "centered": (407, 467),
    "shifted_plus_7": (414, 474),
    "shifted_minus_14": (393, 453),
    "shifted_14_and_a_half": (421, 482),
    "end_is_the_theft_minute": (377, 437),
    "start_is_the_theft_minute": (437, 497),
}
ACCEPTED_ALIBIS = {
    "shifted_plus_15": (422, 482),
    "shifted_minus_15": (392, 452),
    "shifted_15_and_a_half": (422, 483),
    "shifted_minus_20": (377, 457),
    "shifted_plus_30": (427, 507),
}


@pytest.mark.parametrize("name", list(REJECTED_ALIBIS))
def test_s4_ac35_a_hard_culprit_alibi_centered_or_near_the_theft_is_rejected_by_v_q8(
    build: Any, validate: Any, name: str
) -> None:
    start, end = REJECTED_ALIBIS[name]
    assert_rejected(validate, build, _alibi("s_ana", start=start, end=end), "V-q8")


@pytest.mark.parametrize("name", list(ACCEPTED_ALIBIS))
def test_s4_ac35_a_hard_culprit_alibi_displaced_by_at_least_15_minutes_is_accepted(
    build: Any, validate: Any, name: str
) -> None:
    start, end = ACCEPTED_ALIBIS[name]
    assert_approved(validate, build, _alibi("s_ana", start=start, end=end))


def test_s4_ac35_the_alibi_of_a_hard_innocent_may_be_centered(build: Any, validate: Any) -> None:
    """V-q8 only reads the culprit."""
    assert_approved(validate, build, _span("s_dario", 407, 467))


# ---------------------------------------------------------------------------
# V-ded / V-k / V-h: the solution is unique (AC-39 side of the validator)
# ---------------------------------------------------------------------------
def _liar_presence(m: Any, kw: dict[str, Any]) -> None:
    hc.ev(
        kw, "e8", kind=m.EvidenceKind.PRESENCE, template_id="presence_log", location_key=hc.SCENE,
        stance=m.Stance.INCRIMINATING, subject_key="s_dario", minute=440,
        mentions=(name_of("s_dario"),),
        base_text="El registro de accesos del despacho anota la entrada de Dario Vega a las 07:20.",
    )


V_DED: dict[str, tuple[Any, tuple[str, ...]]] = {
    "liar_exculpatory_in_the_scene": (_move("e6", hc.SCENE), ("V-ded",)),
    "second_liar_exculpatory_in_the_scene": (_move("e5", hc.SCENE), ("V-ded",)),
    "liar_exculpatory_does_not_cover_the_window": (_span("s_dario", 430, 475), ("V-ded",)),
    "honest_exculpatory_does_not_cover_the_window": (_span("s_bruno", 430, 480), ("V-ded",)),
    "liar_without_exculpatory": (lambda m, kw: hc.drop(kw, "e6"), ("V-h", "V-ded")),
    "honest_without_exculpatory": (lambda m, kw: hc.drop(kw, "e4"), ("V-h", "V-ded")),
    "liar_with_incriminating_presence": (_liar_presence, ("V-h", "V-ded")),
    "presence_outside_the_crime_window": (
        lambda m, kw: hc.ev(kw, "e1", minute=470),
        ("V-ded",),
    ),
    "culprit_alibi_not_contradicted": (_alibi("s_ana", place=hc.SCENE), ("V-k",)),
}


@pytest.mark.parametrize("name", list(V_DED))
def test_s4_ac17_a_hard_case_with_more_than_one_possible_solution_is_rejected(
    build: Any, validate: Any, name: str
) -> None:
    mutator, codes = V_DED[name]
    assert_rejected(validate, build, mutator, *codes)


def test_s4_ac39_only_the_culprit_is_compatible_with_the_crime_in_the_valid_case(
    build: Any, validate: Any
) -> None:
    case = hc.hard_case(build, strict=True)
    assert hc.compatible_with_the_crime(case) == {hc.CULPRIT}
    assert validate(case).ok is True


def test_s4_ac39_a_liar_with_incriminating_presence_is_a_real_second_solution_and_is_rejected(
    build: Any, validate: Any
) -> None:
    case = hc.hard_case(build, _liar_presence)
    assert hc.compatible_with_the_crime(case) == {"s_ana", "s_dario"}
    assert_rejected(validate, build, _liar_presence, "V-h", "V-ded")


# ---------------------------------------------------------------------------
# Easy and Medium keep their rules: no V-ind, V-t or Hard layout outside Hard
# ---------------------------------------------------------------------------
def _medium(build: Any, mutator: Any) -> Any:
    return medium_tests.medium_case(build, mutator)


def test_s4_ac17_medium_still_rejects_indirect_evidence_with_v_f_and_never_v_ind(
    build: Any, validate: Any
) -> None:
    result = validate(_medium(build, lambda m, kw: hc.ev(kw, "e1", directness="indirect")))
    assert "V-f" in codes_of(result)
    assert codes_of(result) & {"V-ind", "V-t"} == set()


def test_s4_ac17_medium_still_rejects_an_evasive_suspect_with_v_f(
    build: Any, validate: Any
) -> None:
    def mutate(m: Any, kw: dict[str, Any]) -> None:
        hc.edit_suspect(kw, "s_dario", private={"cooperative": False})

    assert "V-f" in codes_of(validate(_medium(build, mutate)))


def test_s4_ac17_medium_does_not_apply_v_t_to_an_alibi_that_names_a_companion(
    build: Any, validate: Any
) -> None:
    """V-t is Hard-only: a Medium alibi that names another suspect is not a violation."""

    def mutate(m: Any, kw: dict[str, Any]) -> None:
        private = hc.get_suspect(kw, "s_bruno").private
        claim = private.declared_alibi.model_copy(
            update={"base_text": "Estuve en el jardin interior con Carla Quispe toda la manana."}
        )
        hc.edit_suspect(kw, "s_bruno", private={"declared_alibi": claim})

    result = validate(_medium(build, mutate))
    assert result.violations == ()


def test_s4_ac17_medium_rejects_the_hard_two_exculpatory_layout_with_v_i(
    build: Any, validate: Any
) -> None:
    """Medium keeps {exculpatory, distractor} in both free places (V-i' unchanged)."""

    def mutate(m: Any, kw: dict[str, Any]) -> None:
        hc.ev(
            kw, "e7", kind=m.EvidenceKind.ALIBI_PROOF, template_id="alibi_camera",
            stance=m.Stance.EXCULPATORY, interval=m.Interval(start=410, end=480), mentions=(),
        )

    assert "V-i" in codes_of(validate(_medium(build, mutate)))


@pytest.mark.parametrize("change", ["indirect", "evasive"])
def test_s4_ac17_easy_still_rejects_indirect_evidence_and_evasive_suspects_with_v_f(
    build: Any, validate: Any, change: str
) -> None:
    kw = build.case_kwargs()
    if change == "indirect":
        hc.ev(kw, "e1", directness="indirect")
    else:
        hc.edit_suspect(kw, "s_bruno", private={"cooperative": False})
    result = validate(build.m.CanonicalCase.model_construct(**kw))
    assert "V-f" in codes_of(result)
    assert codes_of(result) & {"V-ind", "V-t"} == set()


def test_s4_ac17_easy_does_not_apply_v_t_to_an_alibi_that_names_a_companion(
    build: Any, validate: Any
) -> None:
    kw = build.case_kwargs()
    private = hc.get_suspect(kw, "s_bruno").private
    claim = private.declared_alibi.model_copy(
        update={"base_text": "Dice que hizo la ronda por el jardin con Carla Quispe."}
    )
    hc.edit_suspect(kw, "s_bruno", private={"declared_alibi": claim})
    result = validate(build.m.CanonicalCase(**kw))
    assert result.violations == ()


# ---------------------------------------------------------------------------
# union of the negatives (used by the message-leak test above)
# ---------------------------------------------------------------------------
ALL_NEGATIVES: dict[str, tuple[Any, tuple[str, ...]]] = {
    **{f"f_{k}": v for k, v in V_F.items()},
    **{f"i_{k}": v for k, v in V_I.items()},
    **{f"h_{k}": v for k, v in V_H.items()},
    **{f"ind_{k}": v for k, v in V_IND.items()},
    **{f"fa_{k}": v for k, v in V_FA.items()},
    **{f"t_{k}": v for k, v in V_T.items()},
    **{f"ded_{k}": v for k, v in V_DED.items()},
}
