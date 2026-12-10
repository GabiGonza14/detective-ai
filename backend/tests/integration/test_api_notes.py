"""S4-T6 (Red): notes API (B1).

Spec refs: S4-R-1..R-6, R-30; S4-BR-9; S4-AC-1..6, 12, 32 (plan sections 3.2 and 3.4).

Routes: `GET|POST /api/games/{id}/notes`, `PUT|DELETE /api/games/{id}/notes/{note_id}`.
DTO: `NoteDto{id, text, created_at, updated_at}`, `NotesDto{notes, limit: 50}`; the POST answers
201, the PUT 200 and the DELETE 204 without a body. The order of the checks is the one of
`NoteService`: body (422 `INVALID_REQUEST`), text (422 `INVALID_NOTE`), game (404), note of that
game (404 `NOTE_NOT_FOUND`), closed (409 `GAME_CLOSED`), limit (409 `NOTE_LIMIT_REACHED`).

No network and no model: real app over SQLite and the Fake provider. Red-phase note: the
composition (`create_app(..., notes=)`) does not exist yet, so every test fails on its own.
"""

from __future__ import annotations

import functools
import logging
import uuid
from pathlib import Path
from typing import Any

import _accusation_api_helpers as aapi
import _s4_api_helpers as h
import pytest

MARKER = "ZZ_NOTA_PRIVADA_58213"
NOTE = "Sospecho de quien tenía la llave."


@pytest.fixture
def open_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    return functools.partial(h.open_s4, tmp_path, monkeypatch)


async def note_ids(env: Any, game_id: str) -> list[str]:
    body = (await env.client.get(h.notes_path(game_id))).json()
    return [item["id"] for item in body["notes"]]


