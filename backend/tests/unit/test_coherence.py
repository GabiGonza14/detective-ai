# ruff: noqa: E501
"""Red-phase tests for `app.domain.coherence.CoherenceValidator` (task T3).

Spec refs: R-6 b-f/h-k, BR-2, BR-3, BR-6, BR-8, BR-13, BR-14;
AC-2, AC-5..AC-9, AC-18, AC-19, AC-33, AC-34, AC-37 (plan sections 7.1 and 12).

ASSUMED API (to be implemented by the developer; documented for the director):

    from app.domain.coherence import CoherenceValidator, CoherenceResult, Violation

    result = CoherenceValidator().validate(case)   # case: CanonicalCase, no-arg ctor
    result.ok          -> bool, True iff there are no violations
    result.violations  -> tuple[Violation, ...]
    Violation.code     -> str, one of "V-b", "V-c", "V-d", "V-e", "V-f", "V-h",
                          "V-i", "V-j", "V-k", "V-ded", "V-loc"
    Violation.message  -> non-empty str (must not be asserted on by content)

The validator is pure (no I/O, no clock, no LLM) and reports every violated
rule, not only the first one. Tests assert that the expected code is present
(`in`), never that it is the only one, except for the pilot fixtures, which are
built to isolate a single defect.

VALID CASE. The shared `canonical_case` fixture of conftest.py now satisfies
every rule of plan section 7.1 (BR-13 / V-ded layout; real `easy-v1` ids for
method and motive). `valid_kwargs` below is just a fresh copy of its kwargs, and
`test_rf02_shared_canonical_case_fixture_passes_the_validator` guards that the
shared fixture stays valid.

V-d / CATALOG. method_id and motive_id must be ids of `easy_v1.METHODS` /
`easy_v1.MOTIVES` (plan 7.1). Out-of-catalog ids are flagged with V-d.

LAYERS. Some defects are already rejected when the model is built (T1:
fixed-size tuples, THEFT/DISCOVERY validators, unique evidence). For those the
tests check BOTH that strict construction raises ValidationError AND that the
validator, fed an instance created with `model_construct`, still reports the
rule. `model_construct` is used only for that: the validator must not rely on
construction having happened (defense in depth; plan 7: a construction error is
an engine defect, while V-* rules also guard cases from any other source).
`model_copy(update=...)` is used for single-field edits of valid instances.
"""

from __future__ import annotations

import importlib
import json
import re
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from app.domain.catalogs import easy_v1 as EASY

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "adapted_from_pilot"
CODE_RE = re.compile(r"^V-(b|c|d|e|f|h|i|j|k|ded|loc)$")


# ---------------------------------------------------------------------------
# fixtures and helpers
# ---------------------------------------------------------------------------
@pytest.fixture
def coherence() -> Any:
    return importlib.import_module("app.domain.coherence")


@pytest.fixture
def validate(coherence: Any):
    validator = coherence.CoherenceValidator()
    return validator.validate


def codes_of(result: Any) -> set[str]:
    return {v.code for v in result.violations}


def assert_flags(validate: Any, case: Any, code: str) -> None:
    result = validate(case)
    assert result.ok is False, f"expected {code}, got a passing result"
    assert code in codes_of(result), f"expected {code}, got {sorted(codes_of(result))}"


def _ev(kw: dict[str, Any], key: str, **updates: Any) -> None:
    kw["evidence"] = tuple(
        e.model_copy(update=updates) if e.key == key else e for e in kw["evidence"]
    )


def _suspect(kw: dict[str, Any], key: str, *, public: dict | None = None, private: dict | None = None) -> None:
    out = []
    for s in kw["suspects"]:
        if s.public.key == key:
            if public:
                s = s.model_copy(update={"public": s.public.model_copy(update=public)})
            if private:
                s = s.model_copy(update={"private": s.private.model_copy(update=private)})
        out.append(s)
    kw["suspects"] = tuple(out)


def _location(kw: dict[str, Any], key: str, **updates: Any) -> None:
    kw["locations"] = tuple(
        loc.model_copy(update=updates) if loc.key == key else loc for loc in kw["locations"]
    )


# (seq, minute, kind, actor, location)
EV_ARRIVE = (0, 425, "arrive", "s_ana", "loc_office")
EV_THEFT = (1, 437, "theft", "s_ana", "loc_office")
EV_LEAVE = (2, 450, "leave", "s_ana", "loc_office")
EV_DISCOVERY = (3, 482, "discovery", None, "loc_office")


def _set_events(build: Any, kw: dict[str, Any], specs: list[tuple], strict: bool) -> None:
    m = build.m
    events = tuple(
        m.TimelineEvent(seq=s, minute=mn, kind=m.EventKind(k), actor_key=a, location_key=loc)
        for s, mn, k, a, loc in specs
    )
    timeline = m.Timeline(events=events) if strict else m.Timeline.model_construct(events=events)
    kw["solution"] = kw["solution"].model_copy(update={"timeline": timeline})


