"""T1 (Red): canonical fact models, deep immutability and public projection.

Spec refs: R-3, R-7, R-8, R-11, BR-4, AC-24, AC-25, AC-33.
Plan refs: section 4 (canonical fact model).

Assumed public-projection API (not defined by the plan, proposed by QA):
    CanonicalCase.public_view() -> PublicCaseView
    PublicCaseView(title, discovery_minute, victim: Victim, stolen_item: StolenItem,
                   locations: tuple[PublicLocation, ...], suspects: tuple[PublicSuspect, ...])
    PublicLocation(name, base_description)
    PublicSuspect(name, role, base_description)
"""

from __future__ import annotations

import inspect
import types
import typing
from typing import Any

import _approved_case_helpers as helpers
import pytest
from pydantic import BaseModel, ValidationError

FORBIDDEN_CONTAINERS = (dict, list, set)

# Must match the minutes used by CaseBuilder in conftest.py.
THEFT_MINUTE = 437
DISCOVERY_MINUTE = 482


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _module_models(models: Any) -> list[type[BaseModel]]:
    return [
        cls
        for _, cls in inspect.getmembers(models, inspect.isclass)
        if issubclass(cls, BaseModel) and cls.__module__ == models.__name__
    ]


def _find_forbidden(annotation: Any) -> list[Any]:
    """Return forbidden container types found anywhere inside an annotation."""
    found: list[Any] = []
    if annotation in FORBIDDEN_CONTAINERS:
        found.append(annotation)
    origin = typing.get_origin(annotation)
    if origin is typing.Literal:
        return found  # literal values are data, not types
    if origin in FORBIDDEN_CONTAINERS:
        found.append(origin)
    if origin is typing.Annotated:
        found.extend(_find_forbidden(typing.get_args(annotation)[0]))
        return found
    if origin is typing.Union or origin is types.UnionType:
        for arg in typing.get_args(annotation):
            found.extend(_find_forbidden(arg))
        return found
    for arg in typing.get_args(annotation):
        found.extend(_find_forbidden(arg))
    return found


def _collect_keys(data: Any) -> set[str]:
    keys: set[str] = set()
    if isinstance(data, dict):
        for key, value in data.items():
            keys.add(key)
            keys |= _collect_keys(value)
    elif isinstance(data, (list, tuple)):
        for item in data:
            keys |= _collect_keys(item)
    return keys


# ---------------------------------------------------------------------------
# Valid baseline
# ---------------------------------------------------------------------------
def test_rf01_r3_valid_minimal_case_builds(canonical_case, models):
    assert isinstance(canonical_case, models.CanonicalCase)
    assert len(canonical_case.locations) == 4
    assert len(canonical_case.suspects) == 3
    assert len(canonical_case.evidence) == 5
    assert canonical_case.title == "Robo de " + canonical_case.stolen_item.name


def test_rf01_r3_enum_values_match_plan(models):
    assert models.Level.EASY == "easy"
    assert {e.value for e in models.EventKind} == {
        "arrive", "leave", "stay", "theft", "discovery",
    }
    # S4-T9 (plan 5.1, Issue #48): Medium adds `neutral` and `distractor`.
    assert {e.value for e in models.Stance} == {"incriminating", "exculpatory", "neutral"}
    assert {e.value for e in models.EvidenceKind} == {
        "presence", "method_trace", "motive", "alibi_proof", "distractor",
    }


# ---------------------------------------------------------------------------
# AC-25 / R-7: deep immutability, extra="forbid"
# ---------------------------------------------------------------------------
def test_rf01_ac25_top_level_field_assignment_fails(canonical_case):
    with pytest.raises(ValidationError):
        canonical_case.title = "Robo de otra cosa"
    with pytest.raises(ValidationError):
        canonical_case.discovery_minute = 10