# ---------------------------------------------------------------------------
# AC-1: add and list
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac1_a_new_game_has_no_notes_and_the_limit_is_50(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        response = await env.client.get(h.notes_path(game.id))
    assert response.status_code == 200
    assert response.json() == {"notes": [], "limit": 50}


@pytest.mark.anyio
async def test_s4_ac1_posting_a_note_returns_201_with_the_note_dto(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        response = await h.add_note(env, game.id, NOTE)
    assert response.status_code == 201
    assert "application/json" in response.headers["content-type"]
    note = response.json()
    assert set(note) == h.NOTE_KEYS
    assert str(uuid.UUID(note["id"])) == note["id"]
    assert note["text"] == NOTE
    assert note["created_at"] == note["updated_at"]


@pytest.mark.anyio
async def test_s4_ac1_notes_are_listed_in_creation_order_and_survive_a_reload(open_api: Any):
    texts = ["primera", "segunda", "tercera"]
    async with open_api() as env:
        game = await h.new_game(env)
        created = [(await h.add_note(env, game.id, t)).json() for t in texts]
        first = await env.client.get(h.notes_path(game.id))
        second = await env.client.get(h.notes_path(game.id))
    assert first.status_code == 200
    body = first.json()
    assert set(body) == h.NOTES_KEYS
    assert body["limit"] == 50
    assert [n["text"] for n in body["notes"]] == texts
    assert body["notes"] == created
    assert second.json() == body


@pytest.mark.anyio
async def test_s4_ac1_the_text_is_trimmed_before_it_is_stored(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        response = await h.add_note(env, game.id, f"   {NOTE}  \n")
        listed = await env.client.get(h.notes_path(game.id))
    assert response.status_code == 201
    assert response.json()["text"] == NOTE
    assert listed.json()["notes"][0]["text"] == NOTE


@pytest.mark.anyio
async def test_s4_ac12_ac1_notes_persist_after_the_app_is_reopened(
    open_api: Any, tmp_path: Path
):
    db_file = tmp_path / "persist.sqlite3"
    async with open_api(db_file=db_file) as env:
        game = await h.new_game(env)
        created = (await h.add_note(env, game.id, NOTE)).json()
    async with open_api(db_file=db_file) as env:
        response = await env.client.get(h.notes_path(game.id))
    assert response.status_code == 200
    assert response.json() == {"notes": [created], "limit": 50}


# ---------------------------------------------------------------------------
# AC-2: edit and delete change only that note
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac2_editing_a_note_changes_only_that_note(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        notes = [(await h.add_note(env, game.id, t)).json() for t in ("uno", "dos", "tres")]
        target = notes[1]
        response = await env.client.put(
            h.notes_path(game.id, target["id"]), json={"text": "  dos corregida "}
        )
        listed = (await env.client.get(h.notes_path(game.id))).json()["notes"]
    assert response.status_code == 200
    edited = response.json()
    assert set(edited) == h.NOTE_KEYS
    assert edited["id"] == target["id"]
    assert edited["text"] == "dos corregida"
    assert edited["created_at"] == target["created_at"]
    assert edited["updated_at"] >= target["updated_at"]
    assert listed == [notes[0], edited, notes[2]]


@pytest.mark.anyio
async def test_s4_ac2_deleting_a_note_returns_204_and_leaves_the_others(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        notes = [(await h.add_note(env, game.id, t)).json() for t in ("uno", "dos", "tres")]
        response = await env.client.delete(h.notes_path(game.id, notes[0]["id"]))
        listed = (await env.client.get(h.notes_path(game.id))).json()["notes"]
    assert response.status_code == 204
    assert response.content == b""
    assert listed == notes[1:]


@pytest.mark.anyio
async def test_s4_ac2_a_deleted_note_cannot_be_edited_or_deleted_again(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        note = (await h.add_note(env, game.id, NOTE)).json()
        path = h.notes_path(game.id, note["id"])
        assert (await env.client.delete(path)).status_code == 204
        edit = await env.client.put(path, json={"text": "otra"})
        again = await env.client.delete(path)
    for response in (edit, again):
        assert response.status_code == 404
        assert response.json() == h.error_body(h.MSG_NOTE_NOT_FOUND)


# ---------------------------------------------------------------------------
# AC-3: invalid text, body and limit
# ---------------------------------------------------------------------------
INVALID_TEXTS = [
    pytest.param("", id="empty"),
    pytest.param("   \n\t ", id="blank"),
    pytest.param("a" * 501, id="501-chars"),
    pytest.param("a" * 4000, id="4000-chars"),
    pytest.param("nota\x00oculta", id="nul"),
    pytest.param("nota\x07oculta", id="bell"),
]


@pytest.mark.anyio
@pytest.mark.parametrize("text", INVALID_TEXTS)
async def test_s4_ac3_an_invalid_text_is_rejected_and_nothing_is_stored(
    open_api: Any, text: str
):
    async with open_api() as env:
        game = await h.new_game(env)
        response = await h.add_note(env, game.id, text)
        count = aapi.count_rows(env, "game_notes")
    assert response.status_code == 422
    assert response.json() == h.error_body(h.MSG_INVALID_NOTE)
    assert count == 0


@pytest.mark.anyio
@pytest.mark.parametrize("text", INVALID_TEXTS)
async def test_s4_ac3_an_invalid_edit_is_rejected_and_the_note_is_unchanged(
    open_api: Any, text: str
):
    async with open_api() as env:
        game = await h.new_game(env)
        note = (await h.add_note(env, game.id, NOTE)).json()
        response = await env.client.put(h.notes_path(game.id, note["id"]), json={"text": text})
        listed = (await env.client.get(h.notes_path(game.id))).json()["notes"]
    assert response.status_code == 422
    assert response.json() == h.error_body(h.MSG_INVALID_NOTE)
    assert listed == [note]


@pytest.mark.anyio
async def test_s4_ac3_a_note_of_exactly_500_characters_is_accepted(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        response = await h.add_note(env, game.id, "n" * 500)
    assert response.status_code == 201
    assert response.json()["text"] == "n" * 500


@pytest.mark.anyio
async def test_s4_ac3_the_rejected_text_is_never_echoed(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        response = await h.add_note(env, game.id, MARKER * 40)
    assert response.status_code == 422
    assert MARKER not in response.text


@pytest.mark.anyio
@pytest.mark.parametrize(
    "raw",
    [
        f"{{not json {MARKER}".encode(),
        b"{}",
        b"[]",
        b'{"text": 5}',
        b'{"text": null}',
    ],
    ids=["not-json", "missing-text", "not-an-object", "not-a-string", "null"],
)
async def test_s4_ac3_malformed_bodies_are_invalid_request_without_echo(
    open_api: Any, raw: bytes
):
    headers = {"content-type": "application/json"}
    async with open_api() as env:
        game = await h.new_game(env)
        post = await env.client.post(h.notes_path(game.id), content=raw, headers=headers)
        note = (await h.add_note(env, game.id, NOTE)).json()
        put = await env.client.put(h.notes_path(game.id, note["id"]), content=raw, headers=headers)
        count = aapi.count_rows(env, "game_notes")
    for response in (post, put):
        assert response.status_code == 422
        assert response.json() == h.error_body(h.MSG_INVALID_REQUEST)
        assert MARKER not in response.text
    assert count == 1


@pytest.mark.anyio
async def test_s4_ac3_a_body_text_over_4000_characters_is_invalid_request(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        response = await h.add_note(env, game.id, "a" * 4001)
        count = aapi.count_rows(env, "game_notes")
    assert response.status_code == 422
    assert response.json() == h.error_body(h.MSG_INVALID_REQUEST)
    assert count == 0


@pytest.mark.anyio
async def test_s4_ac3_the_51st_note_is_rejected_with_the_limit_error(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        for n in range(h.NOTE_LIMIT):
            assert (await h.add_note(env, game.id, f"nota {n}")).status_code == 201
        response = await h.add_note(env, game.id, "nota 51")
        listed = (await env.client.get(h.notes_path(game.id))).json()["notes"]
        count = aapi.count_rows(env, "game_notes")
    assert response.status_code == 409
    assert response.json() == h.error_body(h.MSG_NOTE_LIMIT)
    assert len(listed) == 50
    assert count == 50


@pytest.mark.anyio
async def test_s4_ac3_deleting_a_note_frees_a_slot_at_the_limit(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        first = (await h.add_note(env, game.id, "nota 0")).json()
        for n in range(1, h.NOTE_LIMIT):
            await h.add_note(env, game.id, f"nota {n}")
        assert (await h.add_note(env, game.id, "de más")).status_code == 409
        assert (await env.client.delete(h.notes_path(game.id, first["id"]))).status_code == 204
        response = await h.add_note(env, game.id, "de más")
    assert response.status_code == 201


@pytest.mark.anyio
async def test_s4_ac3_editing_at_the_limit_is_allowed(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        first = (await h.add_note(env, game.id, "nota 0")).json()
        for n in range(1, h.NOTE_LIMIT):
            await h.add_note(env, game.id, f"nota {n}")
        response = await env.client.put(h.notes_path(game.id, first["id"]), json={"text": "ok"})
    assert response.status_code == 200
    assert response.json()["text"] == "ok"


@pytest.mark.anyio
async def test_s4_ac3_the_text_is_checked_before_the_game_and_before_the_closing(
    open_api: Any,
):
    async with open_api() as env:
        unknown = await h.add_note(env, h.MISSING_ID, "")
        game = await h.new_game(env)
        await h.close_by_accusation(env, game)
        closed = await h.add_note(env, game.id, "   ")
    for response in (unknown, closed):
        assert response.status_code == 422
        assert response.json() == h.error_body(h.MSG_INVALID_NOTE)


# ---------------------------------------------------------------------------
# AC-4: isolation between games
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac4_each_game_shows_only_its_own_notes(open_api: Any):
    async with open_api() as env:
        one = await h.new_game(env)
        two = await h.new_game(env)
        await h.add_note(env, one.id, "de la uno")
        await h.add_note(env, two.id, "de la dos")
        await h.add_note(env, two.id, "otra de la dos")
        first = (await env.client.get(h.notes_path(one.id))).json()
        second = (await env.client.get(h.notes_path(two.id))).json()
    assert [n["text"] for n in first["notes"]] == ["de la uno"]
    assert [n["text"] for n in second["notes"]] == ["de la dos", "otra de la dos"]


@pytest.mark.anyio
async def test_s4_ac4_a_note_cannot_be_edited_or_deleted_through_another_game(open_api: Any):
    async with open_api() as env:
        one = await h.new_game(env)
        two = await h.new_game(env)
        note = (await h.add_note(env, one.id, NOTE)).json()
        edit = await env.client.put(h.notes_path(two.id, note["id"]), json={"text": "robada"})
        delete = await env.client.delete(h.notes_path(two.id, note["id"]))
        listed = (await env.client.get(h.notes_path(one.id))).json()["notes"]
    for response in (edit, delete):
        assert response.status_code == 404
        assert response.json() == h.error_body(h.MSG_NOTE_NOT_FOUND)
    assert listed == [note]


@pytest.mark.anyio
async def test_s4_ac4_the_limit_is_per_game(open_api: Any):
    async with open_api() as env:
        one = await h.new_game(env)
        two = await h.new_game(env)
        for n in range(h.NOTE_LIMIT):
            await h.add_note(env, one.id, f"nota {n}")
        response = await h.add_note(env, two.id, "primera de la dos")
    assert response.status_code == 201


# ---------------------------------------------------------------------------
# AC-5: closed game (read only)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac5_a_closed_game_shows_its_notes_and_rejects_every_write(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        note = (await h.add_note(env, game.id, NOTE)).json()
        await h.close_by_accusation(env, game)
        listed = await env.client.get(h.notes_path(game.id))
        post = await h.add_note(env, game.id, "tarde")
        put = await env.client.put(h.notes_path(game.id, note["id"]), json={"text": "tarde"})
        delete = await env.client.delete(h.notes_path(game.id, note["id"]))
        after = (await env.client.get(h.notes_path(game.id))).json()
        count = aapi.count_rows(env, "game_notes")
    assert listed.status_code == 200
    assert listed.json() == {"notes": [note], "limit": 50}
    for response in (post, put, delete):
        assert response.status_code == 409
        assert response.json() == h.error_body(h.MSG_GAME_CLOSED)
    assert after == {"notes": [note], "limit": 50}
    assert count == 1


@pytest.mark.anyio
async def test_s4_ac5_closed_wins_over_the_limit_and_the_note_must_belong_to_the_game(
    open_api: Any,
):
    async with open_api() as env:
        game = await h.new_game(env)
        for n in range(h.NOTE_LIMIT):
            await h.add_note(env, game.id, f"nota {n}")
        await h.close_by_accusation(env, game)
        full_and_closed = await h.add_note(env, game.id, "otra")
        unknown_note = await env.client.put(
            h.notes_path(game.id, h.MISSING_ID), json={"text": "x"}
        )
        unknown_delete = await env.client.delete(h.notes_path(game.id, h.MISSING_ID))
    assert full_and_closed.status_code == 409
    assert full_and_closed.json() == h.error_body(h.MSG_GAME_CLOSED)
    for response in (unknown_note, unknown_delete):
        assert response.status_code == 404
        assert response.json() == h.error_body(h.MSG_NOTE_NOT_FOUND)


# ---------------------------------------------------------------------------
# AC-32: unknown game and note, bad ids, undefined methods
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac32_an_unknown_game_is_not_found_on_every_note_route(open_api: Any):
    async with open_api() as env:
        responses = [
            await env.client.get(h.notes_path(h.MISSING_ID)),
            await h.add_note(env, h.MISSING_ID, NOTE),
            await env.client.put(h.notes_path(h.MISSING_ID, h.MISSING_ID), json={"text": NOTE}),
            await env.client.delete(h.notes_path(h.MISSING_ID, h.MISSING_ID)),
        ]
        calls = (env.fake.calls, env.fake.reply_calls, env.fake.feedback_calls)
    for response in responses:
        assert response.status_code == 404
        assert response.json() == h.error_body(h.MSG_NO_GAME)
    assert calls == ([], [], [])


@pytest.mark.anyio
async def test_s4_ac32_an_unknown_note_of_an_existing_game_is_note_not_found(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        put = await env.client.put(h.notes_path(game.id, h.MISSING_ID), json={"text": NOTE})
        delete = await env.client.delete(h.notes_path(game.id, h.MISSING_ID))
    for response in (put, delete):
        assert response.status_code == 404
        assert response.json() == h.error_body(h.MSG_NOTE_NOT_FOUND)


@pytest.mark.anyio
async def test_s4_ac32_invalid_uuids_are_invalid_request_without_echo(open_api: Any):
    bad = f"{MARKER}-no-es-uuid"
    async with open_api() as env:
        game = await h.new_game(env)
        note = (await h.add_note(env, game.id, NOTE)).json()
        calls = [
            ("GET", h.notes_path(bad), None),
            ("POST", h.notes_path(bad), {"text": NOTE}),
            ("PUT", h.notes_path(bad, note["id"]), {"text": NOTE}),
            ("PUT", h.notes_path(game.id, bad), {"text": NOTE}),
            ("DELETE", h.notes_path(bad, note["id"]), None),
            ("DELETE", h.notes_path(game.id, bad), None),
        ]
        for method, path, body in calls:
            response = await env.client.request(method, path, json=body)
            assert response.status_code == 422, (method, path)
            assert response.json() == h.error_body(h.MSG_INVALID_REQUEST), (method, path)
            assert MARKER not in response.text, (method, path)
        listed = (await env.client.get(h.notes_path(game.id))).json()["notes"]
    assert listed == [note]


@pytest.mark.anyio
async def test_s4_ac32_undefined_methods_keep_the_json_404(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        note = (await h.add_note(env, game.id, NOTE)).json()
        responses = [
            await env.client.put(h.notes_path(game.id), json={"text": NOTE}),
            await env.client.delete(h.notes_path(game.id)),
            await env.client.get(h.notes_path(game.id, note["id"])),
            await env.client.post(h.notes_path(game.id, note["id"]), json={"text": NOTE}),
            await env.client.patch(h.notes_path(game.id, note["id"]), json={"text": NOTE}),
        ]
        listed = (await env.client.get(h.notes_path(game.id))).json()["notes"]
    for response in responses:
        assert response.status_code == 404
        assert response.json() == h.error_body(h.MSG_NOT_FOUND)
    assert listed == [note]


# ---------------------------------------------------------------------------
# AC-6 and R-11: no AI, no gate, no text in logs
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac6_notes_never_reach_the_ai_provider(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        before = (len(env.fake.calls), len(env.fake.reply_calls), len(env.fake.feedback_calls))
        note = (await h.add_note(env, game.id, f"{NOTE} {MARKER}")).json()
        await env.client.put(h.notes_path(game.id, note["id"]), json={"text": f"{MARKER} v2"})
        await env.client.get(h.notes_path(game.id))
        await env.client.post(h.hints_path(game.id))
        await env.client.delete(h.notes_path(game.id, note["id"]))
        await h.add_note(env, game.id, MARKER)
        requests = [*env.fake.calls, *env.fake.reply_calls, *env.fake.feedback_calls]
        after = (len(env.fake.calls), len(env.fake.reply_calls), len(env.fake.feedback_calls))
    assert after == before  # not a single request after the game was created
    assert not [call for call in requests if MARKER in repr(call)]


@pytest.mark.anyio
async def test_s4_ac6_the_note_routes_do_not_take_the_generation_gate(open_api: Any):
    async with open_api() as env:
        game = await h.new_game(env)
        async with env.gate.hold():
            created = await h.add_note(env, game.id, NOTE)
            listed = await env.client.get(h.notes_path(game.id))
            edited = await env.client.put(
                h.notes_path(game.id, created.json()["id"]), json={"text": "otra"}
            )
            deleted = await env.client.delete(h.notes_path(game.id, created.json()["id"]))
    assert (created.status_code, listed.status_code) == (201, 200)
    assert (edited.status_code, deleted.status_code) == (200, 204)


@pytest.mark.anyio
@pytest.mark.parametrize("log_level", [logging.INFO, logging.DEBUG], ids=["info", "debug"])
async def test_s4_ac6_logs_of_the_note_routes_never_carry_the_text(
    log_level: int, caplog: pytest.LogCaptureFixture, open_api: Any
):
    caplog.set_level(log_level)
    async with open_api() as env:
        game = await h.new_game(env)
        note = (await h.add_note(env, game.id, f"{MARKER} uno")).json()
        await env.client.put(h.notes_path(game.id, note["id"]), json={"text": f"{MARKER} dos"})
        await h.add_note(env, game.id, MARKER * 200)  # rejected: too long
        await env.client.delete(h.notes_path(game.id, note["id"]))
    server = [
        r for r in caplog.records if r.name != "httpx" and not r.name.startswith("httpx.")
    ]
    text = "\n".join(caplog.handler.format(r) for r in server)
    assert MARKER not in text
    assert not [r for r in server if r.exc_info]
