"""S3-T2 (Red): revelation of the solution and minimal feedback, `app/domain/revelation.py`.

Spec refs: S3-R-15, S3-R-18; S3-AC-13, S3-AC-18; decisions Q-5, S3-D-8 (plan 3.3).
Target module (does not exist yet; pure domain, no IA, SQL, MCP or HTTP):

    class InconsistentCaseData(RuntimeError)
        # An unresolved key makes the case unreadable. Domain code cannot import `app.infra`,
        # so the class is defined in the domain (here or re-exported from here) and
        # `app.infra.sqlite_repository.InconsistentCaseData` must be that very class: one
        # exception type, mapped to 500 INTERNAL_ERROR in the API.

    class Revelation(Frozen)             frozen, extra="forbid", tuples only; exactly:
        culprit_name: str                public name of basis.culprit_id
        method: str                      basis.method_text
        motive: str                      basis.motive_text
        theft_time: str                  "HH:MM" of the THEFT event
        timeline: tuple[str, ...]        one readable line per event, in timeline order

    reveal(basis: EvaluationBasis) -> Revelation
        # Fixed template per EventKind (em dash U+2014 after the time; `{who}` and `{where}` are
        # public names, `{item}` is basis.item_name):
        #   arrive     "{HH:MM} — {who} llega a {where}."
        #   theft      "{HH:MM} — {who} roba {item} en {where}."
        #   leave      "{HH:MM} — {who} sale de {where}."
        #   stay       "{HH:MM} — {who} está en {where}."
        #   discovery  "{HH:MM} — Se descubre el robo en {where}."
        # Canonical keys (`actor_key`, `location_key`) are resolved through `basis.suspects` and
        # `basis.locations`; one that does not resolve (also an unknown `culprit_id`) raises
        # InconsistentCaseData.

    minimal_feedback(basis, accusation, evaluation) -> str
        # Fixed Spanish text, 1..1200 characters, deterministic, no IA. It contains, as plain
        # substrings (`{n}` = number of distinct cited evidences that are pertinent):
        #   the verdict literal ("Caso resuelto" or "Caso no resuelto"; never the other one)
        #   "Puntuación: {score}/100"
        #   "Culpable: correcto (40/40)"     or "Culpable: incorrecto (0/40)"
        #   "Motivo: correcto (30/30)"       or "Motivo: incorrecto (0/30)"
        #   "Evidencias pertinentes: {n} de 3 ({10 * n}/30)"
        #   "Evidencias que no sustentan la acusación: {k}"   only when k > 0 (not pertinent cited)
        #   the word "solución" (invitation to review the revealed solution)
        # It never echoes the reasoning and has no UUID, canonical key, catalog id or case data
        # (names, places): the same outcome gives the same text in every game.

`evaluate` is specified in `test_scoring.py`, the models in `test_accusation_input.py`.
"""

from __future__ import annotations

import importlib
import itertools
import re
from typing import Any

import _accusation_helpers as h
import pytest
from _interrogation_helpers import SEEDS, UUID_RE, hhmm, load
from pydantic import ValidationError

REVELATION_FIELDS = {"culprit_name", "method", "motive", "theft_time", "timeline"}
DASH = "\u2014"
KEY_TOKEN_RE = re.compile(r"\b(?:s[1-9]|e[1-9])\b")
SENTINEL = "ZQX-REASONING-SENTINEL"
COMBINATIONS = list(itertools.product((True, False), repeat=3))


def _mod() -> Any:
    return load("app.domain.revelation")


def _setup(seed: int = SEEDS[0]) -> tuple[Any, Any, Any]:
    case = h.unit_case(seed)
    ids = h.make_ids(case)
    return case, ids, h.expected_basis(case, ids)


def _expected_lines(case: Any) -> list[str]:
    who = {s.public.key: s.public.name for s in case.suspects}
    where = {loc.key: loc.name for loc in case.locations}
    item = case.stolen_item.name
    lines = []
    for event in case.solution.timeline.events:
        time = hhmm(event.minute)
        place = where[event.location_key]
        actor = who.get(event.actor_key or "")
        match event.kind.value:
            case "arrive":
                lines.append(f"{time} {DASH} {actor} llega a {place}.")
            case "theft":
                lines.append(f"{time} {DASH} {actor} roba {item} en {place}.")
            case "leave":
                lines.append(f"{time} {DASH} {actor} sale de {place}.")
            case "stay":
                lines.append(f"{time} {DASH} {actor} está en {place}.")
            case "discovery":
                lines.append(f"{time} {DASH} Se descubre el robo en {place}.")
            case other:
                raise AssertionError(f"unexpected event kind {other}")
    return lines


