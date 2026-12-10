"""HTTP routes of slice 1 (plan section 9).

Endpoints that wait on the game service are async; the static level list is sync.
"""

from __future__ import annotations

from typing import cast
from uuid import UUID

from fastapi import APIRouter, Request, Response

from app.api.dto import (
    AccusationRequest,
    AccusationResultDto,
    CaseFileDto,
    ConversationDto,
    CreateGameRequest,
    EvidenceListDto,
    GameCreatedDto,
    GameSummaryDto,
    HintCreatedDto,
    HintDto,
    HintsDto,
    InspectionDto,
    LevelDto,
    MotiveDto,
    NoteDto,
    NoteRequest,
    NotesDto,
    SendMessageRequest,
    TurnCreatedDto,
    TurnDto,
    accusation_result_dto,
    case_file_dto,
    evidence_dto,
    game_summary_dto,
    motive_dtos,
    note_dto,
)
from app.api.errors import HTTP_UNPROCESSABLE, INVALID_LEVEL, LEVEL_NOT_AVAILABLE, ApiError
from app.domain.accusation import AccusationInput
from app.domain.accusation_service import AccusationService
from app.domain.catalogs import easy_v1
from app.domain.game_service import GameService
from app.domain.hint_service import HintService
from app.domain.interrogation_service import InterrogationService
from app.domain.levels import IMPLEMENTED_LEVELS
from app.domain.models import Level
from app.domain.note_service import NoteService
from app.domain.notes import MAX_NOTES

HTTP_CREATED = 201
HTTP_NO_CONTENT = 204

_LEVEL_LABELS = ((Level.EASY, "Fácil"), (Level.MEDIUM, "Medio"), (Level.HARD, "Difícil"))
LEVELS = [
    LevelDto(id=level.value, label=label, available=level in IMPLEMENTED_LEVELS)
    for level, label in _LEVEL_LABELS
]
_UNAVAILABLE_IDS = frozenset(level.id for level in LEVELS if not level.available)

router = APIRouter(prefix="/api")


def _service(request: Request) -> GameService:
    return cast(GameService, request.app.state.service)


def _interrogation(request: Request) -> InterrogationService:
    return cast(InterrogationService, request.app.state.interrogation)


def _accusation(request: Request) -> AccusationService:
    return cast(AccusationService, request.app.state.accusation)


def _notes(request: Request) -> NoteService:
    return cast(NoteService, request.app.state.notes)


def _hints(request: Request) -> HintService:
    return cast(HintService, request.app.state.hints)


@router.get("/levels")
def list_levels() -> list[LevelDto]:
    return LEVELS


@router.post("/games", status_code=HTTP_CREATED)
async def create_game(body: CreateGameRequest, request: Request) -> GameCreatedDto:
    if body.level in _UNAVAILABLE_IDS:
        raise ApiError(HTTP_UNPROCESSABLE, LEVEL_NOT_AVAILABLE)
    try:
        level = Level(body.level)
    except ValueError:
        raise ApiError(HTTP_UNPROCESSABLE, INVALID_LEVEL) from None
    game_id = await _service(request).create_game(level)
    return GameCreatedDto(game_id=game_id)


@router.get("/games")
async def list_games(request: Request) -> list[GameSummaryDto]:
    return [game_summary_dto(row) for row in await _service(request).list_games()]


@router.get("/games/{game_id}")
async def get_game(game_id: UUID, request: Request) -> CaseFileDto:
    return case_file_dto(await _service(request).get_case(str(game_id)))


@router.post("/games/{game_id}/locations/{location_id}/inspection")
async def inspect_location(game_id: UUID, location_id: UUID, request: Request) -> InspectionDto:
    rows = await _service(request).inspect_location(str(game_id), str(location_id))
    return InspectionDto(
        location_id=str(location_id), evidence=[evidence_dto(row) for row in rows]
    )