def test_rf01_ac25_nested_suspect_assignment_fails(canonical_case):
    suspect = canonical_case.suspects[0]
    with pytest.raises(ValidationError):
        suspect.public.name = "Otro Nombre"
    with pytest.raises(ValidationError):
        suspect.private.secret = "Ya no hay secreto."
    with pytest.raises(ValidationError):
        suspect.private.declared_alibi.base_text = "Estuvo en otro sitio."
    with pytest.raises(ValidationError):
        suspect.private.declared_alibi.interval.start = 1
    with pytest.raises(ValidationError):
        suspect.private = suspect.private


def test_rf01_ac25_nested_evidence_assignment_fails(canonical_case, models):
    evidence = canonical_case.evidence[0]
    with pytest.raises(ValidationError):
        evidence.base_text = "Texto alterado."
    with pytest.raises(ValidationError):
        evidence.stance = models.Stance.EXCULPATORY


def test_rf01_ac25_nested_timeline_event_assignment_fails(canonical_case):
    timeline = canonical_case.solution.timeline
    with pytest.raises(ValidationError):
        timeline.events[0].minute = 1
    with pytest.raises(ValidationError):
        timeline.events = ()
    with pytest.raises(ValidationError):
        canonical_case.solution.culprit_key = "s_bruno"


def test_rf01_ac25_nested_location_victim_item_assignment_fails(canonical_case):
    with pytest.raises(ValidationError):
        canonical_case.locations[0].name = "Sotano"
    with pytest.raises(ValidationError):
        canonical_case.victim.name = "Otra Persona"
    with pytest.raises(ValidationError):
        canonical_case.stolen_item.name = "otro objeto"


def test_rf01_ac25_collections_are_tuples_and_not_mutable(canonical_case):
    for collection in (
        canonical_case.locations,
        canonical_case.suspects,
        canonical_case.evidence,
        canonical_case.solution.timeline.events,
        canonical_case.suspects[0].private.whereabouts,
        canonical_case.suspects[0].private.authorized_facts,
        canonical_case.evidence[0].mentions,
    ):
        assert isinstance(collection, tuple)
    with pytest.raises(TypeError):
        canonical_case.suspects[0] = canonical_case.suspects[1]  # type: ignore[index]


def test_rf01_ac25_every_model_is_frozen_and_forbids_extra(models):
    classes = _module_models(models)
    assert classes, "app.domain.models must define pydantic models"
    for cls in classes:
        assert cls.model_config.get("frozen") is True, f"{cls.__name__} is not frozen"
        assert cls.model_config.get("extra") == "forbid", f"{cls.__name__} allows extras"


def test_rf01_r7_expected_models_exist(models):
    names = {cls.__name__ for cls in _module_models(models)}
    expected = {
        "Interval", "Location", "Victim", "StolenItem", "AlibiClaim", "SuspectPublic",
        "SuspectPrivate", "Suspect", "EvidenceFact", "TimelineEvent", "Timeline",
        "Solution", "CanonicalCase", "NarrativeTexts", "ApprovedCase", "PublicCaseView",
        "PublicLocation", "PublicSuspect",
    }
    assert expected <= names


def test_rf01_r7_extra_fields_are_rejected(build, models):
    with pytest.raises(ValidationError):
        models.Interval(start=0, end=10, unexpected=1)
    with pytest.raises(ValidationError):
        build.case(unexpected="x")
    with pytest.raises(ValidationError):
        models.TimelineEvent(
            seq=0, minute=1, kind=models.EventKind.ARRIVE, actor_key=None,
            location_key="loc_hall", unexpected=1,
        )
    evidence = build.evidence()[0].model_dump()
    evidence["unexpected"] = "x"
    with pytest.raises(ValidationError):
        models.EvidenceFact(**evidence)


def test_rf01_r7_evidence_directness_accepts_direct_and_indirect_only(build, models):
    # S4-D-15 (B4): `indirect` is a valid model value; the level rules (V-f) decide where it may
    # appear. An unknown value is still rejected.
    data = build.evidence()[0].model_dump()
    for value in ("direct", "indirect"):
        data["directness"] = value
        assert models.EvidenceFact(**data).directness == value
    data["directness"] = "other"
    with pytest.raises(ValidationError):
        models.EvidenceFact(**data)


