"""Contract of the `suspect_reply` boundary (slice 2, plan section 2.3).

Pydantic models shared by the backend and the MCP gateway. This module must not
import `app.*`. The request carries only what the suspect may know: public case
facts, the suspect's own profile and the names and roles of the other suspects.
It never carries the culprit, method, motive, timeline, evidence, seeds or ids.
The draft is only a reply text: the schema checks type and extra keys; emptiness
and length are rules of the suspect validator (S-1).
"""

from __future__ import annotations

import json

from pydantic import BaseModel, ConfigDict, Field

SUSPECT_PROMPT_VERSION = "suspect_reply.v3"
MAX_MESSAGE_CHARS = 500
MAX_REPLY_CHARS = 800
MAX_HISTORY_TURNS = 6
EVASIVE_PROMPT_VERSION = "suspect_reply.evasive.v1"
MAX_OTHERS = 4
MAX_FEEDBACK = 4

# S2-D-11: character budget of the prompt. It is an approximation (3 characters per token);
# the real tokens are verified in S2-T15 with `prompt_eval_count`.
NUM_CTX = 4096
SUSPECT_NUM_PREDICT = 400
CHARS_PER_TOKEN = 3
CONTEXT_BUDGET_CHARS = (NUM_CTX - SUSPECT_NUM_PREDICT) * CHARS_PER_TOKEN
SYSTEM_PROMPT_RESERVE_CHARS = 1200  # system prompt + the two data delimiters
DATA_BUDGET_CHARS = CONTEXT_BUDGET_CHARS - SYSTEM_PROMPT_RESERVE_CHARS


class _Strict(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class SuspectLimits(_Strict):
    """Maximum length of the reply."""

    reply: int = MAX_REPLY_CHARS


class VictimInfo(_Strict):
    name: str
    relation: str


class ItemInfo(_Strict):
    name: str


class LocationInfo(_Strict):
    name: str
    description: str


class CaseInfo(_Strict):
    title: str
    discovery_time: str
    victim: VictimInfo
    item: ItemInfo
    locations: list[LocationInfo]


class StayInfo(_Strict):
    place: str
    start: str
    end: str


class AlibiInfo(_Strict):
    place: str
    start: str
    end: str
    statement: str


class SelfInfo(_Strict):
    name: str
    role: str
    description: str
    cooperative: bool
    declared_alibi: AlibiInfo
    secret: str
    authorized_facts: list[str]
    whereabouts: list[StayInfo] | None = None


class OtherInfo(_Strict):
    name: str
    role: str


class HistoryTurn(_Strict):
    player: str = Field(max_length=MAX_MESSAGE_CHARS)


class SuspectReplyRequest(_Strict):
    """Input of `suspect_reply`: the authorized context of one suspect, no solution."""

    prompt_version: str = SUSPECT_PROMPT_VERSION
    language: str = "es"
    case: CaseInfo
    me: SelfInfo
    others: list[OtherInfo] = Field(max_length=MAX_OTHERS)
    history: list[HistoryTurn] = Field(max_length=MAX_HISTORY_TURNS)
    player_message: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)
    limits: SuspectLimits = SuspectLimits()
    feedback: list[str] | None = Field(default=None, max_length=MAX_FEEDBACK)


def serialize_request_data(request: BaseModel) -> str:
    """The data block of the prompt: the gateway sends it and the agent measures it.

    One escape for every gateway contract (`suspect_reply`, `accusation_feedback`).

    `<` and `>` are escaped (still valid JSON, same decoded text), so the data cannot
    contain the closing delimiter and cannot leave its block.
    """
    data = json.dumps(
        request.model_dump(mode="json", exclude_none=True),
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return data.replace("<", "\\u003c").replace(">", "\\u003e")


def request_data_chars(request: SuspectReplyRequest) -> int:
    """Characters of the data block exactly as the gateway sends it."""
    return len(serialize_request_data(request))


class SuspectReplyDraft(_Strict):
    """Output of `suspect_reply`: only the reply text (length is validator rule S-1)."""

    reply: str