def valid_kwargs(build: Any) -> dict[str, Any]:
    """Fresh kwargs of a case that satisfies every rule of plan section 7.1.

    Layout: scene = office (presence + method trace), motive place = hall (letter),
    Bruno's place = garden, Carla's place = storage. W = [425, 450].
    """
    kw = build.case_kwargs()
    _set_events(build, kw, [EV_ARRIVE, EV_THEFT, EV_LEAVE, EV_DISCOVERY], strict=True)
    return kw


def make_case(build: Any, mutator: Any, strict: bool) -> Any:
    kw = valid_kwargs(build)
    mutator(build, kw, strict)
    m = build.m
    return m.CanonicalCase(**kw) if strict else m.CanonicalCase.model_construct(**kw)


@pytest.fixture
def valid_case(build: Any) -> Any:
    return build.m.CanonicalCase(**valid_kwargs(build))


# ---------------------------------------------------------------------------
# contract and valid case
# ---------------------------------------------------------------------------
def test_rf02_valid_hand_built_case_has_no_violations(valid_case, validate):
    result = validate(valid_case)
    assert result.ok is True
    assert result.violations == ()


def test_rf02_shared_canonical_case_fixture_passes_the_validator(canonical_case, validate):
    """The conftest `canonical_case` is fully valid: BR-13 layout, V-ded, V-k, real catalog ids."""
    result = validate(canonical_case)
    assert result.violations == ()
    assert result.ok is True


def test_rf02_valid_case_with_stay_events_has_no_false_positives(build, validate):
    kw = valid_kwargs(build)
    _set_events(
        build,
        kw,
        [
            EV_ARRIVE,
            (1, 430, "stay", "s_bruno", "loc_garden"),
            (2, 430, "stay", "s_carla", "loc_storage"),
            (3, 437, "theft", "s_ana", "loc_office"),
            (4, 450, "leave", "s_ana", "loc_office"),
            (5, 482, "discovery", None, "loc_office"),
        ],
        strict=True,
    )
    case = build.m.CanonicalCase(**kw)
    assert validate(case).violations == ()


def test_rf02_result_contract_on_failure(build, validate):
    def mut(b: Any, kw: dict[str, Any], strict: bool) -> None:
        _suspect(kw, "s_carla", private={"cooperative": False})

    result = validate(make_case(build, mut, strict=True))
    assert result.ok is False
    assert isinstance(result.violations, tuple)
    assert result.violations
    for violation in result.violations:
        assert CODE_RE.match(violation.code), violation.code
        assert isinstance(violation.message, str)
        assert violation.message.strip()


def test_rf02_validation_is_deterministic_and_does_not_mutate(build, validate):
    case = make_case(build, lambda b, kw, s: _ev(kw, "e5", stance=b.m.Stance.INCRIMINATING), strict=True)
    snapshot = case.model_dump()
    first = validate(case)
    second = validate(case)
    assert [(v.code, v.message) for v in first.violations] == [(v.code, v.message) for v in second.violations]
    assert case.model_dump() == snapshot


# ---------------------------------------------------------------------------
# defects the T1 model already rejects at construction
# (the validator must still report them when handed such an instance)
# ---------------------------------------------------------------------------
def _m_second_theft(b, kw, strict):
    _set_events(b, kw, [EV_ARRIVE, EV_THEFT, (2, 445, "theft", "s_ana", "loc_storage"), (3, 450, "leave", "s_ana", "loc_office"), (4, 482, "discovery", None, "loc_office")], strict)


def _m_no_theft(b, kw, strict):
    _set_events(b, kw, [EV_ARRIVE, (1, 450, "leave", "s_ana", "loc_office"), (2, 482, "discovery", None, "loc_office")], strict)


def _m_discovery_minute_mismatch(b, kw, strict):
    kw["discovery_minute"] = 500


def _m_discovery_before_theft(b, kw, strict):
    kw["discovery_minute"] = 430
    _set_events(b, kw, [EV_ARRIVE, (1, 430, "discovery", None, "loc_office"), (2, 437, "theft", "s_ana", "loc_office"), (3, 450, "leave", "s_ana", "loc_office")], strict)


def _m_two_discoveries(b, kw, strict):
    _set_events(b, kw, [EV_ARRIVE, EV_THEFT, EV_LEAVE, EV_DISCOVERY, (4, 490, "discovery", None, "loc_office")], strict)


def _m_unordered_timeline(b, kw, strict):
    _set_events(b, kw, [EV_ARRIVE, (1, 450, "leave", "s_ana", "loc_office"), (2, 437, "theft", "s_ana", "loc_office"), (3, 482, "discovery", None, "loc_office")], strict)


def _m_dup_base_text(b, kw, strict):
    _ev(kw, "e5", base_text="  EL registro de rondas confirma que  Bruno Salcedo recorrio el jardin.")


def _m_dup_template_subject(b, kw, strict):
    _ev(kw, "e2", template_id="presence_camera")  # same (template_id, subject s_ana) as e1


def _m_two_suspects(b, kw, strict):
    kw["suspects"] = kw["suspects"][:2]


