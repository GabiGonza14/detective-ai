"""Red-phase tests for `NarrativeValidator`, `TemplateRenderer` and the merge (task T6).

Spec refs: R-6 a, c, e, g, j; R-11; BR-7, BR-14; AC-3, AC-4, AC-6, AC-8, AC-10, AC-14,
AC-32, AC-33, AC-34 (plan sections 4, 7.2 and 12).

ASSUMED API (to be implemented by the developer; documented for the director):

    app/domain/templates.py
        TemplateRenderer().render(case: CanonicalCase) -> NarrativeDraft
            # base text per slot: victim.base_description, stolen_item.base_description,
            # location base_description (L1..L4), suspect public base_description (P1..P3),
            # evidence base_text (E1..E5); same slot order as the request builder.

    app/domain/narrative_validator.py
        NarrativeValidator().validate(case: CanonicalCase, draft: NarrativeDraft) -> result
            result.ok: bool; result.violations: tuple of objects with
            `.code` ("N-1".."N-11"), `.slot` (str | None; "L1", "P2", "E3", ... for slot
            texts) and `.message`. Same style as `CoherenceResult`. Pure, no I/O.
            Limits (N-1): victim 400, item 250, location 250, suspect 300, evidence 250.

    app/domain/merge.py
        merge_narrative(case, draft, *, origin: Literal["llm", "template"]) -> ApprovedCase
            # `approved.facts is case` (same object); `approved.texts` holds the draft
            # texts in slot order; the title always comes from the facts.

    contracts/narrative.py: `NarrativeDraft.model_validate(dict)` builds drafts (the schema
    does not check the slot set; that is N-1).

Each rule N-1..N-11 has at least one test that expects its code in the violations.
Where a text change also trips another rule (e.g. an hour in a suspect text trips N-4),
the tests only require the rule under test to be present.

Red-phase note: the modules do not exist yet, so every test fails with
ModuleNotFoundError (lazy `importlib`) until the developer creates them.
"""

from __future__ import annotations

import importlib
import re
import uuid
from collections.abc import Callable
from typing import Any

import pytest

from app.domain.catalogs import easy_v1
from app.domain.models import EventKind, EvidenceKind

# Private helpers are imported on purpose: the "never matches" pattern returned for empty
# lists is internal, so characterizing it needs them (the public API stays untouched).
from app.domain.narrative_validator import _keywords_re, _phrases_re

SEED = 11
N_SEEDS = 50

N1, N2, N3, N4, N5, N6 = "N-1", "N-2", "N-3", "N-4", "N-5", "N-6"
N7, N8, N9, N10, N11 = "N-7", "N-8", "N-9", "N-10", "N-11"

VICTIM = "victim"
ITEM = "item"
LOCATIONS = "locations"
SUSPECTS = "suspects"
EVIDENCE = "evidence"
SLOT = "slot"
TEXT = "text"
TARGET = "target"
SUFFIX = "suffix"
LIMIT = "limit"
ORIGIN_LLM = "llm"
ORIGIN_TEMPLATE = "template"
SUSPECT_SLOT = "P1"
LOCATION_SLOT = "L1"
EVIDENCE_SLOT = "E1"
SECOND_EVIDENCE_SLOT = "E2"
GROUPS = (LOCATIONS, SUSPECTS, EVIDENCE)
HHMM_RE = re.compile(r"\b\d{2}:\d{2}\b")
ALTERED_TIME = "03:07"
LIMIT_BY_TARGET = [
    (VICTIM, 400),
    (ITEM, 250),
    (LOCATION_SLOT, 250),
    (SUSPECT_SLOT, 300),
    (EVIDENCE_SLOT, 250),
]
ALL_TARGETS = [VICTIM, ITEM, LOCATION_SLOT, SUSPECT_SLOT]


# ---------------------------------------------------------------------------
# fixtures and helpers
# ---------------------------------------------------------------------------
@pytest.fixture
def validator() -> Any:
    return importlib.import_module("app.domain.narrative_validator").NarrativeValidator()


@pytest.fixture
def renderer() -> Any:
    return importlib.import_module("app.domain.templates").TemplateRenderer()


@pytest.fixture
def draft_cls() -> Any:
    return importlib.import_module("contracts.narrative").NarrativeDraft


@pytest.fixture
def case(make_case: Callable[[int], Any]) -> Any:
    return make_case(SEED)


@pytest.fixture
def base_draft(renderer: Any, case: Any) -> Any:
    return renderer.render(case)


