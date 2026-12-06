"""Application factory and composition root (plan sections 2 and 9, D12)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.agents.case_writer import CaseWriter
from app.ai.fake_provider import FakeAiProvider
from app.api.errors import is_api_path, register_error_handlers
from app.api.routes import router
from app.config import Settings
from app.domain.catalogs import easy_v1
from app.domain.facts_engine import CaseFactsEngine
from app.domain.game_service import GameService
from app.infra.sqlite_repository import SqliteCaseRepository
from app.infra.system_clock import SystemClock

FAKE_PROVIDER = "fake"


def _build_service(settings: Settings) -> GameService:
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    clock = SystemClock()
    provider = FakeAiProvider(clock=clock, when_empty=settings.fake_mode)
    is_fake = settings.ai_provider == FAKE_PROVIDER
    return GameService(
        engine=CaseFactsEngine(catalog=easy_v1),
        writer=CaseWriter(provider=provider),
        repository=SqliteCaseRepository(str(settings.db_path)),
        clock=clock,
        fallback_enabled=settings.narrative_fallback,
        narrative_origin="template" if is_fake else "llm",
        model_id=FAKE_PROVIDER if is_fake else None,
    )


def _mount_frontend(app: FastAPI, settings: Settings) -> None:
    dist = settings.frontend_dist
    index = dist / "index.html"
    if not index.is_file():
        return
    if (dist / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str) -> FileResponse:
        if is_api_path(f"/{full_path}"):
            raise HTTPException(status_code=404)
        return FileResponse(index)


def create_app(settings: Settings | None = None, *, service: GameService | None = None) -> FastAPI:
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        if service is None:
            application.state.service = _build_service(settings)
        yield

    app = FastAPI(title="Detective AI", lifespan=lifespan)
    if service is not None:
        app.state.service = service
    register_error_handlers(app)
    app.include_router(router)
    _mount_frontend(app, settings)
    return app


app = create_app()
