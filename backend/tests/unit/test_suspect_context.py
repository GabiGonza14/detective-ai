"""S2-T3 (Red): interrogation models, message validation and `build_suspect_context`.

Spec refs: S2-R-9, S2-R-10, S2-R-17, S2-R-23; S2-AC-4, S2-AC-12, S2-AC-13, S2-AC-21, S2-AC-30
(spec section 6 "Recibe" / "Nunca recibe"; plan 2.2 and 4 step 1). Decisions D-2, D-3, D-4, D-6.

Target module `app/domain/interrogation.py` (does not exist yet; pure domain, no MCP/SQL/HTTP):

    InterrogationDossier, SuspectContext, Turn     frozen, extra="forbid", tuples only
    InvalidMessage(Exception)
    validate_player_message(raw: str) -> str       NFC, strip, 1..500, no Cc except "\\n", no Cs
    build_suspect_context(dossier, suspect_id) -> SuspectContext     (LookupError if unknown)
    history_window(turns) -> tuple[Turn, ...]      the last `MAX_HISTORY_TURNS` (6) turns

The exact fields of the three models are documented in `_interrogation_helpers.py`.

S2-DEF-1 (fixed in Issue #52, 12/12/2026; status in slice-2 spec §12): the culprit's declared
alibi used to be [theft - 30, theft + 30]; every suspect now declares a franja
[theft - before, theft + after] that is never centered. These tests require that the theft
hour and the real crime window never appear as strings and that the declared alibi is
received as is.
"""

from __future__ import annotations

import json
import unicodedata
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import _interrogation_helpers as helpers
import pytest
from pydantic import BaseModel, ValidationError

MODULE_FILE = Path(__file__).resolve().parents[2] / "app" / "domain" / "interrogation.py"
MAX_MESSAGE = 500
WINDOW = 6
DOSSIER_FIELDS = {
    "title",
    "discovery_minute",
    "victim_name",
    "victim_relation",
    "item_name",
    "locations",
    "suspects",
    "culprit_id",
}
SUSPECT_DUMP_KEYS = {
    "id",
    "name",
    "role",
    "description",
    "cooperative",
    "declared_alibi",
    "whereabouts",
    "secret",
    "authorized_facts",
}
SOLUTION_FIELD_NAMES = (
    "seed",
    "method_id",
    "method_text",
    "motive_id",
    "motive_text",
    "timeline",
    "solution",
    "evidence",
    "culprit_key",
)


# ---------------------------------------------------------------------------
# fixtures and helpers
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def domain() -> Any:
    return helpers.load("app.domain.interrogation")


@pytest.fixture(scope="module")
def suspect_contract() -> Any:
    return helpers.load("contracts.suspect")


def contexts(domain: Any) -> Iterator[tuple[int, Any, str, Any]]:
    """(seed, case, canonical suspect key, context) for 50 seeds x 3 suspects."""
    for seed in helpers.SEEDS:
        case = helpers.generate_case(seed)
        dossier = helpers.dossier_from_canonical(case)
        ids = helpers.suspect_ids(case)
        for suspect in case.suspects:
            key = suspect.public.key
            yield seed, case, key, domain.build_suspect_context(dossier, ids[key])


def dump(context: Any) -> dict[str, Any]:
    return context.model_dump(mode="json", exclude_none=True)


def blob(context: Any) -> str:
    return json.dumps(dump(context), ensure_ascii=False)


def make_turns(domain: Any, count: int) -> tuple[Any, ...]:
    return tuple(
        domain.Turn(index=i, player_message=f"pregunta {i}", suspect_reply=f"respuesta {i}")
        for i in range(count)
    )


def mutable_containers(value: Any, path: str = "") -> list[str]:
    """Paths of lists, dicts or sets reachable from a model instance (deep immutability)."""
    if isinstance(value, list | dict | set):
        return [path or "<root>"]
    found: list[str] = []
    if isinstance(value, BaseModel):
        for name in type(value).model_fields:
            found += mutable_containers(getattr(value, name), f"{path}.{name}".lstrip("."))
    elif isinstance(value, tuple):
        for index, item in enumerate(value):
            found += mutable_containers(item, f"{path}[{index}]")
    return found