def _m_four_suspects(b, kw, strict):
    carla = kw["suspects"][2]
    dario = carla.model_copy(
        update={"public": carla.public.model_copy(update={"key": "s_dario", "name": "Dario Vega", "role": "chofer"})}
    )
    kw["suspects"] = (*kw["suspects"], dario)


def _m_unknown_culprit(b, kw, strict):
    kw["solution"] = kw["solution"].model_copy(update={"culprit_key": "s_zoe"})


def _m_indirect_evidence(b, kw, strict):
    e1 = kw["evidence"][0]
    factory = b.m.EvidenceFact if strict else b.m.EvidenceFact.model_construct
    fields = {name: getattr(e1, name) for name in type(e1).model_fields}
    fields["directness"] = "indirect"
    kw["evidence"] = (factory(**fields), *kw["evidence"][1:])


def _m_three_locations(b, kw, strict):
    kw["locations"] = kw["locations"][:3]


def _m_five_locations(b, kw, strict):
    extra = kw["locations"][3].model_copy(update={"key": "loc_roof", "name": "Azotea", "base_description": "Terraza abierta con vista a los tejados vecinos."})
    kw["locations"] = (*kw["locations"], extra)


MODEL_REJECTED: dict[str, tuple[Any, str]] = {
    # AC-5 / AC-33 (V-b)
    "b_second_theft": (_m_second_theft, "V-b"),
    "b_no_theft": (_m_no_theft, "V-b"),
    "b_discovery_minute_differs_from_discovery_event": (_m_discovery_minute_mismatch, "V-b"),
    "b_discovery_before_theft": (_m_discovery_before_theft, "V-b"),
    "b_two_discoveries": (_m_two_discoveries, "V-b"),
    "b_timeline_not_strictly_ordered": (_m_unordered_timeline, "V-b"),
    # AC-6 (V-c)
    "c_duplicate_normalized_base_text": (_m_dup_base_text, "V-c"),
    "c_duplicate_template_and_subject": (_m_dup_template_subject, "V-c"),
    # AC-2 / AC-9 (V-f)
    "f_two_suspects": (_m_two_suspects, "V-f"),
    "f_four_suspects": (_m_four_suspects, "V-f"),
    "f_culprit_not_among_suspects": (_m_unknown_culprit, "V-f"),
    # AC-37 (V-i)
    "i_three_locations": (_m_three_locations, "V-i"),
    "i_five_locations": (_m_five_locations, "V-i"),
}


@pytest.mark.parametrize("name", sorted(MODEL_REJECTED))
def test_rf02_t1_model_layer_rejects_invalid_case_at_construction(build, name):
    mutator, _ = MODEL_REJECTED[name]
    with pytest.raises(ValidationError):
        make_case(build, mutator, strict=True)


@pytest.mark.parametrize("name", sorted(MODEL_REJECTED))
def test_rf02_validator_flags_case_even_if_model_checks_were_bypassed(build, validate, name):
    mutator, code = MODEL_REJECTED[name]
    assert_flags(validate, make_case(build, mutator, strict=False), code)


# ---------------------------------------------------------------------------
# defects only the CoherenceValidator can detect (model builds them fine)
# ---------------------------------------------------------------------------
def _m_theft_not_in_scene(b, kw, strict):
    _set_events(b, kw, [EV_ARRIVE, (1, 437, "theft", "s_ana", "loc_garden"), EV_LEAVE, EV_DISCOVERY], strict)


def _m_duplicate_event(b, kw, strict):
    _set_events(b, kw, [EV_ARRIVE, (1, 425, "arrive", "s_ana", "loc_office"), (2, 437, "theft", "s_ana", "loc_office"), (3, 450, "leave", "s_ana", "loc_office"), (4, 482, "discovery", None, "loc_office")], strict)


def _m_actor_in_two_places(b, kw, strict):
    _set_events(b, kw, [EV_ARRIVE, (1, 425, "stay", "s_ana", "loc_garden"), (2, 437, "theft", "s_ana", "loc_office"), (3, 450, "leave", "s_ana", "loc_office"), (4, 482, "discovery", None, "loc_office")], strict)


def _m_not_cooperative_innocent(b, kw, strict):
    _suspect(kw, "s_carla", private={"cooperative": False})


def _m_not_cooperative_culprit(b, kw, strict):
    _suspect(kw, "s_ana", private={"cooperative": False})


def _m_four_incriminating(b, kw, strict):
    _ev(kw, "e5", stance=b.m.Stance.INCRIMINATING)  # 4 / 1 / 0


def _m_two_incriminating(b, kw, strict):
    _ev(kw, "e3", stance=b.m.Stance.EXCULPATORY)  # 2 / 2 / 1


def _m_two_exculpatory_for_one_innocent(b, kw, strict):
    _ev(kw, "e5", subject_key="s_bruno")  # Bruno 2, Carla 0


def _m_location_without_evidence(b, kw, strict):
    _ev(kw, "e5", location_key="loc_hall")  # storage 0, hall 2


def _m_location_with_three(b, kw, strict):
    _ev(kw, "e3", location_key="loc_office")  # office 3, hall 0


