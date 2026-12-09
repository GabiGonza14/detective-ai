"""Red-phase API tests of the interrogation (slice 2, task S2-T9).

Spec refs: S2-AC-1, 2, 15, 23, 26..36, 40; plan section 6 (routes, DTO, codes and fixed
messages), section 4 (shared gate) and section 1 (composition).

Imposed interface (see `_interrogation_api_helpers`):

    app.main.create_app(settings, *, service=None, interrogation=None)
    app.api.dto: SendMessageRequest{message}, TurnDto{index, player_message, suspect_reply},
        ConversationDto{suspect_id, turns, turn_limit, turns_remaining}; the 201 body is the
        flat TurnDto plus `turns_remaining`. All strict (`extra="forbid"`).
    GET  /api/games/{game_id}/suspects/{suspect_id}/conversation -> 200 ConversationDto
    POST /api/games/{game_id}/suspects/{suspect_id}/messages     -> 201 turn + turns_remaining

The app is the real one (`create_app`) over a real SQLite repository in `tmp_path`, the real
`GameService`, `InterrogationService` and `SuspectAgent`, and a `FakeAiProvider` (its default
reply is the declared alibi of the asking suspect). No network, no model.
"""

from __future__ import annotations

import asyncio
import functools
import importlib
import logging
import sqlite3
import time
import uuid
from contextlib import closing
from pathlib import Path
from typing import Any

import _interrogation_api_helpers as helpers
import pytest

SLOW_S = 1.0
MARKER = "ZZ_MARK_55820"
SECRET_PATH = "C:\\Users\\secret\\db.sqlite3"
SECRET_SQL = "SELECT seed FROM case_solution"
LEAK_TEXTS = (SECRET_PATH, SECRET_SQL, MARKER, "Traceback", "RuntimeError")
TURN_KEYS = {"index", "player_message", "suspect_reply"}
CREATED_KEYS = TURN_KEYS | {"turns_remaining"}
CONVERSATION_KEYS = {"suspect_id", "turns", "turn_limit", "turns_remaining"}
QUESTION = "¿Dónde estabas cuando ocurrió el robo?"


@pytest.fixture
def open_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    return functools.partial(helpers.open_api, tmp_path, monkeypatch)


def turn_count(env: Any) -> int:
    with closing(sqlite3.connect(str(env.db_path))) as conn:
        return int(conn.execute("SELECT COUNT(*) FROM interrogation_turns").fetchone()[0])


async def start_slow_turn(env: Any, game: helpers.Game, index: int = 0) -> Any:
    """Start a turn that stays inside the provider for `SLOW_S` seconds."""
    env.fake.push_reply(helpers.reply_json(game.statement(index)), delay_s=SLOW_S)
    task = asyncio.create_task(helpers.post_message(env, game, index, "pregunta lenta"))
    await helpers.wait_until(lambda: len(env.fake.reply_calls) == 1)
    return task


# ---------------------------------------------------------------------------
# DTO
# ---------------------------------------------------------------------------
def test_s2_ac15_dtos_are_strict_and_expose_only_the_public_fields():
    dto = importlib.import_module("app.api.dto")
    for name in ("SendMessageRequest", "TurnDto", "ConversationDto"):
        assert getattr(dto, name).model_config.get("extra") == "forbid", name
    assert set(dto.SendMessageRequest.model_fields) == {"message"}
    assert set(dto.TurnDto.model_fields) == TURN_KEYS
    assert set(dto.ConversationDto.model_fields) == CONVERSATION_KEYS


# ---------------------------------------------------------------------------
# conversation and turns (AC-1, AC-2, AC-26, AC-36)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s2_ac1_ac36_each_suspect_has_an_empty_conversation_of_the_exact_shape(
    open_api: Any,
):
    async with open_api() as env:
        game = await helpers.make_game(env)
        assert len(game.suspect_ids) == 3
        for index, suspect_id in enumerate(game.suspect_ids):
            response = await helpers.get_conversation(env, game, index)
            assert response.status_code == 200
            assert "application/json" in response.headers["content-type"]
            assert response.json() == {
                "suspect_id": suspect_id,
                "turns": [],
                "turn_limit": 20,
                "turns_remaining": 20,
            }
        assert env.fake.reply_calls == []


