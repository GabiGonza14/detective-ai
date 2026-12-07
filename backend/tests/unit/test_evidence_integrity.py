"""Integrity of the evidences (D19, tasks T5-D19 and T6-D19; AC-3, AC-6, AC-38, AC-39).

E1..E5 keep the exact canonical `base_text` of the engine: the LLM neither receives nor
generates them, and `merge_narrative` is the only place that fills them. Sources: plan 6.1,
7.3, 12 (unit domain rows) and 17.1.

Covered here:
- 1,000 official-style seeds: the template draft (no E) passes the validator and the merge
  keeps every evidence exactly once, with its identical text, in the public order;
- the canonical facts are unchanged by validation and merge (same object, same dump);
- a draft with an `E<n>` slot is rejected (N-1 `unknown`, merge `ValueError`) and a draft with
  an `evidence` key is a schema error;
- rewritten L/P texts never alter the evidence texts.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable
from typing import Any

import pytest
from pydantic import ValidationError

N_SEEDS = 1000
N_SAMPLE = 30
REWRITE_SUFFIX = " Todo y cada detalle se ve limpio y en orden."


@pytest.fixture
def validator() -> Any:
    return importlib.import_module("app.domain.narrative_validator").NarrativeValidator()


@pytest.fixture
def renderer() -> Any:
    return importlib.import_module("app.domain.templates").TemplateRenderer()


@pytest.fixture
def merge() -> Callable[..., Any]:
    return importlib.import_module("app.domain.merge").merge_narrative


@pytest.fixture
def draft_cls() -> Any:
    return importlib.import_module("contracts.narrative").NarrativeDraft


def canonical_evidence(case: Any) -> tuple[tuple[str, str], ...]:
    return tuple((fact.key, fact.base_text) for fact in case.evidence)


def test_d19_ac38_ac3_1000_seeds_template_draft_passes_and_merge_keeps_exact_evidence(
    validator: Any, renderer: Any, merge: Callable[..., Any], make_case: Callable[[int], Any]
):
    failing: dict[int, str] = {}
    for seed in range(N_SEEDS):
        case = make_case(seed)
        before = case.model_dump()
        draft = renderer.render(case)
        result = validator.validate(case, draft)
        if not result.ok:
            failing[seed] = ",".join(sorted(f"{v.code}:{v.slot}" for v in result.violations))
            continue
        approved = merge(case, draft, origin="llm")
        assert approved.facts is case, seed
        assert case.model_dump() == before, seed  # canonical facts unchanged
        assert approved.texts.evidence == canonical_evidence(case), seed
        keys = [key for key, _ in approved.texts.evidence]
        assert keys == [fact.key for fact in case.evidence], seed  # public order
        assert len(keys) == len(set(keys)) == 5, seed  # each exactly once
    first = list(failing.items())[:5]
    assert not failing, f"{len(failing)}/{N_SEEDS} fail the validator; first: {first}"


def test_d19_ac38_template_draft_has_neither_evidence_key_nor_e_slot(
    renderer: Any, make_case: Callable[[int], Any]
):
    for seed in range(N_SAMPLE):
        data = renderer.render(make_case(seed)).model_dump()
        assert "evidence" not in data
        slots = [e["slot"] for g in ("locations", "suspects") for e in data[g]]
        assert not [s for s in slots if s.startswith("E")]


def test_d19_ac38_rewritten_location_and_suspect_texts_never_change_the_evidence(
    renderer: Any, merge: Callable[..., Any], draft_cls: Any, validator: Any,
    make_case: Callable[[int], Any],
):
    for seed in range(N_SAMPLE):
        case = make_case(seed)
        data = renderer.render(case).model_dump()
        for group in ("locations", "suspects"):
            for entry in data[group]:
                entry["text"] += REWRITE_SUFFIX
        draft = draft_cls.model_validate(data)
        assert validator.validate(case, draft).ok, seed
        approved = merge(case, draft, origin="llm")
        assert approved.texts.evidence == canonical_evidence(case), seed
        assert all(text.endswith(REWRITE_SUFFIX) for _, text in approved.texts.locations)
        assert all(text.endswith(REWRITE_SUFFIX) for _, text in approved.texts.suspects)


def test_d19_ac38_evidence_text_is_never_taken_from_any_draft_text(
    renderer: Any, merge: Callable[..., Any], draft_cls: Any, make_case: Callable[[int], Any]
):
    case = make_case(7)
    data = renderer.render(case).model_dump()
    data["victim"] = "TEXTO_DE_VICTIMA"
    data["item"] = "TEXTO_DE_OBJETO"
    approved = merge(case, draft_cls.model_validate(data), origin="llm")
    for _, text in approved.texts.evidence:
        assert text not in {"TEXTO_DE_VICTIMA", "TEXTO_DE_OBJETO"}
    assert approved.texts.evidence == canonical_evidence(case)


@pytest.mark.parametrize("slot", ["E1", "E2", "E3", "E4", "E5"])
@pytest.mark.parametrize("group", ["locations", "suspects"])
def test_d19_ac38_a_draft_with_an_evidence_slot_is_rejected_by_validator_and_merge(
    slot: str, group: str, renderer: Any, validator: Any, merge: Callable[..., Any],
    draft_cls: Any, make_case: Callable[[int], Any],
):
    case = make_case(5)
    data = renderer.render(case).model_dump()
    data[group].append({"slot": slot, "text": "Texto de evidencia alterado por el modelo."})
    draft = draft_cls.model_validate(data)
    result = validator.validate(case, draft)
    assert not result.ok
    assert [(v.code, v.slot, v.detail) for v in result.violations if v.slot == slot] == [
        ("N-1", slot, "unknown")
    ]
    with pytest.raises(ValueError):
        merge(case, draft, origin="llm")


def test_d19_ac38_an_evidence_slot_replacing_a_location_is_rejected(
    renderer: Any, validator: Any, merge: Callable[..., Any], draft_cls: Any,
    make_case: Callable[[int], Any],
):
    case = make_case(5)
    data = renderer.render(case).model_dump()
    data["locations"][0]["slot"] = "E1"
    draft = draft_cls.model_validate(data)
    codes = {(v.code, v.slot) for v in validator.validate(case, draft).violations}
    assert ("N-1", "E1") in codes
    assert ("N-1", "L1") in codes
    with pytest.raises(ValueError):
        merge(case, draft, origin="llm")


def test_d19_ac38_a_draft_with_an_evidence_key_is_a_schema_error(
    renderer: Any, draft_cls: Any, make_case: Callable[[int], Any]
):
    case = make_case(5)
    data = renderer.render(case).model_dump()
    altered = [{"slot": f"E{i + 1}", "text": "alterado"} for i in range(5)]
    with pytest.raises(ValidationError):
        draft_cls.model_validate({**data, "evidence": altered})


def test_d19_ac38_validation_and_merge_do_not_mutate_the_facts_of_the_case(
    renderer: Any, validator: Any, merge: Callable[..., Any], make_case: Callable[[int], Any]
):
    case = make_case(3)
    snapshot = case.model_dump()
    evidence_before = tuple(case.evidence)
    draft = renderer.render(case)
    validator.validate(case, draft)
    approved = merge(case, draft, origin="template")
    assert approved.facts is case
    assert case.model_dump() == snapshot
    assert tuple(case.evidence) == evidence_before