def _m_scene_with_one(b, kw, strict):
    _ev(kw, "e2", location_key="loc_garden")  # office 1, garden 2


def _m_presence_outside_scene(b, kw, strict):
    _ev(kw, "e1", location_key="loc_hall")


def _m_motive_outside_its_place(b, kw, strict):
    _ev(kw, "e3", location_key="loc_storage")


def _m_alibi_window_misses_presence(b, kw, strict):
    _suspect(kw, "s_ana", private={"declared_alibi": kw["suspects"][0].private.declared_alibi.model_copy(update={"interval": b.interval(440, 480)})})


def _m_alibi_declared_at_scene(b, kw, strict):
    _suspect(kw, "s_ana", private={"declared_alibi": kw["suspects"][0].private.declared_alibi.model_copy(update={"location_key": "loc_office"})})


def _m_presence_without_minute(b, kw, strict):
    _ev(kw, "e1", minute=None)


def _m_exculpatory_too_short(b, kw, strict):
    _ev(kw, "e4", interval=b.interval(420, 430))  # does not cover W = [425, 450]


def _m_exculpatory_without_interval(b, kw, strict):
    _ev(kw, "e4", interval=None)


def _m_exculpatory_in_scene(b, kw, strict):
    _ev(kw, "e4", location_key="loc_office")


def _m_shared_role(b, kw, strict):
    _suspect(kw, "s_bruno", public={"role": kw["suspects"][0].public.role})


def _m_presence_outside_window(b, kw, strict):
    _ev(kw, "e1", minute=460)  # after LEAVE (450), still inside the declared alibi


MODEL_ACCEPTED: dict[str, tuple[Any, str]] = {
    # AC-5 / AC-33 (V-b)
    "b_theft_not_in_scene": (_m_theft_not_in_scene, "V-b"),
    "b_duplicate_event_minute_kind_actor": (_m_duplicate_event, "V-b"),
    "b_actor_in_two_places_at_once": (_m_actor_in_two_places, "V-b"),
    # AC-9 (V-f)
    "f_non_cooperative_innocent": (_m_not_cooperative_innocent, "V-f"),
    "f_non_cooperative_culprit": (_m_not_cooperative_culprit, "V-f"),
    # S4-D-15 (B4): the model accepts `indirect`; in Easy only the validator rejects it (V-f).
    # Moved from MODEL_REJECTED: the rejection is still tested, now at the validator layer.
    "f_indirect_evidence": (_m_indirect_evidence, "V-f"),
    # AC-18 (V-h)
    "h_stance_4_1_0": (_m_four_incriminating, "V-h"),
    "h_stance_2_2_1": (_m_two_incriminating, "V-h"),
    "h_two_exculpatory_for_one_innocent": (_m_two_exculpatory_for_one_innocent, "V-h"),
    # AC-18 / AC-37 (V-i, BR-13)
    "i_location_without_evidence": (_m_location_without_evidence, "V-i"),
    "i_location_with_three": (_m_location_with_three, "V-i"),
    "i_scene_with_one": (_m_scene_with_one, "V-i"),
    "i_presence_outside_scene": (_m_presence_outside_scene, "V-i"),
    "i_motive_outside_its_place": (_m_motive_outside_its_place, "V-i"),
    # AC-19 (V-k)
    "k_alibi_interval_misses_presence_minute": (_m_alibi_window_misses_presence, "V-k"),
    "k_alibi_declared_at_the_scene": (_m_alibi_declared_at_scene, "V-k"),
    "k_presence_without_minute": (_m_presence_without_minute, "V-k"),
    # AC-18 (V-ded, BR-6)
    "ded_exculpatory_does_not_cover_window": (_m_exculpatory_too_short, "V-ded"),
    "ded_exculpatory_without_interval": (_m_exculpatory_without_interval, "V-ded"),
    "ded_exculpatory_in_the_scene": (_m_exculpatory_in_scene, "V-ded"),
    "ded_trace_compatible_with_innocent_shared_role": (_m_shared_role, "V-ded"),
    "ded_presence_minute_outside_window": (_m_presence_outside_window, "V-ded"),
}


@pytest.mark.parametrize("name", sorted(MODEL_ACCEPTED))
def test_rf02_validator_only_defects_build_under_the_model_and_are_flagged(build, validate, name):
    mutator, code = MODEL_ACCEPTED[name]
    case = make_case(build, mutator, strict=True)  # must NOT raise: only the validator can catch it
    assert_flags(validate, case, code)


# ---------------------------------------------------------------------------
# V-d (AC-7): empty or filler method / motive
# ---------------------------------------------------------------------------
FILLER_TEXTS = [
    "",
    "   ",
    "No especificado",
    "no especificado.",
    "Desconocido",
    "desconocido por ahora, sin mas datos",
    "No especificado en el caso",
    "Robo",
    "Robo y vandalismo",  # case_2 method of the pilot (17 chars)
    "Vandalismo",
    "Un motivo corto",  # < 20 chars
    "No está especificado en la solución",  # literal text of pilot case_3
]


