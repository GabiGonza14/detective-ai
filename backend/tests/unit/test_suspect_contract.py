"""S2-T1 (Red): contract of the `suspect_reply` boundary (plan 2.3).

Spec refs: S2-R-3, S2-R-9, S2-R-14; S2-AC-12, S2-AC-17 (spec sections 5.3 and 6; decisions D-4,
D-6, D-9). Target module `backend/contracts/suspect.py` (does not exist yet). It follows the
style of `contracts/narrative.py`: Pydantic v2, frozen, `extra="forbid"`, no `app.*` imports.

Contract fixed here (field names are an interface decision of QA; plan 2.2 gives the content):

    SUSPECT_PROMPT_VERSION = "suspect_reply.v3" (S2-D-13); MAX_MESSAGE_CHARS = 500
    MAX_REPLY_CHARS = 800; MAX_HISTORY_TURNS = 6

    SuspectReplyRequest
        prompt_version: str = SUSPECT_PROMPT_VERSION      language: str = "es"
        case: {title, discovery_time "HH:MM", victim {name, relation}, item {name},
               locations [{name, description}]}
        me: {name, role, description, cooperative, declared_alibi {place, start, end, statement},
             secret, authorized_facts [str], whereabouts [{place, start, end}] (optional)}
        others: [{name, role}]  (max 2)
        history: [HistoryTurn]  (max 6)       HistoryTurn: {player <= 500} (S2-D-13: no replies)
        player_message: str  (1..500)
        limits: {reply: 800}  (default)       feedback: list[str] | None  (max 4)
    SuspectReplyDraft: {reply: str}   JSON Schema without maxLength (length is validator rule S-1)
"""

from __future__ import annotations

import ast
import copy
import json
from pathlib import Path
from typing import Any

import _interrogation_helpers as helpers
import pytest
from pydantic import ValidationError

CONTRACT_FILE = Path(__file__).resolve().parents[2] / "contracts" / "suspect.py"
TOP_LEVEL_FIELDS = {
    "prompt_version",
    "language",
    "case",
    "me",
    "others",
    "history",
    "player_message",
    "limits",
    "feedback",
}
# Name tokens that would reveal private facts when found in any field name of the request.
FORBIDDEN_NAME_TOKENS = {
    "culprit",
    "guilty",
    "innocent",
    "method",
    "motive",
    "seed",
    "solution",
    "timeline",
    "evidence",
    "stance",
    "subject",
    "theft",
    "key",
    "id",
    "uuid",
    "template",
    "directness",
    "mentions",
    "minute",
}


# ---------------------------------------------------------------------------
# fixtures and helpers
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def contract() -> Any:
    return helpers.load("contracts.suspect")


def valid_request() -> dict[str, Any]:
    """A fresh, valid request payload (innocent suspect, with `whereabouts`)."""
    return {
        "case": {
            "title": "Robo de la pintura «Marea Alta»",
            "discovery_time": "21:15",
            "victim": {"name": "Marta Ibáñez", "relation": "directora del museo"},
            "item": {"name": "la pintura «Marea Alta»"},
            "locations": [
                {"name": f"Lugar {i}", "description": f"Descripción pública {i}."}
                for i in range(4)
            ],
        },
        "me": {
            "name": "Bruno Salcedo",
            "role": "Guardia de sala",
            "description": "Bruno Salcedo trabaja como guardia de sala en el museo.",
            "cooperative": True,
            "declared_alibi": {
                "place": "Lugar 1",
                "start": "20:00",
                "end": "21:00",
                "statement": "Estuve en Lugar 1 entre las 20:00 y las 21:00.",
            },
            "secret": "Prefiere que nadie sepa que pidió un préstamo personal.",
            "authorized_facts": ["Conoce a Marta Ibáñez.", "Sabe que la pintura desapareció."],
            "whereabouts": [{"place": "Lugar 1", "start": "20:00", "end": "21:00"}],
        },
        "others": [
            {"name": "Ana Beltrán", "role": "Restauradora"},
            {"name": "Carla Quispe", "role": "Guía de visitas"},
        ],
        "history": [{"player": "Hola."}],
        "player_message": "¿Dónde estabas a las 20:30?",
        "limits": {"reply": 800},
    }


def without(data: dict[str, Any], path: tuple[str | int, ...]) -> dict[str, Any]:
    clone = copy.deepcopy(data)
    node: Any = clone
    for step in path[:-1]:
        node = node[step]
    del node[path[-1]]
    return clone


