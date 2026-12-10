"""Error bodies `{"error": {"code", "message"}}` with fixed messages (never `str(exc)`)."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.domain.accusation import GameClosed, GameNotClosed, InvalidAccusation
from app.domain.game_service import (
    GameNotFound,
    GenerationInProgress,
    LevelNotAvailable,
    LocationNotFound,
)
from app.domain.generation_policy import FailureKind, GenerationFailed, GenerationTimeout
from app.domain.hint_service import HintLimitReached, NoUsefulHint
from app.domain.interrogation import InvalidMessage
from app.domain.interrogation_service import (
    InferenceInProgress,
    ReplyFailed,
    ReplyTimeout,
    SuspectNotFound,
    SuspectUnavailable,
    TurnLimitReached,
)
from app.domain.notes import InvalidNote, NoteLimitReached, NoteNotFound
from app.domain.ports import AiUnavailable

HTTP_NOT_FOUND = 404
HTTP_METHOD_NOT_ALLOWED = 405
HTTP_UNPROCESSABLE = 422
HTTP_CONFLICT = 409
HTTP_SERVER_ERROR = 500
HTTP_BAD_GATEWAY = 502
HTTP_UNAVAILABLE = 503
HTTP_TIMEOUT = 504

INVALID_REQUEST = ("INVALID_REQUEST", "Solicitud no válida.")
INVALID_LEVEL = ("INVALID_LEVEL", "Nivel no válido.")
LEVEL_NOT_AVAILABLE = ("LEVEL_NOT_AVAILABLE", "Este nivel estará disponible próximamente.")
NOT_FOUND = ("NOT_FOUND", "Recurso no encontrado.")
_IN_PROGRESS = ("GENERATION_IN_PROGRESS", "Ya hay una generación en curso. Espera a que termine.")
_UNAVAILABLE = ("AI_UNAVAILABLE", "El generador no está disponible. Inténtalo de nuevo.")
_TIMEOUT = ("GENERATION_TIMEOUT", "La generación tardó demasiado.")
_FAILED = ("GENERATION_FAILED", "No se pudo generar el caso. Inténtalo de nuevo.")
_NO_GAME = ("GAME_NOT_FOUND", "No se encontró la investigación.")
_NO_LOCATION = ("LOCATION_NOT_FOUND", "No se encontró el lugar.")
_INVALID_MESSAGE = (
    "INVALID_MESSAGE",
    "Escribe un mensaje de 1 a 500 caracteres, sin caracteres especiales de control.",
)
_NO_SUSPECT = ("SUSPECT_NOT_FOUND", "No se encontró la investigación o el sospechoso.")
_TURN_LIMIT = (
    "TURN_LIMIT_REACHED",
    "Has alcanzado el máximo de 20 preguntas a este sospechoso. Su conversación sigue disponible.",
)
_INFERENCE = ("INFERENCE_IN_PROGRESS", "Hay una operación en curso. Espera a que termine.")
_SUSPECT_UNAVAILABLE = (
    "SUSPECT_UNAVAILABLE",
    "El sospechoso no está disponible ahora. Inténtalo de nuevo.",
)
_REPLY_TIMEOUT = ("REPLY_TIMEOUT", "La respuesta tardó demasiado.")
_REPLY_FAILED = ("REPLY_FAILED", "El sospechoso no pudo responder. Inténtalo de nuevo.")
_INVALID_ACCUSATION = (
    "INVALID_ACCUSATION",
    "Revisa la acusación: elige un sospechoso, un motivo y de 1 a 5 evidencias descubiertas, "
    "y explica tu razonamiento (máximo 1.000 caracteres, sin caracteres de control).",
)
_GAME_CLOSED = (
    "GAME_CLOSED",
    "La investigación está cerrada: ya presentaste tu acusación. Consulta el resultado.",
)
_GAME_NOT_CLOSED = ("GAME_NOT_CLOSED", "Todavía no has presentado tu acusación.")
_INVALID_NOTE = (
    "INVALID_NOTE",
    "Escribe una nota de 1 a 500 caracteres, sin caracteres especiales de control.",
)
_NOTE_LIMIT = (
    "NOTE_LIMIT_REACHED",
    "Has alcanzado el máximo de 50 notas en esta investigación.",
)
_NO_NOTE = ("NOTE_NOT_FOUND", "No se encontró la nota.")
_HINT_LIMIT = ("HINT_LIMIT_REACHED", "No quedan pistas en esta investigación.")
_NO_USEFUL_HINT = (
    "NO_USEFUL_HINT",
    "Ahora no hay ninguna pista nueva. Repasa tus notas y las evidencias.",
)
INTERNAL_ERROR = ("INTERNAL_ERROR", "Se produjo un error interno. Inténtalo de nuevo.")

_LOGGER = logging.getLogger(__name__)


class ApiError(Exception):
    """Error raised by the routes themselves (level validation)."""

    def __init__(self, status: int, error: tuple[str, str]) -> None:
        super().__init__(error[0])
        self.status = status
        self.error = error


def is_api_path(path: str) -> bool:
    return path == "/api" or path.startswith("/api/")


def error_response(status: int, error: tuple[str, str]) -> JSONResponse:
    code, message = error
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}})


# Handlers are synchronous (Starlette runs them in a worker thread): none awaits anything.
def _api_error(_request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, ApiError)
    return error_response(exc.status, exc.error)


def _invalid_request(_request: Request, _exc: Exception) -> JSONResponse:
    return error_response(HTTP_UNPROCESSABLE, INVALID_REQUEST)


def _in_progress(_request: Request, _exc: Exception) -> JSONResponse:
    return error_response(HTTP_CONFLICT, _IN_PROGRESS)


def _ai_unavailable(_request: Request, _exc: Exception) -> JSONResponse:
    return error_response(HTTP_UNAVAILABLE, _UNAVAILABLE)


def _timeout(_request: Request, _exc: Exception) -> JSONResponse:
    return error_response(HTTP_TIMEOUT, _TIMEOUT)


def _failed(_request: Request, exc: Exception) -> JSONResponse:
    facts = isinstance(exc, GenerationFailed) and exc.kind == FailureKind.FACTS
    return error_response(HTTP_SERVER_ERROR if facts else HTTP_BAD_GATEWAY, _FAILED)


def _no_game(_request: Request, _exc: Exception) -> JSONResponse:
    return error_response(HTTP_NOT_FOUND, _NO_GAME)


def _no_location(_request: Request, _exc: Exception) -> JSONResponse:
    return error_response(HTTP_NOT_FOUND, _NO_LOCATION)


def _invalid_message(_request: Request, _exc: Exception) -> JSONResponse:
    return error_response(HTTP_UNPROCESSABLE, _INVALID_MESSAGE)


def _no_suspect(_request: Request, _exc: Exception) -> JSONResponse:
    return error_response(HTTP_NOT_FOUND, _NO_SUSPECT)


def _turn_limit(_request: Request, _exc: Exception) -> JSONResponse:
    return error_response(HTTP_CONFLICT, _TURN_LIMIT)


def _inference(_request: Request, _exc: Exception) -> JSONResponse:
    return error_response(HTTP_CONFLICT, _INFERENCE)


def _suspect_unavailable(_request: Request, _exc: Exception) -> JSONResponse:
    return error_response(HTTP_UNAVAILABLE, _SUSPECT_UNAVAILABLE)


def _reply_timeout(_request: Request, _exc: Exception) -> JSONResponse:
    return error_response(HTTP_TIMEOUT, _REPLY_TIMEOUT)


def _reply_failed(_request: Request, _exc: Exception) -> JSONResponse:
    return error_response(HTTP_BAD_GATEWAY, _REPLY_FAILED)


def _invalid_accusation(_request: Request, _exc: Exception) -> JSONResponse:
    return error_response(HTTP_UNPROCESSABLE, _INVALID_ACCUSATION)


def _game_closed(_request: Request, _exc: Exception) -> JSONResponse:
    return error_response(HTTP_CONFLICT, _GAME_CLOSED)


def _game_not_closed(_request: Request, _exc: Exception) -> JSONResponse:
    return error_response(HTTP_CONFLICT, _GAME_NOT_CLOSED)


def _level_not_available(_request: Request, _exc: Exception) -> JSONResponse:
    return error_response(HTTP_UNPROCESSABLE, LEVEL_NOT_AVAILABLE)


def _invalid_note(_request: Request, _exc: Exception) -> JSONResponse:
    return error_response(HTTP_UNPROCESSABLE, _INVALID_NOTE)


def _note_limit(_request: Request, _exc: Exception) -> JSONResponse:
    return error_response(HTTP_CONFLICT, _NOTE_LIMIT)


def _no_note(_request: Request, _exc: Exception) -> JSONResponse:
    return error_response(HTTP_NOT_FOUND, _NO_NOTE)


def _hint_limit(_request: Request, _exc: Exception) -> JSONResponse:
    return error_response(HTTP_CONFLICT, _HINT_LIMIT)


def _no_useful_hint(_request: Request, _exc: Exception) -> JSONResponse:
    return error_response(HTTP_CONFLICT, _NO_USEFUL_HINT)


def _http_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)
    unknown = exc.status_code in (HTTP_NOT_FOUND, HTTP_METHOD_NOT_ALLOWED)
    if unknown and is_api_path(request.url.path):
        return error_response(HTTP_NOT_FOUND, NOT_FOUND)
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


async def _internal_error_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Answer unexpected exceptions without re-raising (no traceback, no exception text)."""
    try:
        return await call_next(request)
    except Exception as exc:
        # Only the type name is logged: never str(exc), exc_info or the traceback.
        _LOGGER.error("Unhandled %s while serving a request", type(exc).__name__)
        return error_response(HTTP_SERVER_ERROR, INTERNAL_ERROR)


