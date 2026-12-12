"""Helpers of the Hard facts engine tests (S4-T16): an independent reading of a Hard case.

Nothing here imports `app.domain.coherence`. Subjects are identified from the public text of
each evidence (full name or trade of a suspect), as a player would, and then contrasted with
`subject_key`. The compatibility check of the uniqueness of the solution (S4-AC-39) uses only
public canonical evidence plus the declared alibis and whereabouts.
"""

from __future__ import annotations

import re
from typing import Any

from app.domain.catalogs import easy_v1
from app.domain.models import EventKind, EvidenceKind, Stance, normalize_text


def has_phrase(text: str, phrase: str) -> bool:
    """True when `phrase` appears in `text` as whole words (accents and case ignored)."""
    pattern = rf"(?<!\w){re.escape(normalize_text(phrase))}(?!\w)"
    return re.search(pattern, normalize_text(text)) is not None


def clock(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def by_key(case: Any) -> dict[str, Any]:
    return {s.public.key: s for s in case.suspects}


def place_in_text(case: Any, location_key: str) -> str:
    scenario = next(s for s in easy_v1.SCENARIOS if s.id == case.setting_id)
    return next(p.in_text for p in scenario.places if p.id == location_key)


def theft_minute(case: Any) -> int:
    return next(e.minute for e in case.solution.timeline.events if e.kind == EventKind.THEFT)


def crime_window(case: Any) -> tuple[int, int]:
    culprit = case.solution.culprit_key
    events = [e for e in case.solution.timeline.events if e.actor_key == culprit]
    arrive = next(e.minute for e in events if e.kind == EventKind.ARRIVE)
    leave = next(e.minute for e in events if e.kind == EventKind.LEAVE)
    return arrive, leave


def real_places(suspect: Any) -> set[str]:
    return {place for place, _ in suspect.private.whereabouts}


def liars_of(case: Any) -> list[Any]:
    """Innocents whose declared place is not among the places of their real whereabouts."""
    return [
        s
        for s in case.suspects
        if s.public.key != case.solution.culprit_key
        and s.private.declared_alibi.location_key not in real_places(s)
    ]


def honest_of(case: Any) -> list[Any]:
    liar_keys = {s.public.key for s in liars_of(case)}
    return [
        s
        for s in case.suspects
        if s.public.key != case.solution.culprit_key and s.public.key not in liar_keys
    ]


def kind_of_suspect(case: Any, key: str) -> str:
    """'culprit', 'liar' or 'honest'."""
    if key == case.solution.culprit_key:
        return "culprit"
    return "liar" if key in {s.public.key for s in liars_of(case)} else "honest"


def identified_keys(case: Any, text: str) -> set[str]:
    """Suspects a reader identifies in `text`: by full public name or by public trade."""
    return {
        s.public.key
        for s in case.suspects
        if has_phrase(text, s.public.name) or has_phrase(text, s.public.role)
    }


def named_keys(case: Any, text: str) -> set[str]:
    """Suspects named in `text` by full public name only."""
    return {s.public.key for s in case.suspects if has_phrase(text, s.public.name)}


def companions_of(case: Any, key: str) -> set[str]:
    """Keys named in the declared alibi text of `key` (its own key included if self-named)."""
    return named_keys(case, by_key(case)[key].private.declared_alibi.base_text)


def exculpatory_for(case: Any, key: str) -> list[Any]:
    return [
        e
        for e in case.evidence
        if e.stance == Stance.EXCULPATORY and e.subject_key == key
    ]


def presence_minute(case: Any) -> int:
    found = [
        e.minute
        for e in case.evidence
        if e.kind == EvidenceKind.PRESENCE and e.stance == Stance.INCRIMINATING
    ]
    assert len(found) == 1 and found[0] is not None
    return found[0]


def clears_by_text(case: Any, key: str, minute: int) -> bool:
    """An exculpatory evidence identifying `key` by its text, off the scene, covering `minute`."""
    return any(
        key in identified_keys(case, e.base_text)
        and e.location_key != case.scene_key
        and e.interval is not None
        and e.interval.start <= minute <= e.interval.end
        for e in case.evidence
        if e.stance == Stance.EXCULPATORY
    )


def linked_by_text(case: Any, key: str) -> bool:
    """Every incriminating evidence identifies `key` by its text."""
    incriminating = [e for e in case.evidence if e.stance == Stance.INCRIMINATING]
    return bool(incriminating) and all(
        key in identified_keys(case, e.base_text) for e in incriminating
    )


def compatible_with_the_crime(case: Any) -> set[str]:
    """Suspects whom the public evidence does not rule out.

    Compatible = every incriminating evidence points to them (by name or trade) and no
    exculpatory evidence that identifies them puts them off the scene at the minute of the
    incriminating presence.
    """
    minute = presence_minute(case)
    return {
        s.public.key
        for s in case.suspects
        if linked_by_text(case, s.public.key) and not clears_by_text(case, s.public.key, minute)
    }


def contradictory_pairs(case: Any) -> int:
    """Pairs (x, companion y) whose declared places differ while the franjas overlap."""
    people = by_key(case)
    count = 0
    for key, s in people.items():
        (other,) = companions_of(case, key) - {key}
        a = s.private.declared_alibi
        b = people[other].private.declared_alibi
        overlap = a.interval.start < b.interval.end and b.interval.start < a.interval.end
        if a.location_key != b.location_key and overlap:
            count += 1
    return count