def with_extra(data: dict[str, Any], path: tuple[str | int, ...]) -> dict[str, Any]:
    clone = copy.deepcopy(data)
    node: Any = clone
    for step in path:
        node = node[step]
    node["unexpected"] = "x"
    return clone


def with_value(data: dict[str, Any], path: tuple[str | int, ...], value: Any) -> dict[str, Any]:
    clone = copy.deepcopy(data)
    node: Any = clone
    for step in path[:-1]:
        node = node[step]
    node[path[-1]] = value
    return clone


def property_names(schema: Any) -> set[str]:
    """Every property name declared anywhere in a JSON Schema (including `$defs`)."""
    found: set[str] = set()
    if isinstance(schema, dict):
        for key, value in schema.items():
            if key == "properties" and isinstance(value, dict):
                found |= set(value)
            found |= property_names(value)
    elif isinstance(schema, list):
        for value in schema:
            found |= property_names(value)
    return found


def test_rf04_ac12_contract_module_exists():
    assert CONTRACT_FILE.is_file(), "backend/contracts/suspect.py does not exist yet"


# ---------------------------------------------------------------------------
# constants
# ---------------------------------------------------------------------------
def test_rf04_ac12_constants_follow_the_approved_decisions(contract: Any):
    assert contract.SUSPECT_PROMPT_VERSION == "suspect_reply.v4"  # Issue #63 (was v3, S2-D-13)
    assert contract.MAX_MESSAGE_CHARS == 500  # D-4
    assert contract.MAX_REPLY_CHARS == 800  # D-9
    assert contract.MAX_HISTORY_TURNS == 6  # D-6


def test_rf04_ac12_request_defaults(contract: Any):
    payload = without(valid_request(), ("limits",))
    request = contract.SuspectReplyRequest.model_validate(payload)
    assert request.prompt_version == contract.SUSPECT_PROMPT_VERSION == "suspect_reply.v4"
    assert request.language == "es"
    assert request.limits.model_dump() == {"reply": 800}
    assert request.feedback is None


# ---------------------------------------------------------------------------
# SuspectReplyRequest: accepted shape
# ---------------------------------------------------------------------------
def test_rf04_ac12_request_has_exactly_the_documented_top_level_fields(contract: Any):
    assert set(contract.SuspectReplyRequest.model_fields) == TOP_LEVEL_FIELDS


def test_rf04_ac12_valid_request_roundtrips_through_dict_and_json(contract: Any):
    model = contract.SuspectReplyRequest
    request = model.model_validate(valid_request())
    assert model.model_validate(request.model_dump(mode="json")) == request
    assert model.model_validate_json(request.model_dump_json()) == request
    expected = {**valid_request(), "prompt_version": "suspect_reply.v4", "language": "es"}
    assert request.model_dump(mode="json", exclude_none=True) == expected


def test_rf04_ac12_whereabouts_is_optional_for_the_culprit(contract: Any):
    payload = without(valid_request(), ("me", "whereabouts"))
    request = contract.SuspectReplyRequest.model_validate(payload)
    assert "whereabouts" not in request.model_dump(mode="json", exclude_none=True)["me"]
    me_model = contract.SuspectReplyRequest.model_fields["me"].annotation
    assert me_model.model_fields["whereabouts"].is_required() is False


def test_rf04_ac12_history_items_are_history_turns(contract: Any):
    request = contract.SuspectReplyRequest.model_validate(valid_request())
    assert all(isinstance(t, contract.HistoryTurn) for t in request.history)
    # S2-D-13: the history sent to the model carries only the player's questions.
    assert set(contract.HistoryTurn.model_fields) == {"player"}


def test_s2d13_history_turn_with_a_suspect_reply_is_rejected(contract: Any):
    with pytest.raises(ValidationError):
        contract.HistoryTurn(player="Hola.", suspect="Buenas noches.")
    with pytest.raises(ValidationError):
        contract.HistoryTurn.model_validate({"player": "Hola.", "suspect": "Buenas noches."})


def test_s2d13_request_with_a_suspect_reply_in_the_history_is_rejected(contract: Any):
    payload = {**valid_request(), "history": [{"player": "Hola.", "suspect": "Buenas noches."}]}
    with pytest.raises(ValidationError):
        contract.SuspectReplyRequest.model_validate(payload)
    one_bad_of_two = [{"player": "Hola."}, {"player": "Y luego?", "suspect": "Nada."}]
    with pytest.raises(ValidationError):
        contract.SuspectReplyRequest.model_validate({**valid_request(), "history": one_bad_of_two})