def sample_dossier() -> Any:
    return helpers.dossier_from_canonical(helpers.generate_case(helpers.SEEDS[0]))


def test_rf04_ac12_interrogation_module_exists():
    assert MODULE_FILE.is_file(), "backend/app/domain/interrogation.py does not exist yet"


# ---------------------------------------------------------------------------
# models: shape and immutability (plan 1 and 2.2)
# ---------------------------------------------------------------------------
def test_rf04_ac13_dossier_has_exactly_the_documented_fields(domain: Any):
    assert set(domain.InterrogationDossier.model_fields) == DOSSIER_FIELDS
    suspect = sample_dossier().model_dump(mode="json")["suspects"][0]
    assert set(suspect) == SUSPECT_DUMP_KEYS


@pytest.mark.parametrize("extra_field", SOLUTION_FIELD_NAMES)
def test_rf04_ac13_dossier_rejects_solution_fields(domain: Any, extra_field: str):
    data = helpers.dossier_data(helpers.generate_case(helpers.SEEDS[0]))
    with pytest.raises(ValidationError):
        domain.InterrogationDossier.model_validate({**data, extra_field: "x"})


def test_rf04_ac13_dossier_suspect_rejects_extra_fields(domain: Any):
    data = helpers.dossier_data(helpers.generate_case(helpers.SEEDS[0]))
    data["suspects"][0]["is_culprit"] = True
    with pytest.raises(ValidationError):
        domain.InterrogationDossier.model_validate(data)


def test_rf04_ac12_context_has_exactly_the_recibe_top_level_fields(domain: Any):
    assert set(domain.SuspectContext.model_fields) == {"case", "me", "others"}


def test_rf04_ac12_models_are_frozen(domain: Any):
    dossier = sample_dossier()
    context = domain.build_suspect_context(dossier, dossier.suspects[0].id)
    turn = make_turns(domain, 1)[0]
    with pytest.raises(ValidationError):
        dossier.title = "otro"
    with pytest.raises(ValidationError):
        dossier.suspects[0].secret = "otro"
    with pytest.raises(ValidationError):
        context.me = context.me
    with pytest.raises(ValidationError):
        context.me.secret = "otro"
    with pytest.raises(ValidationError):
        context.case.title = "otro"
    with pytest.raises(ValidationError):
        turn.player_message = "otro"


def test_rf04_ac12_models_use_tuples_only(domain: Any):
    dossier = sample_dossier()
    context = domain.build_suspect_context(dossier, dossier.suspects[0].id)
    assert mutable_containers(dossier) == []
    assert mutable_containers(context) == []
    assert isinstance(context.others, tuple)
    assert isinstance(context.case.locations, tuple)
    assert isinstance(context.me.authorized_facts, tuple)


def test_rf05_ac21_turn_has_the_documented_fields_and_forbids_extras(domain: Any):
    assert set(domain.Turn.model_fields) == {"index", "player_message", "suspect_reply"}
    with pytest.raises(ValidationError):
        domain.Turn(index=0, player_message="a", suspect_reply="b", suspect_id="x")


# ---------------------------------------------------------------------------
# build_suspect_context: exactly "Recibe" (S2-AC-12, 50 seeds x 3 suspects)
# ---------------------------------------------------------------------------
def test_rf04_ac12_context_equals_the_recibe_list_for_50_seeds_x_3_suspects(domain: Any):
    checked = 0
    for seed, case, key, context in contexts(domain):
        assert dump(context) == helpers.expected_context(case, key), f"seed {seed}, suspect {key}"
        checked += 1
    assert checked == len(helpers.SEEDS) * 3


def test_rf04_ac12_context_does_carry_its_own_authorized_data(domain: Any):
    """Non-vacuity: what a suspect may receive is really there, so the leak scans can fail."""
    for seed, case, key, context in contexts(domain):
        suspect = next(s for s in case.suspects if s.public.key == key)
        text = blob(context)
        owned = [
            suspect.public.name,
            suspect.public.base_description,
            suspect.private.secret,
            suspect.private.declared_alibi.base_text,
            *suspect.private.authorized_facts,
            helpers.hhmm(case.discovery_minute),
        ]
        escaped = [json.dumps(value, ensure_ascii=False)[1:-1] for value in owned]
        missing = [value for value in escaped if value not in text]
        assert not missing, f"seed {seed}, suspect {key}: {missing}"