@pytest.mark.anyio
@pytest.mark.parametrize("index", [0, 1, 2])
async def test_s2_ac1_ac2_a_valid_message_returns_201_and_the_suspects_reply(
    open_api: Any, index: int
):
    async with open_api() as env:
        game = await helpers.make_game(env)
        response = await helpers.post_message(env, game, index, QUESTION)
        assert response.status_code == 201
        assert "application/json" in response.headers["content-type"]
        body = response.json()
        assert set(body) == CREATED_KEYS
        assert body["index"] == 0
        assert body["player_message"] == QUESTION
        assert body["suspect_reply"] == game.statement(index)
        assert body["turns_remaining"] == 19
        assert len(env.fake.reply_calls) == 1
        assert env.fake.reply_calls[0].request.player_message == QUESTION
        assert turn_count(env) == 1


@pytest.mark.anyio
async def test_s2_ac2_ac26_turns_are_listed_in_order_and_the_next_turn_sends_the_history(
    open_api: Any,
):
    messages = ["primera pregunta", "segunda pregunta", "tercera pregunta"]
    async with open_api() as env:
        game = await helpers.make_game(env)
        for position, message in enumerate(messages):
            response = await helpers.post_message(env, game, 1, message)
            assert response.status_code == 201
            assert response.json()["index"] == position
            assert response.json()["turns_remaining"] == 19 - position
        listed = await helpers.get_conversation(env, game, 1)
        body = listed.json()
        assert set(body) == CONVERSATION_KEYS
        assert body["suspect_id"] == game.suspect_ids[1]
        assert body["turn_limit"] == 20
        assert body["turns_remaining"] == 17
        assert [turn["index"] for turn in body["turns"]] == [0, 1, 2]
        assert [turn["player_message"] for turn in body["turns"]] == messages
        for turn in body["turns"]:
            assert set(turn) == TURN_KEYS
        # the first turn is the alibi statement; later ones the Fake follow-up (S2-D-12)
        assert [turn["suspect_reply"] for turn in body["turns"]] == [
            game.statement(1), helpers.follow_up(), helpers.follow_up()
        ]
        # S2-D-13: the model gets the previous questions only, never the stored replies.
        history = env.fake.reply_calls[1].request.history
        assert [h.model_dump() for h in history] == [{"player": messages[0]}]
        history = env.fake.reply_calls[2].request.history
        assert [h.model_dump() for h in history] == [
            {"player": messages[0]},
            {"player": messages[1]},
        ]


@pytest.mark.anyio
async def test_s2d13_ac21_the_request_has_the_two_questions_and_no_reply_but_the_api_lists_all(
    open_api: Any,
):
    serialize = importlib.import_module("contracts.suspect").serialize_request_data
    async with open_api() as env:
        game = await helpers.make_game(env)
        for number in range(2):
            mine = await helpers.post_message(env, game, 1, f"mia {number}")
            other = await helpers.post_message(env, game, 2, f"ajena {number}")
            assert (mine.status_code, other.status_code) == (201, 201)
        assert (await helpers.post_message(env, game, 1, "mia tercera")).status_code == 201

        request = env.fake.reply_calls[-1].request
        data = serialize(request)
        assert [h.player for h in request.history] == ["mia 0", "mia 1"]
        assert helpers.follow_up() not in data  # reply of the stored turn 1
        assert '"suspect":' not in data
        assert "ajena" not in data
        body = (await helpers.get_conversation(env, game, 1)).json()
        assert [t["player_message"] for t in body["turns"]] == ["mia 0", "mia 1", "mia tercera"]
        assert [t["suspect_reply"] for t in body["turns"]] == [
            game.statement(1), helpers.follow_up(), helpers.follow_up()
        ]


