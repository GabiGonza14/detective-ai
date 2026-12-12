"""S4-T10 (Red): rules of `CoherenceValidator` by level (Medium): V-f, V-h, V-i', V-dis, V-fa, V-q8.

Spec refs: S4-R-15, S4-R-32, S4-R-33, S4-BR-12; S4-AC-16, S4-AC-17, S4-AC-35, S4-AC-38;
plan 5.3 (revised 10/12/2026, Issue #48).

ASSUMED API (fixed by plan 5.3; same entry point as test_coherence.py)

    CoherenceValidator().validate(case) -> CoherenceResult(ok, violations: tuple[Violation, ...])
    Violation.code: the existing codes plus "V-dis", "V-fa" and "V-q8" (new, only outside Easy).
    ASSUMPTION: the Medium distribution rule V-i' reports under the existing code "V-i" (the
    spec names it V-i' only to tell it apart from the Easy one).

    V-f   Medium: 4 distinct suspects (LEVEL_RULES), culprit among them, all cooperative,
          all direct.
    V-h   Medium: 8 evidence items; incriminating = presence, method trace and motive of the
          culprit; 1 exculpatory per innocent; `rules.distractors` (2) with stance NEUTRAL and
          kind DISTRACTOR.
    V-i'  Medium: scene = {presence, trace}; motive place = {motive, exculpatory};
          the other two places = {exculpatory, distractor}.
    V-dis number of distractors; stance neutral; `minute` and `interval` null; `template_id` in
          `medium_v1.DISTRACTOR_TEMPLATES`; text without hours, method/motive keywords, authorship
          (regex or verb near a name) or evidence terms.
    V-fa  innocents whose declared place is not in their `whereabouts` are the liars: Medium
          requires EXACTLY `min_innocent_false_alibis` (1). Liar: (a) declared interval ==
          interval of their exculpatory evidence; (b) declared place != scene; (c) neither end
          equals the theft minute; (d) the exculpatory is in a place != the declared one.
          Honest innocents: declared place == real place and declared interval == their
          exculpatory interval.
    V-q8  S4-R-32: |midpoint of the culprit's alibi - theft minute| >= 15 and neither end equals
          the theft minute. Easy: not applied.

The Medium cases are HAND-BUILT here (they do not depend on the engine of S4-T11). The valid one is
built strictly through the model (it needs S4-T9); the negatives use `model_construct` plus
`model_copy`, as in test_coherence.py (the validator must not rely on construction).

Hand-built Medium case (theft 437, crime window W = [425, 450], 4 places, 8 evidence items):
    scene  loc_office   e1 presence(Ana, 435)  e2 method trace(Ana)
    motive loc_hall     e3 motive(Ana)         e6 exculpatory(Dario, 410-480)
    A      loc_garden   e4 exculpatory(Bruno, 420-480)        e7 distractor(Dario)
    B      loc_storage  e5 exculpatory(Carla, 400-470)        e8 distractor(Bruno)
    Ana (culprit) declares the garden 377-457: midpoint 417 = theft - 20 (S4-R-32).
    Carla is the single lying innocent: declares the garden 400-470 (not the scene), was in storage.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

import pytest

THEFT = 437
WINDOW = (425, 450)
CODE_RE = re.compile(r"^V-(b|c|d|e|f|h|i|j|k|ded|loc|dis|fa|q8)$")

Mutator = Callable[[Any, dict[str, Any]], None]


def need(obj: Any, name: str) -> Any:
    if not hasattr(obj, name):
        pytest.fail(f"{obj.__name__}.{name} does not exist yet (Red phase)", pytrace=False)
    return getattr(obj, name)


# ---------------------------------------------------------------------------
# kwargs editing helpers
# ---------------------------------------------------------------------------
def _ev(kw: dict[str, Any], key: str, **updates: Any) -> None:
    kw["evidence"] = tuple(
        e.model_copy(update=updates) if e.key == key else e for e in kw["evidence"]
    )


def _drop(kw: dict[str, Any], *keys: str) -> None:
    kw["evidence"] = tuple(e for e in kw["evidence"] if e.key not in keys)


def _suspect(
    kw: dict[str, Any], key: str, *, public: dict | None = None, private: dict | None = None
) -> None:
    out = []
    for s in kw["suspects"]:
        if s.public.key == key:
            if public:
                s = s.model_copy(update={"public": s.public.model_copy(update=public)})
            if private:
                s = s.model_copy(update={"private": s.private.model_copy(update=private)})
        out.append(s)
    kw["suspects"] = tuple(out)


def _alibi(kw: dict[str, Any], key: str, **updates: Any) -> None:
    claim = next(s for s in kw["suspects"] if s.public.key == key).private.declared_alibi
    _suspect(kw, key, private={"declared_alibi": claim.model_copy(update=updates)})


def _both(m: Any, kw: dict[str, Any], key: str, evidence_key: str, start: int, end: int) -> None:
    """Same interval in the declared alibi and in the exculpatory evidence of an innocent."""
    interval = m.Interval(start=start, end=end)
    _alibi(kw, key, interval=interval)
    _ev(kw, evidence_key, interval=interval)


def _distractor(
    m: Any, key: str, template: str, place: str, subject: str, name: str, text: str
) -> Any:
    return m.EvidenceFact(
        key=key,
        kind=need(m.EvidenceKind, "DISTRACTOR"),
        template_id=template,
        location_key=place,
        subject_key=subject,
        stance=need(m.Stance, "NEUTRAL"),
        directness="direct",
        minute=None,
        interval=None,
        mentions=(name,),
        base_text=text,
    )


# ---------------------------------------------------------------------------
# the hand-built Medium case
# ---------------------------------------------------------------------------
def medium_kwargs(build: Any) -> dict[str, Any]:
    m = build.m
    kw = build.case_kwargs()
    ana, bruno, carla = kw["suspects"]
    iv = m.Interval

    ana = ana.model_copy(
        update={
            "private": ana.private.model_copy(
                update={
                    "declared_alibi": ana.private.declared_alibi.model_copy(
                        update={"interval": iv(start=377, end=457)}
                    )
                }
            )
        }
    )
    carla = carla.model_copy(
        update={
            "private": carla.private.model_copy(
                update={
                    "declared_alibi": m.AlibiClaim(
                        location_key="loc_garden",
                        interval=iv(start=400, end=470),
                        base_text="Afirma que estuvo en el jardin interior leyendo en un banco.",
                    )
                }
            )
        }
    )
    dario = m.Suspect(
        public=m.SuspectPublic(
            key="s_dario",
            name="Dario Vega",
            role="chofer",
            base_description="Chofer de la galeria que reparte encargos por la ciudad.",
        ),
        private=m.SuspectPrivate(
            cooperative=True,
            declared_alibi=m.AlibiClaim(
                location_key="loc_hall",
                interval=iv(start=410, end=480),
                base_text="Dice que estuvo en el vestibulo principal atendiendo a los visitantes.",
            ),
            whereabouts=(("loc_hall", iv(start=410, end=480)),),
            secret="Dario cobro horas extra que nunca trabajo y teme que lo descubran.",
            authorized_facts=("Atendio a los visitantes en el vestibulo.",),
        ),
    )
    e6 = m.EvidenceFact(
        key="e6",
        kind=m.EvidenceKind.ALIBI_PROOF,
        template_id="alibi_witness",
        location_key="loc_hall",
        subject_key="s_dario",
        stance=m.Stance.EXCULPATORY,
        directness="direct",
        minute=None,
        interval=iv(start=410, end=480),
        mentions=("Dario Vega",),
        base_text=(
            "Varios visitantes vieron a Dario Vega en el vestibulo principal de forma continua."
        ),
    )
    e7 = _distractor(
        m, "e7", "distractor_notice", "loc_garden", "s_dario", "Dario Vega",
        "En el jardín interior cuelga un aviso firmado por Dario Vega que pide mantener el orden.",
    )
    e8 = _distractor(
        m, "e8", "distractor_birthday_card", "loc_storage", "s_bruno", "Bruno Salcedo",
        "En el almacén de restauración hay una tarjeta de felicitación para Bruno Salcedo, "
        "firmada por varios colegas.",
    )
    kw.update(
        engine_version="facts-engine-3",
        catalog_version="medium-v1",
        level=m.Level.MEDIUM,
        suspects=(ana, bruno, carla, dario),
        evidence=(*kw["evidence"], e6, e7, e8),
    )
    return kw


def medium_case(build: Any, mutator: Mutator | None = None, *, strict: bool = False) -> Any:
    kw = medium_kwargs(build)
    if mutator is not None:
        mutator(build.m, kw)
    case = build.m.CanonicalCase
    return case(**kw) if strict else case.model_construct(**kw)


def compatible_with_the_crime(case: Any) -> set[str]:
    """Suspects with incriminating presence at the scene inside the crime window AND a declared
    alibi that this presence contradicts. Independent of the validator."""
    culprit_key = case.solution.culprit_key
    events = case.solution.timeline.events
    arrive = [e.minute for e in events if e.kind == "arrive" and e.actor_key == culprit_key]
    leave = [e.minute for e in events if e.kind == "leave" and e.actor_key == culprit_key]
    start, end = min(arrive), max(leave)
    found: set[str] = set()
    for s in case.suspects:
        alibi = s.private.declared_alibi
        for e in case.evidence:
            if (
                e.kind == "presence"
                and e.stance == "incriminating"
                and e.subject_key == s.public.key
                and e.location_key == case.scene_key
                and e.minute is not None
                and start <= e.minute <= end
                and e.location_key != alibi.location_key
                and alibi.interval.start <= e.minute <= alibi.interval.end
            ):
                found.add(s.public.key)
    return found


@pytest.fixture
def validate() -> Any:
    from app.domain.coherence import CoherenceValidator

    return CoherenceValidator().validate


def codes_of(result: Any) -> set[str]:
    return {v.code for v in result.violations}


def assert_flags(validate: Any, case: Any, *codes: str) -> None:
    result = validate(case)
    assert result.ok is False, f"expected {codes}, got a passing result"
    found = codes_of(result)
    missing = [c for c in codes if c not in found]
    assert not missing, f"missing {missing}, got {sorted(found)}"


# ---------------------------------------------------------------------------
# valid Medium case
# ---------------------------------------------------------------------------
def test_s4_ac16_a_valid_hand_built_medium_case_is_approved(build: Any, validate: Any) -> None:
    case = medium_case(build, strict=True)
    result = validate(case)
    assert result.violations == ()
    assert result.ok is True


def test_s4_ac16_the_hand_built_case_has_the_medium_parameters(build: Any) -> None:
    from app.domain.levels import LEVEL_RULES

    case = medium_case(build, strict=True)
    rules = LEVEL_RULES[case.level]
    assert len(case.suspects) == rules.suspects == 4
    assert len(case.evidence) == rules.evidence == 8
    assert sum(1 for e in case.evidence if e.kind == "distractor") == rules.distractors == 2
    liars = [
        s.public.key
        for s in case.suspects
        if s.public.key != case.solution.culprit_key
        and s.private.declared_alibi.location_key not in {loc for loc, _ in s.private.whereabouts}
    ]
    assert liars == ["s_carla"]
    assert len(liars) == rules.min_innocent_false_alibis


def test_s4_ac16_validation_is_deterministic_and_does_not_mutate_a_medium_case(
    build: Any, validate: Any
) -> None:
    case = medium_case(build, lambda m, kw: _ev(kw, "e7", minute=430))
    snapshot = case.model_dump()
    first, second = validate(case), validate(case)
    assert [(v.code, v.message) for v in first.violations] == [
        (v.code, v.message) for v in second.violations
    ]
    assert first.violations
    assert case.model_dump() == snapshot


def test_s4_ac17_result_codes_are_well_formed_and_messages_do_not_leak_private_texts(
    build: Any, validate: Any
) -> None:
    def mutate(m: Any, kw: dict[str, Any]) -> None:
        _alibi(kw, "s_carla", location_key="loc_office")  # liar declaring the scene
        _ev(kw, "e7", base_text="Una huella de Dario Vega en el jardín interior, a las 21:30.")

    case = medium_case(build, mutate)
    result = validate(case)
    assert result.ok is False
    private_texts = [s.private.secret for s in case.suspects]
    private_texts += [s.private.declared_alibi.base_text for s in case.suspects]
    private_texts += [case.solution.method_text, case.solution.motive_text]
    for violation in result.violations:
        assert CODE_RE.match(violation.code), violation.code
        assert violation.message.strip()
        assert not any(text in violation.message for text in private_texts)


# ---------------------------------------------------------------------------
# AC-17: negative cases (code expected for each defect)
# ---------------------------------------------------------------------------
def _three_suspects(m: Any, kw: dict[str, Any]) -> None:
    kw["suspects"] = kw["suspects"][:3]


def _five_suspects(m: Any, kw: dict[str, Any]) -> None:
    dario = kw["suspects"][3]
    public = dario.public.model_copy(
        update={"key": "s_elena", "name": "Elena Rojas", "role": "archivista"}
    )
    elena = dario.model_copy(update={"public": public})
    kw["suspects"] = (*kw["suspects"], elena)


def _evasive(m: Any, kw: dict[str, Any]) -> None:
    _suspect(kw, "s_dario", private={"cooperative": False})


def _indirect_evidence(m: Any, kw: dict[str, Any]) -> None:
    _ev(kw, "e1", directness="indirect")


def _unknown_culprit(m: Any, kw: dict[str, Any]) -> None:
    kw["solution"] = kw["solution"].model_copy(update={"culprit_key": "s_zoe"})


def _extra_incriminating(m: Any, kw: dict[str, Any]) -> None:
    _ev(
        kw, "e7", kind=m.EvidenceKind.PRESENCE, template_id="presence_log",
        stance=m.Stance.INCRIMINATING, subject_key="s_ana", minute=440, mentions=("Ana Beltran",),
        base_text="El registro de accesos del jardin anota la entrada de Ana Beltran.",
    )


def _incriminating_on_the_liar(m: Any, kw: dict[str, Any]) -> None:
    _ev(
        kw, "e7", kind=m.EvidenceKind.PRESENCE, template_id="presence_log",
        stance=m.Stance.INCRIMINATING, subject_key="s_carla", location_key="loc_office",
        minute=440, mentions=("Carla Quispe",),
        base_text="El registro de accesos del despacho anota la entrada de Carla Quispe.",
    )


def _no_exculpatory_for_an_innocent(m: Any, kw: dict[str, Any]) -> None:
    _drop(kw, "e6")


def _two_exculpatory_for_one_innocent(m: Any, kw: dict[str, Any]) -> None:
    _ev(
        kw, "e8", kind=m.EvidenceKind.ALIBI_PROOF, template_id="alibi_camera",
        stance=m.Stance.EXCULPATORY, subject_key="s_bruno",
        interval=m.Interval(start=420, end=480),
        base_text="El registro de rondas del almacen anota a Bruno Salcedo de forma continua.",
    )


def _seven_evidence_items(m: Any, kw: dict[str, Any]) -> None:
    _drop(kw, "e8")


def _nine_evidence_items(m: Any, kw: dict[str, Any]) -> None:
    kw["evidence"] = (
        *kw["evidence"],
        _distractor(
            m, "e9", "distractor_plant", "loc_storage", "s_ana", "Ana Beltran",
            "En el almacén de restauración hay una planta con una etiqueta que indica que "
            "la cuida Ana Beltran.",
        ),
    )


def _distractor_not_neutral_in_v_h(m: Any, kw: dict[str, Any]) -> None:
    _ev(kw, "e7", stance=m.Stance.INCRIMINATING)


def _distractor_in_the_scene(m: Any, kw: dict[str, Any]) -> None:
    _ev(kw, "e7", location_key="loc_office")


def _both_distractors_in_one_place(m: Any, kw: dict[str, Any]) -> None:
    _ev(kw, "e8", location_key="loc_garden")


def _exculpatory_in_the_wrong_place(m: Any, kw: dict[str, Any]) -> None:
    _ev(kw, "e6", location_key="loc_garden")  # the motive place keeps only the motive


def _motive_place_without_exculpatory_but_with_a_distractor(m: Any, kw: dict[str, Any]) -> None:
    _ev(kw, "e7", location_key="loc_hall")


def _presence_outside_the_window(m: Any, kw: dict[str, Any]) -> None:
    _ev(kw, "e1", minute=470)


def _culprit_alibi_not_contradicted(m: Any, kw: dict[str, Any]) -> None:
    _alibi(kw, "s_ana", location_key="loc_office")


def _liar_same_role_as_the_culprit(m: Any, kw: dict[str, Any]) -> None:
    _suspect(kw, "s_carla", public={"role": "restauradora"})


def _honest_innocent_not_cleared(m: Any, kw: dict[str, Any]) -> None:
    _both(m, kw, "s_dario", "e6", 430, 480)


NEGATIVES: dict[str, tuple[Mutator, tuple[str, ...]]] = {
    # V-f
    "three_suspects": (_three_suspects, ("V-f",)),
    "five_suspects": (_five_suspects, ("V-f",)),
    "evasive_suspect_in_medium": (_evasive, ("V-f",)),
    "indirect_evidence_in_medium": (_indirect_evidence, ("V-f",)),
    "culprit_not_a_suspect": (_unknown_culprit, ("V-f",)),
    # V-h
    "extra_incriminating_item": (_extra_incriminating, ("V-h",)),
    "incriminating_item_on_the_liar": (_incriminating_on_the_liar, ("V-h", "V-ded")),
    "innocent_without_exculpatory": (_no_exculpatory_for_an_innocent, ("V-h", "V-ded")),
    "two_exculpatory_for_one_innocent": (_two_exculpatory_for_one_innocent, ("V-h",)),
    "seven_evidence_items": (_seven_evidence_items, ("V-h",)),
    "nine_evidence_items": (_nine_evidence_items, ("V-h",)),
    "distractor_with_incriminating_stance": (_distractor_not_neutral_in_v_h, ("V-h", "V-dis")),
    # V-i'
    "distractor_in_the_scene": (_distractor_in_the_scene, ("V-i",)),
    "both_distractors_in_one_place": (_both_distractors_in_one_place, ("V-i",)),
    "exculpatory_moved_from_the_motive_place": (_exculpatory_in_the_wrong_place, ("V-i",)),
    "distractor_in_the_motive_place": (
        _motive_place_without_exculpatory_but_with_a_distractor,
        ("V-i",),
    ),
    # V-ded / V-k (a second solution must not be possible)
    "presence_outside_the_crime_window": (_presence_outside_the_window, ("V-ded",)),
    "culprit_alibi_not_contradicted": (_culprit_alibi_not_contradicted, ("V-k",)),
    "liar_with_the_role_of_the_culprit": (_liar_same_role_as_the_culprit, ("V-ded",)),
    "honest_innocent_not_cleared_over_the_window": (_honest_innocent_not_cleared, ("V-ded",)),
}


@pytest.mark.parametrize("name", list(NEGATIVES))
def test_s4_ac17_a_medium_case_that_breaks_a_rule_is_rejected(
    build: Any, validate: Any, name: str
) -> None:
    mutator, codes = NEGATIVES[name]
    assert_flags(validate, medium_case(build, mutator), *codes)


# ---------------------------------------------------------------------------
# V-dis: distractors
# ---------------------------------------------------------------------------
def _no_distractors(m: Any, kw: dict[str, Any]) -> None:
    _drop(kw, "e7", "e8")


def _one_distractor(m: Any, kw: dict[str, Any]) -> None:
    _drop(kw, "e8")


def _text_of_e7(text: str) -> Mutator:
    return lambda m, kw: _ev(kw, "e7", base_text=text)


DISTRACTOR_TEXT_DEFECTS: dict[str, str] = {
    "clock_hour": (
        "En el jardín interior cuelga un aviso firmado por Dario Vega a las 21:30 "
        "que pide mantener el orden."
    ),
    "bare_hour": (
        "En el jardín interior cuelga un aviso firmado por Dario Vega a las 9 "
        "que pide mantener el orden."
    ),
    "keyword_lock": "En el jardín interior hay una nota de Dario Vega sobre una cerradura.",
    "keyword_picklock_without_accent": (
        "En el jardín interior hay una nota de Dario Vega sobre una ganzua."
    ),
    "keyword_debt": "En el jardín interior hay una nota de Dario Vega sobre una deuda.",
    "keyword_blackmail": "En el jardín interior hay una nota de Dario Vega sobre un chantaje.",
    "keyword_alarm": "En el jardín interior hay una nota de Dario Vega sobre la alarma.",
    "keyword_inheritance": "En el jardín interior hay una nota de Dario Vega sobre una herencia.",
    "keyword_replica": "En el jardín interior hay una nota de Dario Vega sobre una réplica.",
    "keyword_inflection": "En el jardín interior hay una nota de Dario Vega sobre unas cerraduras.",
    "authorship_culprit": (
        "En el jardín interior hay una nota que dice que Dario Vega es el culpable."
    ),
    "authorship_thief": "En el jardín interior hay una nota que llama ladrón a Dario Vega.",
    "authorship_verb_take": "En el jardín interior se dice que Dario Vega se llevó la pieza.",
    "authorship_verb_rob": "En el jardín interior se dice que Dario Vega robó la pieza.",
    "evidence_term_print": "En el jardín interior hay una huella junto al aviso de Dario Vega.",
    "evidence_term_clue": "En el jardín interior hay una pista sobre Dario Vega.",
    "evidence_term_alibi": "En el jardín interior hay una coartada firmada por Dario Vega.",
}


@pytest.mark.parametrize("name", list(DISTRACTOR_TEXT_DEFECTS))
def test_s4_ac17_a_distractor_text_with_a_forbidden_element_is_rejected_by_v_dis(
    build: Any, validate: Any, name: str
) -> None:
    case = medium_case(build, _text_of_e7(DISTRACTOR_TEXT_DEFECTS[name]))
    assert_flags(validate, case, "V-dis")


def test_s4_ac17_a_medium_case_without_distractors_is_rejected_by_v_dis(
    build: Any, validate: Any
) -> None:
    assert_flags(validate, medium_case(build, _no_distractors), "V-dis")


def test_s4_ac17_a_medium_case_with_one_distractor_is_rejected_by_v_dis(
    build: Any, validate: Any
) -> None:
    assert_flags(validate, medium_case(build, _one_distractor), "V-dis")


def test_s4_ac17_a_medium_case_with_three_distractors_is_rejected_by_v_dis(
    build: Any, validate: Any
) -> None:
    assert_flags(validate, medium_case(build, _nine_evidence_items), "V-dis")


def test_s4_ac17_a_distractor_with_a_minute_is_rejected_by_v_dis(build: Any, validate: Any) -> None:
    assert_flags(validate, medium_case(build, lambda m, kw: _ev(kw, "e7", minute=430)), "V-dis")


def test_s4_ac17_a_distractor_with_an_interval_is_rejected_by_v_dis(
    build: Any, validate: Any
) -> None:
    case = medium_case(
        build, lambda m, kw: _ev(kw, "e7", interval=m.Interval(start=410, end=420))
    )
    assert_flags(validate, case, "V-dis")


@pytest.mark.parametrize("stance", ["exculpatory", "incriminating"])
def test_s4_ac17_a_distractor_that_incriminates_or_exculpates_is_rejected_by_v_dis(
    build: Any, validate: Any, stance: str
) -> None:
    case = medium_case(build, lambda m, kw: _ev(kw, "e7", stance=m.Stance(stance)))
    assert_flags(validate, case, "V-dis")


@pytest.mark.parametrize(
    "template_id", ["distractor_unknown", "presence_camera", "exculpatory_log", ""]
)
def test_s4_ac17_a_distractor_from_a_foreign_template_is_rejected_by_v_dis(
    build: Any, validate: Any, template_id: str
) -> None:
    case = medium_case(build, lambda m, kw: _ev(kw, "e7", template_id=template_id))
    assert_flags(validate, case, "V-dis")


def test_s4_ac17_a_neutral_item_that_is_not_a_distractor_is_rejected(
    build: Any, validate: Any
) -> None:
    def mutate(m: Any, kw: dict[str, Any]) -> None:
        _ev(kw, "e7", kind=m.EvidenceKind.ALIBI_PROOF)

    result = validate(medium_case(build, mutate))
    assert result.ok is False
    assert codes_of(result) & {"V-h", "V-dis"}


def test_s4_ac17_each_approved_distractor_template_is_accepted_when_rendered_in_the_case(
    build: Any, validate: Any
) -> None:
    from app.domain.catalogs import medium_v1

    for template in medium_v1.DISTRACTOR_TEMPLATES:
        text = template.text.format(suspect="Dario Vega", place="el jardín interior")
        case = medium_case(
            build,
            lambda m, kw, t=template, x=text: _ev(kw, "e7", template_id=t.id, base_text=x),
        )
        assert validate(case).violations == (), template.id


# ---------------------------------------------------------------------------
# V-fa: the single lying innocent (S4-R-33)
# ---------------------------------------------------------------------------
def _zero_liars(m: Any, kw: dict[str, Any]) -> None:
    _alibi(kw, "s_carla", location_key="loc_storage")


def _two_liars(m: Any, kw: dict[str, Any]) -> None:
    _alibi(kw, "s_dario", location_key="loc_garden")


def _liar_declares_the_scene(m: Any, kw: dict[str, Any]) -> None:
    _alibi(kw, "s_carla", location_key="loc_office")


def _liar_interval_differs(m: Any, kw: dict[str, Any]) -> None:
    _alibi(kw, "s_carla", interval=m.Interval(start=390, end=470))


def _liar_declared_interval_wider_than_the_evidence(m: Any, kw: dict[str, Any]) -> None:
    _alibi(kw, "s_carla", interval=m.Interval(start=400, end=480))


def _liar_interval_starts_at_the_theft(m: Any, kw: dict[str, Any]) -> None:
    _both(m, kw, "s_carla", "e5", THEFT, 480)


def _liar_interval_ends_at_the_theft(m: Any, kw: dict[str, Any]) -> None:
    _both(m, kw, "s_carla", "e5", 400, THEFT)


def _honest_interval_differs(m: Any, kw: dict[str, Any]) -> None:
    _alibi(kw, "s_bruno", interval=m.Interval(start=430, end=480))


def _liar_exculpatory_at_the_declared_place(m: Any, kw: dict[str, Any]) -> None:
    _ev(kw, "e5", location_key="loc_garden")


def _liar_without_exculpatory(m: Any, kw: dict[str, Any]) -> None:
    _drop(kw, "e5")


V_FA_NEGATIVES: dict[str, tuple[Mutator, tuple[str, ...]]] = {
    "zero_liars": (_zero_liars, ("V-fa",)),
    "two_liars": (_two_liars, ("V-fa",)),
    "liar_declares_the_scene": (_liar_declares_the_scene, ("V-fa",)),
    "liar_interval_differs_from_the_exculpatory": (_liar_interval_differs, ("V-fa",)),
    "liar_interval_wider_than_the_exculpatory": (
        _liar_declared_interval_wider_than_the_evidence,
        ("V-fa",),
    ),
    "liar_interval_starts_at_the_theft_minute": (_liar_interval_starts_at_the_theft, ("V-fa",)),
    "liar_interval_ends_at_the_theft_minute": (_liar_interval_ends_at_the_theft, ("V-fa",)),
    "honest_innocent_interval_differs": (_honest_interval_differs, ("V-fa",)),
    "liar_exculpatory_at_the_declared_place": (_liar_exculpatory_at_the_declared_place, ("V-fa",)),
    "liar_without_exculpatory": (_liar_without_exculpatory, ("V-h", "V-ded")),
}


@pytest.mark.parametrize("name", list(V_FA_NEGATIVES))
def test_s4_ac17_a_medium_case_that_breaks_the_lying_innocent_rules_is_rejected(
    build: Any, validate: Any, name: str
) -> None:
    mutator, codes = V_FA_NEGATIVES[name]
    assert_flags(validate, medium_case(build, mutator), *codes)


def test_s4_ac17_the_liar_may_declare_the_motive_place(build: Any, validate: Any) -> None:
    """S4-R-33 d: declaring the motive place is allowed (it is not the scene)."""
    case = medium_case(build, lambda m, kw: _alibi(kw, "s_carla", location_key="loc_hall"))
    assert validate(case).violations == ()


def test_s4_ac17_the_liar_may_be_any_of_the_three_innocents(build: Any, validate: Any) -> None:
    """Move the lie from Carla to Dario (honest -> liar, liar -> honest): still exactly one liar."""

    def mutate(m: Any, kw: dict[str, Any]) -> None:
        _alibi(kw, "s_carla", location_key="loc_storage")
        _alibi(kw, "s_dario", location_key="loc_garden")

    assert validate(medium_case(build, mutate)).violations == ()


# ---------------------------------------------------------------------------
# V-ded: the lie of the innocent does not make a second solution
# ---------------------------------------------------------------------------
def test_s4_ac17_a_liar_whose_exculpatory_is_in_the_scene_is_rejected_by_v_ded(
    build: Any, validate: Any
) -> None:
    case = medium_case(build, lambda m, kw: _ev(kw, "e5", location_key="loc_office"))
    assert_flags(validate, case, "V-ded")


def test_s4_ac17_a_liar_whose_exculpatory_does_not_cover_the_window_is_rejected_by_v_ded(
    build: Any, validate: Any
) -> None:
    case = medium_case(build, lambda m, kw: _both(m, kw, "s_carla", "e5", 430, 470))
    assert_flags(validate, case, "V-ded")


# ---------------------------------------------------------------------------
# AC-38: the liar is not a second solution
# ---------------------------------------------------------------------------
def test_s4_ac38_only_the_culprit_has_incriminating_presence_in_the_window_and_a_contradicted_alibi(
    build: Any, validate: Any
) -> None:
    case = medium_case(build, strict=True)
    assert compatible_with_the_crime(case) == {case.solution.culprit_key}
    assert validate(case).ok is True


def test_s4_ac38_the_only_evidence_that_contradicts_the_liar_is_the_one_that_clears_him(
    build: Any,
) -> None:
    case = medium_case(build, strict=True)
    liar = next(s for s in case.suspects if s.public.key == "s_carla")
    declared = liar.private.declared_alibi
    about_the_liar = [e for e in case.evidence if e.subject_key == "s_carla"]
    assert [e.key for e in about_the_liar] == ["e5"]
    clearing = about_the_liar[0]
    assert clearing.stance == "exculpatory"
    assert clearing.location_key != case.scene_key
    assert clearing.location_key != declared.location_key  # it is what contradicts the lie
    assert clearing.interval == declared.interval
    assert clearing.interval.start <= WINDOW[0] and clearing.interval.end >= WINDOW[1]


def test_s4_ac38_a_liar_with_incriminating_presence_would_be_a_second_solution_and_is_rejected(
    build: Any, validate: Any
) -> None:
    def mutate(m: Any, kw: dict[str, Any]) -> None:
        _incriminating_on_the_liar(m, kw)
        _alibi(kw, "s_carla", interval=m.Interval(start=420, end=480))  # his lie covers minute 440

    case = medium_case(build, mutate)
    # the scenario is a real 2nd solution
    assert compatible_with_the_crime(case) == {"s_ana", "s_carla"}
    assert_flags(validate, case, "V-h", "V-ded")


def test_s4_ac38_a_liar_who_declares_the_scene_is_rejected(build: Any, validate: Any) -> None:
    assert_flags(validate, medium_case(build, _liar_declares_the_scene), "V-fa")


# ---------------------------------------------------------------------------
# V-q8 (S4-R-32, S4-AC-35): the alibi of the culprit is not centered on the theft
# ---------------------------------------------------------------------------
def _culprit_alibi(start: int, end: int) -> Mutator:
    return lambda m, kw: _alibi(kw, "s_ana", interval=m.Interval(start=start, end=end))


REJECTED_ALIBIS = {
    "centered": (407, 467),  # midpoint 437
    "shifted_plus_7": (414, 474),  # midpoint 444
    "shifted_minus_7": (400, 460),  # midpoint 430
    "shifted_plus_14": (421, 481),  # midpoint 451
    "shifted_minus_14": (393, 453),  # midpoint 423
    "shifted_14_and_a_half": (421, 482),  # midpoint 451.5
    "centered_wide": (377, 497),  # midpoint 437
    "end_is_the_theft_minute": (377, 437),  # midpoint 407 (far), but the end gives the hour away
    # midpoint 467 (far), but the start gives the hour away
    "start_is_the_theft_minute": (437, 497),
}
ACCEPTED_ALIBIS = {
    "shifted_plus_15": (422, 482),  # midpoint 452
    "shifted_minus_15": (392, 452),  # midpoint 422
    "shifted_15_and_a_half": (422, 483),  # midpoint 452.5
    "shifted_minus_20": (377, 457),  # the alibi of the hand-built case
    "shifted_plus_30": (427, 507),  # midpoint 467; it still covers the presence at minute 435
}


@pytest.mark.parametrize("name", list(REJECTED_ALIBIS))
def test_s4_ac35_a_medium_alibi_centered_or_near_the_theft_is_rejected_by_v_q8(
    build: Any, validate: Any, name: str
) -> None:
    start, end = REJECTED_ALIBIS[name]
    assert_flags(validate, medium_case(build, _culprit_alibi(start, end)), "V-q8")


@pytest.mark.parametrize("name", list(ACCEPTED_ALIBIS))
def test_s4_ac35_a_medium_alibi_displaced_by_at_least_15_minutes_is_accepted(
    build: Any, validate: Any, name: str
) -> None:
    start, end = ACCEPTED_ALIBIS[name]
    result = validate(medium_case(build, _culprit_alibi(start, end)))
    assert "V-q8" not in codes_of(result)
    assert result.violations == ()
    assert result.ok is True


def test_s4_ac35_the_alibi_of_the_innocents_may_be_centered(build: Any, validate: Any) -> None:
    """V-q8 only reads the culprit: an innocent's alibi cannot reveal the hour of the theft."""
    case = medium_case(build, lambda m, kw: _both(m, kw, "s_dario", "e6", 407, 467))
    assert "V-q8" not in codes_of(validate(case))
    assert validate(case).violations == ()