def test_rf04_ac12_declared_alibi_is_received_for_every_suspect(domain: Any):
    """The declared alibi (also the culprit's) is part of "Recibe": place and hours as stated."""
    for seed, case, key, context in contexts(domain):
        suspect = next(s for s in case.suspects if s.public.key == key)
        alibi = suspect.private.declared_alibi
        assert context.me.declared_alibi.place == helpers.place_name(case, alibi.location_key)
        assert context.me.declared_alibi.start == helpers.hhmm(alibi.interval.start), seed
        assert context.me.declared_alibi.end == helpers.hhmm(alibi.interval.end), seed
        assert context.me.declared_alibi.statement == alibi.base_text, seed


def test_rf04_ac12_all_suspects_are_cooperative_in_the_context(domain: Any):
    assert all(context.me.cooperative is True for *_, context in contexts(domain))


def test_rf04_ac12_others_hold_only_name_and_role_of_the_other_two(domain: Any):
    for seed, case, key, context in contexts(domain):
        names = [s.public.name for s in case.suspects if s.public.key != key]
        assert [o.name for o in context.others] == names, f"seed {seed}, suspect {key}"
        assert [set(o.model_dump()) for o in context.others] == [{"name", "role"}] * 2


def test_rf04_ac12_build_is_deterministic_and_does_not_touch_the_dossier(domain: Any):
    dossier = sample_dossier()
    before = dossier.model_dump(mode="json")
    first = domain.build_suspect_context(dossier, dossier.suspects[1].id)
    second = domain.build_suspect_context(dossier, dossier.suspects[1].id)
    assert first == second
    assert dossier.model_dump(mode="json") == before


# ---------------------------------------------------------------------------
# build_suspect_context: never "Nunca recibe" (S2-AC-13, S2-AC-4)
# ---------------------------------------------------------------------------
def test_rf04_ac13_context_never_carries_a_never_receives_value_for_50_seeds_x_3_suspects(
    domain: Any,
):
    for seed, case, key, context in contexts(domain):
        leaks = helpers.find_leaks(blob(context), case, key, seed)
        assert not leaks, f"seed {seed}, suspect {key}: {leaks}"


def test_rf04_ac13_leak_scan_detects_planted_values():
    """The scan above must not pass vacuously: it flags each planted category."""
    seed = helpers.SEEDS[0]
    case = helpers.generate_case(seed)
    key = case.suspects[0].public.key
    other = case.suspects[1].private
    times = helpers.crime_minutes(case)
    planted = {
        "method": case.solution.method_text,
        "motive": case.solution.motive_text,
        "other secret": other.secret,
        "other alibi": other.declared_alibi.base_text,
        "evidence text": case.evidence[0].base_text,
        "real crime time": helpers.hhmm(times["theft"]),
        "seed": str(seed),
        "suspect key": case.suspects[2].public.key,
        "location key": case.locations[0].key,
        "internal id": next(iter(helpers.suspect_ids(case).values())),
        "label of guilt": "el culpable",
    }
    for category, value in planted.items():
        leaks = helpers.find_leaks(f"texto {value} fin", case, key, seed)
        assert any(category in leak for leak in leaks), category


def test_rf04_ac13_the_expected_context_is_itself_free_of_never_receives_values():
    """Guards the oracle against false positives: "Recibe" and "Nunca recibe" are disjoint."""
    for seed in helpers.SEEDS:
        case = helpers.generate_case(seed)
        for suspect in case.suspects:
            key = suspect.public.key
            text = json.dumps(helpers.expected_context(case, key), ensure_ascii=False)
            leaks = helpers.find_leaks(text, case, key, seed)
            assert not leaks, f"seed {seed}, suspect {key}: {leaks}"