def test_s2d13_json_schema_of_the_request_has_no_suspect_reply_field(contract: Any):
    turn_schema = contract.SuspectReplyRequest.model_json_schema()["$defs"]["HistoryTurn"]
    assert set(turn_schema["properties"]) == {"player"}


def test_rf04_ac12_request_accepts_an_empty_history_and_feedback_entries(contract: Any):
    payload = {**valid_request(), "history": [], "feedback": ["Mantén tu coartada."]}
    request = contract.SuspectReplyRequest.model_validate(payload)
    assert list(request.history) == []
    assert list(request.feedback) == ["Mantén tu coartada."]


# ---------------------------------------------------------------------------
# SuspectReplyRequest: strictness (extra keys, required fields, types)
# ---------------------------------------------------------------------------
EXTRA_PATHS = [
    pytest.param((), id="top-level"),
    pytest.param(("case",), id="case"),
    pytest.param(("case", "victim"), id="case.victim"),
    pytest.param(("case", "item"), id="case.item"),
    pytest.param(("case", "locations", 0), id="case.locations[0]"),
    pytest.param(("me",), id="me"),
    pytest.param(("me", "declared_alibi"), id="me.declared_alibi"),
    pytest.param(("me", "whereabouts", 0), id="me.whereabouts[0]"),
    pytest.param(("others", 0), id="others[0]"),
    pytest.param(("history", 0), id="history[0]"),
    pytest.param(("limits",), id="limits"),
]


@pytest.mark.parametrize("path", EXTRA_PATHS)
def test_rf04_ac12_extra_keys_are_rejected_at_every_level(contract: Any, path: tuple[Any, ...]):
    payload = with_extra(valid_request(), path)
    with pytest.raises(ValidationError):
        contract.SuspectReplyRequest.model_validate(payload)


@pytest.mark.parametrize(
    "extra_field",
    ["culprit", "solution", "method", "motive", "seed", "timeline", "evidence", "suspect_id"],
)
def test_rf04_ac12_private_fields_cannot_be_added_to_the_request(contract: Any, extra_field: str):
    payload = {**valid_request(), extra_field: "x"}
    with pytest.raises(ValidationError):
        contract.SuspectReplyRequest.model_validate(payload)


REQUIRED_PATHS = [
    pytest.param(("case",), id="case"),
    pytest.param(("me",), id="me"),
    pytest.param(("player_message",), id="player_message"),
    pytest.param(("case", "title"), id="case.title"),
    pytest.param(("case", "discovery_time"), id="case.discovery_time"),
    pytest.param(("case", "victim"), id="case.victim"),
    pytest.param(("case", "item"), id="case.item"),
    pytest.param(("case", "locations"), id="case.locations"),
    pytest.param(("me", "name"), id="me.name"),
    pytest.param(("me", "role"), id="me.role"),
    pytest.param(("me", "description"), id="me.description"),
    pytest.param(("me", "cooperative"), id="me.cooperative"),
    pytest.param(("me", "declared_alibi"), id="me.declared_alibi"),
    pytest.param(("me", "declared_alibi", "place"), id="me.declared_alibi.place"),
    pytest.param(("me", "declared_alibi", "start"), id="me.declared_alibi.start"),
    pytest.param(("me", "declared_alibi", "end"), id="me.declared_alibi.end"),
    pytest.param(("me", "declared_alibi", "statement"), id="me.declared_alibi.statement"),
    pytest.param(("me", "secret"), id="me.secret"),
    pytest.param(("me", "authorized_facts"), id="me.authorized_facts"),
    pytest.param(("others", 0, "name"), id="others[0].name"),
    pytest.param(("others", 0, "role"), id="others[0].role"),
    pytest.param(("history", 0, "player"), id="history[0].player"),
]


@pytest.mark.parametrize("path", REQUIRED_PATHS)
def test_rf04_ac12_required_fields_are_enforced(contract: Any, path: tuple[Any, ...]):
    payload = without(valid_request(), path)
    with pytest.raises(ValidationError):
        contract.SuspectReplyRequest.model_validate(payload)


@pytest.mark.parametrize(
    ("path", "value"),
    [
        pytest.param(("player_message",), 5, id="player_message-int"),
        pytest.param(("player_message",), None, id="player_message-null"),
        pytest.param(("case", "title"), 7, id="title-int"),
        pytest.param(("me", "secret"), ["x"], id="secret-list"),
        pytest.param(("me", "authorized_facts"), "una frase", id="facts-string"),
        pytest.param(("me", "authorized_facts"), [1, 2], id="facts-ints"),
        pytest.param(("others",), "Ana", id="others-string"),
        pytest.param(("history",), "Hola", id="history-string"),
        pytest.param(("history", 0, "player"), 3, id="history-player-int"),
    ],
)
def test_rf04_ac12_wrong_types_are_rejected(contract: Any, path: tuple[Any, ...], value: Any):
    payload = with_value(valid_request(), path, value)
    with pytest.raises(ValidationError):
        contract.SuspectReplyRequest.model_validate(payload)


