"""S4-T1 (Red): `validate_note` and the note errors of `app/domain/notes.py`.

Spec refs: S4-R-2, S4-R-5; S4-AC-3 (the 51st note is covered in `test_note_service.py` and
`test_notes_repository.py`); plan 3.2; decision Q-1 (500 characters, 50 notes).

ASSUMED API (the plan fixes the names; nothing else is assumed)

`app/domain/notes.py` (new)
    MAX_NOTE_CHARS = 500
    MAX_NOTES = 50
    class InvalidNote(Exception)        the note is not acceptable; never carries the rejected text
    class NoteNotFound(Exception)       the note does not belong to the game
    class NoteLimitReached(Exception)   the game already has `MAX_NOTES` notes
    validate_note(raw: str) -> str      `normalize_player_text(raw, MAX_NOTE_CHARS)` and
                                        `InvalidNote` (without the text) on any `ValueError`

Rules reused from S2 (`normalize_player_text`): NFC, trimmed, 1..500 characters, no control
character except "\\n", no surrogate (`Cs`) and no bidirectional control. Deterministic, no I/O.
"""

from __future__ import annotations

from typing import Any

import _interrogation_helpers as helpers
import pytest

from app.domain.interrogation import normalize_player_text

MODULE = "app.domain.notes"
SENTINEL = "ZORGNAK-NOTA-5521"
BIDI = (
    "\N{LEFT-TO-RIGHT EMBEDDING}",
    "\N{RIGHT-TO-LEFT EMBEDDING}",
    "\N{POP DIRECTIONAL FORMATTING}",
    "\N{LEFT-TO-RIGHT OVERRIDE}",
    "\N{RIGHT-TO-LEFT OVERRIDE}",
    "\N{LEFT-TO-RIGHT ISOLATE}",
    "\N{RIGHT-TO-LEFT ISOLATE}",
    "\N{FIRST STRONG ISOLATE}",
    "\N{POP DIRECTIONAL ISOLATE}",
)
MARKS = (
    "\N{LEFT-TO-RIGHT MARK}",
    "\N{RIGHT-TO-LEFT MARK}",
    "\N{ARABIC LETTER MARK}",
)


@pytest.fixture
def notes() -> Any:
    return helpers.load(MODULE)


def need(module: Any, name: str) -> Any:
    """Attribute of a module that may not exist yet; a missing one is a clear Red failure."""
    if not hasattr(module, name):
        pytest.fail(f"{module.__name__}.{name} does not exist yet (Red phase)", pytrace=False)
    return getattr(module, name)


# ---------------------------------------------------------------------------
# constants and errors
# ---------------------------------------------------------------------------
def test_s4_r2_limits_are_500_characters_and_50_notes(notes: Any) -> None:
    assert need(notes, "MAX_NOTE_CHARS") == 500
    assert need(notes, "MAX_NOTES") == 50


def test_s4_r2_note_errors_are_plain_and_distinct(notes: Any) -> None:
    errors = [
        need(notes, "InvalidNote"),
        need(notes, "NoteNotFound"),
        need(notes, "NoteLimitReached"),
    ]
    for error in errors:
        assert issubclass(error, Exception)
        others = [other for other in errors if other is not error]
        assert not any(issubclass(error, other) for other in others), error.__name__
        assert not issubclass(error, ValueError)  # the `ValueError` of S2 never leaks as is


# ---------------------------------------------------------------------------
# valid notes
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Sospechar de Ana.", "Sospechar de Ana."),
        ("  recortada \t", "recortada"),
        ("\n\n con saltos \n\n", "con saltos"),
        ("línea uno\nlínea dos", "línea uno\nlínea dos"),
        ("a\n\nb", "a\n\nb"),
        ("x", "x"),
        ("é", "é"),  # NFC: composed form
        ("ñandú, 12:30 — «cita» 😀", "ñandú, 12:30 — «cita» 😀"),
    ],
)
def test_s4_ac1_a_valid_note_is_normalized_and_returned(
    notes: Any, raw: str, expected: str
) -> None:
    assert need(notes, "validate_note")(raw) == expected


@pytest.mark.parametrize("length", [1, 499, 500])
def test_s4_ac3_the_limits_of_the_length_are_accepted(notes: Any, length: int) -> None:
    text = "n" * length
    assert need(notes, "validate_note")(text) == text