def test_rf01_ac25_no_dict_list_set_in_any_annotation(models):
    classes = _module_models(models)
    assert classes
    offenders: list[str] = []
    for cls in classes:
        for field_name, field in cls.model_fields.items():
            hits = _find_forbidden(field.annotation)
            if hits:
                offenders.append(f"{cls.__name__}.{field_name}: {hits}")
    assert offenders == []


def test_rf01_ac25_introspection_helper_detects_forbidden_containers():
    # Guards the helper itself so the introspection test cannot pass vacuously.
    assert _find_forbidden(dict[str, int]) == [dict]
    assert _find_forbidden(tuple[list[str], ...]) == [list]
    assert _find_forbidden(set[int] | None) == [set]
    assert _find_forbidden(typing.Optional[typing.List[str]]) == [list]  # noqa: UP006, UP045
    assert _find_forbidden(tuple[tuple[str, int], ...]) == []


# ---------------------------------------------------------------------------
# Interval
# ---------------------------------------------------------------------------
def test_rf01_r3_interval_accepts_valid_bounds(models):
    assert models.Interval(start=0, end=1439).end == 1439
    assert models.Interval(start=0, end=1).start == 0


@pytest.mark.parametrize(
    ("start", "end"),
    [(10, 10), (20, 10), (-1, 10), (0, 1440), (1440, 1441), (5, -3)],
)
def test_rf01_r3_interval_rejects_invalid_bounds(models, start, end):
    with pytest.raises(ValidationError):
        models.Interval(start=start, end=end)


# ---------------------------------------------------------------------------
# Minute range 0..1439 (R-3; review finding on models.py:126,134,186)
# ---------------------------------------------------------------------------
BAD_MINUTES = [-1, 1440]
GOOD_MINUTES = [0, 1439]


@pytest.mark.parametrize("minute", BAD_MINUTES)
def test_rf01_r3_timeline_event_minute_out_of_range_fails(models, minute):
    with pytest.raises(ValidationError):
        models.TimelineEvent(
            seq=0, minute=minute, kind=models.EventKind.STAY, actor_key="s_ana",
            location_key="loc_office",
        )


@pytest.mark.parametrize("minute", GOOD_MINUTES)
def test_rf01_r3_timeline_event_minute_at_range_edges_is_valid(models, minute):
    event = models.TimelineEvent(
        seq=0, minute=minute, kind=models.EventKind.STAY, actor_key="s_ana",
        location_key="loc_office",
    )
    assert event.minute == minute


def _evidence_with_minute(build, minute):
    data = build.evidence()[0].model_dump()
    data["minute"] = minute
    return build.m.EvidenceFact(**data)


@pytest.mark.parametrize("minute", BAD_MINUTES)
def test_rf01_r3_evidence_minute_out_of_range_fails(build, minute):
    with pytest.raises(ValidationError):
        _evidence_with_minute(build, minute)


@pytest.mark.parametrize("minute", GOOD_MINUTES)
def test_rf01_r3_evidence_minute_at_range_edges_is_valid(build, minute):
    assert _evidence_with_minute(build, minute).minute == minute


def test_rf01_r3_evidence_minute_none_is_still_valid(build):
    assert _evidence_with_minute(build, None).minute is None


@pytest.mark.parametrize(("theft", "discovery"), [(-5, -1), (1438, 1440)])
def test_rf01_r3_case_discovery_minute_out_of_range_fails(build, models, theft, discovery):
    """Events are built with `model_construct` so only the case-level field can reject."""
    events = (
        models.TimelineEvent.model_construct(
            seq=0, minute=theft, kind=models.EventKind.THEFT, actor_key="s_ana",
            location_key="loc_office",
        ),
        models.TimelineEvent.model_construct(
            seq=1, minute=discovery, kind=models.EventKind.DISCOVERY, actor_key=None,
            location_key="loc_office",
        ),
    )
    solution = build.solution(timeline=build.timeline(events))
    with pytest.raises(ValidationError):
        build.case(discovery_minute=discovery, solution=solution)


