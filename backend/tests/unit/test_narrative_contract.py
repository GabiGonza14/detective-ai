"""Tests for the narrative contract and the request builder (task T5; D19 update: T5-D19).

Spec refs: R-4, R-5; NFR-1; AC-4, AC-14, AC-38 (plan sections 6.1 and 12). Also AC-33 and
AC-34 where the contract carries them (victim times, location slots).

D19 contract (`case_narrate.v3`): the LLM neither receives nor generates evidences.

    contracts/narrative.py   (Pydantic v2, `extra="forbid"`, must not import `app.*`)
        NarrativeRequest     # no `evidence`; `limits` without `evidence`
        NarrativeDraft       # victim, item, locations, suspects; NO evidence, NO title.
                             # A draft carrying `evidence` is a schema error.
        PROMPT_VERSION == "case_narrate.v3"; no NarrativeEvidence, no EVIDENCE_PREFIX.

    app/agents/case_writer.py
        build_narrative_request(case, *, feedback=()) -> NarrativeRequest
        L1..L4 = case.locations, P1..P3 = case.suspects (public order).
        `victim.times` = [HH:MM of case.discovery_minute]; location `times` = [].

Replaced from the earlier version: the evidence slot, `times` and theft-hour tests (the request
has no evidence at all now) and the `evidence` limits. Private-data and size tests are kept and
made stricter (the theft hour must not appear anywhere in the request).
"""

from __future__ import annotations

import ast
import importlib
import json
import re
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from app.domain.catalogs import easy_v1
from app.domain.coherence import EVIDENCE_TERMS_RE
from app.domain.models import EventKind, normalize_text

N_SEEDS = 50
SAMPLE_SEED = 3
MAX_REQUEST_BYTES = 16 * 1024  # gateway limit (plan section 10.2)
HHMM_RE = re.compile(r"\b\d{2}:\d{2}\b")

FEEDBACK = "feedback"
SLOT = "slot"
TEXT = "text"
BASE = "base"
NAME = "name"
TIMES = "times"
VICTIM = "victim"
ITEM = "item"
LOCATIONS = "locations"
SUSPECTS = "suspects"
EVIDENCE = "evidence"
LOCATION = "location"
TITLE = "title"

LIMITS = {VICTIM: 400, ITEM: 250, LOCATION: 250, "suspect": 300}
TOP_LEVEL_KEYS = {
    "prompt_version",
    "language",
    "setting",
    TITLE,
    ITEM,
    VICTIM,
    LOCATIONS,
    SUSPECTS,
    "limits",
}
# Fragments that would reveal private facts when found in any key of the request.
FORBIDDEN_KEY_FRAGMENTS = (
    "evidence",
    "mentions",
    "method",
    "motive",
    "alibi",
    "secret",
    "stance",
    "subject",
    "culprit",
    "solution",
    "timeline",
    "theft",
    "seed",
    "minute",
    "cooperative",
    "authorized",
    "whereabouts",
    "template",
    "directness",
    "key",
)
CONTRACTS_FILE = Path(__file__).resolve().parents[2] / "contracts" / "narrative.py"


# ---------------------------------------------------------------------------
# fixtures and helpers
# ---------------------------------------------------------------------------
@pytest.fixture
def narrative_mod() -> Any:
    return importlib.import_module("contracts.narrative")


@pytest.fixture
def build_request() -> Callable[..., Any]:
    return importlib.import_module("app.agents.case_writer").build_narrative_request