@pytest.mark.anyio
async def test_s2d13_ac21_with_more_than_six_turns_only_six_questions_travel_and_all_are_listed(
    open_api: Any,
):
    previous = 8
    async with open_api() as env:
        game = await helpers.make_game(env)
        for number in range(previous):
            response = await helpers.post_message(env, game, 0, f"previa {number}")
            assert response.status_code == 201
        assert (await helpers.post_message(env, game, 0, "ultima")).status_code == 201

        sent = env.fake.reply_calls[-1].request.history
        assert [h.player for h in sent] == [f"previa {n}" for n in range(previous - 6, previous)]
        assert all(set(h.model_dump()) == {"player"} for h in sent)
        body = (await helpers.get_conversation(env, game, 0)).json()
        assert len(body["turns"]) == previous + 1
        assert all(set(t) == TURN_KEYS for t in body["turns"])
        assert all(t["suspect_reply"] for t in body["turns"])


@pytest.mark.anyio
async def test_s2_ac2_the_message_is_trimmed_and_may_contain_a_newline(open_api: Any):
    async with open_api() as env:
        game = await helpers.make_game(env)
        trimmed = await helpers.post_message(env, game, 0, f"  {QUESTION}  ")
        multiline = await helpers.post_message(env, game, 0, "hola\nmundo")
    assert trimmed.status_code == 201
    assert trimmed.json()["player_message"] == QUESTION
    assert trimmed.json()["suspect_reply"] == game.statement(0)
    assert multiline.status_code == 201
    assert multiline.json()["suspect_reply"] == helpers.follow_up()
    assert multiline.json()["player_message"] == "hola\nmundo"


@pytest.mark.anyio
async def test_s2_ac2_a_message_of_exactly_500_characters_is_accepted(open_api: Any):
    async with open_api() as env:
        game = await helpers.make_game(env)
        response = await helpers.post_message(env, game, 0, "a" * 500)
    assert response.status_code == 201
    assert response.json()["player_message"] == "a" * 500


@pytest.mark.anyio
async def test_s2_ac1_conversations_are_isolated_by_suspect_and_by_game(open_api: Any):
    async with open_api(games=2) as env:
        first = await helpers.make_game(env)
        second = await helpers.make_game(env)
        sent = await helpers.post_message(env, first, 0, "solo para el primero")
        assert sent.status_code == 201
        same_game_other_suspect = await helpers.get_conversation(env, first, 1)
        other_game_same_slot = await helpers.get_conversation(env, second, 0)
        own = await helpers.get_conversation(env, first, 0)
    assert len(own.json()["turns"]) == 1
    assert same_game_other_suspect.json()["turns"] == []
    assert other_game_same_slot.json()["turns"] == []


# ---------------------------------------------------------------------------
# 422 INVALID_REQUEST and INVALID_MESSAGE (AC-30)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
@pytest.mark.parametrize(
    "message",
    ["", "   ", " \n\t ", "a" * 501, "hola\x00mundo", "\x07", "hola\tmundo", "x\x1b[31m"],
    ids=["empty", "spaces", "blank", "501-chars", "nul", "bell", "tab", "escape"],
)
async def test_s2_ac30_invalid_messages_are_422_without_ai_and_without_saving(
    open_api: Any, message: str
):
    async with open_api() as env:
        game = await helpers.make_game(env)
        response = await helpers.post_message(env, game, 0, message)
        assert response.status_code == 422
        assert response.json() == helpers.error_body(helpers.MSG_INVALID_MESSAGE)
        assert env.fake.reply_calls == []
        assert turn_count(env) == 0
        assert (await helpers.get_conversation(env, game, 0)).json()["turns"] == []


@pytest.mark.anyio
async def test_s2_ac30_a_bidirectional_control_is_422_without_ai_and_without_saving(
    open_api: Any,
):
    async with open_api() as env:
        game = await helpers.make_game(env)
        response = await helpers.post_message(env, game, 0, "¿Dónde estabas?\u202e")
        assert response.status_code == 422
        assert response.json() == helpers.error_body(helpers.MSG_INVALID_MESSAGE)
        assert "\u202e" not in response.text
        assert env.fake.reply_calls == []
        assert turn_count(env) == 0
        assert (await helpers.get_conversation(env, game, 0)).json()["turns"] == []