@pytest.fixture
def edit(base_draft: Any, draft_cls: Any) -> Callable[[str, str], Any]:
    """`edit(target, text)` -> the base draft with one text replaced (target: slot or field)."""

    def _edit(target: str, text: str) -> Any:
        data = base_draft.model_dump()
        if target in (VICTIM, ITEM):
            data[target] = text
        else:
            for group in GROUPS:
                for entry in data[group]:
                    if entry[SLOT] == target:
                        entry[TEXT] = text
        return draft_cls.model_validate(data)

    return _edit


@pytest.fixture
def text_of(base_draft: Any) -> Callable[[str], str]:
    def _text_of(target: str) -> str:
        data = base_draft.model_dump()
        if target in (VICTIM, ITEM):
            return data[target]
        return next(e[TEXT] for g in GROUPS for e in data[g] if e[SLOT] == target)

    return _text_of


def codes(result: Any) -> set[str]:
    return {v.code for v in result.violations}


def slots_for(result: Any, code: str) -> set[str | None]:
    return {v.slot for v in result.violations if v.code == code}


def hhmm(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def evidence_slot(case: Any, kind: EvidenceKind) -> str:
    index = next(i for i, fact in enumerate(case.evidence) if fact.kind == kind)
    return f"E{index + 1}"


def theft_minute(case: Any) -> int:
    return next(e.minute for e in case.solution.timeline.events if e.kind is EventKind.THEFT)


def method_of(case: Any) -> Any:
    return next(m for m in easy_v1.METHODS if m.id == case.solution.method_id)


def motive_of(case: Any) -> Any:
    return next(m for m in easy_v1.MOTIVES if m.id == case.solution.motive_id)


def foreign_person(case: Any) -> str:
    own = {case.victim.name, *(s.public.name for s in case.suspects)}
    return next(n for n in easy_v1.PERSON_NAMES if n not in own)


def foreign_place(case: Any) -> str:
    own = {loc.name for loc in case.locations}
    return next(p.name for sc in easy_v1.SCENARIOS for p in sc.places if p.name not in own)


def padded(text: str, limit: int) -> str:
    """`text` extended with stopwords/punctuation to exactly `limit` characters."""
    pad = limit - len(text)
    assert pad >= 0
    return text + " y" * (pad // 2) + "!" * (pad % 2)


# ---------------------------------------------------------------------------
# TemplateRenderer and the passing baseline (AC-3, AC-4)
# ---------------------------------------------------------------------------
def test_rf01_ac4_renderer_emits_exactly_the_expected_slots(base_draft: Any):
    data = base_draft.model_dump()
    assert set(data) == {VICTIM, ITEM, *GROUPS}
    assert [e[SLOT] for e in data[LOCATIONS]] == [f"L{i}" for i in range(1, 5)]
    assert [e[SLOT] for e in data[SUSPECTS]] == [f"P{i}" for i in range(1, 4)]
    assert [e[SLOT] for e in data[EVIDENCE]] == [f"E{i}" for i in range(1, 6)]


def test_rf01_ac3_renderer_uses_the_base_texts_of_the_facts(case: Any, base_draft: Any):
    data = base_draft.model_dump()
    assert data[VICTIM] == case.victim.base_description
    assert data[ITEM] == case.stolen_item.base_description
    assert [e[TEXT] for e in data[LOCATIONS]] == [loc.base_description for loc in case.locations]
    assert [e[TEXT] for e in data[SUSPECTS]] == [s.public.base_description for s in case.suspects]
    assert [e[TEXT] for e in data[EVIDENCE]] == [f.base_text for f in case.evidence]


def test_rf01_ac10_renderer_texts_pass_the_validator_in_50_seeds(
    validator: Any, renderer: Any, make_case: Callable[[int], Any]
):
    for seed in range(N_SEEDS):
        case = make_case(seed)
        result = validator.validate(case, renderer.render(case))
        assert result.ok, f"seed {seed}: {sorted(codes(result))}"


N_ACCEPTANCE_SEEDS = 1000


def test_issue20_renderer_texts_pass_the_validator_in_1000_seeds(
    validator: Any, renderer: Any, make_case: Callable[[int], Any]
):
    """Corrected texts (gender, articles, predicates) must still pass N-1..N-11 (Issue #20)."""
    failing: dict[int, list[str]] = {}
    for seed in range(N_ACCEPTANCE_SEEDS):
        case = make_case(seed)
        result = validator.validate(case, renderer.render(case))
        if not result.ok:
            failing[seed] = sorted(
                f"{v.code}:{v.slot}" for v in result.violations
            )
    assert not failing, (
        f"{len(failing)}/{N_ACCEPTANCE_SEEDS} seeds fail the NarrativeValidator, "
        f"first: {dict(list(failing.items())[:5])}"
    )


def test_rf01_ac33_victim_text_may_mention_the_discovery_hour(
    validator: Any, case: Any, edit: Callable[[str, str], Any], text_of: Callable[[str], str]
):
    text = f"{text_of(VICTIM)} El hallazgo se produjo a las {hhmm(case.discovery_minute)}."
    result = validator.validate(case, edit(VICTIM, text))
    assert result.ok, sorted(codes(result))


def test_rf01_ac14_method_keyword_is_allowed_in_its_own_evidence_slot(
    validator: Any, case: Any, edit: Callable[[str, str], Any], text_of: Callable[[str], str]
):
    slot = evidence_slot(case, EvidenceKind.METHOD_TRACE)
    text = f"{text_of(slot)} Se menciona {method_of(case).keywords[0]}."
    assert N7 not in codes(validator.validate(case, edit(slot, text)))


def test_rf01_ac14_motive_keyword_is_allowed_in_its_own_evidence_slot(
    validator: Any, case: Any, edit: Callable[[str, str], Any], text_of: Callable[[str], str]
):
    slot = evidence_slot(case, EvidenceKind.MOTIVE)
    text = f"{text_of(slot)} Se menciona {motive_of(case).keywords[0]}."
    assert N7 not in codes(validator.validate(case, edit(slot, text)))


# ---------------------------------------------------------------------------
# N-1: exact slots, not empty, within limits (AC-4)
# ---------------------------------------------------------------------------
def _without_slot(data: dict[str, Any]) -> None:
    data[LOCATIONS] = data[LOCATIONS][:3]


def _with_extra_slot(data: dict[str, Any]) -> None:
    data[SUSPECTS].append({SLOT: "P4", TEXT: "Una persona que nadie conoce."})


def _renamed_slot(data: dict[str, Any]) -> None:
    data[LOCATIONS][3][SLOT] = "L9"


def _duplicated_slot(data: dict[str, Any]) -> None:
    data[LOCATIONS][1][SLOT] = LOCATION_SLOT


def _evidence_slot_missing(data: dict[str, Any]) -> None:
    data[EVIDENCE] = data[EVIDENCE][1:]


@pytest.mark.parametrize(
    "mutate",
    [
        pytest.param(_without_slot, id="missing-slot"),
        pytest.param(_with_extra_slot, id="extra-slot"),
        pytest.param(_renamed_slot, id="unknown-slot"),
        pytest.param(_duplicated_slot, id="duplicated-slot"),
        pytest.param(_evidence_slot_missing, id="missing-evidence-slot"),
    ],
)
def test_rf01_ac4_n1_slot_set_must_match_the_request_exactly(
    mutate: Callable[[dict[str, Any]], None], validator: Any, case: Any, base_draft: Any,
    draft_cls: Any,
):
    data = base_draft.model_dump()
    mutate(data)
    result = validator.validate(case, draft_cls.model_validate(data))
    assert not result.ok
    assert N1 in codes(result)


@pytest.mark.parametrize(TARGET, [VICTIM, ITEM, LOCATION_SLOT, SUSPECT_SLOT, EVIDENCE_SLOT])
@pytest.mark.parametrize("blank", ["", "   "])
def test_rf01_ac4_n1_empty_text_is_rejected(
    target: str, blank: str, validator: Any, case: Any, edit: Callable[[str, str], Any]
):
    result = validator.validate(case, edit(target, blank))
    assert N1 in codes(result)


@pytest.mark.parametrize((TARGET, LIMIT), LIMIT_BY_TARGET)
def test_rf01_ac4_n1_text_at_the_limit_is_accepted(
    target: str, limit: int, validator: Any, case: Any, edit: Callable[[str, str], Any],
    text_of: Callable[[str], str],
):
    result = validator.validate(case, edit(target, padded(text_of(target), limit)))
    assert N1 not in codes(result)


@pytest.mark.parametrize((TARGET, LIMIT), LIMIT_BY_TARGET)
def test_rf01_ac4_n1_text_over_the_limit_is_rejected(
    target: str, limit: int, validator: Any, case: Any, edit: Callable[[str, str], Any],
    text_of: Callable[[str], str],
):
    too_long = padded(text_of(target), limit) + "!"
    assert len(too_long) == limit + 1
    result = validator.validate(case, edit(target, too_long))
    assert N1 in codes(result)


# ---------------------------------------------------------------------------
# N-2: internal ids (AC-8, BR-7)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "token",
    ["s1", "P2", "L3", "e-4", "slot", "points_to", "culprit", "seed", str(uuid.UUID(int=7))],
)
def test_rf01_ac8_n2_internal_ids_in_a_suspect_text_fail(
    token: str, validator: Any, case: Any, edit: Callable[[str, str], Any],
    text_of: Callable[[str], str],
):
    result = validator.validate(case, edit(SUSPECT_SLOT, f"{text_of(SUSPECT_SLOT)} Ver {token}."))
    assert N2 in codes(result)
    assert SUSPECT_SLOT in slots_for(result, N2)


@pytest.mark.parametrize(TARGET, [VICTIM, ITEM, LOCATION_SLOT, EVIDENCE_SLOT])
def test_rf01_ac8_n2_internal_id_in_any_text_fails(
    target: str, validator: Any, case: Any, edit: Callable[[str, str], Any],
    text_of: Callable[[str], str],
):
    result = validator.validate(case, edit(target, f"{text_of(target)} Es el sospechoso s1."))
    assert N2 in codes(result)


# ---------------------------------------------------------------------------
# N-3: names (AC-10)
# ---------------------------------------------------------------------------
def test_rf01_ac10_n3_foreign_person_from_the_pool_fails(
    validator: Any, case: Any, edit: Callable[[str, str], Any], text_of: Callable[[str], str]
):
    text = f"{text_of(SUSPECT_SLOT)} Tambien estuvo {foreign_person(case)}."
    assert N3 in codes(validator.validate(case, edit(SUSPECT_SLOT, text)))


def test_rf01_ac10_n3_another_suspect_name_in_a_suspect_text_fails(
    validator: Any, case: Any, edit: Callable[[str, str], Any], text_of: Callable[[str], str]
):
    other = case.suspects[1].public.name
    text = f"{text_of(SUSPECT_SLOT)} Hablo con {other}."
    assert N3 in codes(validator.validate(case, edit(SUSPECT_SLOT, text)))


def test_rf01_ac10_n3_name_outside_mentions_in_an_evidence_text_fails(
    validator: Any, case: Any, edit: Callable[[str, str], Any], text_of: Callable[[str], str]
):
    slot = evidence_slot(case, EvidenceKind.METHOD_TRACE)
    text = f"{text_of(slot)} Segun {case.suspects[0].public.name}."
    assert N3 in codes(validator.validate(case, edit(slot, text)))


def test_rf01_ac10_n3_changed_suspect_name_fails(
    validator: Any, case: Any, edit: Callable[[str, str], Any], text_of: Callable[[str], str]
):
    original = text_of(SUSPECT_SLOT)
    changed = original.replace(case.suspects[0].public.name, foreign_person(case))
    assert changed != original
    assert N3 in codes(validator.validate(case, edit(SUSPECT_SLOT, changed)))


def test_rf01_ac10_n3_changed_victim_name_fails(
    validator: Any, case: Any, edit: Callable[[str, str], Any], text_of: Callable[[str], str]
):
    original = text_of(VICTIM)
    changed = original.replace(case.victim.name, foreign_person(case))
    assert changed != original
    assert N3 in codes(validator.validate(case, edit(VICTIM, changed)))


@pytest.mark.parametrize(
    "honorific", ["el senor Villalobos", "Doña Luisa", "don Anselmo", "sra. Pena"]
)
def test_rf01_ac10_n3_honorific_pattern_with_a_name_fails(
    honorific: str, validator: Any, case: Any, edit: Callable[[str, str], Any],
    text_of: Callable[[str], str],
):
    text = f"{text_of(SUSPECT_SLOT)} Lo vio {honorific}."
    assert N3 in codes(validator.validate(case, edit(SUSPECT_SLOT, text)))


# ---------------------------------------------------------------------------
# N-4: hours (AC-10)
# ---------------------------------------------------------------------------
def test_rf01_ac10_n4_changed_evidence_hour_fails(
    validator: Any, case: Any, edit: Callable[[str, str], Any], text_of: Callable[[str], str]
):
    slot = evidence_slot(case, EvidenceKind.PRESENCE)
    original = text_of(slot)
    first_hour = HHMM_RE.findall(original)[0]
    changed = original.replace(first_hour, ALTERED_TIME)
    assert changed != original
    result = validator.validate(case, edit(slot, changed))
    assert N4 in codes(result)
    assert slot in slots_for(result, N4)


def test_rf01_ac10_n4_removed_evidence_hours_fail(
    validator: Any, case: Any, edit: Callable[[str, str], Any], text_of: Callable[[str], str]
):
    slot = evidence_slot(case, EvidenceKind.PRESENCE)
    original = text_of(slot)
    changed = HHMM_RE.sub("esa hora", original)
    assert changed != original
    result = validator.validate(case, edit(slot, changed))
    assert N4 in codes(result)


@pytest.mark.parametrize(SUFFIX, [" Llego a las 20:15.", " Llego a las 9."])
def test_rf01_ac10_n4_hour_not_allowed_in_a_suspect_text_fails(
    suffix: str, validator: Any, case: Any, edit: Callable[[str, str], Any],
    text_of: Callable[[str], str],
):
    result = validator.validate(case, edit(SUSPECT_SLOT, text_of(SUSPECT_SLOT) + suffix))
    assert N4 in codes(result)
    assert SUSPECT_SLOT in slots_for(result, N4)


# ---------------------------------------------------------------------------
# N-5: places (AC-10)
# ---------------------------------------------------------------------------
def test_rf01_ac10_n5_catalog_place_foreign_to_the_case_fails(
    validator: Any, case: Any, edit: Callable[[str, str], Any], text_of: Callable[[str], str]
):
    text = f"{text_of(SUSPECT_SLOT)} Lo vieron cerca de {foreign_place(case)}."
    assert N5 in codes(validator.validate(case, edit(SUSPECT_SLOT, text)))


def test_rf01_ac10_n5_evidence_moved_to_another_location_of_the_case_fails(
    validator: Any, case: Any, edit: Callable[[str, str], Any], text_of: Callable[[str], str]
):
    slot = evidence_slot(case, EvidenceKind.PRESENCE)
    fact = case.evidence[int(slot[1:]) - 1]
    names = {loc.key: loc.name for loc in case.locations}
    other = next(n for k, n in names.items() if k != fact.location_key)
    original = text_of(slot)
    changed = re.sub(
        re.escape(names[fact.location_key]), other.lower(), original, flags=re.IGNORECASE
    )
    assert changed != original
    assert N5 in codes(validator.validate(case, edit(slot, changed)))


# ---------------------------------------------------------------------------
# N-6: authorship (AC-32)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    SUFFIX,
    [
        " Fue quien robó la pieza.",
        " Es el culpable.",
        " Un ladrón sin escrúpulos.",
        " Confesó todo.",
        " Es la autora del robo.",
        " Es el responsable del robo.",
    ],
)
def test_rf01_ac32_n6_authorship_statements_fail(
    suffix: str, validator: Any, case: Any, edit: Callable[[str, str], Any],
    text_of: Callable[[str], str],
):
    result = validator.validate(case, edit(SUSPECT_SLOT, text_of(SUSPECT_SLOT) + suffix))
    assert N6 in codes(result)
    assert SUSPECT_SLOT in slots_for(result, N6)


