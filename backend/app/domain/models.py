"""Canonical case facts: deeply immutable domain models and public projections.

Spec refs: R-3, R-7, R-8, R-11, BR-4, AC-24, AC-25, AC-33 (plan section 4).

Immutability is enforced by `frozen=True` plus tuples as the only collections.
Bypassing it with `object.__setattr__` is outside the threat model.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

MINUTES_PER_DAY = 1440
Minute = Annotated[int, Field(ge=0, le=MINUTES_PER_DAY - 1)]


class Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Level(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class EventKind(StrEnum):
    ARRIVE = "arrive"
    LEAVE = "leave"
    STAY = "stay"
    THEFT = "theft"
    DISCOVERY = "discovery"


class Stance(StrEnum):
    INCRIMINATING = "incriminating"
    EXCULPATORY = "exculpatory"
    NEUTRAL = "neutral"


class EvidenceKind(StrEnum):
    PRESENCE = "presence"
    METHOD_TRACE = "method_trace"
    MOTIVE = "motive"
    ALIBI_PROOF = "alibi_proof"
    DISTRACTOR = "distractor"


def _require_unique(values: Iterable[object], label: str) -> None:
    items = list(values)
    if len(items) != len(set(items)):
        raise ValueError(f"duplicate {label}")


def _require_known(values: Iterable[str], known: set[str], label: str) -> None:
    for value in values:
        if value not in known:
            raise ValueError(f"unknown {label}: {value!r}")


def normalize_text(text: str) -> str:
    """Lowercase, strip accents and collapse whitespace (single source for V-c and models)."""
    decomposed = unicodedata.normalize("NFD", text.lower())
    stripped = "".join(c for c in decomposed if unicodedata.category(c) != "Mn")
    return " ".join(stripped.split())


class Interval(Frozen):
    start: int
    end: int

    @model_validator(mode="after")
    def _check_bounds(self) -> Self:
        if not 0 <= self.start < self.end < MINUTES_PER_DAY:
            raise ValueError("interval must satisfy 0 <= start < end <= 1439")
        return self


class Location(Frozen):
    key: str
    name: str
    base_description: str


class Victim(Frozen):
    name: str
    relation: str
    base_description: str


class StolenItem(Frozen):
    name: str
    base_description: str


class AlibiClaim(Frozen):
    location_key: str
    interval: Interval
    base_text: str


class SuspectPublic(Frozen):
    key: str
    name: str
    role: str
    base_description: str


class SuspectPrivate(Frozen):
    cooperative: bool
    declared_alibi: AlibiClaim
    whereabouts: tuple[tuple[str, Interval], ...]
    secret: str
    authorized_facts: tuple[str, ...]


class Suspect(Frozen):
    public: SuspectPublic
    private: SuspectPrivate


class EvidenceFact(Frozen):
    key: str
    kind: EvidenceKind
    template_id: str
    location_key: str
    subject_key: str
    stance: Stance
    directness: Literal["direct", "indirect"]
    minute: Minute | None
    interval: Interval | None
    mentions: tuple[str, ...]
    base_text: str


class TimelineEvent(Frozen):
    seq: int
    minute: Minute
    kind: EventKind
    actor_key: str | None
    location_key: str


class Timeline(Frozen):
    events: tuple[TimelineEvent, ...]

    @model_validator(mode="after")
    def _check_order(self) -> Self:
        order = [(event.minute, event.seq) for event in self.events]
        if any(a >= b for a, b in zip(order, order[1:], strict=False)):
            raise ValueError("timeline must be strictly ordered by (minute, seq)")
        return self


class Solution(Frozen):
    culprit_key: str
    method_id: str
    method_text: str
    motive_id: str
    motive_text: str
    timeline: Timeline


class PublicLocation(Frozen):
    name: str
    base_description: str


class PublicSuspect(Frozen):
    name: str
    role: str
    base_description: str


class PublicCaseView(Frozen):
    title: str
    discovery_minute: int
    victim: Victim
    stolen_item: StolenItem
    locations: tuple[PublicLocation, ...]
    suspects: tuple[PublicSuspect, ...]


class CanonicalCase(Frozen):
    engine_version: str
    catalog_version: str
    level: Level
    setting_id: str
    title: str
    discovery_minute: Minute
    victim: Victim
    stolen_item: StolenItem
    scene_key: str
    motive_location_key: str
    locations: tuple[Location, Location, Location, Location]
    suspects: tuple[Suspect, ...]
    evidence: tuple[EvidenceFact, ...]
    solution: Solution

    @model_validator(mode="after")
    def _check_integrity(self) -> Self:
        # Deferred import: `levels` imports this module (avoids a circular import).
        from app.domain.levels import LEVEL_RULES

        expected_suspects = LEVEL_RULES[self.level].suspects
        if len(self.suspects) != expected_suspects:
            raise ValueError(
                f"level {self.level.value} requires exactly {expected_suspects} suspects"
            )
        location_keys = [loc.key for loc in self.locations]
        suspect_keys = [s.public.key for s in self.suspects]
        _require_unique(location_keys, "location key")
        _require_unique(suspect_keys, "suspect key")
        _require_unique((e.key for e in self.evidence), "evidence key")
        _require_unique(((e.template_id, e.subject_key) for e in self.evidence), "template/subject")
        _require_unique((normalize_text(e.base_text) for e in self.evidence), "evidence base_text")

        locations = set(location_keys)
        suspects = set(suspect_keys)
        _require_known([self.scene_key, self.motive_location_key], locations, "location")
        _require_known([self.solution.culprit_key], suspects, "culprit")
        _require_known((e.location_key for e in self.evidence), locations, "evidence location")
        _require_known((e.subject_key for e in self.evidence), suspects, "evidence subject")
        events = self.solution.timeline.events
        _require_known((e.location_key for e in events), locations, "timeline location")
        _require_known((e.actor_key for e in events if e.actor_key is not None), suspects, "actor")
        for suspect in self.suspects:
            private = suspect.private
            _require_known([private.declared_alibi.location_key], locations, "alibi location")
            _require_known((loc for loc, _ in private.whereabouts), locations, "whereabouts")

        theft = [e.minute for e in events if e.kind is EventKind.THEFT]
        discovery = [e.minute for e in events if e.kind is EventKind.DISCOVERY]
        if len(theft) != 1 or len(discovery) != 1:
            raise ValueError("timeline needs exactly one THEFT and one DISCOVERY event")
        if self.discovery_minute != discovery[0]:
            raise ValueError("discovery_minute must equal the DISCOVERY event minute")
        if self.discovery_minute <= theft[0]:
            raise ValueError("discovery_minute must be later than the theft")
        return self

    def public_view(self) -> PublicCaseView:
        return PublicCaseView(
            title=self.title,
            discovery_minute=self.discovery_minute,
            victim=self.victim,
            stolen_item=self.stolen_item,
            locations=tuple(
                PublicLocation(name=loc.name, base_description=loc.base_description)
                for loc in self.locations
            ),
            suspects=tuple(
                PublicSuspect(
                    name=s.public.name,
                    role=s.public.role,
                    base_description=s.public.base_description,
                )
                for s in self.suspects
            ),
        )


class NarrativeTexts(Frozen):
    victim: str
    item: str
    locations: tuple[tuple[str, str], ...]
    suspects: tuple[tuple[str, str], ...]
    evidence: tuple[tuple[str, str], ...]


class ApprovedCase(Frozen):
    facts: CanonicalCase
    texts: NarrativeTexts
    origin: Literal["llm", "template"]

    @model_validator(mode="after")
    def _check_text_keys(self) -> Self:
        groups = (
            ("locations", [loc.key for loc in self.facts.locations], self.texts.locations),
            ("suspects", [s.public.key for s in self.facts.suspects], self.texts.suspects),
            ("evidence", [e.key for e in self.facts.evidence], self.texts.evidence),
        )
        for name, fact_keys, pairs in groups:
            if sorted(key for key, _ in pairs) != sorted(fact_keys):
                raise ValueError(f"texts.{name} keys must match the facts exactly")
        return self