@router.get("/games/{game_id}/evidence")
async def list_evidence(game_id: UUID, request: Request) -> EvidenceListDto:
    rows = await _service(request).list_evidence(str(game_id))
    return EvidenceListDto(evidence=[evidence_dto(row) for row in rows])


@router.get("/games/{game_id}/suspects/{suspect_id}/conversation")
async def get_conversation(game_id: UUID, suspect_id: UUID, request: Request) -> ConversationDto:
    conversation = await _interrogation(request).get_conversation(str(game_id), str(suspect_id))
    return ConversationDto(
        suspect_id=str(suspect_id),
        turns=[
            TurnDto(
                index=turn.index,
                player_message=turn.player_message,
                suspect_reply=turn.suspect_reply,
            )
            for turn in conversation.turns
        ],
        turn_limit=conversation.turn_limit,
        turns_remaining=conversation.turns_remaining,
    )


@router.post("/games/{game_id}/suspects/{suspect_id}/messages", status_code=HTTP_CREATED)
async def send_message(
    game_id: UUID, suspect_id: UUID, body: SendMessageRequest, request: Request
) -> TurnCreatedDto:
    turn, remaining = await _interrogation(request).send_message(
        str(game_id), str(suspect_id), body.message
    )
    return TurnCreatedDto(
        index=turn.index,
        player_message=turn.player_message,
        suspect_reply=turn.suspect_reply,
        turns_remaining=remaining,
    )


@router.get("/motives")
def list_motives() -> list[MotiveDto]:
    return motive_dtos(easy_v1.MOTIVES)


@router.post("/games/{game_id}/accusation", status_code=HTTP_CREATED)
async def submit_accusation(
    game_id: UUID, body: AccusationRequest, request: Request
) -> AccusationResultDto:
    result = await _accusation(request).submit(
        str(game_id),
        AccusationInput(
            suspect_id=str(body.suspect_id),
            motive_id=body.motive_id,
            evidence_ids=tuple(str(evidence_id) for evidence_id in body.evidence_ids),
            reasoning=body.reasoning,
        ),
    )
    return accusation_result_dto(result)


@router.get("/games/{game_id}/accusation")
async def get_accusation(game_id: UUID, request: Request) -> AccusationResultDto:
    return accusation_result_dto(await _accusation(request).get_result(str(game_id)))


@router.get("/games/{game_id}/notes")
async def list_notes(game_id: UUID, request: Request) -> NotesDto:
    rows = await _notes(request).list_notes(str(game_id))
    return NotesDto(notes=[note_dto(row) for row in rows], limit=MAX_NOTES)


@router.post("/games/{game_id}/notes", status_code=HTTP_CREATED)
async def add_note(game_id: UUID, body: NoteRequest, request: Request) -> NoteDto:
    return note_dto(await _notes(request).add_note(str(game_id), body.text))


@router.put("/games/{game_id}/notes/{note_id}")
async def update_note(
    game_id: UUID, note_id: UUID, body: NoteRequest, request: Request
) -> NoteDto:
    return note_dto(await _notes(request).update_note(str(game_id), str(note_id), body.text))


@router.delete("/games/{game_id}/notes/{note_id}", status_code=HTTP_NO_CONTENT)
async def delete_note(game_id: UUID, note_id: UUID, request: Request) -> Response:
    await _notes(request).delete_note(str(game_id), str(note_id))
    return Response(status_code=HTTP_NO_CONTENT)


@router.get("/games/{game_id}/hints")
async def list_hints(game_id: UUID, request: Request) -> HintsDto:
    data = await _hints(request).list_hints(str(game_id))
    return HintsDto(
        hints=[HintDto(index=row["index"], text=row["text"]) for row in data["hints"]],
        limit=data["limit"],
        remaining=data["remaining"],
    )


@router.post("/games/{game_id}/hints", status_code=HTTP_CREATED)
async def request_hint(game_id: UUID, request: Request) -> HintCreatedDto:
    data = await _hints(request).request(str(game_id))
    return HintCreatedDto(index=data["index"], text=data["text"], remaining=data["remaining"])
