"""Application factory and composition root (plan sections 2 and 9, D12)."""

from __future__ import annotations

import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import anyio
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from mcp import StdioServerParameters

from app.agents.case_writer import CaseWriter
from app.agents.evaluator_agent import EvaluatorAgent
from app.agents.suspect_agent import SuspectAgent
from app.ai.fake_provider import FakeAiProvider
from app.ai.mcp_provider import McpAiProvider
from app.ai.mcp_session import GatewaySessionManager
from app.api.errors import is_api_path, register_error_handlers
from app.api.routes import router
from app.config import Settings
from app.domain.accusation_service import AccusationService
from app.domain.catalogs import easy_v1
from app.domain.facts_engine import CaseFactsEngine
from app.domain.game_service import GameService, GenerationGate
from app.domain.hint_service import HintService
from app.domain.interrogation_service import InterrogationService
from app.domain.note_service import NoteService
from app.domain.ports import AiProvider
from app.infra.sqlite_repository import SqliteCaseRepository
from app.infra.system_clock import SystemClock

FAKE_PROVIDER = "fake"
_BACKEND_DIR = Path(__file__).resolve().parents[1]


def build_server_parameters(settings: Settings) -> StdioServerParameters:
    """Launch parameters of the gateway subprocess: only its own variables, no secrets."""
    env = {"OLLAMA_BASE_URL": settings.ollama_base_url, "OLLAMA_MODEL": settings.ollama_model}
    if settings.gateway_record_dir is not None:
        env["GATEWAY_RECORD_DIR"] = str(settings.gateway_record_dir)
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "gateway.server"],
        cwd=str(_BACKEND_DIR),
        env=env,
    )


def _compose(application: FastAPI, settings: Settings, provider: AiProvider | None = None) -> None:
    """Build both services over one repository, one provider and one shared gate."""
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    clock = SystemClock()
    if provider is None:
        provider = FakeAiProvider(clock=clock, when_empty=settings.fake_mode)
    is_fake = settings.ai_provider == FAKE_PROVIDER
    repository = SqliteCaseRepository(str(settings.db_path))
    gate = GenerationGate()
    application.state.gate = gate
    application.state.service = GameService(
        engine=CaseFactsEngine(catalog=easy_v1),
        writer=CaseWriter(provider=provider),
        repository=repository,
        clock=clock,
        fallback_enabled=settings.narrative_fallback,
        narrative_origin="template" if is_fake else "llm",
        model_id=FAKE_PROVIDER if is_fake else settings.ollama_model,
        gate=gate,
    )
    application.state.interrogation = InterrogationService(
        repository=repository,
        responder=SuspectAgent(provider=provider),
        gate=gate,
        clock=clock,
    )
    application.state.accusation = AccusationService(
        repository=repository,
        gate=gate,
        feedback_writer=EvaluatorAgent(provider=provider),
        clock=clock,
    )
    application.state.notes = NoteService(repository=repository)
    application.state.hints = HintService(repository=repository)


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


def create_app(
    settings: Settings | None = None,
    *,
    service: GameService | None = None,
    interrogation: InterrogationService | None = None,
    accusation: AccusationService | None = None,
    notes: NoteService | None = None,
    hints: HintService | None = None,
) -> FastAPI:
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        if service is not None or settings.ai_provider == FAKE_PROVIDER:
            if service is None:
                _compose(application, settings)
            yield
            return
        manager = GatewaySessionManager(build_server_parameters(settings))
        _compose(application, settings, McpAiProvider(manager))
        async with anyio.create_task_group() as tg:
            tg.start_soon(manager.run)  # the app starts even if the gateway is broken
            try:
                yield
            finally:
                await manager.close()
                tg.cancel_scope.cancel()

    app = FastAPI(title="Detective AI", lifespan=lifespan)
    if service is not None:
        app.state.service = service
    if interrogation is not None:
        app.state.interrogation = interrogation
    if accusation is not None:
        app.state.accusation = accusation
    if notes is not None:
        app.state.notes = notes
    if hints is not None:
        app.state.hints = hints
    register_error_handlers(app)
    app.include_router(router)
    _mount_frontend(app, settings)
    return app


app = create_app()
