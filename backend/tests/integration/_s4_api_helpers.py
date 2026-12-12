"""Harness and constants of the slice 4 API tests (S4-T6, B1+B2).

Imposed composition (plan sections 3.4 and 4.4; the developer must provide it):

    app.main.create_app(settings, *, service=None, interrogation=None, accusation=None,
                        notes=None, hints=None)
        `notes` is a `NoteService`, `hints` a `HintService` (module `app.domain.hint_service`).
        Neither takes the generation gate. Without injected services and with `AI_PROVIDER=fake`,
        the lifespan builds them over the same repository.
    NoteService(repository=)   HintService(repository=)   (as in their unit tests)

Routes, DTO and fixed messages are the ones of plan sections 3.4 and 4.4. Production modules are
imported lazily so that a missing module fails each test on its own.
"""

from __future__ import annotations

import importlib
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import _accusation_api_helpers as aapi
import _interrogation_api_helpers as iapi
import pytest

UNIT_DIR = Path(__file__).resolve().parents[1] / "unit"

MSG_INVALID_NOTE = (
    "INVALID_NOTE",
    "Escribe una nota de 1 a 500 caracteres, sin caracteres especiales de control.",
)
MSG_NOTE_LIMIT = (
    "NOTE_LIMIT_REACHED",
    "Has alcanzado el máximo de 50 notas en esta investigación.",
)
MSG_NOTE_NOT_FOUND = ("NOTE_NOT_FOUND", "No se encontró la nota.")
MSG_HINT_LIMIT = ("HINT_LIMIT_REACHED", "No quedan pistas en esta investigación.")
MSG_NO_USEFUL_HINT = (
    "NO_USEFUL_HINT",
    "Ahora no hay ninguna pista nueva. Repasa tus notas y las evidencias.",
)
MSG_GAME_CLOSED = aapi.MSG_GAME_CLOSED
MSG_NO_GAME = aapi.MSG_NO_GAME
MSG_INVALID_REQUEST = iapi.MSG_INVALID_REQUEST
MSG_NOT_FOUND = iapi.MSG_NOT_FOUND

NOTE_KEYS = {"id", "text", "created_at", "updated_at"}
NOTES_KEYS = {"notes", "limit"}
SUMMARY_KEYS = {
    "game_id",
    "title",
    "level",
    "created_at",
    "closed",
    "verdict",
    "score",
    "hints_used",
}
HINTS_KEYS = {"hints", "limit", "remaining"}
HINT_KEYS = {"index", "text"}
HINT_CREATED_KEYS = {"index", "text", "remaining"}
EASY_HINT_LIMIT = 3
NOTE_LIMIT = 50
MISSING_ID = "00000000-0000-4000-8000-000000000000"


def simulate_unimplemented_hard(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make `hard` a valid level that is not implemented (S4-T18, plan 6.8).

    `IMPLEMENTED_LEVELS` is imported by name in `app.domain.game_service` (defense in depth at
    creation) and in `app.api.routes`, where it is consumed once at import time to build `LEVELS`
    (`GET /api/levels`) and `_UNAVAILABLE_IDS` (the 422 check of `POST /api/games`). All four
    bindings are replaced, so the simulation holds even if the route stops using the derived ones.
    """
    level = importlib.import_module("app.domain.models").Level
    routes = importlib.import_module("app.api.routes")
    implemented = frozenset({level.EASY, level.MEDIUM})
    levels = [
        routes.LevelDto(id=dto.id, label=dto.label, available=level(dto.id) in implemented)
        for dto in routes.LEVELS
    ]
    monkeypatch.setattr("app.domain.game_service.IMPLEMENTED_LEVELS", implemented)
    monkeypatch.setattr("app.api.routes.IMPLEMENTED_LEVELS", implemented)
    monkeypatch.setattr("app.api.routes.LEVELS", levels)
    monkeypatch.setattr(
        "app.api.routes._UNAVAILABLE_IDS",
        frozenset(dto.id for dto in levels if not dto.available),
    )


def unit_helpers() -> Any:
    """`tests/unit/_s4_helpers.py` (old databases and closed games, shared with the repo tests)."""
    if str(UNIT_DIR) not in sys.path:
        sys.path.append(str(UNIT_DIR))
    return importlib.import_module("_s4_helpers")


def error_body(message: tuple[str, str]) -> dict[str, Any]:
    return iapi.error_body(message)


def notes_path(game_id: str, note_id: str | None = None) -> str:
    base = f"/api/games/{game_id}/notes"
    return base if note_id is None else f"{base}/{note_id}"


def hints_path(game_id: str) -> str:
    return f"/api/games/{game_id}/hints"


@asynccontextmanager
async def open_s4(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    db_file: Path | None = None,
    games: int = 3,
    fake: Any = None,
) -> Any:
    """Real app over SQLite and FakeAiProvider with the five services and one gate.

    Yields the namespace of `aapi.open_api` plus `notes` and `hints`.
    """
    import httpx

    main = importlib.import_module("app.main")
    note_service = importlib.import_module("app.domain.note_service")
    hint_service = importlib.import_module("app.domain.hint_service")

    async with aapi.open_api(
        tmp_path, monkeypatch, db_file=db_file, games=games, fake=fake
    ) as env:
        # Same repository, gate and services as the S3 harness; the app is rebuilt with the two
        # slice 4 services (neither takes the gate).
        env.notes = note_service.NoteService(repository=env.repo)
        env.hints = hint_service.HintService(repository=env.repo)
        env.app = main.create_app(
            env.settings,
            service=env.games,
            interrogation=env.interrogation,
            accusation=env.accusation,
            notes=env.notes,
            hints=env.hints,
        )
        transport = httpx.ASGITransport(app=env.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            env.client = client
            yield env


async def new_game(env: Any) -> Any:
    """Create a game through the API (`iapi.Game`: id, reference case, suspect ids)."""
    return await iapi.make_game(env)


async def add_note(env: Any, game_id: str, text: str) -> Any:
    return await env.client.post(notes_path(game_id), json={"text": text})


async def close_by_accusation(env: Any, game: Any) -> Any:
    """Inspect everything and file the right accusation through the API; returns the 201."""
    ids = aapi.db_ids(env.repo, game)
    for location_id in ids.locations.values():
        done = await env.client.post(aapi.inspection_path(game.id, location_id))
        assert done.status_code == 200, done.text
    inv = aapi.Investigation(game, ids)
    posted = await aapi.post_accusation(env, inv)
    assert posted.status_code == 201, posted.text
    return posted


async def request_hints(env: Any, game_id: str, count: int) -> list[Any]:
    out = []
    for _ in range(count):
        response = await env.client.post(hints_path(game_id))
        assert response.status_code == 201, response.text
        out.append(response.json())
    return out
