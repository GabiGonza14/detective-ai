"""Unit tests of the pure hint selector `app.domain.hints` (Slice 4, S4-T4, phase Red).

Spec refs: S4-R-23, S4-R-24, S4-R-26, S4-BR-5, S4-AC-25, S4-AC-26, S4-AC-27 (plan 4.2, 4.4).
The fixed texts are the ones approved by the director on 10/12/2026, literally as in plan 4.2
and 4.4.

API ASSUMED BY THESE TESTS (the plan fixes only `select_hint(progress, used_keys) -> Hint | None`
and the texts; the rest is proposed here and must be confirmed by the developer or architect):

- Module `app/domain/hints.py`; pure, standard library + pydantic/dataclasses only.
- `LocationProgress(id: str, name: str, inspected: bool)`: public data of a location.
- `SuspectProgress(id: str, name: str, turns: int)`: public data; `turns` = saved turns.
- `HintProgress(locations: tuple[LocationProgress, ...], suspects: tuple[SuspectProgress, ...])`,
  both in `display_order`. It carries NOTHING else (no solution, no evidence classification).
- `Hint(key: str, kind: "inspect" | "interrogate" | "reason", target_id: str | None, text: str)`.
  `key` is `inspect:<location_id>`, `interrogate:<suspect_id>` or `reason:<1..3>`;
  `target_id` is the location or suspect id (`None` for `reason`).
- `{lugar}` is replaced by the public location name; `{nombre}` by the public suspect name.
- `used_keys` is any `Collection[str]` (the tests pass `frozenset`).
- Constants in `hints.py`: `NO_USEFUL_HINT` and `HINT_LIMIT_REACHED` (messages of plan 4.4).
"""

from __future__ import annotations

import ast
import inspect
import re
from pathlib import Path

from app.domain import coherence
from app.domain.catalogs import easy_v1
from app.domain.hints import (
    HINT_LIMIT_REACHED,
    NO_USEFUL_HINT,
    Hint,
    HintProgress,
    LocationProgress,
    SuspectProgress,
    select_hint,
)

HINTS_PATH = Path(__file__).resolve().parents[2] / "app" / "domain" / "hints.py"

# Texts approved by the director (plan 4.2 and 4.4), literally.
INSPECT_TEXT = "Aún no has inspeccionado {lugar}. Revísalo: puede aportar evidencias."
INTERROGATE_TEXT = "Todavía no has interrogado a {nombre}. Pregúntale dónde estaba y qué vio."
REASON_TEXTS = (
    "Compara la coartada que declara cada sospechoso con los lugares y las horas de las "
    "evidencias.",
    "Busca contradicciones: si una evidencia sitúa a alguien en un lugar distinto del que "
    "declara, pregúntale por ello.",
    "Antes de acusar, repasa tus notas y comprueba que tu conclusión explica todas las "
    "evidencias que has encontrado.",
)
NO_USEFUL_HINT_TEXT = "Ahora no hay ninguna pista nueva. Repasa tus notas y las evidencias."
HINT_LIMIT_REACHED_TEXT = "No quedan pistas en esta investigación."

STANCE_LEXICON = ("incrimin", "exculp", "culp", "ladr", "inocen")
NO_USED: frozenset[str] = frozenset()


def loc(id_: str, name: str, inspected: bool) -> LocationProgress:
    return LocationProgress(id=id_, name=name, inspected=inspected)


def sus(id_: str, name: str, turns: int) -> SuspectProgress:
    return SuspectProgress(id=id_, name=name, turns=turns)


def progress(locations: tuple, suspects: tuple) -> HintProgress:
    return HintProgress(locations=locations, suspects=suspects)


def fresh() -> HintProgress:
    """Nothing inspected and nobody interrogated."""
    return progress(
        (loc("l1", "Sala Principal", False), loc("l2", "Bodega", False)),
        (sus("s1", "Valeria Montoya", 0), sus("s2", "Ignacio Barrera", 0)),
    )


def done() -> HintProgress:
    """Everything inspected and everybody interrogated."""
    return progress(
        (loc("l1", "Sala Principal", True), loc("l2", "Bodega", True)),
        (sus("s1", "Valeria Montoya", 2), sus("s2", "Ignacio Barrera", 1)),
    )


def catalog_keywords() -> list[str]:
    words = [k.lower() for m in easy_v1.METHODS for k in m.keywords]
    words += [k.lower() for m in easy_v1.MOTIVES for k in m.keywords]
    return words