def test_rf01_r3_case_discovery_minute_at_upper_edge_is_valid(build, models):
    events = (
        models.TimelineEvent(
            seq=0, minute=1438, kind=models.EventKind.THEFT, actor_key="s_ana",
            location_key="loc_office",
        ),
        models.TimelineEvent(
            seq=1, minute=1439, kind=models.EventKind.DISCOVERY, actor_key=None,
            location_key="loc_office",
        ),
    )
    case = build.case(
        discovery_minute=1439,
        solution=build.solution(timeline=build.timeline(events)),
    )
    assert case.discovery_minute == 1439


# ---------------------------------------------------------------------------
# Uniqueness and referential integrity
# ---------------------------------------------------------------------------
def test_rf01_r7_duplicate_location_keys_fail(build):
    locations = list(build.locations())
    locations[1] = build.replace(locations[1], key=locations[0].key)
    with pytest.raises(ValidationError):
        build.case(locations=tuple(locations))


def test_rf01_r7_duplicate_suspect_keys_fail(build):
    suspects = list(build.suspects())
    duplicated_public = build.replace(suspects[1].public, key=suspects[0].public.key)
    suspects[1] = build.replace(suspects[1], public=duplicated_public)
    with pytest.raises(ValidationError):
        build.case(suspects=tuple(suspects))


def test_rf01_r7_duplicate_evidence_keys_fail(build):
    evidence = list(build.evidence())
    evidence[1] = build.replace(evidence[1], key=evidence[0].key)
    with pytest.raises(ValidationError):
        build.case(evidence=tuple(evidence))


def test_rf01_r7_duplicate_template_and_subject_fail(build):
    evidence = list(build.evidence())
    evidence[1] = build.replace(
        evidence[1],
        template_id=evidence[0].template_id,
        subject_key=evidence[0].subject_key,
    )
    with pytest.raises(ValidationError):
        build.case(evidence=tuple(evidence))


def test_rf01_r7_same_template_with_different_subject_is_allowed(build):
    evidence = list(build.evidence())
    evidence[4] = build.replace(evidence[4], template_id=evidence[3].template_id)
    assert build.case(evidence=tuple(evidence)) is not None


def test_rf01_r7_duplicate_normalized_base_text_fails(build):
    evidence = list(build.evidence())
    noisy = "  " + evidence[0].base_text.upper().replace(" ", "   ") + "  "
    evidence[1] = build.replace(evidence[1], base_text=noisy)
    with pytest.raises(ValidationError):
        build.case(evidence=tuple(evidence))


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("Una cámara del despacho registró a Ana frente a la vitrina.",
         "Una camara del despacho registro a Ana frente a la vitrina."),
        ("Una camara del despacho registro a Ana frente a la vitrina.",
         "UNA CAMARA DEL DESPACHO REGISTRO A ANA FRENTE A LA VITRINA."),
        ("Una cámara del despacho registró a Ana frente a la vitrina.",
         "  una   CÁMARA del\tdespacho registró a Ana  frente a la vitrina.  "),
    ],
    ids=["accents_only", "case_only", "accents_case_and_spaces"],
)
def test_rf01_r7_base_texts_differing_only_in_accents_case_or_spaces_fail(build, first, second):
    """Same normalization as V-c (accents, case, whitespace)."""
    evidence = list(build.evidence())
    evidence[0] = build.replace(evidence[0], base_text=first)
    evidence[1] = build.replace(evidence[1], base_text=second)
    with pytest.raises(ValidationError):
        build.case(evidence=tuple(evidence))


def test_rf01_r7_base_texts_with_different_words_are_still_allowed(build):
    evidence = list(build.evidence())
    evidence[0] = build.replace(evidence[0], base_text="Una cámara registró a Ana.")
    evidence[1] = build.replace(evidence[1], base_text="Una cámara registró a Bruno.")
    assert build.case(evidence=tuple(evidence)) is not None


def test_rf01_r7_exact_duplicate_base_text_fails(build):
    evidence = list(build.evidence())
    evidence[2] = build.replace(evidence[2], base_text=evidence[0].base_text)
    with pytest.raises(ValidationError):
        build.case(evidence=tuple(evidence))


