"""Player notes: limits, errors and validation (slice 4, plan section 3.2).

Spec refs: S4-R-2, S4-R-5; S4-AC-3.

A note is free text of the player. It follows the rule of the interrogation messages (S2) with
its own length limit. Errors never carry the text of a note.
"""

from __future__ import annotations

from app.domain.interrogation import normalize_player_text

MAX_NOTE_CHARS = 500
MAX_NOTES = 50


class InvalidNote(Exception):
    """The note is empty, too long or has invalid characters."""


class NoteNotFound(Exception):
    """The note does not belong to the game."""


class NoteLimitReached(Exception):
    """The game already has `MAX_NOTES` notes."""


def validate_note(raw: str) -> str:
    """NFC-normalize and trim `raw`; require 1..500 characters without control chars."""
    try:
        return normalize_player_text(raw, MAX_NOTE_CHARS)
    except ValueError:
        raise InvalidNote("invalid note") from None
