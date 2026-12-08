"""HTTP routes of slice 1 (plan section 9).

Endpoints that wait on the game service are async; the static level list is sync.
"""

from __future__ import annotations

from typing import cast
from uuid import UUID

from fastapi import APIRouter, Request

from app.api.dto import (
    CaseFileDto,
    ConversationDto,
    CreateGameRequest,
    EvidenceListDto,
    GameCreatedDto,
    InspectionDto,
    LevelDto,
    SendMessageRequest,
    TurnCreatedDto,
    TurnDto,
    case_file_dto,
    evidence_dto,
)
from app.api.errors import HTTP_UNPROCESSABLE, INVALID_LEVEL, LEVEL_NOT_AVAILABLE, ApiError
from app.domain.game_service import GameService
from app.domain.interrogation_service import InterrogationService
from app.domain.models import Level

HTTP_CREATED = 201

LEVELS = [
    LevelDto(id="easy", label="Fácil", available=True),
    LevelDto(id="medium", label="Medio", available=False),
    LevelDto(id="hard", label="Difícil", available=False),
]
_UNAVAILABLE_IDS = frozenset(level.id for level in LEVELS if not level.available)

router = APIRouter(prefix="/api")


def _service(request: Request) -> GameService:
    return cast(GameService, request.app.state.service)


def _interrogation(request: Request) -> InterrogationService:
    return cast(InterrogationService, request.app.state.interrogation)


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