@pytest.mark.anyio
async def test_s2_ac30_the_dto_ceiling_is_4000_and_the_domain_limit_is_500(open_api: Any):
    async with open_api() as env:
        game = await helpers.make_game(env)
        domain_limit = await helpers.post_message(env, game, 0, "Q" * 4000)
        over_dto = await helpers.post_message(env, game, 0, "Q" * 4001)
        assert env.fake.reply_calls == []
        assert turn_count(env) == 0
    assert domain_limit.status_code == 422
    assert domain_limit.json() == helpers.error_body(helpers.MSG_INVALID_MESSAGE)
    assert over_dto.status_code == 422
    assert over_dto.json() == helpers.error_body(helpers.MSG_INVALID_REQUEST)
    assert "QQQQ" not in over_dto.text
    assert "QQQQ" not in domain_limit.text


@pytest.mark.anyio
@pytest.mark.parametrize(
    "raw",
    [
        f"{{not json {MARKER}".encode(),
        b"{}",
        b"[]",
        b"null",
        f'{{"message": 5, "x": "{MARKER}"}}'.encode(),
        b'{"message": null}',
        f'{{"message": "hola", "extra": "{MARKER}"}}'.encode(),
        b'{"message": ["hola"]}',
    ],
    ids=["not-json", "missing", "list", "null", "number", "null-message", "extra", "list-message"],
)
async def test_s2_ac30_malformed_bodies_are_invalid_request_without_echo(
    open_api: Any, raw: bytes
):
    async with open_api() as env:
        game = await helpers.make_game(env)
        path = helpers.messages_path(game.id, game.suspect_ids[0])
        response = await env.client.post(
            path, content=raw, headers={"content-type": "application/json"}
        )
        assert response.status_code == 422
        assert response.json() == helpers.error_body(helpers.MSG_INVALID_REQUEST)
        assert MARKER not in response.text
        assert env.fake.reply_calls == []
        assert turn_count(env) == 0


@pytest.mark.anyio
async def test_s2_ac31_invalid_uuids_are_invalid_request_without_echo(open_api: Any):
    bad = f"{MARKER}-not-a-uuid"
    async with open_api() as env:
        game = await helpers.make_game(env)
        ok_game, ok_suspect = game.id, game.suspect_ids[0]
        cases = [
            ("GET", helpers.conversation_path(bad, ok_suspect)),
            ("GET", helpers.conversation_path(ok_game, bad)),
            ("POST", helpers.messages_path(bad, ok_suspect)),
            ("POST", helpers.messages_path(ok_game, bad)),
        ]
        for method, path in cases:
            response = await env.client.request(
                method, path, json={"message": QUESTION} if method == "POST" else None
            )
            assert response.status_code == 422, path
            assert response.json() == helpers.error_body(helpers.MSG_INVALID_REQUEST), path
            assert MARKER not in response.text, path
        assert env.fake.reply_calls == []
        assert turn_count(env) == 0


# ---------------------------------------------------------------------------
# 404 SUSPECT_NOT_FOUND (AC-31)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
@pytest.mark.parametrize("kind", ["unknown-game", "unknown-suspect", "foreign-suspect"])
@pytest.mark.parametrize("method", ["GET", "POST"])
async def test_s2_ac31_unknown_game_or_suspect_of_another_game_is_the_same_404(
    open_api: Any, kind: str, method: str
):
    async with open_api(games=2) as env:
        first = await helpers.make_game(env)
        second = await helpers.make_game(env)
        game_id, suspect_id = {
            "unknown-game": (str(uuid.uuid4()), first.suspect_ids[0]),
            "unknown-suspect": (first.id, str(uuid.uuid4())),
            "foreign-suspect": (first.id, second.suspect_ids[0]),
        }[kind]
        path = (
            helpers.conversation_path(game_id, suspect_id)
            if method == "GET"
            else helpers.messages_path(game_id, suspect_id)
        )
        response = await env.client.request(
            method, path, json={"message": QUESTION} if method == "POST" else None
        )
        assert response.status_code == 404
        assert response.json() == helpers.error_body(helpers.MSG_SUSPECT_NOT_FOUND)
        assert env.fake.reply_calls == []
        assert turn_count(env) == 0