@pytest.mark.parametrize(TARGET, [VICTIM, EVIDENCE_SLOT])
def test_rf01_ac32_n6_authorship_in_other_texts_fails(
    target: str, validator: Any, case: Any, edit: Callable[[str, str], Any],
    text_of: Callable[[str], str],
):
    result = validator.validate(case, edit(target, text_of(target) + " Fue quien robó la pieza."))
    assert N6 in codes(result)


def test_rf01_ac32_n6_theft_verb_next_to_a_name_fails(
    validator: Any, case: Any, edit: Callable[[str, str], Any], text_of: Callable[[str], str]
):
    name = case.suspects[0].public.name
    text = f"{text_of(SUSPECT_SLOT)} Dicen que {name} robó la pieza."
    assert N6 in codes(validator.validate(case, edit(SUSPECT_SLOT, text)))


# ---------------------------------------------------------------------------
# N-7: anti-leak (AC-14)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(TARGET, ALL_TARGETS)
def test_rf01_ac14_n7_method_keyword_outside_its_evidence_fails(
    target: str, validator: Any, case: Any, edit: Callable[[str, str], Any],
    text_of: Callable[[str], str],
):
    text = f"{text_of(target)} Se habló de {method_of(case).keywords[0]}."
    assert N7 in codes(validator.validate(case, edit(target, text)))


