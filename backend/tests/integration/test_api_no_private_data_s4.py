"""S4-T6 (Red): leak scan of the new routes while the games are open (slice 4, B1+B2).

Spec refs: S4-R-8, S4-AC-8, S4-AC-37, S4-NFR (no solution, no private context).
Named `_s4` because `test_api_no_private_data.py` already exists (slices 1 and 2) and is reused
here as `base` (scanners and private-data helpers), as `test_api_no_private_data_s3.py` does.

Three games are played through the list, the notes (every success and error), the hints (the
three given, the limit error), the unknown game, the creation of unavailable levels and the case
file, all without closing any. Every response is scanned for private values (method, motive text,
secrets, alibis, seeds), canonical keys, the real timeline and the theft time.
"""

from __future__ import annotations

import functools
import json
import re
from pathlib import Path
from typing import Any, NamedTuple

import _s4_api_helpers as h
import pytest
import test_api_no_private_data as base

from app.domain.models import normalize_text

GAMES = 3
TIMELINE_RE = re.compile(r"\d{2}:\d{2} — ")
NEVER_KEYS = base.S2_NEVER_PRESENT_KEYS | {"culprit", "culprit_name", "reasoning", "revelation"}
NEW_ROUTE_CODES = {
    "INVALID_NOTE",
    "NOTE_LIMIT_REACHED",
    "NOTE_NOT_FOUND",
    "HINT_LIMIT_REACHED",
    "GAME_NOT_FOUND",
    "INVALID_REQUEST",
    "LEVEL_NOT_AVAILABLE",
    "INVALID_LEVEL",
    "NOT_FOUND",
}


class Exchange(NamedTuple):
    label: str
    game: int | None
    status: int
    text: str
    payload: Any


@pytest.fixture
def open_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    return functools.partial(h.open_s4, tmp_path, monkeypatch)


async def play(open_api: Any) -> tuple[list[Exchange], list[Any], list[int], list[int]]:
    out: list[Exchange] = []

    def rec(label: str, game: int | None, response: Any) -> Any:
        payload = response.json() if response.content else None
        out.append(Exchange(label, game, response.status_code, response.text, payload))
        return response

    async with open_api(games=GAMES) as env:
        c = env.client
        rec("list_empty", None, await c.get("/api/games"))
        rec("level_medium", None, await c.post("/api/games", json={"level": "medium"}))
        rec("level_hard", None, await c.post("/api/games", json={"level": "hard"}))
        rec("level_bad", None, await c.post("/api/games", json={"level": "x"}))
        rec("no_game_notes", None, await c.get(h.notes_path(h.MISSING_ID)))
        rec("no_game_hints", None, await c.post(h.hints_path(h.MISSING_ID)))
        rec("no_game_hints_get", None, await c.get(h.hints_path(h.MISSING_ID)))
        games = []
        for g in range(GAMES):
            game = await h.new_game(env)
            games.append(game)
            rec("case", g, await c.get(f"/api/games/{game.id}"))
            rec("notes_empty", g, await c.get(h.notes_path(game.id)))
            rec("hints_empty", g, await c.get(h.hints_path(game.id)))
            note = rec("note_add", g, await h.add_note(env, game.id, f"mi nota {g}"))
            note_id = note.json()["id"]
            rec("note_edit", g, await c.put(h.notes_path(game.id, note_id), json={"text": "v2"}))
            rec("note_invalid", g, await h.add_note(env, game.id, " "))
            rec("note_body", g, await c.post(h.notes_path(game.id), json={}))
            missing = h.notes_path(game.id, h.MISSING_ID)
            rec("note_missing", g, await c.put(missing, json={"text": "x"}))
            rec("note_list", g, await c.get(h.notes_path(game.id)))
            rec("note_delete", g, await c.delete(h.notes_path(game.id, note_id)))
            rec("note_put_coll", g, await c.put(h.notes_path(game.id), json={"text": "x"}))
            for _ in range(3):
                rec("hint", g, await c.post(h.hints_path(game.id)))
            rec("hint_limit", g, await c.post(h.hints_path(game.id)))
            rec("hints_full", g, await c.get(h.hints_path(game.id)))
            for n in range(h.NOTE_LIMIT):
                await h.add_note(env, game.id, f"n{n}")
            rec("note_limit", g, await h.add_note(env, game.id, "de más"))
            rec("list", g, await c.get("/api/games"))
        refs = [h.iapi.reference_case(seed) for seed in env.engine_seeds]
        seeds = (env.engine_seeds, env.narrative_seeds)
    return out, refs, seeds[0], seeds[1]


@pytest.mark.anyio
async def test_s4_ac8_the_exercise_covers_every_new_route_and_error(open_api: Any):
    out, _, _, _ = await play(open_api)
    labels = [e.label for e in out]
    assert labels.count("hint") == GAMES * 3
    for label in ("note_add", "note_edit", "note_delete", "hint_limit", "note_limit", "list"):
        assert label in labels, label
    codes = {e.payload["error"]["code"] for e in out if e.status >= 400 and e.payload}
    assert NEW_ROUTE_CODES <= codes
    assert all(e.status != 500 for e in out)


@pytest.mark.anyio
async def test_s4_ac8_no_new_response_has_a_private_key(open_api: Any):
    out, _, _, _ = await play(open_api)
    for e in out:
        leaked = NEVER_KEYS.intersection(base.json_keys(e.payload))
        assert not leaked, f"{e.label} (game {e.game}): {sorted(leaked)}"


@pytest.mark.anyio
async def test_s4_ac8_no_new_response_has_a_private_value_or_canonical_key(open_api: Any):
    out, refs, eng, nar = await play(open_api)
    keys = [k for case in refs for k in base.private_keys(case)]
    values = [v for i, case in enumerate(refs) for v in base.private_values(case, eng[i], nar[i])]
    for e in out:
        stripped, _ = base.split_evidence_descriptions(e.payload)
        haystack = normalize_text(json.dumps(stripped, ensure_ascii=False))
        found = [v for v in values if normalize_text(v) in haystack]
        assert not found, f"{e.label} (game {e.game}): {found}"
        base.assert_no_keys(haystack, keys, f"{e.label} (game {e.game})")


@pytest.mark.anyio
async def test_s4_ac8_the_theft_time_and_the_real_timeline_never_appear(open_api: Any):
    out, refs, _, _ = await play(open_api)
    for e in out:
        assert not TIMELINE_RE.search(e.text), e.label
        if e.game is None or e.label == "case":
            continue  # the case file shows only the discovery time, tested in S1
        assert base.theft_time(refs[e.game]) not in e.text, f"{e.label} (game {e.game})"


@pytest.mark.anyio
async def test_s4_ac37_the_list_of_open_games_never_carries_a_result(open_api: Any):
    out, _, _, _ = await play(open_api)
    for e in (x for x in out if x.label in ("list", "list_empty")):
        for row in e.payload:
            assert set(row) == h.SUMMARY_KEYS
            assert row["verdict"] is None
            assert row["score"] is None
            assert row["closed"] is False


@pytest.mark.anyio
async def test_s4_ac8_every_new_error_has_the_fixed_shape_without_echo(open_api: Any):
    out, _, _, _ = await play(open_api)
    for e in out:
        if e.status < 400:
            continue
        assert set(e.payload) == {"error"}, e.label
        assert set(e.payload["error"]) == {"code", "message"}, e.label