# ---------------------------------------------------------------------------
# 409 TURN_LIMIT_REACHED (AC-29)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s2_ac29_the_21st_message_is_409_without_ai_and_the_history_is_kept(
    open_api: Any,
):
    async with open_api() as env:
        game = await helpers.make_game(env)
        for position in range(20):
            response = await helpers.post_message(env, game, 0, f"pregunta {position}")
            assert response.status_code == 201
            assert response.json()["index"] == position
            assert response.json()["turns_remaining"] == 19 - position
        blocked = await helpers.post_message(env, game, 0, "una más")
        assert blocked.status_code == 409
        assert blocked.json() == helpers.error_body(helpers.MSG_TURN_LIMIT)
        assert len(env.fake.reply_calls) == 20
        assert turn_count(env) == 20
        listed = (await helpers.get_conversation(env, game, 0)).json()
        assert len(listed["turns"]) == 20
        assert [t["suspect_reply"] for t in listed["turns"]] == [
            game.statement(0), *[helpers.follow_up()] * 19
        ]
        assert listed["turns_remaining"] == 0
        assert listed["turn_limit"] == 20
        other = await helpers.post_message(env, game, 1, "otro sospechoso")
        assert other.status_code == 201  # the limit is per suspect


# ---------------------------------------------------------------------------
# concurrency and the shared gate (AC-34)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s2_ac34_a_second_turn_gets_409_inference_in_progress_without_a_queue(
    open_api: Any,
):
    async with open_api() as env:
        game = await helpers.make_game(env)
        slow = await start_slow_turn(env, game, 0)

        started = time.perf_counter()
        other_suspect = await helpers.post_message(env, game, 1, QUESTION)
        same_suspect = await helpers.post_message(env, game, 0, QUESTION)
        assert time.perf_counter() - started < SLOW_S / 2
        for response in (other_suspect, same_suspect):
            assert response.status_code == 409
            assert response.json() == helpers.error_body(helpers.MSG_INFERENCE)
        reading = await helpers.get_conversation(env, game, 1)
        assert reading.status_code == 200  # reads never wait for the gate

        finished = await slow
        assert finished.status_code == 201
        assert len(env.fake.reply_calls) == 1  # the rejected requests never reached the AI
        assert turn_count(env) == 1
        assert (await helpers.post_message(env, game, 1, QUESTION)).status_code == 201


@pytest.mark.anyio
async def test_s2_ac34_a_turn_blocks_game_creation_with_the_unchanged_s1_409(open_api: Any):
    async with open_api(games=3) as env:
        game = await helpers.make_game(env)
        narrations = len(env.fake.calls)
        slow = await start_slow_turn(env, game, 0)

        started = time.perf_counter()
        creation = await env.client.post("/api/games", json={"level": "easy"})
        assert time.perf_counter() - started < SLOW_S / 2
        assert creation.status_code == 409
        assert creation.json() == helpers.error_body(helpers.MSG_GENERATION_IN_PROGRESS)
        assert len(env.fake.calls) == narrations  # no generation reached the provider

        assert (await slow).status_code == 201
        assert (await env.client.post("/api/games", json={"level": "easy"})).status_code == 201


@pytest.mark.anyio
async def test_s2_ac34_a_generation_blocks_turns_with_409_inference_in_progress(
    open_api: Any,
):
    async with open_api(games=3) as env:
        game = await helpers.make_game(env)
        narrations = len(env.fake.calls)
        env.fake.push_valid(delay_s=SLOW_S)
        creating = asyncio.create_task(env.client.post("/api/games", json={"level": "easy"}))
        await helpers.wait_until(lambda: len(env.fake.calls) == narrations + 1)

        started = time.perf_counter()
        blocked = await helpers.post_message(env, game, 0, QUESTION)
        assert time.perf_counter() - started < SLOW_S / 2
        assert blocked.status_code == 409
        assert blocked.json() == helpers.error_body(helpers.MSG_INFERENCE)
        assert env.fake.reply_calls == []
        assert turn_count(env) == 0

        assert (await creating).status_code == 201
        assert (await helpers.post_message(env, game, 0, QUESTION)).status_code == 201


