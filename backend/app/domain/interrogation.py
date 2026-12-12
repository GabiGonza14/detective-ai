"""Interrogation domain (slice 2): dossier, authorized suspect context and message rules.

The dossier is the private view loaded by the repository: it carries the culprit id as
the only solution datum. `build_suspect_context` derives from it exactly what one
suspect may receive; nothing else ever leaves the domain towards the AI layer.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable

from app.domain.models import Frozen
from contracts.suspect import MAX_HISTORY_TURNS, MAX_MESSAGE_CHARS


class DossierLocation(Frozen):
    key: str
    name: str
    description: str


class DossierAlibi(Frozen):
    location_key: str
    start: int
    end: int
    statement: str


class DossierStay(Frozen):
    location_key: str
    start: int
    end: int


class DossierSuspect(Frozen):
    id: str
    name: str
    role: str
    description: str
    cooperative: bool
    declared_alibi: DossierAlibi
    whereabouts: tuple[DossierStay, ...]
    secret: str
    authorized_facts: tuple[str, ...]


class InterrogationDossier(Frozen):
    """Private data of a game needed to interrogate (never serialized to the frontend)."""

    title: str
    discovery_minute: int
    victim_name: str
    victim_relation: str
    item_name: str
    locations: tuple[DossierLocation, ...]
    suspects: tuple[DossierSuspect, ...]
    culprit_id: str


class Turn(Frozen):
    index: int
    player_message: str
    suspect_reply: str


class _Victim(Frozen):
    name: str
    relation: str


class _Item(Frozen):
    name: str


class _Place(Frozen):
    name: str
    description: str


class CaseContext(Frozen):
    title: str
    discovery_time: str
    victim: _Victim
    item: _Item
    locations: tuple[_Place, ...]


class StayContext(Frozen):
    place: str
    start: str
    end: str


class AlibiContext(Frozen):
    place: str
    start: str
    end: str
    statement: str


class SelfContext(Frozen):
    name: str
    role: str
    description: str
    cooperative: bool
    declared_alibi: AlibiContext
    secret: str
    authorized_facts: tuple[str, ...]
    whereabouts: tuple[StayContext, ...] | None = None


class OtherContext(Frozen):
    name: str
    role: str


class SuspectContext(Frozen):
    """Exactly what `suspect_reply` may receive for one suspect."""

    case: CaseContext
    me: SelfContext
    others: tuple[OtherContext, ...]


BIDIRECTIONAL_CONTROLS = frozenset(
    {chr(code) for code in range(0x202A, 0x202F)}
    | {chr(code) for code in range(0x2066, 0x206A)}
    | {"\u200e", "\u200f", "\u061c"}  # LRM, RLM, ALM (escaped: no literal bidi controls)
)


class InvalidMessage(Exception):
    """The player message is not acceptable. Never carries the rejected text."""


def normalize_player_text(raw: str, max_chars: int) -> str:
    """NFC-normalize and trim `raw`; require 1..`max_chars` characters without control chars.

    Raises `ValueError` with a fixed message (never the rejected text).
    """
    text = unicodedata.normalize("NFC", raw).strip()
    if not text:
        raise ValueError("message is empty")
    if len(text) > max_chars:
        raise ValueError(f"message exceeds {max_chars} characters")
    for char in text:
        category = unicodedata.category(char)
        if (
            category == "Cs"
            or (category == "Cc" and char != "\n")
            or char in BIDIRECTIONAL_CONTROLS
        ):
            raise ValueError("message contains invalid characters")
    return text


def validate_player_message(raw: str) -> str:
    """NFC-normalize and trim `raw`; require 1..500 characters without control chars."""
    try:
        return normalize_player_text(raw, MAX_MESSAGE_CHARS)
    except ValueError as exc:
        raise InvalidMessage(str(exc)) from None


def history_window(turns: Iterable[Turn]) -> tuple[Turn, ...]:
    """The last `MAX_HISTORY_TURNS` turns, in order."""
    return tuple(turns)[-MAX_HISTORY_TURNS:]


def _clock(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def build_suspect_context(dossier: InterrogationDossier, suspect_id: str) -> SuspectContext:
    """Authorized context of `suspect_id`; `LookupError` if it is not in the dossier."""
    me = next((s for s in dossier.suspects if s.id == suspect_id), None)
    if me is None:
        raise LookupError("unknown suspect")
    names = {loc.key: loc.name for loc in dossier.locations}
    alibi = me.declared_alibi
    # S4-BR-10: real whereabouts only for a non-culprit whose stays are all at his declared place.
    hide_whereabouts = me.id == dossier.culprit_id or any(
        s.location_key != alibi.location_key for s in me.whereabouts
    )
    whereabouts = (
        None
        if hide_whereabouts
        else tuple(
            StayContext(place=names[s.location_key], start=_clock(s.start), end=_clock(s.end))
            for s in me.whereabouts
        )
    )
    return SuspectContext(
        case=CaseContext(
            title=dossier.title,
            discovery_time=_clock(dossier.discovery_minute),
            victim=_Victim(name=dossier.victim_name, relation=dossier.victim_relation),
            item=_Item(name=dossier.item_name),
            locations=tuple(
                _Place(name=loc.name, description=loc.description) for loc in dossier.locations
            ),
        ),
        me=SelfContext(
            name=me.name,
            role=me.role,
            description=me.description,
            cooperative=me.cooperative,
            declared_alibi=AlibiContext(
                place=names[alibi.location_key],
                start=_clock(alibi.start),
                end=_clock(alibi.end),
                statement=alibi.statement,
            ),
            secret=me.secret,
            authorized_facts=me.authorized_facts,
            whereabouts=whereabouts,
        ),
        others=tuple(
            OtherContext(name=s.name, role=s.role) for s in dossier.suspects if s.id != me.id
        ),
    )
