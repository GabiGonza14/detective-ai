"""Merge of the engine facts with the approved narrative texts (AC-3, plan section 4).

The approved texts are indexed by canonical key: the public slot ids of the draft are
translated with the same slot <-> entity correspondence the narrative request uses. The
evidence texts are never generated: they are the canonical `base_text` of the facts (D19).
"""

from __future__ import annotations

from typing import Literal

from app.domain.models import ApprovedCase, CanonicalCase, NarrativeTexts
from app.domain.templates import slot_keys
from contracts.narrative import NarrativeDraft, SlotText


def _by_key(entries: list[SlotText], keys: dict[str, str]) -> tuple[tuple[str, str], ...]:
    try:
        return tuple((keys[entry.slot], entry.text) for entry in entries)
    except KeyError:
        raise ValueError("draft slot does not belong to the case") from None


def merge_narrative(
    case: CanonicalCase, draft: NarrativeDraft, *, origin: Literal["llm", "template"]
) -> ApprovedCase:
    """Compose the approved case; the facts are the very same object as `case`."""
    keys = slot_keys(case)
    texts = NarrativeTexts(
        victim=draft.victim,
        item=draft.item,
        locations=_by_key(draft.locations, keys),
        suspects=_by_key(draft.suspects, keys),
        evidence=tuple((fact.key, fact.base_text) for fact in case.evidence),
    )
    return ApprovedCase(facts=case, texts=texts, origin=origin)