@pytest.mark.parametrize(
    "field",
    ["scene_key", "motive_location_key"],
)
def test_rf01_r7_unknown_case_level_location_reference_fails(build, field):
    with pytest.raises(ValidationError):
        build.case(**{field: "loc_missing"})


def test_rf01_r7_unknown_culprit_key_fails(build):
    solution = build.solution(culprit_key="s_missing")
    with pytest.raises(ValidationError):
        build.case(solution=solution)


def test_rf01_r7_unknown_evidence_location_fails(build):
    evidence = list(build.evidence())
    evidence[0] = build.replace(evidence[0], location_key="loc_missing")
    with pytest.raises(ValidationError):
        build.case(evidence=tuple(evidence))


def test_rf01_r7_unknown_evidence_subject_fails(build):
    evidence = list(build.evidence())
    evidence[0] = build.replace(evidence[0], subject_key="s_missing")
    with pytest.raises(ValidationError):
        build.case(evidence=tuple(evidence))


def test_rf01_r7_unknown_timeline_location_fails(build, models):
    events = list(build.events())
    events[0] = build.replace(events[0], location_key="loc_missing")
    solution = build.solution(timeline=build.timeline(tuple(events)))
    with pytest.raises(ValidationError):
        build.case(solution=solution)


def test_rf01_r7_unknown_timeline_actor_fails(build):
    events = list(build.events())
    events[0] = build.replace(events[0], actor_key="s_missing")
    solution = build.solution(timeline=build.timeline(tuple(events)))
    with pytest.raises(ValidationError):
        build.case(solution=solution)


def test_rf01_r7_unknown_declared_alibi_location_fails(build):
    suspects = list(build.suspects())
    private = suspects[0].private
    alibi = build.replace(private.declared_alibi, location_key="loc_missing")
    suspects[0] = build.replace(suspects[0], private=build.replace(private, declared_alibi=alibi))
    with pytest.raises(ValidationError):
        build.case(suspects=tuple(suspects))


def test_rf01_r7_unknown_whereabouts_location_fails(build):
    suspects = list(build.suspects())
    private = suspects[0].private
    bad = build.replace(private, whereabouts=(("loc_missing", build.interval(400, 410)),))
    suspects[0] = build.replace(suspects[0], private=bad)
    with pytest.raises(ValidationError):
        build.case(suspects=tuple(suspects))


# ---------------------------------------------------------------------------
# Timeline ordering by (minute, seq)
# ---------------------------------------------------------------------------
def test_rf01_r7_timeline_strictly_ordered_is_valid(build):
    assert len(build.timeline().events) == 4


def test_rf01_r7_timeline_same_minute_increasing_seq_is_valid(build):
    events = list(build.events())
    events[2] = build.replace(events[2], minute=events[1].minute, seq=2)
    assert build.timeline(tuple(events)) is not None


def test_rf01_r7_timeline_out_of_order_minutes_fail(build):
    events = build.events()
    with pytest.raises(ValidationError):
        build.timeline((events[1], events[0], events[2], events[3]))


def test_rf01_r7_timeline_same_minute_decreasing_seq_fails(build):
    events = list(build.events())
    events[1] = build.replace(events[1], minute=450, seq=5)
    events[2] = build.replace(events[2], minute=450, seq=2)
    with pytest.raises(ValidationError):
        build.timeline(tuple(events))


def test_rf01_r7_timeline_repeated_minute_and_seq_fails(build):
    events = list(build.events())
    events[2] = build.replace(events[2], minute=events[1].minute, seq=events[1].seq)
    with pytest.raises(ValidationError):
        build.timeline(tuple(events))


# ---------------------------------------------------------------------------
# Discovery minute vs real theft minute (R-3, AC-33)
# ---------------------------------------------------------------------------
def test_rf01_ac33_discovery_minute_must_match_discovery_event(build):
    with pytest.raises(ValidationError):
        build.case(discovery_minute=DISCOVERY_MINUTE + 1)