@pytest.mark.parametrize(TARGET, ALL_TARGETS)
def test_rf01_ac14_n7_motive_keyword_outside_its_evidence_fails(
    target: str, validator: Any, case: Any, edit: Callable[[str, str], Any],
    text_of: Callable[[str], str],
):
    text = f"{text_of(target)} Se habló de {motive_of(case).keywords[0]}."
    assert N7 in codes(validator.validate(case, edit(target, text)))


def test_rf01_ac14_n7_a_secret_text_in_a_suspect_text_fails(
    validator: Any, case: Any, edit: Callable[[str, str], Any], text_of: Callable[[str], str]
):
    secret = case.suspects[0].private.secret
    result = validator.validate(case, edit(SUSPECT_SLOT, f"{text_of(SUSPECT_SLOT)} {secret}"))
    assert N7 in codes(result)


def test_rf01_ac14_n7_an_alibi_text_in_a_suspect_text_fails(
    validator: Any, case: Any, edit: Callable[[str, str], Any], text_of: Callable[[str], str]
):
    alibi = case.suspects[0].private.declared_alibi.base_text
    result = validator.validate(case, edit(SUSPECT_SLOT, f"{text_of(SUSPECT_SLOT)} {alibi}"))
    assert N7 in codes(result)


# ---------------------------------------------------------------------------
# N-8: nearly identical evidence (AC-6)
# ---------------------------------------------------------------------------
def test_rf01_ac6_n8_identical_evidence_texts_fail(
    validator: Any, case: Any, edit: Callable[[str, str], Any], text_of: Callable[[str], str]
):
    result = validator.validate(case, edit(SECOND_EVIDENCE_SLOT, text_of(EVIDENCE_SLOT)))
    assert N8 in codes(result)