def hhmm(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def theft_minute(case: Any) -> int:
    events = case.solution.timeline.events
    return next(e.minute for e in events if e.kind is EventKind.THEFT)


def dump(req: Any) -> dict[str, Any]:
    return req.model_dump(mode="json")


def walk_keys(node: Any) -> Iterator[str]:
    if isinstance(node, dict):
        for key, value in node.items():
            yield key
            yield from walk_keys(value)
    elif isinstance(node, list):
        for value in node:
            yield from walk_keys(value)


def normalized_dump(data: dict[str, Any]) -> str:
    return normalize_text(json.dumps(data, ensure_ascii=False))


def draft_data(data: dict[str, Any]) -> dict[str, Any]:
    """The exact-shape NarrativeDraft payload built from the request base texts."""
    return {
        VICTIM: data[VICTIM][BASE],
        ITEM: data[ITEM][BASE],
        LOCATIONS: [{SLOT: e[SLOT], TEXT: e[BASE]} for e in data[LOCATIONS]],
        SUSPECTS: [{SLOT: e[SLOT], TEXT: e[BASE]} for e in data[SUSPECTS]],
    }


@pytest.fixture
def sample_case(make_case: Callable[[int], Any]) -> Any:
    return make_case(SAMPLE_SEED)


@pytest.fixture
def sample_data(build_request: Callable[..., Any], sample_case: Any) -> dict[str, Any]:
    return dump(build_request(sample_case))


# ---------------------------------------------------------------------------
# NarrativeRequest: shape and public content (AC-14, AC-33, AC-34)
# ---------------------------------------------------------------------------
def test_rf01_ac14_request_top_level_contract(sample_case: Any, sample_data: dict[str, Any]):
    scenario = next(s for s in easy_v1.SCENARIOS if s.id == sample_case.setting_id)
    assert set(sample_data) - {FEEDBACK} == TOP_LEVEL_KEYS
    assert sample_data["prompt_version"] == "case_narrate.v3"
    assert sample_data["language"] == "es"
    assert sample_data["setting"] == scenario.name
    assert sample_data[TITLE] == sample_case.title
    assert sample_data["limits"] == LIMITS


def test_rf01_ac14_request_victim_and_item_follow_the_facts(
    sample_case: Any, sample_data: dict[str, Any]
):
    victim = sample_case.victim
    item = sample_case.stolen_item
    assert sample_data[VICTIM][NAME] == victim.name
    assert sample_data[VICTIM]["relation"] == victim.relation
    assert sample_data[VICTIM][BASE] == victim.base_description
    assert sample_data[ITEM][NAME] == item.name
    assert sample_data[ITEM][BASE] == item.base_description


def test_rf01_ac14_request_location_slots_follow_public_order(
    sample_case: Any, sample_data: dict[str, Any]
):
    entries = sample_data[LOCATIONS]
    assert [e[SLOT] for e in entries] == ["L1", "L2", "L3", "L4"]
    assert [e[NAME] for e in entries] == [loc.name for loc in sample_case.locations]
    assert [e[BASE] for e in entries] == [loc.base_description for loc in sample_case.locations]


def test_rf01_ac14_request_suspect_slots_follow_public_order(
    sample_case: Any, sample_data: dict[str, Any]
):
    entries = sample_data[SUSPECTS]
    public = [s.public for s in sample_case.suspects]
    assert [e[SLOT] for e in entries] == ["P1", "P2", "P3"]
    assert [e[NAME] for e in entries] == [p.name for p in public]
    assert [e["role"] for e in entries] == [p.role for p in public]
    assert [e[BASE] for e in entries] == [p.base_description for p in public]
    assert all(set(e) == {SLOT, NAME, "role", BASE} for e in entries)


def test_d19_ac38_request_has_no_evidence_section_nor_slot(
    sample_case: Any, sample_data: dict[str, Any]
):
    assert EVIDENCE not in sample_data
    assert EVIDENCE not in sample_data["limits"]
    dumped = json.dumps(sample_data, ensure_ascii=False)
    assert not re.search(r"\bE[1-9]\b", dumped)
    for fact in sample_case.evidence:
        assert fact.base_text not in dumped


def test_d19_ac38_request_carries_no_evidence_base_text_in_50_seeds(
    build_request: Callable[..., Any], make_case: Callable[[int], Any]
):
    for seed in range(N_SEEDS):
        case = make_case(seed)
        data = dump(build_request(case))
        assert EVIDENCE not in data, seed
        blob = json.dumps(data, ensure_ascii=False)
        leaked = [f.base_text for f in case.evidence if f.base_text in blob]
        assert not leaked, f"seed {seed}: {leaked}"
        assert not re.search(r"\bE[1-9]\b", blob), seed


def test_d19_ac38_contract_module_drops_the_evidence_types(narrative_mod: Any):
    assert not hasattr(narrative_mod, "NarrativeEvidence")
    assert not hasattr(narrative_mod, "EVIDENCE_PREFIX")
    assert narrative_mod.PROMPT_VERSION == "case_narrate.v3"
    assert "evidence" not in narrative_mod.NarrativeRequest.model_fields
    assert "evidence" not in narrative_mod.NarrativeLimits.model_fields
    assert "evidence" not in narrative_mod.NarrativeDraft.model_fields


def test_d19_ac38_request_rejects_an_evidence_field(
    narrative_mod: Any, sample_data: dict[str, Any]
):
    with pytest.raises(ValidationError):
        narrative_mod.NarrativeRequest.model_validate({**sample_data, EVIDENCE: []})


def test_d19_ac38_limits_reject_an_evidence_limit(narrative_mod: Any):
    assert narrative_mod.NarrativeLimits().model_dump() == LIMITS
    with pytest.raises(ValidationError):
        narrative_mod.NarrativeLimits.model_validate({**LIMITS, EVIDENCE: 250})


def test_rf01_ac33_request_victim_times_hold_only_the_discovery_hour(
    sample_case: Any, sample_data: dict[str, Any]
):
    assert sample_data[VICTIM][TIMES] == [hhmm(sample_case.discovery_minute)]


def test_rf01_ac34_request_location_slots_have_no_times_or_evidence_refs(
    sample_case: Any, sample_data: dict[str, Any]
):
    evidence_texts = [normalize_text(f.base_text) for f in sample_case.evidence]
    for entry in sample_data[LOCATIONS]:
        assert set(entry) == {SLOT, NAME, BASE, TIMES}
        assert entry[TIMES] == []
        base = normalize_text(entry[BASE])
        assert EVIDENCE_TERMS_RE.search(base) is None
        assert not any(text in base for text in evidence_texts)


# ---------------------------------------------------------------------------
# NarrativeRequest: no private data over 50 seeds (AC-14, NFR-1, AC-33)
# ---------------------------------------------------------------------------
def test_rf01_ac14_request_has_no_private_keys_in_50_seeds(
    build_request: Callable[..., Any], make_case: Callable[[int], Any]
):
    for seed in range(N_SEEDS):
        data = dump(build_request(make_case(seed)))
        offending = {
            key
            for key in walk_keys(data)
            if any(fragment in key.lower() for fragment in FORBIDDEN_KEY_FRAGMENTS)
        }
        assert not offending, f"seed {seed}: {sorted(offending)}"


def test_rf01_ac14_request_has_no_private_values_in_50_seeds(
    build_request: Callable[..., Any], make_case: Callable[[int], Any]
):
    for seed in range(N_SEEDS):
        case = make_case(seed)
        blob = normalized_dump(dump(build_request(case)))
        solution = case.solution
        private_texts = [solution.method_text, solution.motive_text]
        private_texts += [fact.base_text for fact in case.evidence]  # D19: no evidence either
        for suspect in case.suspects:
            private_texts += [suspect.private.secret, suspect.private.declared_alibi.base_text]
        leaked = [t for t in private_texts if normalize_text(t) in blob]
        assert not leaked, f"seed {seed}: {leaked}"
        internal_ids = [solution.method_id, solution.motive_id]
        internal_ids += [fact.template_id for fact in case.evidence]
        assert not [i for i in internal_ids if i in blob], f"seed {seed}: internal id"
        assert re.search(rf"\b{re.escape(solution.culprit_key)}\b", blob) is None, seed


def test_d19_ac33_request_never_carries_the_theft_time_anywhere(
    build_request: Callable[..., Any], make_case: Callable[[int], Any]
):
    """Without evidences the real theft hour cannot reach the LLM in any field (plan 6.1)."""
    for seed in range(N_SEEDS):
        case = make_case(seed)
        theft = hhmm(theft_minute(case))
        raw = json.dumps(dump(build_request(case)), ensure_ascii=False)
        assert theft not in raw, f"seed {seed}: theft hour {theft} in the request"


def test_rf01_nfr1_request_fits_the_gateway_size_limit_in_50_seeds(
    build_request: Callable[..., Any], make_case: Callable[[int], Any]
):
    for seed in range(N_SEEDS):
        raw = json.dumps(dump(build_request(make_case(seed))), ensure_ascii=False)
        assert len(raw.encode("utf-8")) <= MAX_REQUEST_BYTES, seed


# ---------------------------------------------------------------------------
# NarrativeRequest: feedback and strictness (AC-36 support, R-5)
# ---------------------------------------------------------------------------
def test_rf01_ac14_first_request_has_no_feedback(sample_data: dict[str, Any]):
    assert not sample_data.get(FEEDBACK)


def test_rf01_ac36_feedback_codes_are_passed_through(
    build_request: Callable[..., Any], sample_case: Any
):
    entries = ("L3: N-4", "P1: N-6")
    data = dump(build_request(sample_case, feedback=entries))
    assert data[FEEDBACK] == list(entries)


def test_rf01_ac4_request_roundtrips_and_rejects_unknown_fields(
    narrative_mod: Any, build_request: Callable[..., Any], sample_case: Any
):
    req = build_request(sample_case)
    data = dump(req)
    assert narrative_mod.NarrativeRequest.model_validate(data) == req
    with pytest.raises(ValidationError):
        narrative_mod.NarrativeRequest.model_validate({**data, "culprit": "s1"})


# ---------------------------------------------------------------------------
# NarrativeDraft: schema rejection (AC-4, R-5)
# ---------------------------------------------------------------------------
def _add_title(d: dict[str, Any]) -> None:
    d[TITLE] = "Robo de algo"


def _add_evidence(d: dict[str, Any]) -> None:
    """D19 (AC-38): a draft with an `evidence` key is a schema error."""
    d[EVIDENCE] = [{SLOT: "E1", TEXT: "Una evidencia inventada por el modelo."}]


def _add_empty_evidence(d: dict[str, Any]) -> None:
    d[EVIDENCE] = []


def _drop_victim(d: dict[str, Any]) -> None:
    del d[VICTIM]


def _extra_field_in_slot(d: dict[str, Any]) -> None:
    d[LOCATIONS][0]["extra"] = "x"


def _slot_without_text(d: dict[str, Any]) -> None:
    del d[SUSPECTS][0][TEXT]


def _slot_without_slot_id(d: dict[str, Any]) -> None:
    del d[SUSPECTS][0][SLOT]


def _victim_not_a_string(d: dict[str, Any]) -> None:
    d[VICTIM] = 5


def _item_is_null(d: dict[str, Any]) -> None:
    d[ITEM] = None


def _locations_not_a_list(d: dict[str, Any]) -> None:
    d[LOCATIONS] = "L1"


def _slot_text_not_a_string(d: dict[str, Any]) -> None:
    d[SUSPECTS][1][TEXT] = 7


def _victim_is_an_object(d: dict[str, Any]) -> None:
    d[VICTIM] = {TEXT: "x"}


INVALID_MUTATIONS = [
    pytest.param(_add_title, id="extra-title-field"),
    pytest.param(_add_evidence, id="extra-evidence-field"),
    pytest.param(_add_empty_evidence, id="extra-empty-evidence-field"),
    pytest.param(_drop_victim, id="missing-victim"),
    pytest.param(_extra_field_in_slot, id="extra-field-in-slot"),
    pytest.param(_slot_without_text, id="slot-without-text"),
    pytest.param(_slot_without_slot_id, id="slot-without-slot-id"),
    pytest.param(_victim_not_a_string, id="victim-not-a-string"),
    pytest.param(_item_is_null, id="item-is-null"),
    pytest.param(_locations_not_a_list, id="locations-not-a-list"),
    pytest.param(_slot_text_not_a_string, id="slot-text-not-a-string"),
    pytest.param(_victim_is_an_object, id="victim-is-an-object"),
]


def test_rf01_ac4_draft_accepts_the_exact_output_shape(
    narrative_mod: Any, sample_data: dict[str, Any]
):
    payload = draft_data(sample_data)
    parsed = narrative_mod.NarrativeDraft.model_validate(payload)
    assert parsed.model_dump() == payload


def test_rf01_ac4_draft_accepts_a_json_string(narrative_mod: Any, sample_data: dict[str, Any]):
    raw = json.dumps(draft_data(sample_data), ensure_ascii=False)
    parsed = narrative_mod.NarrativeDraft.model_validate_json(raw)
    assert parsed.model_dump() == draft_data(sample_data)


@pytest.mark.parametrize("mutate", INVALID_MUTATIONS)
def test_rf01_ac4_draft_rejects_non_conforming_output(
    mutate: Callable[[dict[str, Any]], None], narrative_mod: Any, sample_data: dict[str, Any]
):
    payload = draft_data(sample_data)
    mutate(payload)
    with pytest.raises(ValidationError):
        narrative_mod.NarrativeDraft.model_validate(payload)


@pytest.mark.parametrize("raw", ['{"victim": "x", ', "[]", '"texto"', ""])
def test_rf01_ac4_draft_rejects_malformed_json(narrative_mod: Any, raw: str):
    with pytest.raises(ValidationError):
        narrative_mod.NarrativeDraft.model_validate_json(raw)


def test_rf01_ac4_draft_has_no_title_field(narrative_mod: Any):
    draft_cls = narrative_mod.NarrativeDraft
    assert TITLE not in draft_cls.model_fields
    schema_properties = set(draft_cls.model_json_schema()["properties"])
    assert schema_properties == {VICTIM, ITEM, LOCATIONS, SUSPECTS}
    assert EVIDENCE not in draft_cls.model_fields
    assert EVIDENCE not in draft_cls.model_json_schema().get("required", [])


def test_d19_ac38_draft_json_with_evidence_is_rejected(
    narrative_mod: Any, sample_data: dict[str, Any]
):
    payload = {**draft_data(sample_data), EVIDENCE: [{SLOT: "E1", TEXT: "x"}]}
    with pytest.raises(ValidationError):
        narrative_mod.NarrativeDraft.model_validate_json(json.dumps(payload))


# ---------------------------------------------------------------------------
# Layering (NFR-1, plan section 1)
# ---------------------------------------------------------------------------
def _imported_modules(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            found.append(node.module or "")
    return found


def test_rf01_nfr1_contracts_module_does_not_import_the_app_package():
    assert CONTRACTS_FILE.is_file(), "backend/contracts/narrative.py does not exist yet"
    imports = _imported_modules(CONTRACTS_FILE)
    assert not [m for m in imports if m == "app" or m.startswith("app.")]