# ---------------------------------------------------------------------------- reveal
@pytest.mark.parametrize("seed", SEEDS)
def test_s3_ac18_timeline_is_one_readable_line_per_event_with_fixed_templates(seed: int) -> None:
    case, _, basis = _setup(seed)

    revelation = _mod().reveal(basis)

    assert isinstance(revelation.timeline, tuple)
    assert list(revelation.timeline) == _expected_lines(case)
    assert len(revelation.timeline) == len(case.solution.timeline.events)


@pytest.mark.parametrize("seed", SEEDS)
def test_s3_ac18_revelation_shows_culprit_method_motive_and_theft_time(seed: int) -> None:
    case, _, basis = _setup(seed)
    culprit = next(s for s in case.suspects if s.public.key == case.solution.culprit_key)
    theft = next(e for e in case.solution.timeline.events if e.kind.value == "theft")

    revelation = _mod().reveal(basis)

    assert revelation.culprit_name == culprit.public.name
    assert revelation.method == case.solution.method_text
    assert revelation.motive == case.solution.motive_text
    assert revelation.theft_time == hhmm(theft.minute)


@pytest.mark.parametrize("seed", SEEDS)
def test_s3_ac17_revelation_has_only_names_and_times_never_keys_or_uuids(seed: int) -> None:
    case, ids, basis = _setup(seed)

    revelation = _mod().reveal(basis)

    blob = "\n".join([*revelation.timeline, revelation.culprit_name, revelation.theft_time])
    assert UUID_RE.search(blob) is None
    assert KEY_TOKEN_RE.search(blob) is None
    for public_id in (*ids.suspects.values(), *ids.locations.values(), *ids.evidence.values()):
        assert public_id not in blob
    for line in revelation.timeline:
        assert re.match(r"^\d\d:\d\d " + DASH + " ", line)
        assert line.endswith(".")


def test_s3_ac18_revelation_is_frozen_and_has_exactly_the_agreed_fields() -> None:
    _, _, basis = _setup()
    module = _mod()

    revelation = module.reveal(basis)

    assert set(module.Revelation.model_fields) == REVELATION_FIELDS
    with pytest.raises(ValidationError):
        revelation.culprit_name = "otro"
    assert revelation == module.reveal(basis)


def test_s3_ac18_every_event_kind_of_the_engine_is_covered() -> None:
    kinds = set()
    for seed in SEEDS:
        kinds |= {event.kind.value for event in h.unit_case(seed).solution.timeline.events}

    assert kinds == {"arrive", "theft", "leave", "stay", "discovery"}


# ---------------------------------------------------------------------------- unresolved keys
def test_s3_ac18_an_unresolved_location_key_is_inconsistent_case_data() -> None:
    _, _, basis = _setup()
    module = _mod()

    for index, event in enumerate(basis.timeline):
        broken = list(basis.timeline)
        broken[index] = event.model_copy(update={"location_key": "ghost_place"})
        with pytest.raises(module.InconsistentCaseData):
            module.reveal(basis.model_copy(update={"timeline": tuple(broken)}))


def test_s3_ac18_an_unresolved_actor_key_is_inconsistent_case_data() -> None:
    _, _, basis = _setup()
    module = _mod()
    actors = [i for i, event in enumerate(basis.timeline) if event.actor_key is not None]
    assert actors

    for index in actors:
        broken = list(basis.timeline)
        broken[index] = broken[index].model_copy(update={"actor_key": "s99"})
        with pytest.raises(module.InconsistentCaseData):
            module.reveal(basis.model_copy(update={"timeline": tuple(broken)}))


def test_s3_ac18_an_unknown_culprit_id_is_inconsistent_case_data() -> None:
    _, _, basis = _setup()
    module = _mod()

    with pytest.raises(module.InconsistentCaseData):
        module.reveal(basis.model_copy(update={"culprit_id": "no-such-suspect"}))


def test_s3_ac18_inconsistent_case_data_is_the_same_class_the_repository_raises() -> None:
    infra = importlib.import_module("app.infra.sqlite_repository")

    assert infra.InconsistentCaseData is _mod().InconsistentCaseData
    assert issubclass(_mod().InconsistentCaseData, RuntimeError)


# ---------------------------------------------------------------------------- minimal feedback
def _combination(
    case: Any, ids: Any, culprit_ok: bool, motive_ok: bool, has_pertinent: bool, variant: int
) -> tuple[Any, int, int]:
    """An accusation for one of the 8 outcomes; also returns (n pertinent, k not pertinent)."""
    pertinent = h.pertinent_keys(case)
    other = h.other_keys(case)
    if has_pertinent:
        keys = pertinent[: 1 + variant % 3] + other[: variant % 2]
    else:
        keys = other[: 1 + variant % 2]
    accusation = h.make_accusation(
        case,
        ids,
        accused=None if culprit_ok else h.innocent_keys(case)[variant % 2],
        motive_id=case.solution.motive_id if motive_ok else h.wrong_motive_id(case),
        evidence=keys,
        reasoning=f"{SENTINEL} {h.REASONING}",
    )
    n_pertinent = len([key for key in keys if key in pertinent])
    return accusation, n_pertinent, len(keys) - n_pertinent