def test_rf01_ac6_n8_nearly_identical_evidence_texts_fail(
    validator: Any, case: Any, edit: Callable[[str, str], Any], text_of: Callable[[str], str]
):
    near_copy = text_of(EVIDENCE_SLOT) + " ya"
    result = validator.validate(case, edit(SECOND_EVIDENCE_SLOT, near_copy))
    assert N8 in codes(result)


# ---------------------------------------------------------------------------
# N-9: Spanish text without template markers
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("marker", ["{nombre}", "<texto>", "TODO"])
def test_rf01_n9_template_markers_fail(
    marker: str, validator: Any, case: Any, edit: Callable[[str, str], Any],
    text_of: Callable[[str], str],
):
    result = validator.validate(case, edit(SUSPECT_SLOT, f"{text_of(SUSPECT_SLOT)} {marker}"))
    assert N9 in codes(result)


@pytest.mark.parametrize(
    "text",
    [
        "Marmol bronce jade escultura vitrina pedestal granito cobre hierro acero plomo zinc",
        "The suspect was seen near the old gallery during the whole evening and left late.",
    ],
)
def test_rf01_n9_text_that_is_not_spanish_fails(
    text: str, validator: Any, case: Any, edit: Callable[[str, str], Any]
):
    assert N9 in codes(validator.validate(case, edit(ITEM, text)))


