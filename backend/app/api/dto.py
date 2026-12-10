"""Public DTOs of the API, built field by field from the public reads (plan section 9)."""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

if TYPE_CHECKING:
    from app.domain.accusation_service import AccusationResult

MINUTES_PER_HOUR = 60
MAX_LEVEL_LENGTH = 32
MAX_BODY_MESSAGE = 4000
MAX_BODY_REASONING = 4000
MAX_BODY_EVIDENCE = 10
MAX_MOTIVE_ID = 64
MAX_BODY_NOTE = 4000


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
    closed: bool
    level: str


class GameSummaryDto(_Dto):
    game_id: str
    title: str
    level: str
    created_at: str
    closed: bool
    verdict: str | None
    score: int | None
    hints_used: int


class NoteRequest(_Dto):
    text: str = Field(max_length=MAX_BODY_NOTE)


class NoteDto(_Dto):
    id: str
    text: str
    created_at: str
    updated_at: str


class NotesDto(_Dto):
    notes: list[NoteDto]
    limit: int


class HintDto(_Dto):
    index: int
    text: str


class HintsDto(_Dto):
    hints: list[HintDto]
    limit: int
    remaining: int


class HintCreatedDto(HintDto):
    remaining: int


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


class AccusationRequest(_Dto):
    suspect_id: UUID
    motive_id: str = Field(max_length=MAX_MOTIVE_ID)
    evidence_ids: list[UUID] = Field(max_length=MAX_BODY_EVIDENCE)
    reasoning: str = Field(max_length=MAX_BODY_REASONING)


class MotiveDto(_Dto):
    id: str
    label: str


class ComponentDto(_Dto):
    correct: bool
    points: int


class EvidenceResultDto(_Dto):
    points: int
    pertinent: list[EvidenceDto]
    not_pertinent: list[EvidenceDto]


class AccusedDto(_Dto):
    suspect_id: str
    suspect_name: str
    motive_label: str
    reasoning: str


class FeedbackDto(_Dto):
    source: Literal["llm", "fallback"]
    text: str
    notice: str | None


class SolutionDto(_Dto):
    culprit_name: str
    method: str
    motive: str
    theft_time: str
    timeline: list[str]


class AccusationResultDto(_Dto):
    verdict: str
    score: int
    culprit: ComponentDto
    motive: ComponentDto
    evidence: EvidenceResultDto
    accusation: AccusedDto
    feedback: FeedbackDto
    solution: SolutionDto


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
        closed=public["closed"],
        level=public["level"],
    )


def game_summary_dto(row: dict[str, Any]) -> GameSummaryDto:
    return GameSummaryDto(
        game_id=row["game_id"],
        title=row["title"],
        level=row["level"],
        created_at=row["created_at"],
        closed=row["closed"],
        verdict=row["verdict"],
        score=row["score"],
        hints_used=row["hints_used"],
    )


def note_dto(row: dict[str, Any]) -> NoteDto:
    return NoteDto(
        id=row["id"],
        text=row["text"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def evidence_dto(row: dict[str, Any]) -> EvidenceDto:
    return EvidenceDto(id=row["id"], location_id=row["location_id"], description=row["text"])


def accusation_result_dto(result: AccusationResult) -> AccusationResultDto:
    """Field by field from the service result: the score and verdict come from the saved row."""
    evaluation, revealed = result.evaluation, result.revelation

    def entry(item: Any) -> EvidenceDto:
        return EvidenceDto(id=item.id, location_id=item.location_id, description=item.text)

    return AccusationResultDto(
        verdict=evaluation.verdict,
        score=evaluation.score,
        culprit=ComponentDto(
            correct=evaluation.culprit_correct, points=evaluation.culprit_points
        ),
        motive=ComponentDto(correct=evaluation.motive_correct, points=evaluation.motive_points),
        evidence=EvidenceResultDto(
            points=evaluation.evidence_points,
            pertinent=[entry(item) for item in result.pertinent_evidence],
            not_pertinent=[entry(item) for item in result.not_pertinent_evidence],
        ),
        accusation=AccusedDto(
            suspect_id=result.accusation.suspect_id,
            suspect_name=result.accused_name,
            motive_label=result.motive_label,
            reasoning=result.accusation.reasoning,
        ),
        feedback=FeedbackDto(
            source=result.feedback_source,
            text=result.feedback_text,
            notice=result.feedback_notice,
        ),
        solution=SolutionDto(
            culprit_name=revealed.culprit_name,
            method=revealed.method,
            motive=revealed.motive,
            theft_time=revealed.theft_time,
            timeline=list(revealed.timeline),
        ),
    )


def motive_dtos(motives: Iterable[Any]) -> list[MotiveDto]:
    return [MotiveDto(id=motive.id, label=motive.text) for motive in motives]