def test_s4_ac3_500_characters_with_a_line_break_are_valid(notes: Any) -> None:
    text = "a" * 250 + "\n" + "b" * 249  # exactly 500 characters
    assert len(text) == 500
    assert need(notes, "validate_note")(text) == text


def test_s4_ac3_the_length_is_counted_after_trimming_and_composing(notes: Any) -> None:
    validate = need(notes, "validate_note")
    assert validate("  " + "n" * 500 + "\n ") == "n" * 500
    decomposed = "é" * 251  # 502 code points, 251 characters once composed
    assert len(decomposed) == 502
    assert validate(decomposed) == "é" * 251


# ---------------------------------------------------------------------------
# invalid notes (S4-AC-3)
# ---------------------------------------------------------------------------
INVALID = [
    pytest.param("", id="empty"),
    pytest.param("   ", id="only-spaces"),
    pytest.param("\n \t\n", id="only-whitespace"),
    pytest.param("n" * 501, id="501-characters"),
    pytest.param("  " + "n" * 501 + "  ", id="501-after-trimming"),
    pytest.param("a" * 250 + "\n" + "b" * 250, id="501-with-a-line-break"),
    pytest.param("a\x00b", id="cc-nul"),
    pytest.param("a\x07b", id="cc-bell"),
    pytest.param("a\tb", id="cc-tab-is-not-a-line-break"),
    pytest.param("a\r\nb", id="cc-carriage-return"),
    pytest.param("a\x7fb", id="cc-delete"),
    pytest.param("a\x85b", id="cc-c1-next-line"),
    pytest.param("a\ud800b", id="cs-lone-high-surrogate"),
    pytest.param("a\udc00b", id="cs-lone-low-surrogate"),
    *[pytest.param(f"a{char}b", id=f"bidi-u{ord(char):04x}") for char in (*BIDI, *MARKS)],
]


@pytest.mark.parametrize("raw", INVALID)
def test_s4_ac3_an_invalid_note_raises_invalid_note_without_the_text(
    notes: Any, raw: str
) -> None:
    error = need(notes, "InvalidNote")
    validate = need(notes, "validate_note")
    candidates = [raw]
    if raw.strip():  # a blank note stays blank: the sentinel would make it valid
        candidates.append(raw.replace("a", SENTINEL, 1) if "a" in raw else raw + SENTINEL)
    for candidate in candidates:
        with pytest.raises(error) as excinfo:
            validate(candidate)
        shown = " ".join(
            [str(excinfo.value), repr(excinfo.value), *map(str, excinfo.value.args)]
        )
        assert SENTINEL not in shown
        assert candidate.strip() == "" or candidate.strip()[:40] not in shown
        # the cause (if any) is not the text either
        for linked in (excinfo.value.__cause__, excinfo.value.__context__):
            assert linked is None or SENTINEL not in f"{linked!s} {linked!r}"


def test_s4_ac3_a_note_with_a_control_character_far_from_the_start_is_rejected(
    notes: Any,
) -> None:
    error = need(notes, "InvalidNote")
    validate = need(notes, "validate_note")
    text = "n" * 300 + "\x00" + "n" * 100
    with pytest.raises(error):
        validate(text)


# ---------------------------------------------------------------------------
# the rule is the one of S2 (S4-R-2)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "raw",
    [
        *(p.values[0] for p in INVALID),
        "ok",
        "  ok  ",
        "ok\nok",
        "é",
        "n" * 500,
        "n" * 501,
    ],
)
def test_s4_r2_validate_note_accepts_exactly_what_the_s2_rule_accepts_with_500(
    notes: Any, raw: str
) -> None:
    validate = need(notes, "validate_note")
    try:
        expected = normalize_player_text(raw, 500)
    except ValueError:
        with pytest.raises(need(notes, "InvalidNote")):
            validate(raw)
    else:
        assert validate(raw) == expected


def test_s4_r2_validate_note_is_idempotent_and_has_no_side_effects(notes: Any) -> None:
    validate = need(notes, "validate_note")
    once = validate("  holá\n mundo ")
    assert validate(once) == once
    assert validate("  holá\n mundo ") == once