@pytest.mark.parametrize("text", FILLER_TEXTS, ids=lambda t: repr(t)[:40])
@pytest.mark.parametrize("field", ["motive_text", "method_text"])
def test_rf02_ac7_empty_or_filler_method_or_motive_is_flagged(build, validate, field, text):
    kw = valid_kwargs(build)
    kw["solution"] = kw["solution"].model_copy(update={field: text})
    assert_flags(validate, build.m.CanonicalCase(**kw), "V-d")


@pytest.mark.parametrize("field", ["method_id", "motive_id"])
def test_rf02_ac7_empty_catalog_id_is_flagged(build, validate, field):
    kw = valid_kwargs(build)
    kw["solution"] = kw["solution"].model_copy(update={field: ""})
    assert_flags(validate, build.m.CanonicalCase(**kw), "V-d")


UNKNOWN_IDS = ["method_tool", "motive_debt", "unknown_id", "FORCED_LOCK", "forced lock"]


@pytest.mark.parametrize("bad_id", UNKNOWN_IDS)
@pytest.mark.parametrize("field", ["method_id", "motive_id"])
def test_rf02_ac7_id_outside_the_catalog_is_flagged(build, validate, field, bad_id):
    """Plan 7.1 V-d: method_id / motive_id must be catalog ids (texts stay concrete)."""
    kw = valid_kwargs(build)
    kw["solution"] = kw["solution"].model_copy(update={field: bad_id})
    assert_flags(validate, build.m.CanonicalCase(**kw), "V-d")


def test_rf02_ac7_motive_id_used_as_method_id_is_flagged(build, validate):
    kw = valid_kwargs(build)
    kw["solution"] = kw["solution"].model_copy(update={"method_id": EASY.MOTIVES[0].id})
    assert_flags(validate, build.m.CanonicalCase(**kw), "V-d")


def test_rf02_ac7_method_id_used_as_motive_id_is_flagged(build, validate):
    kw = valid_kwargs(build)
    kw["solution"] = kw["solution"].model_copy(update={"motive_id": EASY.METHODS[0].id})
    assert_flags(validate, build.m.CanonicalCase(**kw), "V-d")


@pytest.mark.parametrize("method", EASY.METHODS, ids=lambda x: x.id)
def test_rf02_ac7_every_catalog_method_is_accepted_as_concrete(build, validate, method):
    kw = valid_kwargs(build)
    kw["solution"] = kw["solution"].model_copy(
        update={"method_id": method.id, "method_text": method.text}
    )
    result = validate(build.m.CanonicalCase(**kw))
    assert "V-d" not in codes_of(result), sorted(codes_of(result))


@pytest.mark.parametrize("motive", EASY.MOTIVES, ids=lambda x: x.id)
def test_rf02_ac7_every_catalog_motive_is_accepted_as_concrete(build, validate, motive):
    kw = valid_kwargs(build)
    kw["solution"] = kw["solution"].model_copy(
        update={"motive_id": motive.id, "motive_text": motive.text}
    )
    result = validate(build.m.CanonicalCase(**kw))
    assert "V-d" not in codes_of(result), sorted(codes_of(result))


# ---------------------------------------------------------------------------
# V-e (AC-8): internal ids in public base texts, title included
# ---------------------------------------------------------------------------
def _set_title(b, kw, text):
    kw["title"] = text


def _set_victim(b, kw, text):
    kw["victim"] = kw["victim"].model_copy(update={"base_description": text})


def _set_item(b, kw, text):
    kw["stolen_item"] = kw["stolen_item"].model_copy(update={"base_description": text})


def _set_location_desc(b, kw, text):
    _location(kw, "loc_garden", base_description=text)


def _set_suspect_desc(b, kw, text):
    _suspect(kw, "s_bruno", public={"base_description": text})


def _set_evidence_text(b, kw, text):
    _ev(kw, "e2", base_text=text)


TEXT_FIELDS = {
    "title": _set_title,
    "victim_description": _set_victim,
    "item_description": _set_item,
    "location_description": _set_location_desc,
    "suspect_description": _set_suspect_desc,
    "evidence_text": _set_evidence_text,
}


@pytest.mark.parametrize("field", sorted(TEXT_FIELDS))
def test_rf02_ac8_internal_id_in_any_public_base_text_is_flagged(build, validate, field):
    kw = valid_kwargs(build)
    TEXT_FIELDS[field](build, kw, "Rastro de cafe en el escritorio de s1")
    assert_flags(validate, build.m.CanonicalCase(**kw), "V-e")


INTERNAL_TOKENS = [
    "s1",
    "S2",
    "e3",
    "l1",
    "p-2",
    "123e4567-e89b-12d3-a456-426614174000",
    "culprit",
    "points_to",
    "slot",
    "key",
    "seed",
]


@pytest.mark.parametrize("token", INTERNAL_TOKENS)
def test_rf02_ac8_internal_id_tokens_in_evidence_text_are_flagged(build, validate, token):
    kw = valid_kwargs(build)
    _ev(kw, "e2", base_text=f"Una nota menciona {token} sobre el escritorio.")
    assert_flags(validate, build.m.CanonicalCase(**kw), "V-e")