def test_rf04_ac13_context_ignores_every_private_datum_of_the_other_suspects(domain: Any):
    """Replace all private data of the others by sentinels: my context must not change."""
    for seed in helpers.SEEDS:
        case = helpers.generate_case(seed)
        data = helpers.dossier_data(case)
        reference = helpers.dossier_from_canonical(case)
        for position, own in enumerate(data["suspects"]):
            altered = json.loads(json.dumps(data))
            for index, other in enumerate(altered["suspects"]):
                if index == position:
                    continue
                other["secret"] = f"SENTINEL-SECRET-{index}"
                other["declared_alibi"]["statement"] = f"SENTINEL-ALIBI-{index}"
                other["authorized_facts"] = [f"SENTINEL-FACT-{index}"]
                other["whereabouts"] = [{**other["whereabouts"][0], "start": 1, "end": 2}]
                other["declared_alibi"]["start"] = 3
                other["declared_alibi"]["end"] = 4
            changed = domain.InterrogationDossier.model_validate(altered)
            expected = domain.build_suspect_context(reference, own["id"])
            got = domain.build_suspect_context(changed, own["id"])
            assert got == expected, f"seed {seed}, suspect {position}"
            assert "SENTINEL" not in blob(got)


def test_rf04_ac12_context_changes_with_the_suspects_own_private_data(domain: Any):
    """Counterpart of the previous test: own secret and alibi do reach the context."""
    case = helpers.generate_case(helpers.SEEDS[0])
    data = helpers.dossier_data(case)
    own = data["suspects"][0]
    data["suspects"][0]["secret"] = "SENTINEL-OWN-SECRET"
    changed = domain.InterrogationDossier.model_validate(data)
    context = domain.build_suspect_context(changed, own["id"])
    assert "SENTINEL-OWN-SECRET" in blob(context)


def test_rf04_ac13_real_theft_hour_and_crime_window_are_never_detectable(domain: Any):
    """Theft, arrival and leaving hours never appear as HH:MM (S2-DEF-1 midpoint not covered)."""
    for seed, case, key, context in contexts(domain):
        times = helpers.crime_minutes(case)
        text = blob(context)
        found = [label for label, m in times.items() if helpers.hhmm(m) in text]
        assert not found, f"seed {seed}, suspect {key}: {found}"


@pytest.mark.parametrize("level", ["easy", "medium", "hard"])
def test_i52_ac13_declared_franja_extremes_never_reveal_the_crime_hours_in_any_level(
    domain: Any, level: str
):
    """Issue #52: no franja extreme coincides with the arrival, leaving or theft of the
    culprit, and those HH:MM never appear in the context of any suspect (~100 seeds)."""
    from app.domain import facts_engine
    from app.domain.catalogs import easy_v1
    from app.domain.models import Level

    engine = facts_engine.CaseFactsEngine(catalog=easy_v1)
    for seed in range(100):
        case = engine.generate(level=Level(level), seed=seed)
        secret = set(helpers.crime_minutes(case).values())
        dossier = helpers.dossier_from_canonical(case)
        ids = helpers.suspect_ids(case)
        for suspect in case.suspects:
            alibi = suspect.private.declared_alibi.interval
            assert not {alibi.start, alibi.end} & secret, (level, seed, suspect.public.key)
            text = blob(domain.build_suspect_context(dossier, ids[suspect.public.key]))
            found = [m for m in secret if helpers.hhmm(m) in text]
            assert not found, (level, seed, suspect.public.key, found)


def test_rf04_ac13_context_has_no_uuid_nor_canonical_key(domain: Any):
    for seed, case, key, context in contexts(domain):
        text = blob(context)
        assert helpers.UUID_RE.search(text) is None, f"seed {seed}, suspect {key}"
        assert not any(i in text for i in helpers.suspect_ids(case).values()), seed


# ---------------------------------------------------------------------------
# the culprit: no whereabouts, no label (D-2); the innocents: whereabouts
# ---------------------------------------------------------------------------
def test_rf04_ac13_culprit_context_has_no_whereabouts_and_no_label(domain: Any):
    culprits = 0
    for seed, case, key, context in contexts(domain):
        if key != case.solution.culprit_key:
            continue
        culprits += 1
        assert getattr(context.me, "whereabouts", None) is None, f"seed {seed}"
        assert "whereabouts" not in dump(context)["me"], f"seed {seed}"
        assert "whereabouts" not in blob(context), f"seed {seed}"
        assert helpers.GUILT_LABEL_RE.search(blob(context)) is None, f"seed {seed}"
    assert culprits == len(helpers.SEEDS)