# ---------------------------------------------------------------------------
# failures: 503, 504, 502 and the unchanged conversation (AC-23, AC-32, AC-33)
# ---------------------------------------------------------------------------
async def play_one_turn(env: Any, game: helpers.Game) -> Any:
    assert (await helpers.post_message(env, game, 0, "primera")).status_code == 201
    before = (await helpers.get_conversation(env, game, 0)).json()
    assert len(before["turns"]) == 1
    return before


@pytest.mark.anyio
async def test_s2_ac32_ac23_unavailable_ai_is_503_without_the_cause_and_saves_nothing(
    open_api: Any, caplog: pytest.LogCaptureFixture
):
    ports = importlib.import_module("app.domain.ports")
    caplog.set_level(logging.DEBUG)
    async with open_api() as env:
        game = await helpers.make_game(env)
        before = await play_one_turn(env, game)
        calls = len(env.fake.reply_calls)
        env.fake.push_reply(ports.AiUnavailable(MARKER))
        response = await helpers.post_message(env, game, 0, "segunda")
        assert response.status_code == 503
        assert response.json() == helpers.error_body(helpers.MSG_SUSPECT_UNAVAILABLE)
        assert MARKER not in response.text
        assert len(env.fake.reply_calls) == calls + 1  # no retry
        assert turn_count(env) == 1
        assert (await helpers.get_conversation(env, game, 0)).json() == before
        assert (await helpers.post_message(env, game, 0, "segunda")).status_code == 201
    assert MARKER not in caplog.text


@pytest.mark.anyio
async def test_s2_ac33_ac23_exhausted_timeouts_are_504_and_save_nothing(open_api: Any):
    ports = importlib.import_module("app.domain.ports")
    async with open_api() as env:
        game = await helpers.make_game(env)
        before = await play_one_turn(env, game)
        calls = len(env.fake.reply_calls)
        for _ in range(3):
            env.fake.push_reply(ports.AiTimeout())
        response = await helpers.post_message(env, game, 0, "segunda")
        assert response.status_code == 504
        assert response.json() == helpers.error_body(helpers.MSG_REPLY_TIMEOUT)
        assert 1 <= len(env.fake.reply_calls) - calls <= 3
        assert turn_count(env) == 1
        assert (await helpers.get_conversation(env, game, 0)).json() == before


@pytest.mark.anyio
async def test_s2_ac33_the_hard_limit_cuts_a_slow_turn_with_504_and_frees_the_gate(
    open_api: Any,
):
    async with open_api(hard_limit_s=0.05) as env:
        game = await helpers.make_game(env)
        env.fake.push_reply(helpers.reply_json(game.statement(0)), delay_s=2.0)
        started = time.perf_counter()
        response = await helpers.post_message(env, game, 0, QUESTION)
        assert time.perf_counter() - started < 1.5
        assert response.status_code == 504
        assert response.json() == helpers.error_body(helpers.MSG_REPLY_TIMEOUT)
        assert turn_count(env) == 0
        assert (await helpers.post_message(env, game, 0, QUESTION)).status_code == 201


@pytest.mark.anyio
async def test_s2_ac23_three_invalid_replies_are_502_and_save_nothing(open_api: Any):
    async with open_api() as env:
        game = await helpers.make_game(env)
        before = await play_one_turn(env, game)
        calls = len(env.fake.reply_calls)
        env.fake.push_reply("{ esto no es json")
        env.fake.push_reply(helpers.reply_json(""))
        env.fake.push_reply('{"reply": 5}')
        response = await helpers.post_message(env, game, 0, "segunda")
        assert response.status_code == 502
        assert response.json() == helpers.error_body(helpers.MSG_REPLY_FAILED)
        assert len(env.fake.reply_calls) - calls == 3
        assert turn_count(env) == 1
        assert (await helpers.get_conversation(env, game, 0)).json() == before


