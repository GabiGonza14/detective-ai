"""Helpers for the ApprovedCase key-set tests (kept out of test_models.py)."""

from __future__ import annotations

from typing import Any

GROUP_NAMES = ("locations", "suspects", "evidence")
UNKNOWN_KEY = "key_that_is_not_in_the_facts"
EXTRA_TEXT = "Un texto cualquiera."


def canonical_pairs(case: Any) -> dict[str, tuple[tuple[str, str], ...]]:
    """Texts indexed by canonical key, exactly as the facts require."""
    return {
        "locations": tuple((loc.key, loc.base_description) for loc in case.locations),
        "suspects": tuple((s.public.key, s.public.base_description) for s in case.suspects),
        "evidence": tuple((e.key, e.base_text) for e in case.evidence),
    }


def build_texts(models: Any, case: Any, group: str | None = None, pairs: Any = None) -> Any:
    """NarrativeTexts for `case`; the entries of `group` are replaced by `pairs`."""
    data = canonical_pairs(case)
    if group is not None:
        data[group] = pairs
    return models.NarrativeTexts(
        victim=case.victim.base_description,
        item=case.stolen_item.base_description,
        locations=data["locations"],
        suspects=data["suspects"],
        evidence=data["evidence"],
    )


def unknown_key(pairs: tuple[tuple[str, str], ...]) -> tuple[tuple[str, str], ...]:
    return ((UNKNOWN_KEY, pairs[0][1]), *pairs[1:])


def missing_key(pairs: tuple[tuple[str, str], ...]) -> tuple[tuple[str, str], ...]:
    return pairs[1:]


def duplicated_key(pairs: tuple[tuple[str, str], ...]) -> tuple[tuple[str, str], ...]:
    """Same length as the facts, but the first key appears twice (the last one is lost)."""
    return (pairs[0], pairs[0], *pairs[2:])


def extra_key(pairs: tuple[tuple[str, str], ...]) -> tuple[tuple[str, str], ...]:
    return (*pairs, (UNKNOWN_KEY, EXTRA_TEXT))