# ---------------------------------------------------------------------------
# N-10: location descriptions (AC-34)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    SUFFIX,
    [
        " Se ven dos pistas en el suelo.",
        " Aqui hay 3 evidencias.",
        " Allí hay indicios.",
        " Alguien estuvo allí a las 21:15.",
        " {name} suele pasar por allí.",
    ],
)
def test_rf01_ac34_n10_location_text_with_hours_names_or_evidence_terms_fails(
    suffix: str, validator: Any, case: Any, edit: Callable[[str, str], Any],
    text_of: Callable[[str], str],
):
    text = text_of(LOCATION_SLOT) + suffix.format(name=case.suspects[0].public.name)
    result = validator.validate(case, edit(LOCATION_SLOT, text))
    assert N10 in codes(result)
    assert LOCATION_SLOT in slots_for(result, N10)


def test_rf01_ac34_n10_location_text_with_an_evidence_keyword_fails(
    validator: Any, case: Any, edit: Callable[[str, str], Any], text_of: Callable[[str], str]
):
    text = f"{text_of(LOCATION_SLOT)} {method_of(case).keywords[0]}."
    assert N10 in codes(validator.validate(case, edit(LOCATION_SLOT, text)))


# ---------------------------------------------------------------------------
# N-11: victim hour and the real theft hour (AC-33)
# ---------------------------------------------------------------------------
def test_rf01_ac33_n11_victim_with_an_hour_other_than_the_discovery_fails(
    validator: Any, case: Any, edit: Callable[[str, str], Any], text_of: Callable[[str], str]
):
    text = f"{text_of(VICTIM)} Todo ocurrió a las {ALTERED_TIME}."
    assert N11 in codes(validator.validate(case, edit(VICTIM, text)))


def test_rf01_ac33_n11_victim_with_the_real_theft_hour_fails(
    validator: Any, case: Any, edit: Callable[[str, str], Any], text_of: Callable[[str], str]
):
    text = f"{text_of(VICTIM)} Todo ocurrió a las {hhmm(theft_minute(case))}."
    assert N11 in codes(validator.validate(case, edit(VICTIM, text)))


def test_rf01_ac33_n11_theft_hour_in_a_suspect_text_fails(
    validator: Any, case: Any, edit: Callable[[str, str], Any], text_of: Callable[[str], str]
):
    text = f"{text_of(SUSPECT_SLOT)} Salió a las {hhmm(theft_minute(case))}."
    assert N11 in codes(validator.validate(case, edit(SUSPECT_SLOT, text)))