@pytest.mark.anyio
async def test_s2_ac23_an_invalid_reply_followed_by_a_valid_one_is_a_201(open_api: Any):
    async with open_api() as env:
        game = await helpers.make_game(env)
        env.fake.push_reply("{ esto no es json")
        response = await helpers.post_message(env, game, 2, QUESTION)
        assert response.status_code == 201
        assert response.json()["suspect_reply"] == game.statement(2)
        assert len(env.fake.reply_calls) == 2
        assert turn_count(env) == 1


@pytest.mark.anyio
@pytest.mark.parametrize("route", ["conversation", "messages"])
async def test_s2_ac15_unexpected_errors_are_a_fixed_500_without_leaks(
    open_api: Any,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    route: str,
):
    caplog.set_level(logging.DEBUG)

    async def boom(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError(f"{SECRET_PATH} {SECRET_SQL} {MARKER}")

    async with open_api() as env:
        game = await helpers.make_game(env)
        method = "get_conversation" if route == "conversation" else "send_message"
        monkeypatch.setattr(env.interrogation, method, boom)
        async with helpers.quiet_client(env.app) as client:
            if route == "conversation":
                path = helpers.conversation_path(game.id, game.suspect_ids[0])
                response = await client.get(path)
            else:
                path = helpers.messages_path(game.id, game.suspect_ids[0])
                response = await client.post(path, json={"message": QUESTION})
    assert response.status_code == 500
    assert response.json() == helpers.error_body(helpers.MSG_INTERNAL)
    assert "application/json" in response.headers["content-type"]
    # S1 handler (approved) logs only the exception TYPE name, never str(exc),
    # exc_info or a traceback: the type name is allowed in the log, not in the body.
    log_allowed = ("RuntimeError",)
    for label, text, allowed in (
        ("response body", response.text, ()),
        ("caplog", caplog.text, log_allowed),
    ):
        found = [v for v in LEAK_TEXTS if v in text and v not in allowed]
        assert not found, f"leaked in {label}: {found}"


# ---------------------------------------------------------------------------
# no edit, no delete, no reset (AC-28)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
@pytest.mark.parametrize("method", ["PUT", "PATCH", "DELETE"])
@pytest.mark.parametrize("route", ["conversation", "messages", "turn", "root"])
async def test_s2_ac28_no_edit_delete_or_reset_operation_exists(
    open_api: Any, method: str, route: str
):
    async with open_api() as env:
        game = await helpers.make_game(env)
        assert (await helpers.post_message(env, game, 0, QUESTION)).status_code == 201
        before = (await helpers.get_conversation(env, game, 0)).json()
        suspect = game.suspect_ids[0]
        path = {
            "conversation": helpers.conversation_path(game.id, suspect),
            "messages": helpers.messages_path(game.id, suspect),
            "turn": f"{helpers.conversation_path(game.id, suspect)}/0",
            "root": f"/api/games/{game.id}/suspects/{suspect}",
        }[route]
        response = await env.client.request(method, path, json={"message": "cambio"})
        assert response.status_code == 404
        assert response.json() == helpers.error_body(helpers.MSG_NOT_FOUND)
        assert (await helpers.get_conversation(env, game, 0)).json() == before
        assert turn_count(env) == 1


@pytest.mark.anyio
async def test_s2_ac28_the_wrong_verb_on_each_new_route_is_a_json_404_not_405(open_api: Any):
    async with open_api() as env:
        game = await helpers.make_game(env)
        suspect = game.suspect_ids[0]
        wrong_post = await env.client.post(
            helpers.conversation_path(game.id, suspect), json={"message": QUESTION}
        )
        wrong_get = await env.client.get(helpers.messages_path(game.id, suspect))
        assert env.fake.reply_calls == []
    for response in (wrong_post, wrong_get):
        assert response.status_code == 404
        assert "application/json" in response.headers["content-type"]
        assert response.json() == helpers.error_body(helpers.MSG_NOT_FOUND)


# ---------------------------------------------------------------------------
# restart and origins (AC-27, AC-40)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s2_ac27_ac26_after_a_restart_the_history_is_kept_and_the_next_turn_uses_it(
    open_api: Any,
):
    first_messages = ["antes del reinicio 1", "antes del reinicio 2"]
    async with open_api() as before:
        game = await helpers.make_game(before)
        for message in first_messages:
            assert (await helpers.post_message(before, game, 0, message)).status_code == 201
        other = await helpers.post_message(before, game, 2, "otro sospechoso")
        assert other.status_code == 201
        stored = (await helpers.get_conversation(before, game, 0)).json()
        db_file = before.db_path

    async with open_api(db_file=db_file, games=0) as after:
        reopened = (await helpers.get_conversation(after, game, 0)).json()
        assert reopened == stored
        assert [t["player_message"] for t in reopened["turns"]] == first_messages
        assert (await helpers.get_conversation(after, game, 1)).json()["turns"] == []
        resumed = await helpers.post_message(after, game, 0, "después del reinicio")
        assert resumed.status_code == 201
        assert resumed.json()["index"] == 2
        assert resumed.json()["turns_remaining"] == 17
        history = after.fake.reply_calls[0].request.history
        assert [h.player for h in history] == first_messages
        assert all(set(h.model_dump()) == {"player"} for h in history)  # S2-D-13: no replies
        assert turn_count(after) == 4