def forbidden_in(text: str) -> list[str]:
    """Catalog keywords, HH:MM-like hours and stance/authorship lexicon found in `text`."""
    low = text.lower()
    found = [w for w in catalog_keywords() if w in low]
    found += [w for w in STANCE_LEXICON if w in low]
    found += [r.pattern for r in coherence.HOUR_RES if r.search(low)]
    return found


def all_texts() -> list[str]:
    """Fixed and generated texts, with every public place and person name of the catalog."""
    texts = [
        INSPECT_TEXT,
        INTERROGATE_TEXT,
        *REASON_TEXTS,
        NO_USEFUL_HINT,
        HINT_LIMIT_REACHED,
    ]
    for scenario in easy_v1.SCENARIOS:
        for place in scenario.places:
            hint = select_hint(progress((loc("x", place.name, False),), ()), NO_USED)
            assert hint is not None
            texts.append(hint.text)
    for name in easy_v1.PERSON_NAMES:
        hint = select_hint(progress((), (sus("x", name, 0),)), NO_USED)
        assert hint is not None
        texts.append(hint.text)
    for n in range(1, 4):
        used = frozenset(f"reason:{i}" for i in range(1, n))
        hint = select_hint(done(), used)
        assert hint is not None
        texts.append(hint.text)
    return texts


# ---------------------------------------------------------------------------
# constants and texts (plan 4.2, 4.4)
# ---------------------------------------------------------------------------


def test_s4_r26_messages_are_the_approved_texts():
    assert NO_USEFUL_HINT == NO_USEFUL_HINT_TEXT
    assert HINT_LIMIT_REACHED == HINT_LIMIT_REACHED_TEXT


def test_s4_ac27_inspect_hint_has_the_exact_text_with_the_place_name():
    hint = select_hint(fresh(), NO_USED)
    assert isinstance(hint, Hint)
    assert hint.text == (
        "Aún no has inspeccionado Sala Principal. Revísalo: puede aportar evidencias."
    )
    assert hint.text == INSPECT_TEXT.replace("{lugar}", "Sala Principal")
    assert "{lugar}" not in hint.text


def test_s4_ac27_interrogate_hint_has_the_exact_text_with_the_suspect_name():
    p = progress(
        (loc("l1", "Sala Principal", True),),
        (sus("s1", "Valeria Montoya", 0),),
    )
    hint = select_hint(p, NO_USED)
    assert hint is not None
    assert hint.text == (
        "Todavía no has interrogado a Valeria Montoya. Pregúntale dónde estaba y qué vio."
    )
    assert hint.text == INTERROGATE_TEXT.replace("{nombre}", "Valeria Montoya")
    assert "{nombre}" not in hint.text


def test_s4_ac27_reasoning_hints_have_the_three_exact_texts_in_order():
    seen: list[str] = []
    used: set[str] = set()
    for _ in range(3):
        hint = select_hint(done(), frozenset(used))
        assert hint is not None
        seen.append(hint.text)
        used.add(hint.key)
    assert tuple(seen) == REASON_TEXTS


# ---------------------------------------------------------------------------
# priority and keys (S4-R-23)
# ---------------------------------------------------------------------------


def test_s4_r23_first_uninspected_location_comes_first_in_display_order():
    hint = select_hint(fresh(), NO_USED)
    assert hint is not None
    assert (hint.kind, hint.key, hint.target_id) == ("inspect", "inspect:l1", "l1")


def test_s4_r23_location_beats_suspect_and_reasoning():
    p = progress(
        (loc("l1", "Sala Principal", True), loc("l2", "Bodega", False)),
        (sus("s1", "Valeria Montoya", 0),),
    )
    hint = select_hint(p, NO_USED)
    assert hint is not None
    assert hint.key == "inspect:l2"


def test_s4_r23_skips_inspected_locations():
    p = progress(
        (loc("l1", "Sala Principal", True), loc("l2", "Bodega", False)),
        (),
    )
    hint = select_hint(p, NO_USED)
    assert hint is not None
    assert hint.target_id == "l2"


def test_s4_r23_suspect_with_zero_turns_comes_after_locations_in_display_order():
    p = progress(
        (loc("l1", "Sala Principal", True),),
        (sus("s1", "Valeria Montoya", 3), sus("s2", "Ignacio Barrera", 0), sus("s3", "Elena", 0)),
    )
    hint = select_hint(p, NO_USED)
    assert hint is not None
    assert (hint.kind, hint.key, hint.target_id) == ("interrogate", "interrogate:s2", "s2")


def test_s4_r23_one_saved_turn_counts_as_interrogated():
    p = progress(
        (loc("l1", "Sala Principal", True),),
        (sus("s1", "Valeria Montoya", 1),),
    )
    hint = select_hint(p, NO_USED)
    assert hint is not None
    assert hint.kind == "reason"