def register_error_handlers(app: FastAPI) -> None:
    # Registered first so it is the innermost user middleware; known errors are handled
    # by the exception handlers below before reaching it.
    app.middleware("http")(_internal_error_middleware)
    app.add_exception_handler(ApiError, _api_error)
    app.add_exception_handler(RequestValidationError, _invalid_request)
    app.add_exception_handler(GenerationInProgress, _in_progress)
    app.add_exception_handler(AiUnavailable, _ai_unavailable)
    app.add_exception_handler(GenerationTimeout, _timeout)
    app.add_exception_handler(GenerationFailed, _failed)
    app.add_exception_handler(GameNotFound, _no_game)
    app.add_exception_handler(LocationNotFound, _no_location)
    app.add_exception_handler(InvalidMessage, _invalid_message)
    app.add_exception_handler(SuspectNotFound, _no_suspect)
    app.add_exception_handler(TurnLimitReached, _turn_limit)
    app.add_exception_handler(InferenceInProgress, _inference)
    app.add_exception_handler(SuspectUnavailable, _suspect_unavailable)
    app.add_exception_handler(ReplyTimeout, _reply_timeout)
    app.add_exception_handler(ReplyFailed, _reply_failed)
    app.add_exception_handler(InvalidAccusation, _invalid_accusation)
    app.add_exception_handler(GameClosed, _game_closed)
    app.add_exception_handler(GameNotClosed, _game_not_closed)
    app.add_exception_handler(LevelNotAvailable, _level_not_available)
    app.add_exception_handler(InvalidNote, _invalid_note)
    app.add_exception_handler(NoteLimitReached, _note_limit)
    app.add_exception_handler(NoteNotFound, _no_note)
    app.add_exception_handler(HintLimitReached, _hint_limit)
    app.add_exception_handler(NoUsefulHint, _no_useful_hint)
    app.add_exception_handler(StarletteHTTPException, _http_error)
