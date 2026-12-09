"""Harness and constants of the interrogation API tests (slice 2, task S2-T9).

Imposed composition (plan sections 1, 4 and 6; the developer must provide it):

    app.main.create_app(settings, *, service=None, interrogation=None)
        `service` is a `GameService`, `interrogation` an `InterrogationService`; both receive
        the very same `GenerationGate` instance (S2-BR-11). Without injected services and with
        `AI_PROVIDER=fake`, the lifespan builds both over one repository and one provider, and
        exposes the shared gate as `application.state.gate`.
    InterrogationService(repository=, responder=SuspectAgent(provider=), gate=, clock=,
                         hard_limit_s=) as in `tests/unit/test_interrogation_service.py`.

Routes, DTO and messages are the ones of plan section 6; they are asserted by the tests.
Production modules are imported lazily so that a missing module fails each test on its own.
"""

from __future__ import annotations

import asyncio
import importlib
import itertools
import json
import time
from collections.abc import Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

ENGINE_BASE = 6_284_017_735_190_422_117
NARRATIVE_BASE = 2_917_305_586_240_118_803
TURN_LIMIT = 20
MAX_MESSAGE = 500
MAX_BODY_MESSAGE = 4000

MSG_INVALID_REQUEST = ("INVALID_REQUEST", "Solicitud no válida.")
MSG_INVALID_MESSAGE = (
    "INVALID_MESSAGE",
    "Escribe un mensaje de 1 a 500 caracteres, sin caracteres especiales de control.",
)
MSG_SUSPECT_NOT_FOUND = (
    "SUSPECT_NOT_FOUND",
    "No se encontró la investigación o el sospechoso.",
)
MSG_TURN_LIMIT = (
    "TURN_LIMIT_REACHED",
    "Has alcanzado el máximo de 20 preguntas a este sospechoso. "
    "Su conversación sigue disponible.",
)
MSG_INFERENCE = ("INFERENCE_IN_PROGRESS", "Hay una operación en curso. Espera a que termine.")
MSG_SUSPECT_UNAVAILABLE = (
    "SUSPECT_UNAVAILABLE",
    "El sospechoso no está disponible ahora. Inténtalo de nuevo.",
)
MSG_REPLY_TIMEOUT = ("REPLY_TIMEOUT", "La respuesta tardó demasiado.")
MSG_REPLY_FAILED = (
    "REPLY_FAILED",
    "El sospechoso no pudo responder. Inténtalo de nuevo.",
)
MSG_GENERATION_IN_PROGRESS = (
    "GENERATION_IN_PROGRESS",
    "Ya hay una generación en curso. Espera a que termine.",
)
MSG_NOT_FOUND = ("NOT_FOUND", "Recurso no encontrado.")
MSG_INTERNAL = ("INTERNAL_ERROR", "Se produjo un error interno. Inténtalo de nuevo.")

# Every (status, code, message) the new routes may answer with.
NEW_ROUTE_ERRORS = {
    (422, *MSG_INVALID_REQUEST),
    (422, *MSG_INVALID_MESSAGE),
    (404, *MSG_SUSPECT_NOT_FOUND),
    (409, *MSG_TURN_LIMIT),
    (409, *MSG_INFERENCE),
    (503, *MSG_SUSPECT_UNAVAILABLE),
    (504, *MSG_REPLY_TIMEOUT),
    (502, *MSG_REPLY_FAILED),
    (500, *MSG_INTERNAL),
    (404, *MSG_NOT_FOUND),
}


def error_body(message: tuple[str, str]) -> dict[str, Any]:
    code, text = message
    return {"error": {"code": code, "message": text}}


def seed_pairs(count: int) -> list[int]:
    """`count` (engine seed, narrative seed) pairs, long and unusual, below 2**63."""
    seeds: list[int] = []
    for index in range(count):
        seeds.append(ENGINE_BASE + index * 90_001_000_049)
        seeds.append(NARRATIVE_BASE + index * 110_003_000_059)
    return seeds


def reference_case(seed: int) -> Any:
    models = importlib.import_module("app.domain.models")
    facts_engine = importlib.import_module("app.domain.facts_engine")
    easy = importlib.import_module("app.domain.catalogs.easy_v1")
    engine = facts_engine.CaseFactsEngine(catalog=easy)
    return engine.generate(level=models.Level.EASY, seed=seed)


def reply_json(text: str) -> str:
    """Raw provider content of a well-formed `SuspectReplyDraft`."""
    return json.dumps({"reply": text}, ensure_ascii=False)


async def wait_until(predicate: Callable[[], bool], timeout_s: float = 2.0) -> None:
    deadline = time.perf_counter() + timeout_s
    while not predicate():
        if time.perf_counter() > deadline:
            raise AssertionError("condition not reached in time")
        await asyncio.sleep(0.01)


@dataclass(frozen=True)
class Game:
    """A created game: its public id, the reference canonical case and the public suspect ids."""

    id: str
    case: Any
    suspect_ids: tuple[str, ...]

    def statement(self, index: int) -> str:
        """Declared alibi text of the suspect: the default reply the Fake gives for it."""
        return str(self.case.suspects[index].private.declared_alibi.base_text)


