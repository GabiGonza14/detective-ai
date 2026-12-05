"""Narrative contract of the `case_narrate` boundary (plan section 6).

Pydantic models shared by the backend and the MCP gateway. This module must not
import `app.*`. The request never carries private facts (culprit, method, motive,
timeline, alibis, secrets, stance, subject, seeds). The draft carries only texts
per slot: the schema checks types, required keys and extra keys; the exact slot
set, emptiness and lengths are rules of the narrative validator (N-1).
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

LOCATION_PREFIX = "L"
SUSPECT_PREFIX = "P"
EVIDENCE_PREFIX = "E"
PROMPT_VERSION = "case_narrate.v1"


def slot_id(prefix: str, index: int) -> str:
    """Public slot id of the 0-based `index` item of a group (`L1`, `P2`, `E5`, ...)."""
    return f"{prefix}{index + 1}"


class _Strict(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class NarrativeLimits(_Strict):
    """Maximum text length per kind of slot."""

    victim: int = 400
    item: int = 250
    location: int = 250
    suspect: int = 300
    evidence: int = 250


class NarrativeItem(_Strict):
    name: str
    base: str


class NarrativeVictim(_Strict):
    name: str
    relation: str
    base: str
    times: list[str]


class NarrativeLocation(_Strict):
    slot: str
    name: str
    base: str
    times: list[str]


class NarrativeSuspect(_Strict):
    slot: str
    name: str
    role: str
    base: str


class NarrativeEvidence(_Strict):
    slot: str
    location: str
    times: list[str]
    mentions: list[str]
    base: str


class NarrativeRequest(_Strict):
    """Input of `case_narrate`: public facts and base texts, no solution."""

    prompt_version: str = PROMPT_VERSION
    language: str = "es"
    setting: str
    title: str
    item: NarrativeItem
    victim: NarrativeVictim
    locations: list[NarrativeLocation]
    suspects: list[NarrativeSuspect]
    evidence: list[NarrativeEvidence]
    limits: NarrativeLimits = NarrativeLimits()
    feedback: list[str] | None = None


class SlotText(_Strict):
    slot: str
    text: str


class NarrativeDraft(_Strict):
    """Output of `case_narrate`: only texts per slot, no facts and no title."""

    victim: str
    item: str
    locations: list[SlotText]
    suspects: list[SlotText]
    evidence: list[SlotText]