def test_rf04_ac13_innocent_contexts_have_whereabouts_matching_their_alibi(domain: Any):
    innocents = 0
    for seed, case, key, context in contexts(domain):
        if key == case.solution.culprit_key:
            continue
        innocents += 1
        suspect = next(s for s in case.suspects if s.public.key == key)
        alibi = suspect.private.declared_alibi
        stays = context.me.whereabouts
        assert stays is not None, seed
        assert len(stays) == len(suspect.private.whereabouts), seed
        assert (stays[0].place, stays[0].start, stays[0].end) == (
            context.me.declared_alibi.place,
            context.me.declared_alibi.start,
            context.me.declared_alibi.end,
        ), f"seed {seed}, suspect {key}: whereabouts must coincide with the declared alibi"
        assert stays[0].place == helpers.place_name(case, alibi.location_key), seed
    assert innocents == len(helpers.SEEDS) * 2


def test_rf04_ac13_culprit_and_innocents_differ_only_by_the_whereabouts_field(domain: Any):
    for seed in helpers.SEEDS:
        case = helpers.generate_case(seed)
        dossier = helpers.dossier_from_canonical(case)
        ids = helpers.suspect_ids(case)
        paths = {
            s.public.key: helpers.key_paths(
                dump(domain.build_suspect_context(dossier, ids[s.public.key]))
            )
            for s in case.suspects
        }
        culprit_paths = paths[case.solution.culprit_key]
        for key, innocent_paths in paths.items():
            if key == case.solution.culprit_key:
                continue
            stripped = {
                p for p in innocent_paths if p != "me.whereabouts" and "me.whereabouts[" not in p
            }
            assert stripped == culprit_paths, f"seed {seed}, suspect {key}"
            assert innocent_paths != culprit_paths, f"seed {seed}: innocent needs whereabouts"


def test_rf04_ac13_culprit_label_depends_only_on_the_dossier_culprit_id(domain: Any):
    """Swap the culprit id: only the whereabouts of the affected suspects change (D-2).

    S4-BR-10 (Issue #48): a non-culprit whose whereabouts differ from the declared alibi (a
    liar) never receives them either. In a real easy case only the culprit differs, so the
    easy context is unchanged; in this synthetic swap the former culprit becomes such a liar.
    """
    case = helpers.generate_case(helpers.SEEDS[0])
    dossier = helpers.dossier_from_canonical(case)
    ids = [s.id for s in dossier.suspects]
    honest = {
        s.id
        for s in dossier.suspects
        if all(w.location_key == s.declared_alibi.location_key for w in s.whereabouts)
    }
    assert len(honest) == len(ids) - 1, "an easy case has exactly one false alibi (the culprit)"
    for culprit_id in ids:
        variant = dossier.model_copy(update={"culprit_id": culprit_id})
        for suspect_id in ids:
            context = domain.build_suspect_context(variant, suspect_id)
            has_whereabouts = getattr(context.me, "whereabouts", None) is not None
            assert has_whereabouts is (suspect_id != culprit_id and suspect_id in honest)


# ---------------------------------------------------------------------------
# unknown suspect (isolation by game)
# ---------------------------------------------------------------------------
def test_rf04_ac4_unknown_suspect_id_is_a_lookup_error(domain: Any):
    case = helpers.generate_case(helpers.SEEDS[0])
    dossier = helpers.dossier_from_canonical(case)
    other_game_ids = helpers.suspect_ids(helpers.generate_case(helpers.SEEDS[1])).values()
    candidates = ["", "no-such-suspect", case.suspects[0].public.key, *other_game_ids]
    for candidate in candidates:
        with pytest.raises(LookupError):
            domain.build_suspect_context(dossier, candidate)


# ---------------------------------------------------------------------------
# history window (D-6; S2-R-17; S2-AC-21)
# ---------------------------------------------------------------------------
def test_rf05_ac21_window_constant_is_six(suspect_contract: Any):
    assert suspect_contract.MAX_HISTORY_TURNS == WINDOW


