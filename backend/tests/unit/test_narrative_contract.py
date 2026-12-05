"""Red-phase tests for the narrative contract and the request builder (task T5).

Spec refs: R-4, R-5; NFR-1; AC-4, AC-14 (plan sections 6 and 12). Also AC-33 and
AC-34 where the contract carries them (victim times, location slots).

ASSUMED API (to be implemented by the developer; documented for the director):

    contracts/narrative.py   (Pydantic v2, `extra="forbid"`, must not import `app.*`)
        NarrativeRequest     # plan section 6 input; `feedback` optional (None or empty)
        NarrativeDraft       # plan section 6 output: victim, item, locations, suspects,
                             # evidence; NO title field. Slot items are `{slot, text}`.
                             # The schema checks types, required keys and extra keys only;
                             # the exact slot set / emptiness / length is rule N-1 of the
                             # NarrativeValidator (T6), not of the schema.

    app/agents/case_writer.py
        build_narrative_request(case: CanonicalCase, *, feedback: Sequence[str] = ())
            -> NarrativeRequest
        Slots follow the public order of the case: L1..L4 = case.locations,
        P1..P3 = case.suspects, E1..E5 = case.evidence (tuple order).
        `evidence[].times` = every HH:MM found in the fact's base_text.
        `victim.times` = [HH:MM of case.discovery_minute]; location `times` = [].
        `setting` = Scenario.name of the catalog; `limits` as in plan section 6.

Red-phase note: the modules do not exist yet, so every test fails with
ModuleNotFoundError (lazy `importlib`) until the developer creates them.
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

LIMITS = {VICTIM: 400, ITEM: 250, LOCATION: 250, "suspect": 300, EVIDENCE: 250}
TOP_LEVEL_KEYS = {
    "prompt_version",
    "language",
    "setting",
    TITLE,
    ITEM,
    VICTIM,
    LOCATIONS,
    SUSPECTS,
    EVIDENCE,
    "limits",
}
# Fragments that would reveal private facts when found in any key of the request.
FORBIDDEN_KEY_FRAGMENTS = (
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
        EVIDENCE: [{SLOT: e[SLOT], TEXT: e[BASE]} for e in data[EVIDENCE]],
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
    assert sample_data["prompt_version"] == "case_narrate.v1"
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


def test_rf01_ac14_request_evidence_slots_follow_case_order(
    sample_case: Any, sample_data: dict[str, Any]
):
    entries = sample_data[EVIDENCE]
    place_names = {loc.key: loc.name for loc in sample_case.locations}
    assert [e[SLOT] for e in entries] == ["E1", "E2", "E3", "E4", "E5"]
    assert [e[BASE] for e in entries] == [f.base_text for f in sample_case.evidence]
    assert [e[LOCATION] for e in entries] == [
        place_names[f.location_key] for f in sample_case.evidence
    ]
    assert [e["mentions"] for e in entries] == [list(f.mentions) for f in sample_case.evidence]
    assert all(set(e) == {SLOT, LOCATION, TIMES, "mentions", BASE} for e in entries)


def test_rf01_ac33_request_victim_times_hold_only_the_discovery_hour(
    sample_case: Any, sample_data: dict[str, Any]
):
    assert sample_data[VICTIM][TIMES] == [hhmm(sample_case.discovery_minute)]


def test_rf01_ac4_request_evidence_times_come_from_the_base_text(sample_data: dict[str, Any]):
    for entry in sample_data[EVIDENCE]:
        assert set(entry[TIMES]) == set(HHMM_RE.findall(entry[BASE])), entry[SLOT]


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
        for suspect in case.suspects:
            private_texts += [suspect.private.secret, suspect.private.declared_alibi.base_text]
        leaked = [t for t in private_texts if normalize_text(t) in blob]
        assert not leaked, f"seed {seed}: {leaked}"
        internal_ids = [solution.method_id, solution.motive_id]
        internal_ids += [fact.template_id for fact in case.evidence]
        assert not [i for i in internal_ids if i in blob], f"seed {seed}: internal id"
        assert re.search(rf"\b{re.escape(solution.culprit_key)}\b", blob) is None, seed


def test_rf01_ac33_request_never_carries_the_theft_time_outside_evidence(
    build_request: Callable[..., Any], make_case: Callable[[int], Any]
):
    for seed in range(N_SEEDS):
        case = make_case(seed)
        theft = hhmm(theft_minute(case))
        data = dump(build_request(case))
        evidence = data.pop(EVIDENCE)
        assert theft not in json.dumps(data), f"seed {seed}: theft hour outside evidence"
        for entry in evidence:
            if theft in json.dumps(entry):
                assert theft in entry[BASE], f"seed {seed}: {entry[SLOT]}"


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
    entries = ("E3: N-4", "P1: N-6")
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


def _drop_evidence(d: dict[str, Any]) -> None:
    del d[EVIDENCE]


def _drop_victim(d: dict[str, Any]) -> None:
    del d[VICTIM]


def _extra_field_in_slot(d: dict[str, Any]) -> None:
    d[LOCATIONS][0]["extra"] = "x"


def _slot_without_text(d: dict[str, Any]) -> None:
    del d[SUSPECTS][0][TEXT]


def _slot_without_slot_id(d: dict[str, Any]) -> None:
    del d[EVIDENCE][0][SLOT]


def _victim_not_a_string(d: dict[str, Any]) -> None:
    d[VICTIM] = 5


def _item_is_null(d: dict[str, Any]) -> None:
    d[ITEM] = None


def _locations_not_a_list(d: dict[str, Any]) -> None:
    d[LOCATIONS] = "L1"


def _slot_text_not_a_string(d: dict[str, Any]) -> None:
    d[EVIDENCE][1][TEXT] = 7


def _victim_is_an_object(d: dict[str, Any]) -> None:
    d[VICTIM] = {TEXT: "x"}


INVALID_MUTATIONS = [
    pytest.param(_add_title, id="extra-title-field"),
    pytest.param(_drop_evidence, id="missing-evidence"),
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
    assert schema_properties == {VICTIM, ITEM, LOCATIONS, SUSPECTS, EVIDENCE}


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