# ---------------------------------------------------------------------------
# Result shape and purity
# ---------------------------------------------------------------------------
def test_rf01_ac4_result_reports_every_violated_rule(
    validator: Any, case: Any, edit: Callable[[str, str], Any], text_of: Callable[[str], str]
):
    text = f"{text_of(SUSPECT_SLOT)} Ver s1. Es el culpable."
    result = validator.validate(case, edit(SUSPECT_SLOT, text))
    assert not result.ok
    assert {N2, N6} <= codes(result)


def test_rf01_ac3_validation_does_not_modify_the_facts(
    validator: Any, case: Any, base_draft: Any
):
    before = case.model_dump()
    validator.validate(case, base_draft)
    assert case.model_dump() == before


# ---------------------------------------------------------------------------
# Regex helpers: characterization (empty list never matches; non-empty lists unchanged)
# ---------------------------------------------------------------------------
PLACE = "sala norte"
KEY_WORD = "llave"
POISON_WORD = "veneno"
LONG_NORMALIZED_TEXT = (
    "el hallazgo ocurrio en la sala, junto a la vitrina; nadie vio nada.\n"
    "luego, entre murmullos (y mucha prisa), se cerro la puerta... ¿quien sabe?\n"
    "a las 21:40 todo seguia igual: el pasillo, la escalera y el patio."
)
NORMALIZED_SAMPLES = [
    pytest.param("", id="empty"),
    pytest.param("   ", id="spaces"),
    pytest.param("\n\t", id="whitespace-controls"),
    pytest.param("casa", id="word"),
    pytest.param("21:40", id="hour"),
    pytest.param("lucia marin", id="name"),
    pytest.param("!?.,;:", id="punctuation"),
    pytest.param(LONG_NORMALIZED_TEXT, id="long-text"),
]


@pytest.mark.parametrize("sample", NORMALIZED_SAMPLES)
def test_rf01_ac10_empty_phrase_list_never_matches(sample: str):
    assert _phrases_re([]).search(sample) is None


@pytest.mark.parametrize("sample", NORMALIZED_SAMPLES)
def test_rf01_ac14_empty_keyword_tuple_never_matches(sample: str):
    assert _keywords_re(()).search(sample) is None


def _first_match(pattern: re.Pattern[str], text: str) -> str | None:
    found = pattern.search(text)
    return found.group(0) if found else None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param(f"la {PLACE} esta cerrada", PLACE, id="inside-text"),
        pytest.param(PLACE, PLACE, id="whole-text"),
        pytest.param(f"({PLACE}).", PLACE, id="punctuation-around"),
        pytest.param("la sala nortena", None, id="longer-word-after"),
        pytest.param("la casala norte", None, id="longer-word-before"),
        pytest.param("la sala", None, id="partial-phrase"),
    ],
)
def test_rf01_ac10_phrase_pattern_matches_whole_phrase_on_word_boundaries(
    text: str, expected: str | None
):
    assert _first_match(_phrases_re([PLACE]), text) == expected


def test_rf01_ac10_phrase_pattern_prefers_the_longest_phrase():
    pattern = _phrases_re(["sala", PLACE])
    assert _first_match(pattern, f"entro en la {PLACE}") == PLACE


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param(f"la {KEY_WORD} rota", KEY_WORD, id="exact-word"),
        pytest.param("las llaves rotas", KEY_WORD, id="plural-inflection"),
        pytest.param("un llavero viejo", KEY_WORD, id="derived-word"),
        pytest.param(f"un {POISON_WORD} fuerte", POISON_WORD, id="second-keyword"),
        pytest.param("la allave", None, id="keyword-inside-word"),
        pytest.param("estaba envenenado", None, id="keyword-not-at-word-start"),
        pytest.param("nada que ver", None, id="no-keyword"),
    ],
)
def test_rf01_ac14_keyword_pattern_matches_word_starts_with_inflections(
    text: str, expected: str | None
):
    assert _first_match(_keywords_re((KEY_WORD, POISON_WORD)), text) == expected


# ---------------------------------------------------------------------------
# Merge facts + texts (AC-3)
# ---------------------------------------------------------------------------
@pytest.fixture
def merge() -> Callable[..., Any]:
    return importlib.import_module("app.domain.merge").merge_narrative


def test_rf01_ac3_merge_keeps_the_very_same_facts_object(
    merge: Callable[..., Any], case: Any, base_draft: Any
):
    approved = merge(case, base_draft, origin=ORIGIN_LLM)
    assert approved.facts is case


