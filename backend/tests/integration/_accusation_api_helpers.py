"""Harness and constants of the accusation API tests (slice 3, task S3-T5).

Imposed composition (plan sections 1, 4 and 6; the developer must provide it):

    app.main.create_app(settings, *, service=None, interrogation=None, accusation=None)
        `accusation` is an `AccusationService`; the three services receive the very same
        `GenerationGate` instance. Without injected services and with `AI_PROVIDER=fake`, the
        lifespan builds the three over one repository and one provider, and exposes the shared
        gate as `application.state.gate` (as in slice 2).
    AccusationService(repository=, gate=) as in `tests/unit/test_accusation_service.py`.

Routes, DTO and fixed messages are the ones of plan section 6; the tests assert them.
Production modules are imported lazily so that a missing module fails each test on its own.
The helpers of `tests/unit` (`_accusation_helpers`) are shared through `unit_helpers()`.
"""

from __future__ import annotations

import importlib
import itertools
import sqlite3
import sys
import time
from collections.abc import Iterable
from contextlib import asynccontextmanager, closing
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import _interrogation_api_helpers as iapi
import pytest

UNIT_DIR = Path(__file__).resolve().parents[1] / "unit"
REASONING = "La cámara me lo muestra en el lugar del robo y su coartada no encaja."

MSG_NO_GAME = ("GAME_NOT_FOUND", "No se encontró la investigación.")
MSG_INVALID_ACCUSATION = (
    "INVALID_ACCUSATION",
    "Revisa la acusación: elige un sospechoso, un motivo y de 1 a 5 evidencias descubiertas, "
    "y explica tu razonamiento (máximo 1.000 caracteres, sin caracteres de control).",
)
MSG_GAME_CLOSED = (
    "GAME_CLOSED",
    "La investigación está cerrada: ya presentaste tu acusación. Consulta el resultado.",
)
MSG_GAME_NOT_CLOSED = ("GAME_NOT_CLOSED", "Todavía no has presentado tu acusación.")
RESULT_KEYS = {
    "verdict",
    "score",
    "culprit",
    "motive",
    "evidence",
    "accusation",
    "feedback",
    "solution",
}
SOLUTION_KEYS = {"culprit_name", "method", "motive", "theft_time", "timeline"}
# Every (status, code, message) the accusation routes and the closing may answer with.
S3_ROUTE_ERRORS = {
    (422, *iapi.MSG_INVALID_REQUEST),
    (422, *MSG_INVALID_ACCUSATION),
    (404, *MSG_NO_GAME),
    (409, *MSG_GAME_CLOSED),
    (409, *MSG_GAME_NOT_CLOSED),
    (409, *iapi.MSG_INFERENCE),
    (404, *iapi.MSG_NOT_FOUND),
    (500, *iapi.MSG_INTERNAL),
}


def unit_helpers() -> Any:
    """`tests/unit/_accusation_helpers.py` (shared with the unit and repository tests)."""
    if str(UNIT_DIR) not in sys.path:
        sys.path.append(str(UNIT_DIR))
    return importlib.import_module("_accusation_helpers")


def accusation_path(game_id: str) -> str:
    return f"/api/games/{game_id}/accusation"


def inspection_path(game_id: str, location_id: str) -> str:
    return f"/api/games/{game_id}/locations/{location_id}/inspection"


@dataclass(frozen=True)
class Investigation:
    """A game created through the API: `game` (iapi.Game) and the public ids by canonical key."""

    game: Any
    ids: SimpleNamespace

    @property
    def id(self) -> str:
        return str(self.game.id)

    @property
    def case(self) -> Any:
        return self.game.case


def db_ids(repo: Any, game: Any) -> SimpleNamespace:
    """Canonical key -> public id (every evidence, discovered or not), read through the repo."""
    basis = repo.load_evaluation_basis(game.id)
    assert basis is not None
    return SimpleNamespace(
        suspects={s.key: s.id for s in basis.suspects},
        locations={loc.key: loc.id for loc in basis.locations},
        evidence={
            fact.key: item.id
            for fact, item in zip(game.case.evidence, basis.evidence, strict=True)
        },
    )


async def open_investigation(env: Any, *, inspect: Iterable[str] | None = None) -> Investigation:
    """Create a game and inspect the given locations (canonical keys; all by default)."""
    game = await iapi.make_game(env)
    ids = db_ids(env.repo, game)
    keys = list(ids.locations) if inspect is None else list(inspect)
    for key in keys:
        response = await env.client.post(inspection_path(game.id, ids.locations[key]))
        assert response.status_code == 200, response.text
    return Investigation(game, ids)