def _expected_parts(
    culprit_ok: bool, motive_ok: bool, n_pertinent: int, n_other: int
) -> tuple[list[str], list[str]]:
    """(substrings that must appear, substrings that must not appear)."""
    score = (40 if culprit_ok else 0) + (30 if motive_ok else 0) + 10 * n_pertinent
    present = [
        h.SOLVED if culprit_ok else h.UNSOLVED,
        f"Puntuación: {score}/100",
        "Culpable: correcto (40/40)" if culprit_ok else "Culpable: incorrecto (0/40)",
        "Motivo: correcto (30/30)" if motive_ok else "Motivo: incorrecto (0/30)",
        f"Evidencias pertinentes: {n_pertinent} de 3 ({10 * n_pertinent}/30)",
        "solución",
    ]
    absent = [
        h.UNSOLVED if culprit_ok else h.SOLVED,
        "Culpable: incorrecto" if culprit_ok else "Culpable: correcto",
        "Motivo: incorrecto" if motive_ok else "Motivo: correcto",
        SENTINEL,
    ]
    extra = "Evidencias que no sustentan la acusación"
    if n_other:
        present.append(f"{extra}: {n_other}")
    else:
        absent.append(extra)
    return present, absent


@pytest.mark.parametrize(("culprit_ok", "motive_ok", "has_pertinent"), COMBINATIONS)
def test_s3_ac13_minimal_feedback_states_verdict_score_and_breakdown(
    culprit_ok: bool, motive_ok: bool, has_pertinent: bool
) -> None:
    from app.domain.scoring import evaluate

    module = _mod()
    for variant, seed in enumerate(SEEDS):
        case, ids, basis = _setup(seed)
        accusation, n_pertinent, n_other = _combination(
            case, ids, culprit_ok, motive_ok, has_pertinent, variant
        )
        evaluation = evaluate(basis, accusation)

        text = module.minimal_feedback(basis, accusation, evaluation)

        present, absent = _expected_parts(culprit_ok, motive_ok, n_pertinent, n_other)
        assert isinstance(text, str)
        assert 1 <= len(text) <= 1200
        for part in present:
            assert part in text, (seed, part)
        for part in absent:
            assert part not in text, (seed, part)


@pytest.mark.parametrize(("culprit_ok", "motive_ok", "has_pertinent"), COMBINATIONS)
def test_s3_ac13_minimal_feedback_has_no_uuid_key_or_catalog_id(
    culprit_ok: bool, motive_ok: bool, has_pertinent: bool
) -> None:
    from app.domain.scoring import evaluate

    module = _mod()
    for variant, seed in enumerate(SEEDS):
        case, ids, basis = _setup(seed)
        accusation, _, _ = _combination(case, ids, culprit_ok, motive_ok, has_pertinent, variant)

        text = module.minimal_feedback(basis, accusation, evaluate(basis, accusation))

        assert UUID_RE.search(text) is None
        assert KEY_TOKEN_RE.search(text) is None
        lowered = text.lower()
        internal = [case.solution.motive_id, case.solution.method_id, h.wrong_motive_id(case)]
        internal += [loc.key for loc in case.locations] + [e.template_id for e in case.evidence]
        for token in internal:
            assert re.search(rf"\b{re.escape(token.lower())}\b", lowered) is None, (seed, token)
        assert "_" not in text
        for public_id in (*ids.suspects.values(), *ids.locations.values(), *ids.evidence.values()):
            assert public_id not in text


def test_s3_ac13_minimal_feedback_is_fixed_by_code_and_deterministic() -> None:
    from app.domain.scoring import evaluate

    case, ids, basis = _setup()
    accusation, _, _ = _combination(case, ids, True, False, True, 1)
    evaluation = evaluate(basis, accusation)
    module = _mod()

    first = module.minimal_feedback(basis, accusation, evaluation)
    second = module.minimal_feedback(basis, accusation, evaluation)

    assert first == second
    other_case, other_ids, other_basis = _setup(SEEDS[1])
    other, _, _ = _combination(other_case, other_ids, True, False, True, 1)
    other_text = module.minimal_feedback(other_basis, other, evaluate(other_basis, other))
    assert other_text == first  # same outcome, same fixed text: no names, no case data
