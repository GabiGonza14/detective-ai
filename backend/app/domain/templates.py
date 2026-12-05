"""Template renderer: the base text of every slot (test oracle and narrative fallback).

Spec refs: R-10, BR-10; AC-3, AC-4, AC-23 (plan sections 1 and 11).
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from app.domain.models import CanonicalCase
from contracts.narrative import (
    EVIDENCE_PREFIX,
    LOCATION_PREFIX,
    SUSPECT_PREFIX,
    NarrativeDraft,
    SlotText,
    slot_id,
)

CLOCK_RE = re.compile(r"\b\d{2}:\d{2}\b")


def format_clock(minute: int) -> str:
    """`HH:MM` of a minute of the day."""
    return f"{minute // 60:02d}:{minute % 60:02d}"


def clock_times(text: str) -> tuple[str, ...]:
    """Every distinct `HH:MM` of `text`, in order of appearance."""
    return tuple(dict.fromkeys(CLOCK_RE.findall(text)))


def slotted[T](prefix: str, items: Sequence[T]) -> list[tuple[str, T]]:
    """Pair each item of a group with its public slot id, in the public order."""
    return [(slot_id(prefix, i), item) for i, item in enumerate(items)]


def slot_keys(case: CanonicalCase) -> dict[str, str]:
    """Public slot id -> canonical key of the entity that owns the slot."""
    pairs = [
        *slotted(LOCATION_PREFIX, [loc.key for loc in case.locations]),
        *slotted(SUSPECT_PREFIX, [s.public.key for s in case.suspects]),
        *slotted(EVIDENCE_PREFIX, [fact.key for fact in case.evidence]),
    ]
    return dict(pairs)


def _slots(prefix: str, texts: list[str]) -> list[SlotText]:
    return [SlotText(slot=slot, text=text) for slot, text in slotted(prefix, texts)]


class TemplateRenderer:
    """Builds a draft out of the base texts of the facts; it never calls an LLM."""

    def render(self, case: CanonicalCase) -> NarrativeDraft:
        return NarrativeDraft(
            victim=case.victim.base_description,
            item=case.stolen_item.base_description,
            locations=_slots(LOCATION_PREFIX, [loc.base_description for loc in case.locations]),
            suspects=_slots(SUSPECT_PREFIX, [s.public.base_description for s in case.suspects]),
            evidence=_slots(EVIDENCE_PREFIX, [fact.base_text for fact in case.evidence]),
        )