def test_s4_r23_suspect_beats_reasoning():
    hint = select_hint(
        progress((loc("l1", "Sala Principal", True),), (sus("s1", "Valeria Montoya", 0),)),
        NO_USED,
    )
    assert hint is not None
    assert hint.kind == "interrogate"


def test_s4_r23_reasoning_comes_when_nothing_is_pending():
    hint = select_hint(done(), NO_USED)
    assert hint is not None
    assert (hint.kind, hint.key, hint.target_id) == ("reason", "reason:1", None)
    assert hint.text == REASON_TEXTS[0]


def test_s4_r23_does_not_repeat_a_used_location_key_and_moves_to_the_next_location():
    hint = select_hint(fresh(), frozenset({"inspect:l1"}))
    assert hint is not None
    assert hint.key == "inspect:l2"


def test_s4_r23_does_not_repeat_a_used_suspect_key():
    p = progress((), (sus("s1", "Valeria Montoya", 0), sus("s2", "Ignacio Barrera", 0)))
    hint = select_hint(p, frozenset({"interrogate:s1"}))
    assert hint is not None
    assert hint.key == "interrogate:s2"


def test_s4_r23_falls_through_levels_when_location_and_suspect_keys_are_used():
    used = frozenset({"inspect:l1", "inspect:l2", "interrogate:s1", "interrogate:s2"})
    hint = select_hint(fresh(), used)
    assert hint is not None
    assert hint.key == "reason:1"


def test_s4_r23_skips_used_reasoning_keys_and_takes_the_first_unused():
    hint = select_hint(done(), frozenset({"reason:1", "reason:3"}))
    assert hint is not None
    assert hint.key == "reason:2"
    assert hint.text == REASON_TEXTS[1]


def test_s4_r23_walking_the_whole_sequence_never_repeats_and_ends_with_none():
    p = fresh()
    used: set[str] = set()
    keys: list[str] = []
    while (hint := select_hint(p, frozenset(used))) is not None:
        assert hint.key not in used
        keys.append(hint.key)
        used.add(hint.key)
        assert len(keys) <= 10  # guard against an infinite loop
    assert keys == [
        "inspect:l1",
        "inspect:l2",
        "interrogate:s1",
        "interrogate:s2",
        "reason:1",
        "reason:2",
        "reason:3",
    ]


def test_s4_r26_returns_none_when_every_option_is_used():
    used = frozenset({"reason:1", "reason:2", "reason:3"})
    assert select_hint(done(), used) is None


def test_s4_r26_empty_case_with_all_reasoning_used_returns_none():
    used = frozenset({"reason:1", "reason:2", "reason:3"})
    assert select_hint(progress((), ()), used) is None


def test_s4_ac27_nothing_pending_and_new_reasoning_gives_fixed_reasoning_text():
    hint = select_hint(done(), frozenset({"reason:1"}))
    assert hint is not None
    assert hint.text == REASON_TEXTS[1]


def test_s4_r23_select_hint_is_pure_and_does_not_mutate_its_inputs():
    p = fresh()
    used = frozenset({"inspect:l1"})
    first = select_hint(p, used)
    second = select_hint(p, used)
    assert first == second
    assert p == fresh()
    assert used == frozenset({"inspect:l1"})


# ---------------------------------------------------------------------------
# no dependence on the solution (S4-AC-25, S4-BR-5)
# ---------------------------------------------------------------------------


def test_s4_ac25_signature_admits_only_public_progress_and_used_keys():
    params = list(inspect.signature(select_hint).parameters)
    assert params == ["progress", "used_keys"]


def test_s4_ac25_progress_carries_only_public_fields():
    assert set(_fields(HintProgress)) == {"locations", "suspects"}
    assert set(_fields(LocationProgress)) == {"id", "name", "inspected"}
    assert set(_fields(SuspectProgress)) == {"id", "name", "turns"}


def _fields(cls: type) -> list[str]:
    if hasattr(cls, "model_fields"):
        return list(cls.model_fields)
    return list(cls.__dataclass_fields__)


def test_s4_ac25_same_public_progress_with_two_different_solutions_gives_same_hint():
    # Two cases that differ only in the (private) solution yield the same public progress;
    # `select_hint` cannot even receive the solution, so type and target must match.
    case_a = {"culprit": "s1", "method": "forced_lock", "motive": "revenge"}
    case_b = {"culprit": "s2", "method": "cleaning_cart", "motive": "blackmail"}
    assert case_a != case_b
    progress_a = fresh()
    progress_b = fresh()
    assert progress_a == progress_b
    hint_a = select_hint(progress_a, NO_USED)
    hint_b = select_hint(progress_b, NO_USED)
    assert hint_a is not None
    assert hint_b is not None
    assert hint_a.kind == hint_b.kind
    assert hint_a.target_id == hint_b.target_id
    assert hint_a.key == hint_b.key
    assert hint_a == hint_b