def test_rf01_ac33_discovery_minute_equal_to_theft_fails(build, models):
    events = list(build.events())
    discovery_at_theft = build.replace(events[3], minute=THEFT_MINUTE)
    # Order by (minute, seq): arrive(400,0), theft(437,1), discovery(437,3).
    timeline = build.timeline((events[0], events[1], discovery_at_theft))
    solution = build.solution(timeline=timeline)
    with pytest.raises(ValidationError):
        build.case(discovery_minute=THEFT_MINUTE, solution=solution)


def test_rf01_ac33_discovery_before_theft_fails(build, models):
    early = models.TimelineEvent(
        seq=0, minute=400, kind=models.EventKind.DISCOVERY, actor_key=None,
        location_key="loc_office",
    )
    theft = models.TimelineEvent(
        seq=1, minute=THEFT_MINUTE, kind=models.EventKind.THEFT, actor_key="s_ana",
        location_key="loc_office",
    )
    solution = build.solution(timeline=build.timeline((early, theft)))
    with pytest.raises(ValidationError):
        build.case(discovery_minute=400, solution=solution)


def test_rf01_ac33_missing_discovery_event_fails(build):
    events = tuple(e for e in build.events() if e.kind.value != "discovery")
    solution = build.solution(timeline=build.timeline(events))
    with pytest.raises(ValidationError):
        build.case(solution=solution)


def test_rf01_ac33_missing_theft_event_fails(build):
    events = tuple(e for e in build.events() if e.kind.value != "theft")
    solution = build.solution(timeline=build.timeline(events))
    with pytest.raises(ValidationError):
        build.case(solution=solution)


# ---------------------------------------------------------------------------
# Fixed-length tuples (4 locations, 3 suspects)
# ---------------------------------------------------------------------------
def test_rf01_ac37_three_locations_fail(build):
    locations = build.locations()[:3]
    with pytest.raises(ValidationError):
        build.case(locations=locations)


def test_rf01_ac37_five_locations_fail(build):
    extra = build.replace(build.locations()[0], key="loc_extra")
    locations = (*build.locations(), extra)
    with pytest.raises(ValidationError):
        build.case(locations=locations)


def test_rf01_ac37_two_suspects_fail(build):
    suspects = build.suspects()[:2]
    with pytest.raises(ValidationError):
        build.case(suspects=suspects)


def test_rf01_ac37_four_suspects_fail(build):
    suspects = build.suspects()
    extra_public = build.replace(suspects[0].public, key="s_extra")
    extra = build.replace(suspects[0], public=extra_public)
    with pytest.raises(ValidationError):
        build.case(suspects=(*suspects, extra))


# ---------------------------------------------------------------------------
# AC-24 / AC-33 / R-8 / R-11 / BR-4: public projection
# ---------------------------------------------------------------------------
def test_rf03_ac24_public_view_exposes_victim_and_public_data(canonical_case, models):
    view = canonical_case.public_view()
    assert isinstance(view, models.PublicCaseView)
    assert view.title == canonical_case.title
    assert view.discovery_minute == canonical_case.discovery_minute
    assert view.victim == canonical_case.victim
    assert view.victim.name == "Marta Ibanez"
    assert view.victim.relation == "propietaria de la galeria"
    assert view.stolen_item == canonical_case.stolen_item
    assert [loc.name for loc in view.locations] == [loc.name for loc in canonical_case.locations]
    assert [loc.base_description for loc in view.locations] == [
        loc.base_description for loc in canonical_case.locations
    ]
    assert [s.name for s in view.suspects] == [s.public.name for s in canonical_case.suspects]
    assert [s.role for s in view.suspects] == [s.public.role for s in canonical_case.suspects]
    assert [s.base_description for s in view.suspects] == [
        s.public.base_description for s in canonical_case.suspects
    ]


def test_rf03_ac24_public_view_is_deterministic_and_frozen(canonical_case):
    first = canonical_case.public_view()
    second = canonical_case.public_view()
    assert first == second
    view = canonical_case.public_view()
    with pytest.raises(ValidationError):
        view.title = "otro"


