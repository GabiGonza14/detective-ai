"""Helpers of the character window tests (S2-D-11, Issue #30).

They drive the real `SuspectAgent` with `FakeAiProvider` (no network, no model) and return the
request the agent sends to the provider, i.e. the request after the history window.

Production interface imposed by the tests (developer, Green phase)

    contracts/suspect.py
        NUM_CTX = 4096
        SUSPECT_NUM_PREDICT = 400
        CHARS_PER_TOKEN = 3
        CONTEXT_BUDGET_CHARS = (NUM_CTX - SUSPECT_NUM_PREDICT) * CHARS_PER_TOKEN      # 11088
        SYSTEM_PROMPT_RESERVE_CHARS                  # system prompt + delimiters (e.g. 1200)
        DATA_BUDGET_CHARS = CONTEXT_BUDGET_CHARS - SYSTEM_PROMPT_RESERVE_CHARS
        request_data_chars(request: SuspectReplyRequest) -> int
            length of the JSON data block exactly as the gateway sends it:
            `model_dump(mode="json", exclude_none=True)`, compact separators,
            `ensure_ascii=False`, and each `<` / `>` counted as 6 (escape `\\u003c`).

    app/agents/suspect_agent.py  (`_build_request` or a domain function it uses)
        starts from `history_window(history)` (<= 6 turns), keeps only each question
        (`HistoryTurn(player=...)`, S2-D-13) and drops whole turns, oldest first,
        while `request_data_chars(request) > DATA_BUDGET_CHARS` and history remains. It never
        cuts a turn in half and never touches case, me, others, feedback or player_message.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

import _interrogation_helpers as helpers
import pytest

from app.agents.suspect_agent import SuspectAgent
from app.ai.fake_provider import FakeAiProvider
from app.domain.interrogation import SuspectContext, Turn
from contracts.suspect import HistoryTurn, SuspectReplyRequest

MESSAGE = "¿Dónde estaba usted cuando ocurrió el robo?"


def contract(name: str) -> Any:
    """Constant or function of `contracts.suspect`; a missing one is a clear Red failure."""
    module = helpers.load("contracts.suspect")
    if not hasattr(module, name):
        pytest.fail(f"contracts.suspect.{name} does not exist yet (Red phase)", pytrace=False)
    return getattr(module, name)


def fill(text: str, size: int) -> str:
    return (text * (size // len(text) + 1))[:size]


def tagged(index: int, size: int, base: str = "Estaba en la sala. ") -> str:
    """Text of exactly `size` characters that starts with a unique `[index]` tag."""
    return (f"[{index}] " + fill(base, size))[:size]


PLAYER_BASE = "¿Dónde estaba usted? "
# S2-D-13: only the questions travel, so a plain 500-character question is small. A question made
# of `<` and `>` weighs 6 characters per symbol (escape), which is how the window gets exercised.
HEAVY_BASE = "<>"


def make_turns(
    sizes: Sequence[tuple[int, int]], *, start: int = 0, player_base: str = PLAYER_BASE
) -> list[Turn]:
    """One distinguishable stored `Turn` per (player chars, suspect chars) pair."""
    return [
        Turn(
            index=start + i,
            player_message=tagged(start + i, player, player_base),
            suspect_reply=tagged(start + i, suspect),
        )
        for i, (player, suspect) in enumerate(sizes)
    ]


def context_of(request: dict[str, Any]) -> SuspectContext:
    """`SuspectContext` with the case, me and others of a request dict."""
    return SuspectContext.model_validate({k: request[k] for k in ("case", "me", "others")})


async def sent_request(
    context: SuspectContext,
    history: Sequence[Turn],
    message: str = MESSAGE,
    *,
    feedback: Sequence[str] = (),
    attempt: int = 1,
) -> SuspectReplyRequest:
    """Run the real agent against a fake provider and return the request it sent."""
    provider = FakeAiProvider(when_empty="valid")
    await SuspectAgent(provider=provider).reply(
        context,
        history,
        message,
        attempt=attempt,
        timeout_s=30.0,
        seed=7,
        feedback=feedback,
    )
    assert len(provider.reply_calls) == 1
    return provider.reply_calls[0].request


def questions(turns: Sequence[Turn]) -> list[str]:
    return [t.player_message for t in turns]


def sent_questions(request: SuspectReplyRequest) -> list[str]:
    return [h.player for h in request.history]


def gateway_data(request: SuspectReplyRequest) -> str:
    """The data block exactly as `gateway.server` builds it (independent re-implementation)."""
    data = json.dumps(
        request.model_dump(mode="json", exclude_none=True),
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return data.replace("<", "\\u003c").replace(">", "\\u003e")


def with_older_turn(request: SuspectReplyRequest, older: Turn) -> SuspectReplyRequest:
    """The same request with one more (older) turn in front of its history."""
    extra = HistoryTurn(player=older.player_message)
    return request.model_copy(update={"history": [extra, *request.history]})