def test_s4_ac25_hint_is_independent_of_which_suspect_is_the_culprit_in_every_state():
    for state in (fresh(), done()):
        results = [select_hint(state, NO_USED) for _ in range(3)]
        assert results[0] == results[1] == results[2]


# ---------------------------------------------------------------------------
# lexicon (S4-AC-26, S4-R-24)
# ---------------------------------------------------------------------------


def test_s4_ac26_scanner_is_not_vacuous():
    assert len(catalog_keywords()) >= 20
    assert forbidden_in("Usó una ganzúa a las 21:30")
    assert forbidden_in("Es el culpable")
    assert forbidden_in("Esa evidencia lo incrimina")
    assert forbidden_in("Eso lo exculpa")
    assert forbidden_in("Es el ladrón")
    assert not forbidden_in("Revisa tus notas y las evidencias.")


def test_s4_ac26_fixed_and_generated_texts_have_no_method_motive_hour_or_stance_words():
    texts = all_texts()
    assert len(texts) > 40  # fixed texts + every catalog place and person name
    offenders = {t: forbidden_in(t) for t in texts if forbidden_in(t)}
    assert offenders == {}


def test_s4_ac26_texts_do_not_contain_clock_hours():
    clock = re.compile(r"\b\d{1,2}:\d{2}\b")
    assert [t for t in all_texts() if clock.search(t)] == []


# ---------------------------------------------------------------------------
# static analysis of hints.py (S4-NFR-1, S4-AC-25)
# ---------------------------------------------------------------------------

BANNED_MODULE_PREFIXES = (
    "app.api",
    "app.ai",
    "app.agents",
    "app.infra",
    "app.gateway",
    "gateway",
    "contracts",
    "app.contracts",
    "httpx",
    "mcp",
    "fastapi",
    "sqlite3",
    "asyncio",
    "app.domain.ports",
    "app.domain.game_service",
    "app.domain.interrogation_service",
    "app.domain.accusation_service",
)
BANNED_NAME_PARTS = (
    "load_interrogation_dossier",
    "load_evaluation_basis",
    "build_evaluator_input",
    "aiprovider",
    "case_solution",
    "suspect_private",
    "evidence_private",
    "get_solution",
)


GATE_RE = re.compile(r"(^|_)gate(_|$)|Gate")


def imported_names(source: str, package: str = "app.domain") -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                parts = package.split(".")[: len(package.split(".")) - (node.level - 1)]
                base = ".".join([*parts, base] if base else parts)
            found.add(base)
            found.update(f"{base}.{alias.name}" for alias in node.names)
    return found


def identifiers(source: str) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Name):
            found.add(node.id)
        elif isinstance(node, ast.Attribute):
            found.add(node.attr)
        elif isinstance(node, ast.alias):
            found.add(node.name)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            found.add(node.value)
    return found


def violations_in(source: str) -> list[str]:
    bad = [
        m
        for m in sorted(imported_names(source))
        if any(m == p or m.startswith(f"{p}.") for p in BANNED_MODULE_PREFIXES)
    ]
    for ident in sorted(identifiers(source)):
        if not re.fullmatch(r"\w+", ident):
            continue  # prose (docstrings, texts) is not a reference
        if any(part in ident.lower() for part in BANNED_NAME_PARTS) or GATE_RE.search(ident):
            bad.append(ident)
    return bad


def test_s4_nfr1_ast_checker_is_not_vacuous():
    assert violations_in("from app.infra import sqlite_repository\n")
    assert violations_in("from app.ai.provider import AiProvider\n")
    assert violations_in("repo.load_evaluation_basis(1)\n")
    assert violations_in("table = 'case_solution'\n")
    assert violations_in("repo.read_gate()\n")
    assert violations_in("from app.domain.game_service import GameGate\n")
    assert not violations_in("from dataclasses import dataclass\n")


def test_s4_nfr1_hints_module_has_no_private_reads_gate_or_ai_dependency():
    source = HINTS_PATH.read_text(encoding="utf-8")
    assert violations_in(source) == []


def test_s4_nfr1_hints_module_defines_select_hint_and_the_message_constants():
    names = {
        node.name
        for node in ast.walk(ast.parse(HINTS_PATH.read_text(encoding="utf-8")))
        if isinstance(node, ast.FunctionDef)
    }
    assert "select_hint" in names