@pytest.mark.parametrize("count", [0, 1, 2, 5, 6, 7, 8, 19, 20])
def test_rf05_ac21_history_window_keeps_the_last_six_turns_in_order(domain: Any, count: int):
    turns = make_turns(domain, count)
    window = domain.history_window(turns)
    assert isinstance(window, tuple)
    assert window == turns[-WINDOW:]
    assert len(window) == min(count, WINDOW)
    assert [t.index for t in window] == list(range(max(0, count - WINDOW), count))


def test_rf05_ac21_history_window_accepts_a_list_and_does_not_mutate_it(domain: Any):
    turns = list(make_turns(domain, 9))
    snapshot = list(turns)
    window = domain.history_window(turns)
    assert window == tuple(snapshot[-WINDOW:])
    assert turns == snapshot


def test_rf05_ac21_two_previous_turns_are_all_sent(domain: Any):
    turns = make_turns(domain, 2)
    assert domain.history_window(turns) == turns


# ---------------------------------------------------------------------------
# validate_player_message (S2-R-23; S2-AC-30; D-4)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        pytest.param("Hola", "Hola", id="plain"),
        pytest.param("  Hola  ", "Hola", id="strips-spaces"),
        pytest.param("\n  Hola\n", "Hola", id="strips-newlines"),
        pytest.param(" Hola ", "Hola", id="strips-unicode-spaces"),
        pytest.param("¿Dónde estabas a las 20:00?", "¿Dónde estabas a las 20:00?", id="spanish"),
        pytest.param("primera\nsegunda", "primera\nsegunda", id="keeps-inner-newline"),
        pytest.param("Hola 😀", "Hola 😀", id="astral-emoji-is-not-a-surrogate"),
        pytest.param("a", "a", id="one-character"),
    ],
)
def test_rf04_ac30_valid_messages_are_trimmed_and_accepted(domain: Any, raw: str, expected: str):
    assert domain.validate_player_message(raw) == expected


def test_rf04_ac30_message_is_normalized_to_nfc(domain: Any):
    decomposed = "Qué estabas haciendo?"
    composed = "Qué estabas haciendo?"
    assert decomposed != composed
    result = domain.validate_player_message(decomposed)
    assert result == composed
    assert unicodedata.is_normalized("NFC", result)


def test_rf04_ac30_validation_is_idempotent(domain: Any):
    once = domain.validate_player_message("  é hola \n")
    assert domain.validate_player_message(once) == once


def test_rf04_ac30_limit_is_500_characters_after_trimming(
    domain: Any, suspect_contract: Any
):
    assert suspect_contract.MAX_MESSAGE_CHARS == MAX_MESSAGE
    assert domain.validate_player_message("a" * MAX_MESSAGE) == "a" * MAX_MESSAGE
    assert domain.validate_player_message("  " + "a" * MAX_MESSAGE + "\n ") == "a" * MAX_MESSAGE
    with pytest.raises(domain.InvalidMessage):
        domain.validate_player_message("a" * (MAX_MESSAGE + 1))
    with pytest.raises(domain.InvalidMessage):
        domain.validate_player_message("a" * 2000)


def test_rf04_ac30_length_is_counted_after_nfc(domain: Any):
    """300 decomposed pairs are 600 raw characters but 300 after NFC: valid."""
    assert domain.validate_player_message("é" * 300) == "é" * 300
    with pytest.raises(domain.InvalidMessage):
        domain.validate_player_message("é" * (MAX_MESSAGE + 1))


@pytest.mark.parametrize(
    "raw",
    [
        pytest.param("", id="empty"),
        pytest.param("   ", id="spaces-only"),
        pytest.param("\n\n", id="newlines-only"),
        pytest.param(" \n   ", id="mixed-whitespace-only"),
    ],
)
def test_rf04_ac30_empty_or_blank_messages_are_rejected(domain: Any, raw: str):
    with pytest.raises(domain.InvalidMessage):
        domain.validate_player_message(raw)