# ---------------------------------------------------------------------------
# V-b (AC-5, plan 7.1): an actor cannot occupy two places at overlapping times
#
# Occupancy model used by these tests (derived from `TimelineEvent`, which only has a
# single `minute`, and from how `facts_engine` emits events):
#   - ARRIVE(actor, place, t0) .. next LEAVE(actor, same place, t1) is an occupied
#     interval of that place.
#   - STAY(actor, place, t) is a point of presence at that place at minute t. Each
#     STAY is an independent point: several STAY events of the same actor at the same
#     place (e.g. 420 and 460) are NOT merged into an interval [min, max].
#   - An actor conflicts when a presence point, or an occupied interval, at ANOTHER place
#     falls strictly inside an occupied interval of the actor (overlap), or when two
#     occupied intervals at different places overlap. Touching at a shared minute is
#     already covered by the same-minute rule; here intervals that are contiguous
#     (end at t, next starts at t + 1) or disjoint are valid.
# ---------------------------------------------------------------------------
_CULPRIT_BASE = [
    (425, "arrive", "s_ana", "loc_office"),
    (437, "theft", "s_ana", "loc_office"),
    (450, "leave", "s_ana", "loc_office"),
    (482, "discovery", None, "loc_office"),
]


def _case_with_events(build: Any, extra: list[tuple], base: list[tuple] | None = None) -> Any:
    """Valid case whose timeline is `base + extra` sorted by minute (seq assigned in order)."""
    points = sorted([*(_CULPRIT_BASE if base is None else base), *extra], key=lambda p: p[0])
    specs = [(seq, minute, kind, actor, loc) for seq, (minute, kind, actor, loc) in enumerate(points)]
    kw = valid_kwargs(build)
    _set_events(build, kw, specs, strict=True)
    return build.m.CanonicalCase(**kw)


OVERLAPPING_PRESENCE = {
    # culprit: ARRIVE 425 / LEAVE 450 at the scene, own STAY in the storage room inside it
    "culprit_stay_elsewhere_inside_scene_interval": [(430, "stay", "s_ana", "loc_storage")],
    # same, with the stay spanning 430..440 (two STAY events at the same other place)
    "culprit_stay_interval_elsewhere_inside_scene_interval": [
        (430, "stay", "s_ana", "loc_storage"),
        (440, "stay", "s_ana", "loc_storage"),
    ],
    # culprit has a second visit elsewhere that overlaps the scene visit
    "culprit_second_visit_overlaps_scene_visit": [
        (430, "arrive", "s_ana", "loc_storage"),
        (440, "leave", "s_ana", "loc_storage"),
    ],
    # innocent: visit to the garden 420..460 with a STAY in the storage room at 440
    "innocent_stay_elsewhere_inside_visit": [
        (420, "arrive", "s_bruno", "loc_garden"),
        (440, "stay", "s_bruno", "loc_storage"),
        (460, "leave", "s_bruno", "loc_garden"),
    ],
    # innocent: garden 420..460 and storage 430..470 overlap
    "innocent_two_visits_overlap": [
        (420, "arrive", "s_bruno", "loc_garden"),
        (430, "arrive", "s_bruno", "loc_storage"),
        (460, "leave", "s_bruno", "loc_garden"),
        (470, "leave", "s_bruno", "loc_storage"),
    ],
}


@pytest.mark.parametrize("name", sorted(OVERLAPPING_PRESENCE))
def test_rf02_ac5_actor_present_in_two_places_over_overlapping_time_is_flagged(build, validate, name):
    case = _case_with_events(build, OVERLAPPING_PRESENCE[name])
    assert_flags(validate, case, "V-b")


NON_OVERLAPPING_PRESENCE = {
    # innocent: garden 400..430, then storage 431..470 (contiguous, never simultaneous)
    "innocent_contiguous_visits": [
        (400, "arrive", "s_bruno", "loc_garden"),
        (430, "leave", "s_bruno", "loc_garden"),
        (431, "arrive", "s_bruno", "loc_storage"),
        (470, "leave", "s_bruno", "loc_storage"),
    ],
    # innocent: disjoint visits with a gap
    "innocent_disjoint_visits": [
        (400, "arrive", "s_bruno", "loc_garden"),
        (410, "leave", "s_bruno", "loc_garden"),
        (440, "arrive", "s_bruno", "loc_storage"),
        (470, "leave", "s_bruno", "loc_storage"),
    ],
    # culprit: stays elsewhere strictly before ARRIVE and strictly after LEAVE
    "culprit_stays_elsewhere_outside_scene_interval": [
        (410, "stay", "s_ana", "loc_storage"),
        (460, "stay", "s_ana", "loc_storage"),
    ],
    # culprit: stays elsewhere right next to the interval (424 and 451), never inside it
    "culprit_stays_elsewhere_adjacent_to_scene_interval": [
        (424, "stay", "s_ana", "loc_storage"),
        (451, "stay", "s_ana", "loc_storage"),
    ],
    # culprit: a STAY at the scene itself inside the interval is the same place
    "culprit_stay_at_scene_inside_interval": [(430, "stay", "s_ana", "loc_office")],
    # STAY points are independent: garden at 420 and 460 do not form a 420..460 interval,
    # so a visit to the storage room 430..440 in between is not a conflict
    "innocent_visit_between_two_point_stays_elsewhere": [
        (420, "stay", "s_bruno", "loc_garden"),
        (430, "arrive", "s_bruno", "loc_storage"),
        (440, "leave", "s_bruno", "loc_storage"),
        (460, "stay", "s_bruno", "loc_garden"),
    ],
    # innocents moving between places with point STAYs only (no interval overlap)
    "innocent_point_stays_in_sequence": [
        (430, "stay", "s_bruno", "loc_garden"),
        (440, "stay", "s_bruno", "loc_storage"),
        (445, "stay", "s_carla", "loc_storage"),
    ],
}