@pytest.mark.anyio
@pytest.mark.parametrize("origin", ["llm", "template"])
async def test_s2_ac40_games_of_either_origin_can_be_interrogated_and_keep_their_origin(
    open_api: Any, origin: str
):
    async with open_api(fallback=origin == "template") as env:
        if origin == "template":
            for _ in range(3):
                env.fake.push_broken_json()
        game = await helpers.make_game(env)
        assert (await env.client.get(f"/api/games/{game.id}")).json()["origin"] == origin
        for index in range(3):
            response = await helpers.post_message(env, game, index, QUESTION)
            assert response.status_code == 201
            assert response.json()["suspect_reply"] == game.statement(index)
        assert (await env.client.get(f"/api/games/{game.id}")).json()["origin"] == origin


# ---------------------------------------------------------------------------
# composition by the lifespan: one gate for both services (plan 4, S2-BR-11)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s2_ac34_lifespan_composition_shares_one_gate_between_both_services(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    import httpx

    config = importlib.import_module("app.config")
    main = importlib.import_module("app.main")
    monkeypatch.setenv("DETECTIVE_DB_PATH", str(tmp_path / "lifespan.sqlite3"))
    monkeypatch.setenv("AI_PROVIDER", "fake")
    monkeypatch.setenv("FAKE_AI_MODE", "valid")
    monkeypatch.setenv("NARRATIVE_FALLBACK", "off")
    monkeypatch.setenv("FRONTEND_DIST", str(tmp_path / "no-dist"))
    application = main.create_app(config.Settings.from_env())  # nothing injected

    async with application.router.lifespan_context(application):
        transport = httpx.ASGITransport(app=application)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            created = await client.post("/api/games", json={"level": "easy"})
            assert created.status_code == 201
            game_id = created.json()["game_id"]
            suspects = (await client.get(f"/api/games/{game_id}")).json()["suspects"]
            suspect_id = suspects[0]["id"]
            conversation = helpers.conversation_path(game_id, suspect_id)
            messages = helpers.messages_path(game_id, suspect_id)

            empty = await client.get(conversation)
            assert empty.status_code == 200
            assert empty.json()["turns"] == []
            first = await client.post(messages, json={"message": QUESTION})
            assert first.status_code == 201
            assert first.json()["index"] == 0

            async with application.state.gate.hold():
                new_game = await client.post("/api/games", json={"level": "easy"})
                new_turn = await client.post(messages, json={"message": QUESTION})
            assert new_game.status_code == 409
            assert new_game.json() == helpers.error_body(helpers.MSG_GENERATION_IN_PROGRESS)
            assert new_turn.status_code == 409
            assert new_turn.json() == helpers.error_body(helpers.MSG_INFERENCE)

            second = await client.post(messages, json={"message": QUESTION})
            assert second.status_code == 201
            assert second.json()["index"] == 1
