"""Public DTOs of the API, built field by field from the public reads (plan section 9)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

MINUTES_PER_HOUR = 60
MAX_LEVEL_LENGTH = 32
MAX_BODY_MESSAGE = 4000


class _Dto(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CreateGameRequest(_Dto):
    level: str = Field(max_length=MAX_LEVEL_LENGTH)


class LevelDto(_Dto):
    id: str
    label: str
    available: bool


class GameCreatedDto(_Dto):
    game_id: str


class VictimDto(_Dto):
    name: str
    relation: str
    description: str


class StolenItemDto(_Dto):
    name: str
    description: str


class SuspectDto(_Dto):
    id: str
    name: str
    role: str
    description: str


class LocationDto(_Dto):
    id: str
    name: str
    description: str
    inspected: bool


class CaseFileDto(_Dto):
    game_id: str
    title: str
    discovery_time: str
    origin: str
    victim: VictimDto
    stolen_item: StolenItemDto
    suspects: list[SuspectDto]
    locations: list[LocationDto]


class EvidenceDto(_Dto):
    id: str
    location_id: str
    description: str


class InspectionDto(_Dto):
    location_id: str
    evidence: list[EvidenceDto]


class EvidenceListDto(_Dto):
    evidence: list[EvidenceDto]


class SendMessageRequest(_Dto):
    message: str = Field(max_length=MAX_BODY_MESSAGE)


class TurnDto(_Dto):
    index: int
    player_message: str
    suspect_reply: str


class TurnCreatedDto(TurnDto):
    turns_remaining: int


class ConversationDto(_Dto):
    suspect_id: str
    turns: list[TurnDto]
    turn_limit: int
    turns_remaining: int


def format_hhmm(minute: int) -> str:
    return f"{minute // MINUTES_PER_HOUR:02d}:{minute % MINUTES_PER_HOUR:02d}"


def case_file_dto(public: dict[str, Any]) -> CaseFileDto:
    victim, item = public["victim"], public["item"]
    return CaseFileDto(
        game_id=public["game_id"],
        title=public["title"],
        discovery_time=format_hhmm(public["discovery_minute"]),
        origin=public["origin"],
        victim=VictimDto(
            name=victim["name"], relation=victim["relation"], description=victim["text"]
        ),
        stolen_item=StolenItemDto(name=item["name"], description=item["text"]),
        suspects=[
            SuspectDto(id=s["id"], name=s["name"], role=s["role"], description=s["text"])
            for s in public["suspects"]
        ],
        locations=[
            LocationDto(
                id=loc["id"],
                name=loc["name"],
                description=loc["text"],
                inspected=loc["inspected"],
            )
            for loc in public["locations"]
        ],
    )


def evidence_dto(row: dict[str, Any]) -> EvidenceDto:
    return EvidenceDto(id=row["id"], location_id=row["location_id"], description=row["text"])