@pytest.mark.parametrize("name", sorted(NON_OVERLAPPING_PRESENCE))
def test_rf02_ac5_contiguous_or_disjoint_presence_is_not_flagged(build, validate, name):
    case = _case_with_events(build, NON_OVERLAPPING_PRESENCE[name])
    assert "V-b" not in codes_of(validate(case)), validate(case).violations


# ---------------------------------------------------------------------------
# V-j (AC-32 part verifiable by code): no authorship statement in base texts
# ---------------------------------------------------------------------------
AUTHORSHIP_TEXTS = [
    "Ana Beltran es la culpable del robo del relicario.",
    "El ladron dejo una pinza junto a la vitrina.",
    "Una ladrona entro por la ventana del despacho.",
    "Ana Beltran es la autora del robo.",
    "Ana Beltran es la responsable del robo.",
    "Ana Beltran confeso haber tomado el relicario.",
    "Fue quien forzo la vitrina con una pinza.",
    "Ana Beltran robo el relicario de plata esa noche.",
    "Ana Beltran se llevo el relicario sin que nadie la viera.",
]


@pytest.mark.parametrize("text", AUTHORSHIP_TEXTS, ids=lambda t: t[:30])
def test_rf02_ac32_authorship_statement_in_evidence_text_is_flagged(build, validate, text):
    kw = valid_kwargs(build)
    _ev(kw, "e1", base_text=text)
    assert_flags(validate, build.m.CanonicalCase(**kw), "V-j")


@pytest.mark.parametrize("field", ["victim_description", "item_description", "suspect_description"])
def test_rf02_ac32_authorship_statement_in_other_base_texts_is_flagged(build, validate, field):
    kw = valid_kwargs(build)
    TEXT_FIELDS[field](build, kw, "Se sabe que Ana Beltran es la culpable.")
    assert_flags(validate, build.m.CanonicalCase(**kw), "V-j")


# N-6 verb rule (review finding on coherence.py:172-175): "robo" as a NOUN next to a
# name is not an authorship statement; "robo" as a VERB is, but only within a window of
# AUTHORSHIP_WINDOW (6) words of a person-name token.
NOT_AUTHORSHIP_TEXTS = {
    "declared_about_the_theft": "Ana Beltran declaro sobre el robo ante la directora.",
    "before_the_theft": "Ana Beltran estuvo en el despacho antes del robo.",
    "after_the_theft": "Bruno Salcedo hizo la ronda tras el robo del relicario.",
    "verb_just_outside_window": "Entonces Bruno Salcedo sin que nadie lo vio y robo",
    "verb_far_from_name": (
        "Ana Beltran trabaja en la galeria desde hace seis anos y ayer alguien robo un cuadro."
    ),
}


@pytest.mark.parametrize("name", sorted(NOT_AUTHORSHIP_TEXTS))
def test_rf02_ac32_noun_robo_or_verb_outside_window_is_not_flagged(build, validate, name):
    kw = valid_kwargs(build)
    _ev(kw, "e1", base_text=NOT_AUTHORSHIP_TEXTS[name])
    result = validate(build.m.CanonicalCase(**kw))
    assert "V-j" not in codes_of(result), result.violations


def test_rf02_ac32_verb_robo_exactly_at_window_edge_is_flagged(build, validate):
    # words: entonces(0) bruno(1) salcedo(2) sin que nadie lo vio(3-7) robo(8) -> 6 from salcedo
    kw = valid_kwargs(build)
    _ev(kw, "e1", base_text="Entonces Bruno Salcedo sin que nadie lo vio robo la pieza.")
    assert_flags(validate, build.m.CanonicalCase(**kw), "V-j")


# ---------------------------------------------------------------------------
# V-loc (AC-34): location descriptions without hours, names or evidence counts
# ---------------------------------------------------------------------------
LOCATION_DESCRIPTIONS = {
    "hour_hhmm": "Despacho donde a las 19:30 reina el silencio.",
    "hour_hhmm_again": "Sala cerrada desde las 20:15 hasta el amanecer.",
    "suspect_full_name": "Sala donde Ana Beltran suele trabajar.",
    "suspect_first_name": "Sala del turno de Bruno.",
    "victim_name": "Sala donde Marta Ibanez guarda sus cosas.",
    "count_pistas": "En este lugar hay dos pistas escondidas.",
    "count_numeric_indicios": "Un lugar con 2 indicios sobre el caso.",
    "evidence_word": "Aqui se encontro una evidencia importante.",
}