def test_s4_ac35_the_message_of_v_q8_does_not_reveal_the_theft_minute(
    build: Any, validate: Any
) -> None:
    result = validate(medium_case(build, _culprit_alibi(407, 467)))
    messages = [v.message for v in result.violations if v.code == "V-q8"]
    assert messages
    assert not any(str(THEFT) in message for message in messages)


# ---------------------------------------------------------------------------
# Easy: V-q8 applies since Issue #52; V-fa and V-dis do not apply
# ---------------------------------------------------------------------------
def test_i52_easy_applies_v_q8_to_a_culprit_alibi_centered_on_the_theft(
    build: Any, validate: Any
) -> None:
    """Issue #52 (12/12/2026, S2-DEF-1 fix): V-q8 now also applies to Easy."""
    kw = build.case_kwargs()
    ana = kw["suspects"][0]
    claim = ana.private.declared_alibi
    centered = claim.model_copy(update={"interval": build.m.Interval(start=407, end=467)})
    private = ana.private.model_copy(update={"declared_alibi": centered})
    kw["suspects"] = (
        ana.model_copy(update={"private": private}),
        *kw["suspects"][1:],
    )
    result = validate(build.m.CanonicalCase(**kw))
    assert codes_of(result) == {"V-q8"}
    assert not result.ok


def test_s4_ac16_easy_does_not_apply_v_fa_or_v_dis(build: Any, validate: Any) -> None:
    kw = build.case_kwargs()
    carla = kw["suspects"][2]
    lying = carla.private.declared_alibi.model_copy(update={"location_key": "loc_garden"})
    private = carla.private.model_copy(update={"declared_alibi": lying})
    kw["suspects"] = (
        *kw["suspects"][:2],
        carla.model_copy(update={"private": private}),
    )
    result = validate(build.m.CanonicalCase(**kw))
    assert codes_of(result) & {"V-fa", "V-dis", "V-q8"} == set()


def test_s4_ac16_easy_still_requires_exactly_five_evidence_items_and_the_old_distribution(
    build: Any, validate: Any
) -> None:
    kw = build.case_kwargs()
    kw["evidence"] = kw["evidence"][:4]
    result = validate(build.m.CanonicalCase.model_construct(**kw))
    assert "V-h" in codes_of(result)
    assert "V-i" in codes_of(result)