@pytest.mark.parametrize(
    "raw",
    [
        pytest.param("hola\x00mundo", id="nul"),
        pytest.param("hola\x07mundo", id="bell"),
        pytest.param("hola\x1bmundo", id="escape"),
        pytest.param("hola\x7fmundo", id="delete"),
        pytest.param("hola\x85mundo", id="c1-next-line"),
        pytest.param("hola\x9fmundo", id="c1-last"),
        pytest.param("hola\tmundo", id="tab"),
        pytest.param("hola\rmundo", id="carriage-return"),
        pytest.param("hola\r\nmundo", id="crlf"),
    ],
)
def test_rf04_ac30_control_characters_other_than_newline_are_rejected(domain: Any, raw: str):
    with pytest.raises(domain.InvalidMessage):
        domain.validate_player_message(raw)


@pytest.mark.parametrize(
    "raw",
    [
        pytest.param("hola\ud800mundo", id="high-surrogate"),
        pytest.param("hola\udfffmundo", id="low-surrogate"),
        pytest.param("\ud83d", id="lone-surrogate-only"),
    ],
)
def test_rf04_ac30_surrogate_code_points_are_rejected(domain: Any, raw: str):
    with pytest.raises(domain.InvalidMessage):
        domain.validate_player_message(raw)


BIDI_CONTROLS = [
    pytest.param("\u202a", id="U+202A-lre"),
    pytest.param("\u202b", id="U+202B-rle"),
    pytest.param("\u202c", id="U+202C-pdf"),
    pytest.param("\u202d", id="U+202D-lro"),
    pytest.param("\u202e", id="U+202E-rlo"),
    pytest.param("\u2066", id="U+2066-lri"),
    pytest.param("\u2067", id="U+2067-rli"),
    pytest.param("\u2068", id="U+2068-fsi"),
    pytest.param("\u2069", id="U+2069-pdi"),
    pytest.param("\u200e", id="U+200E-lrm"),
    pytest.param("\u200f", id="U+200F-rlm"),
    pytest.param("\u061c", id="U+061C-alm"),
]
BIDI_POSITIONS = {
    "start": "{c}pregunta",
    "middle": "pre{c}gunta",
    "end": "pregunta{c}",
}


@pytest.mark.parametrize("position", BIDI_POSITIONS)
@pytest.mark.parametrize("char", BIDI_CONTROLS)
def test_rf04_ac30_bidirectional_controls_are_rejected_in_any_position(
    domain: Any, char: str, position: str
):
    message = BIDI_POSITIONS[position].format(c=char)
    with pytest.raises(domain.InvalidMessage):
        domain.validate_player_message(message)


@pytest.mark.parametrize("char", BIDI_CONTROLS)
def test_rf04_ac30_bidirectional_error_does_not_echo_the_text_or_the_character(
    domain: Any, char: str
):
    with pytest.raises(domain.InvalidMessage) as caught:
        domain.validate_player_message(f"contrasena-privada{char}")
    assert "contrasena-privada" not in str(caught.value)
    assert char not in str(caught.value)


@pytest.mark.parametrize("char", BIDI_CONTROLS)
def test_rf04_ac30_a_bidirectional_control_alone_is_rejected(domain: Any, char: str):
    with pytest.raises(domain.InvalidMessage):
        domain.validate_player_message(char)


@pytest.mark.parametrize(
    "raw",
    [
        pytest.param("pre­gunta", id="U+00AD-soft-hyphen"),
        pytest.param("\U0001f468‍\U0001f469‍\U0001f467", id="U+200D-zwj-emoji"),
        pytest.param("ho‍la", id="U+200D-zwj-inside-text"),
    ],
)
def test_rf04_ac30_guard_other_format_characters_are_still_accepted(domain: Any, raw: str):
    assert domain.validate_player_message(raw) == raw


def test_rf04_ac30_guard_plain_spanish_text_is_still_accepted(domain: Any):
    raw = "¿Dónde estabas, Ñandú? ¡Cuéntame qué pasó después de la exposición!"
    assert domain.validate_player_message(raw) == raw


def test_rf04_ac30_error_does_not_echo_the_rejected_text(domain: Any):
    """S2-R-23 and S2-R-12: the controlled error carries no player text."""
    for raw in ("contrasena-privada\x00", "x" * 800):
        with pytest.raises(domain.InvalidMessage) as caught:
            domain.validate_player_message(raw)
        assert "contrasena-privada" not in str(caught.value)
        assert "x" * 50 not in str(caught.value)