@pytest.mark.parametrize("name", sorted(LOCATION_DESCRIPTIONS))
@pytest.mark.parametrize("loc_key", ["loc_hall", "loc_garden"])
def test_rf02_ac34_location_description_with_hour_name_or_count_is_flagged(build, validate, name, loc_key):
    kw = valid_kwargs(build)
    _location(kw, loc_key, base_description=LOCATION_DESCRIPTIONS[name])
    assert_flags(validate, build.m.CanonicalCase(**kw), "V-loc")


# ---------------------------------------------------------------------------
# pilot fixtures (NFR-8): one per real defect, single defect each
# ---------------------------------------------------------------------------
PILOT_FIXTURES = (
    "duplicate_theft",  # AC-5
    "duplicate_evidence",  # AC-6
    "filler_motive",  # AC-7
    "internal_id_in_text",  # AC-8
)


def _load_fixture(name: str) -> dict[str, Any]:
    return json.loads((FIXTURE_DIR / f"{name}.json").read_text(encoding="utf-8"))


def _lenient_case(m: Any, d: dict[str, Any]) -> Any:
    """Parts are validated one by one; only the top-level cross-checks are skipped."""
    return m.CanonicalCase.model_construct(
        engine_version=d["engine_version"],
        catalog_version=d["catalog_version"],
        level=m.Level(d["level"]),
        setting_id=d["setting_id"],
        title=d["title"],
        discovery_minute=d["discovery_minute"],
        victim=m.Victim.model_validate(d["victim"]),
        stolen_item=m.StolenItem.model_validate(d["stolen_item"]),
        scene_key=d["scene_key"],
        motive_location_key=d["motive_location_key"],
        locations=tuple(m.Location.model_validate(x) for x in d["locations"]),
        suspects=tuple(m.Suspect.model_validate(x) for x in d["suspects"]),
        evidence=tuple(m.EvidenceFact.model_validate(x) for x in d["evidence"]),
        solution=m.Solution.model_validate(d["solution"]),
    )


def _expected_codes(data: dict[str, Any]) -> set[str]:
    """Codes declared by the fixture plus V-q8 when its culprit alibi breaks V-q8.

    Issue #52 (12/12/2026): V-q8 now also applies to Easy. The pilot fixtures are historical
    Easy cases of the old engine whose culprit alibi is not shifted at least 15 min from the
    theft; that extra code is expected. The fixtures themselves are pilot evidence and
    are not modified.
    """
    case = data["case"]
    thefts = [e["minute"] for e in case["solution"]["timeline"]["events"] if e["kind"] == "theft"]
    key = case["solution"]["culprit_key"]
    culprit = next(s for s in case["suspects"] if s["public"]["key"] == key)
    interval = culprit["private"]["declared_alibi"]["interval"]
    codes = set(data["expected"]["codes"])
    # V-q8 (S4-R-32) is checked only with a single theft: midpoint shifted < 15 min from it,
    # or an end at it.
    start, end = interval["start"], interval["end"]
    if len(thefts) == 1 and (abs(start + end - 2 * thefts[0]) < 30 or thefts[0] in (start, end)):
        codes.add("V-q8")
    return codes


@pytest.mark.parametrize("name", PILOT_FIXTURES)
def test_rf02_pilot_fixture_is_flagged_with_exactly_the_expected_code(models, validate, name):
    data = _load_fixture(name)
    case = _lenient_case(models, data["case"])
    result = validate(case)
    assert result.ok is False
    assert codes_of(result) == _expected_codes(data), sorted(codes_of(result))


@pytest.mark.parametrize("name", PILOT_FIXTURES)
def test_rf02_pilot_fixture_model_layer_matches_declared_behaviour(models, name):
    data = _load_fixture(name)
    if data["expected"]["model_rejects"]:
        with pytest.raises(ValidationError):
            models.CanonicalCase.model_validate(data["case"])
    else:
        assert isinstance(models.CanonicalCase.model_validate(data["case"]), models.CanonicalCase)


def test_rf02_pilot_fixture_bases_are_otherwise_valid(models, validate):
    """Guard: the defect-free version of the fixtures (hand-built case) passes.

    Prevents a fixture from "failing for the wrong reason": if the base layout
    itself were invalid, every pilot test above would be meaningless.
    """
    d = _load_fixture("filler_motive")["case"]
    method = next(x for x in EASY.METHODS if x.id == d["solution"]["method_id"])
    motive = next(x for x in EASY.MOTIVES if x.id == d["solution"]["motive_id"])
    d["solution"]["method_text"] = method.text
    d["solution"]["motive_text"] = motive.text
    case = models.CanonicalCase.model_validate(d)
    # Issue #52: this historical Easy case has the culprit's franja centered (theft +-30), so
    # the only violation allowed is V-q8; nothing else.
    assert codes_of(validate(case)) == {"V-q8"}