def follow_up() -> str:
    """Default Fake reply once the suspect has history (S2-D-12); a missing constant is Red."""
    module = importlib.import_module("app.ai.fake_provider")
    if not hasattr(module, "FAKE_FOLLOW_UP_REPLY"):
        pytest.fail(
            "fake_provider.FAKE_FOLLOW_UP_REPLY does not exist yet (Red phase)", pytrace=False
        )
    return str(module.FAKE_FOLLOW_UP_REPLY)


def conversation_path(game_id: str, suspect_id: str) -> str:
    return f"/api/games/{game_id}/suspects/{suspect_id}/conversation"


def messages_path(game_id: str, suspect_id: str) -> str:
    return f"/api/games/{game_id}/suspects/{suspect_id}/messages"


async def make_game(env: Any) -> Game:
    """Create a game through the API (the n-th one uses the n-th engine seed of the env)."""
    index = next(env.counter)
    response = await env.client.post("/api/games", json={"level": "easy"})
    assert response.status_code == 201
    game_id = str(response.json()["game_id"])
    public = (await env.client.get(f"/api/games/{game_id}")).json()
    ids = tuple(item["id"] for item in public["suspects"])
    return Game(game_id, reference_case(env.engine_seeds[index]), ids)


async def post_message(env: Any, game: Game, index: int, message: str) -> Any:
    path = messages_path(game.id, game.suspect_ids[index])
    return await env.client.post(path, json={"message": message})


async def get_conversation(env: Any, game: Game, index: int) -> Any:
    return await env.client.get(conversation_path(game.id, game.suspect_ids[index]))


def quiet_client(app: Any) -> Any:
    """Client that turns an unhandled app exception into a response instead of raising."""
    import httpx

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    return httpx.AsyncClient(transport=transport, base_url="http://testserver")


@asynccontextmanager
async def open_api(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    db_file: Path | None = None,
    games: int = 2,
    fake: Any = None,
    fallback: bool = False,
    hard_limit_s: float | None = None,
) -> Any:
    """Real app (create_app) over SQLite, FakeAiProvider and a gate shared by both services.

    Yields a namespace: `client`, `app`, `fake`, `repo`, `db_path`, `settings`, `gate`,
    `games` (GameService), `interrogation` (InterrogationService), `counter`, `engine_seeds`
    and `narrative_seeds` (those that the next `games` creations will draw).
    """
    import httpx

    config = importlib.import_module("app.config")
    main = importlib.import_module("app.main")
    game_service = importlib.import_module("app.domain.game_service")
    interrogation_service = importlib.import_module("app.domain.interrogation_service")
    facts_engine = importlib.import_module("app.domain.facts_engine")
    easy = importlib.import_module("app.domain.catalogs.easy_v1")
    fake_mod = importlib.import_module("app.ai.fake_provider")
    sqlite_mod = importlib.import_module("app.infra.sqlite_repository")
    clock_mod = importlib.import_module("app.infra.system_clock")
    case_writer = importlib.import_module("app.agents.case_writer")
    suspect_agent = importlib.import_module("app.agents.suspect_agent")

    db_path = db_file or tmp_path / f"interrogation-{time.perf_counter_ns()}.sqlite3"
    monkeypatch.setenv("DETECTIVE_DB_PATH", str(db_path))
    monkeypatch.setenv("AI_PROVIDER", "fake")
    monkeypatch.setenv("FAKE_AI_MODE", "valid")
    monkeypatch.setenv("NARRATIVE_FALLBACK", "on" if fallback else "off")
    monkeypatch.setenv("FRONTEND_DIST", str(tmp_path / "no-dist"))
    settings = config.Settings.from_env()

    clock = clock_mod.SystemClock()
    provider = fake or fake_mod.FakeAiProvider(clock=clock, when_empty="valid")
    gate = game_service.GenerationGate()
    repo = sqlite_mod.SqliteCaseRepository(str(db_path))
    seeds = seed_pairs(games)
    feed = iter(seeds)
    games_service = game_service.GameService(
        engine=facts_engine.CaseFactsEngine(catalog=easy),
        writer=case_writer.CaseWriter(provider=provider),
        repository=repo,
        clock=clock,
        fallback_enabled=fallback,
        seed_source=lambda: next(feed),
        gate=gate,
    )
    kwargs: dict[str, Any] = {
        "repository": repo,
        "responder": suspect_agent.SuspectAgent(provider=provider),
        "gate": gate,
        "clock": clock,
    }
    if hard_limit_s is not None:
        kwargs["hard_limit_s"] = hard_limit_s
    interrogation = interrogation_service.InterrogationService(**kwargs)
    application = main.create_app(settings, service=games_service, interrogation=interrogation)
    transport = httpx.ASGITransport(app=application)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield SimpleNamespace(
            client=client,
            app=application,
            fake=provider,
            repo=repo,
            db_path=db_path,
            settings=settings,
            gate=gate,
            games=games_service,
            interrogation=interrogation,
            counter=itertools.count(),
            engine_seeds=seeds[0::2],
            narrative_seeds=seeds[1::2],
        )