# ---------------------------------------------------------------------------
# SuspectReplyRequest: limits (D-4, D-6, D-9; plan 2.3)
# ---------------------------------------------------------------------------
def history_of(count: int) -> list[dict[str, str]]:
    return [{"player": f"pregunta {i}"} for i in range(count)]


def test_rf04_ac12_history_allows_up_to_six_turns(contract: Any):
    model = contract.SuspectReplyRequest
    for count in (0, 1, 5, 6):
        request = model.model_validate({**valid_request(), "history": history_of(count)})
        assert len(request.history) == count
    seven_turns = {**valid_request(), "history": history_of(7)}
    twenty_turns = {**valid_request(), "history": history_of(20)}
    with pytest.raises(ValidationError):
        model.model_validate(seven_turns)
    with pytest.raises(ValidationError):
        model.model_validate(twenty_turns)


def test_rf04_ac12_others_allows_at_most_four_suspects(contract: Any):
    # S4-D-20 (Issue #50): `others` excludes the current suspect, so Hard has 4 (MAX_OTHERS = 4).
    model = contract.SuspectReplyRequest
    base = valid_request()
    third = {"name": "Dario Ruiz", "role": "Archivista"}
    fourth = {"name": "Elena Mora", "role": "Cartera"}
    fifth = {"name": "Fabio Lara", "role": "Jardinero"}
    assert contract.MAX_OTHERS == 4
    assert len(model.model_validate(base).others) == 2
    assert len(model.model_validate({**base, "others": [*base["others"], third]}).others) == 3
    four = {**base, "others": [*base["others"], third, fourth]}
    assert len(model.model_validate(four).others) == 4
    with pytest.raises(ValidationError):
        model.model_validate({**base, "others": [*base["others"], third, fourth, fifth]})


def test_rf04_ac12_player_message_is_one_to_500_characters(contract: Any):
    model = contract.SuspectReplyRequest
    base = valid_request()
    for message in ("a", "a" * 500):
        assert model.model_validate({**base, "player_message": message}).player_message == message
    for message in ("", "a" * 501, "a" * 5000):
        with pytest.raises(ValidationError):
            model.model_validate({**base, "player_message": message})


def test_rf04_ac12_history_turn_player_length_is_500(contract: Any):
    turn = contract.HistoryTurn
    assert turn(player="a" * 500).player == "a" * 500
    with pytest.raises(ValidationError):
        turn(player="a" * 501)
    too_long = {"player": "a" * 501}
    payload = {**valid_request(), "history": [too_long]}
    with pytest.raises(ValidationError):
        contract.SuspectReplyRequest.model_validate(payload)


def test_rf04_ac12_feedback_allows_at_most_four_entries(contract: Any):
    model = contract.SuspectReplyRequest
    base = valid_request()
    assert model.model_validate({**base, "feedback": None}).feedback is None
    assert len(model.model_validate({**base, "feedback": ["a", "b", "c", "d"]}).feedback) == 4
    with pytest.raises(ValidationError):
        model.model_validate({**base, "feedback": ["a", "b", "c", "d", "e"]})
    with pytest.raises(ValidationError):
        model.model_validate({**base, "feedback": [1]})


# ---------------------------------------------------------------------------
# SuspectReplyRequest: immutability and no private field names (S2-AC-12)
# ---------------------------------------------------------------------------
def test_rf04_ac12_models_are_frozen_with_extra_forbid(contract: Any):
    for model in (contract.SuspectReplyRequest, contract.HistoryTurn, contract.SuspectReplyDraft):
        assert model.model_config.get("frozen") is True, model.__name__
        assert model.model_config.get("extra") == "forbid", model.__name__


def test_rf04_ac12_parsed_request_cannot_be_mutated_at_any_level(contract: Any):
    request = contract.SuspectReplyRequest.model_validate(valid_request())
    with pytest.raises(ValidationError):
        request.player_message = "otra cosa"
    with pytest.raises(ValidationError):
        request.case.title = "otro"
    with pytest.raises(ValidationError):
        request.me.secret = "otro"
    with pytest.raises(ValidationError):
        request.me.declared_alibi.place = "otro"
    with pytest.raises(ValidationError):
        request.others[0].name = "otro"
    with pytest.raises(ValidationError):
        request.history[0].player = "otro"
    with pytest.raises(ValidationError):
        request.limits.reply = 1