def accusation_body(
    inv: Investigation,
    *,
    accused: str | None = None,
    motive_id: str | None = None,
    evidence: Iterable[str] | None = None,
    reasoning: str = REASONING,
) -> dict[str, Any]:
    """JSON body; defaults: the culprit, the real motive and the 3 pertinent evidences."""
    case = inv.case
    keys = unit_helpers().pertinent_keys(case) if evidence is None else list(evidence)
    return {
        "suspect_id": inv.ids.suspects[accused or case.solution.culprit_key],
        "motive_id": motive_id or case.solution.motive_id,
        "evidence_ids": [inv.ids.evidence[key] for key in keys],
        "reasoning": reasoning,
    }


async def post_accusation(env: Any, inv: Investigation, **kwargs: Any) -> Any:
    return await env.client.post(accusation_path(inv.id), json=accusation_body(inv, **kwargs))


async def get_result(env: Any, game_id: str) -> Any:
    return await env.client.get(accusation_path(game_id))


def count_rows(env: Any, table: str) -> int:
    with closing(sqlite3.connect(str(env.db_path))) as conn:
        return int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])


def set_fake_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, db_path: Path | None = None
) -> Any:
    """Environment of the fake provider and the resulting `Settings`."""
    config = importlib.import_module("app.config")
    path = db_path or tmp_path / f"accusation-{time.perf_counter_ns()}.sqlite3"
    monkeypatch.setenv("DETECTIVE_DB_PATH", str(path))
    monkeypatch.setenv("AI_PROVIDER", "fake")
    monkeypatch.setenv("FAKE_AI_MODE", "valid")
    monkeypatch.setenv("NARRATIVE_FALLBACK", "off")
    monkeypatch.setenv("FRONTEND_DIST", str(tmp_path / "no-dist"))
    return config.Settings.from_env()


@asynccontextmanager
async def open_api(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    db_file: Path | None = None,
    games: int = 2,
    fake: Any = None,
    repository_factory: Any = None,
) -> Any:
    """Real app (create_app) over SQLite and FakeAiProvider; one gate shared by 3 services.

    `repository_factory(real_repo)` wraps the repository the services use (`service_repo`);
    `repo` stays the real one.

    Yields a namespace: `client`, `app`, `fake`, `repo`, `db_path`, `settings`, `gate`,
    `games` (GameService), `interrogation`, `accusation` (AccusationService), `counter`,
    `engine_seeds` and `narrative_seeds` (those that the next `games` creations will draw).
    """
    import httpx

    main = importlib.import_module("app.main")
    game_service = importlib.import_module("app.domain.game_service")
    interrogation_service = importlib.import_module("app.domain.interrogation_service")
    accusation_service = importlib.import_module("app.domain.accusation_service")
    facts_engine = importlib.import_module("app.domain.facts_engine")
    easy = importlib.import_module("app.domain.catalogs.easy_v1")
    fake_mod = importlib.import_module("app.ai.fake_provider")
    sqlite_mod = importlib.import_module("app.infra.sqlite_repository")
    clock_mod = importlib.import_module("app.infra.system_clock")
    case_writer = importlib.import_module("app.agents.case_writer")
    suspect_agent = importlib.import_module("app.agents.suspect_agent")

    db_path = db_file or tmp_path / f"accusation-{time.perf_counter_ns()}.sqlite3"
    settings = set_fake_env(tmp_path, monkeypatch, db_path)
    clock = clock_mod.SystemClock()
    provider = fake or fake_mod.FakeAiProvider(clock=clock, when_empty="valid")
    gate = game_service.GenerationGate()
    repo = sqlite_mod.SqliteCaseRepository(str(db_path))
    service_repo = repository_factory(repo) if repository_factory else repo
    seeds = iapi.seed_pairs(games)
    feed = iter(seeds)
    games_service = game_service.GameService(
        engine=facts_engine.CaseFactsEngine(catalog=easy),
        writer=case_writer.CaseWriter(provider=provider),
        repository=service_repo,
        clock=clock,
        seed_source=lambda: next(feed),
        gate=gate,
    )
    interrogation = interrogation_service.InterrogationService(
        repository=service_repo,
        responder=suspect_agent.SuspectAgent(provider=provider),
        gate=gate,
        clock=clock,
    )
    accusation = accusation_service.AccusationService(repository=service_repo, gate=gate)
    application = main.create_app(
        settings, service=games_service, interrogation=interrogation, accusation=accusation
    )
    transport = httpx.ASGITransport(app=application)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield SimpleNamespace(
            client=client,
            app=application,
            fake=provider,
            repo=repo,
            service_repo=service_repo,
            db_path=db_path,
            settings=settings,
            gate=gate,
            games=games_service,
            interrogation=interrogation,
            accusation=accusation,
            counter=itertools.count(),
            engine_seeds=seeds[0::2],
            narrative_seeds=seeds[1::2],
        )