def test_rf01_ac3_merge_does_not_alter_any_fact(
    merge: Callable[..., Any], case: Any, base_draft: Any
):
    before = case.model_dump()
    approved = merge(case, base_draft, origin=ORIGIN_TEMPLATE)
    assert approved.facts.model_dump() == before
    assert approved.facts.title == case.title


@pytest.mark.parametrize("origin", [ORIGIN_LLM, ORIGIN_TEMPLATE])
def test_rf01_ac3_merge_records_the_origin(
    origin: str, merge: Callable[..., Any], case: Any, base_draft: Any
):
    assert merge(case, base_draft, origin=origin).origin == origin


def test_rf01_ac3_merge_carries_the_draft_texts_in_slot_order(
    merge: Callable[..., Any], case: Any, base_draft: Any
):
    approved = merge(case, base_draft, origin=ORIGIN_LLM)
    data = base_draft.model_dump()
    texts = approved.texts
    assert texts.victim == data[VICTIM]
    assert texts.item == data[ITEM]
    assert [text for _, text in texts.locations] == [e[TEXT] for e in data[LOCATIONS]]
    assert [text for _, text in texts.suspects] == [e[TEXT] for e in data[SUSPECTS]]
    assert [text for _, text in texts.evidence] == [e[TEXT] for e in data[EVIDENCE]]


N_MERGE_SEEDS = 20
TAG = "Texto de "


def _tagged_draft(draft: Any, draft_cls: Any) -> Any:
    """Draft whose every slot text is unique and names its slot: `Texto de L1`."""
    data = draft.model_dump()
    for group in GROUPS:
        for entry in data[group]:
            entry[TEXT] = f"{TAG}{entry[SLOT]}"
    return draft_cls.model_validate(data)


def _canonical_keys(case: Any) -> dict[str, list[str]]:
    return {
        LOCATIONS: sorted(loc.key for loc in case.locations),
        SUSPECTS: sorted(s.public.key for s in case.suspects),
        EVIDENCE: sorted(fact.key for fact in case.evidence),
    }


def test_rf01_ac3_merge_indexes_the_texts_by_canonical_keys(
    merge: Callable[..., Any], renderer: Any, draft_cls: Any, make_case: Callable[[int], Any]
):
    for seed in range(N_MERGE_SEEDS):
        case = make_case(seed)
        draft = _tagged_draft(renderer.render(case), draft_cls)
        approved = merge(case, draft, origin=ORIGIN_TEMPLATE)
        texts = approved.texts
        assert approved.facts is case
        assert sorted(key for key, _ in texts.locations) == _canonical_keys(case)[LOCATIONS]
        assert sorted(key for key, _ in texts.suspects) == _canonical_keys(case)[SUSPECTS]
        assert sorted(key for key, _ in texts.evidence) == _canonical_keys(case)[EVIDENCE]


def test_rf01_ac3_merge_assigns_each_text_to_the_entity_of_its_slot(
    merge: Callable[..., Any], renderer: Any, draft_cls: Any, make_case: Callable[[int], Any]
):
    build_request = importlib.import_module("app.agents.case_writer").build_narrative_request
    for seed in range(N_MERGE_SEEDS):
        case = make_case(seed)
        draft = _tagged_draft(renderer.render(case), draft_cls)
        request = build_request(case)
        texts = merge(case, draft, origin=ORIGIN_TEMPLATE).texts
        by_key = {
            LOCATIONS: dict(texts.locations),
            SUSPECTS: dict(texts.suspects),
            EVIDENCE: dict(texts.evidence),
        }
        slot_of_place = {entry.name: entry.slot for entry in request.locations}
        slot_of_suspect = {entry.name: entry.slot for entry in request.suspects}
        slot_of_evidence = {entry.base: entry.slot for entry in request.evidence}
        for loc in case.locations:
            expected = f"{TAG}{slot_of_place[loc.name]}"
            assert by_key[LOCATIONS][loc.key] == expected, f"seed {seed}: {loc.key}"
        for suspect in case.suspects:
            expected = f"{TAG}{slot_of_suspect[suspect.public.name]}"
            assert by_key[SUSPECTS][suspect.public.key] == expected, f"seed {seed}"
        for fact in case.evidence:
            expected = f"{TAG}{slot_of_evidence[fact.base_text]}"
            assert by_key[EVIDENCE][fact.key] == expected, f"seed {seed}: {fact.key}"


def test_rf01_ac3_merge_of_edited_texts_still_uses_the_engine_facts(
    merge: Callable[..., Any], case: Any, edit: Callable[[str, str], Any]
):
    new_item_text = "Una pieza antigua y muy valiosa de la coleccion."
    approved = merge(case, edit(ITEM, new_item_text), origin=ORIGIN_LLM)
    assert approved.facts is case
    assert approved.texts.item == new_item_text