def test_rf04_ac12_no_field_name_of_the_request_can_carry_private_data(contract: Any):
    names = property_names(contract.SuspectReplyRequest.model_json_schema())
    assert names, "the JSON Schema of the request declares no properties"
    offending = {n for n in names if FORBIDDEN_NAME_TOKENS & set(n.lower().split("_"))}
    assert not offending, sorted(offending)


# ---------------------------------------------------------------------------
# SuspectReplyDraft (S2-AC-17; S2-R-14)
# ---------------------------------------------------------------------------
def test_rf04_ac17_draft_json_schema_is_only_a_reply_string(contract: Any):
    schema = contract.SuspectReplyDraft.model_json_schema()
    assert schema["type"] == "object"
    assert set(schema["properties"]) == {"reply"}
    assert schema["properties"]["reply"]["type"] == "string"
    assert schema.get("required") == ["reply"]
    assert schema.get("additionalProperties") is False


def test_rf04_ac17_draft_json_schema_has_no_length_or_pattern_constraints(contract: Any):
    """Length and emptiness are validator rule S-1 (plan 2.3), so feedback can be given."""
    raw = json.dumps(contract.SuspectReplyDraft.model_json_schema())
    for keyword in ("maxLength", "minLength", "pattern", "enum", "const"):
        assert f'"{keyword}"' not in raw, keyword


def test_rf04_ac17_draft_accepts_the_exact_output_shape(contract: Any):
    draft = contract.SuspectReplyDraft.model_validate({"reply": "Estuve en el despacho."})
    assert draft.reply == "Estuve en el despacho."
    parsed = contract.SuspectReplyDraft.model_validate_json('{"reply": "Hola, detective."}')
    assert parsed.model_dump() == {"reply": "Hola, detective."}


@pytest.mark.parametrize("reply", ["", "   ", "a" * 801, "a" * 5000])
def test_rf04_ac17_draft_schema_does_not_judge_length_or_emptiness(contract: Any, reply: str):
    """Empty and over-long replies pass the schema; rule S-1 of the validator rejects them."""
    assert contract.SuspectReplyDraft.model_validate({"reply": reply}).reply == reply


@pytest.mark.parametrize(
    "payload",
    [
        pytest.param({}, id="missing-reply"),
        pytest.param({"reply": "ok", "extra": 1}, id="extra-key"),
        pytest.param({"reply": "ok", "culprit": "s1"}, id="culprit-key"),
        pytest.param({"respuesta": "ok"}, id="wrong-key"),
        pytest.param({"reply": 5}, id="reply-int"),
        pytest.param({"reply": None}, id="reply-null"),
        pytest.param({"reply": ["ok"]}, id="reply-list"),
        pytest.param({"reply": {"text": "ok"}}, id="reply-object"),
    ],
)
def test_rf04_ac17_draft_rejects_non_conforming_output(contract: Any, payload: dict[str, Any]):
    with pytest.raises(ValidationError):
        contract.SuspectReplyDraft.model_validate(payload)


@pytest.mark.parametrize("raw", ['{"reply": "x"', "[]", '"texto"', "", "null", "texto libre"])
def test_rf04_ac17_draft_rejects_malformed_json(contract: Any, raw: str):
    with pytest.raises(ValidationError):
        contract.SuspectReplyDraft.model_validate_json(raw)


def test_rf04_ac17_draft_json_with_an_extra_key_is_rejected(contract: Any):
    with pytest.raises(ValidationError):
        contract.SuspectReplyDraft.model_validate_json('{"reply": "ok", "extra": true}')


def test_rf04_ac17_draft_is_immutable(contract: Any):
    draft = contract.SuspectReplyDraft(reply="ok")
    with pytest.raises(ValidationError):
        draft.reply = "otro"


# ---------------------------------------------------------------------------
# Layering (plan 1 and 2.3): the shared contract never imports `app`
# ---------------------------------------------------------------------------
def imported_modules(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            found.append(node.module or "")
    return found


def test_rf04_nfr3_suspect_contract_does_not_import_the_app_package():
    assert CONTRACT_FILE.is_file(), "backend/contracts/suspect.py does not exist yet"
    imports = imported_modules(CONTRACT_FILE)
    assert not [m for m in imports if m == "app" or m.startswith("app.")]