def test_rf03_ac33_public_view_has_no_private_field_names(canonical_case):
    keys = _collect_keys(canonical_case.public_view().model_dump(mode="json"))
    forbidden = {
        "solution", "culprit_key", "culprit_id", "method_id", "method_text", "motive_id",
        "motive_text", "timeline", "events", "private", "secret", "authorized_facts",
        "declared_alibi", "whereabouts", "cooperative", "alibi", "stance", "subject_key",
        "template_id", "evidence", "directness", "mentions", "minute", "seq", "kind",
        "scene_key", "motive_location_key", "points_to", "key", "location_key",
        "engine_version", "catalog_version",
    }
    assert keys & forbidden == set()
    assert "discovery_minute" in keys  # the only time field that is public


def test_rf03_ac33_public_view_has_no_private_values(canonical_case):
    payload = canonical_case.public_view().model_dump_json()
    private_strings: list[str] = [
        canonical_case.solution.method_text,
        canonical_case.solution.motive_text,
        canonical_case.solution.method_id,
        canonical_case.solution.motive_id,
        canonical_case.solution.culprit_key,
    ]
    for suspect in canonical_case.suspects:
        private_strings += [
            suspect.private.secret,
            suspect.private.declared_alibi.base_text,
            *suspect.private.authorized_facts,
            suspect.public.key,
        ]
    for evidence in canonical_case.evidence:
        private_strings += [evidence.base_text, evidence.key, evidence.template_id]
    for location in canonical_case.locations:
        private_strings.append(location.key)
    for text in private_strings:
        assert text not in payload, f"private text leaked: {text!r}"


def test_rf03_ac33_public_view_does_not_contain_real_theft_minute(canonical_case):
    payload = canonical_case.public_view().model_dump_json()
    assert str(THEFT_MINUTE) not in payload
    assert str(canonical_case.public_view().discovery_minute) in payload
    assert canonical_case.public_view().discovery_minute != THEFT_MINUTE


def test_rf03_ac33_public_view_has_only_whitelisted_fields(canonical_case):
    # No culprit marker of any kind: suspects and locations expose only these fields.
    payload = canonical_case.public_view().model_dump(mode="json")
    for suspect in payload["suspects"]:
        assert set(suspect) == {"name", "role", "base_description"}
    for location in payload["locations"]:
        assert set(location) == {"name", "base_description"}


def test_rf03_ac33_public_view_has_no_dict_list_set_annotations(models):
    for name in ("PublicCaseView", "PublicLocation", "PublicSuspect"):
        cls = getattr(models, name)
        for field_name, field in cls.model_fields.items():
            assert _find_forbidden(field.annotation) == [], f"{name}.{field_name}"


# ---------------------------------------------------------------------------
# ApprovedCase: the text keys must be exactly the canonical keys (AC-3, plan 4)
# ---------------------------------------------------------------------------
def test_rf01_ac3_approved_case_accepts_the_exact_canonical_keys(canonical_case, models):
    texts = helpers.build_texts(models, canonical_case)
    approved = models.ApprovedCase(facts=canonical_case, texts=texts, origin="template")
    assert approved.facts is canonical_case
    assert approved.texts == texts


@pytest.mark.parametrize("group", helpers.GROUP_NAMES)
@pytest.mark.parametrize(
    "defect",
    [
        pytest.param(helpers.unknown_key, id="unknown-key"),
        pytest.param(helpers.missing_key, id="missing-key"),
        pytest.param(helpers.duplicated_key, id="duplicated-key"),
        pytest.param(helpers.extra_key, id="extra-key"),
    ],
)
def test_rf01_ac3_approved_case_rejects_text_keys_that_differ_from_the_facts(
    canonical_case, models, group, defect
):
    broken = defect(helpers.canonical_pairs(canonical_case)[group])
    texts = helpers.build_texts(models, canonical_case, group, broken)
    with pytest.raises(ValidationError):
        models.ApprovedCase(facts=canonical_case, texts=texts, origin="template")
