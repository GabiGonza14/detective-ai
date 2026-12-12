"""Suspect agent (slice 2): authorized context + history + message -> parsed reply draft.

The agent is stateless and has no tools. It builds the request only from the given
`SuspectContext`; the player message is data and travels only in `player_message`.
"""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import ValidationError

from app.domain.interrogation import SuspectContext, Turn, history_window
from app.domain.ports import AiProvider
from contracts.suspect import (
    DATA_BUDGET_CHARS,
    EVASIVE_PROMPT_VERSION,
    AlibiInfo,
    CaseInfo,
    HistoryTurn,
    ItemInfo,
    LocationInfo,
    OtherInfo,
    SelfInfo,
    StayInfo,
    SuspectReplyDraft,
    SuspectReplyRequest,
    VictimInfo,
    request_data_chars,
)


def _build_request(
    context: SuspectContext,
    history: Sequence[Turn],
    message: str,
    feedback: Sequence[str],
) -> SuspectReplyRequest:
    case, me = context.case, context.me
    alibi = me.declared_alibi
    request = SuspectReplyRequest(
        **({} if me.cooperative else {"prompt_version": EVASIVE_PROMPT_VERSION}),
        case=CaseInfo(
            title=case.title,
            discovery_time=case.discovery_time,
            victim=VictimInfo(name=case.victim.name, relation=case.victim.relation),
            item=ItemInfo(name=case.item.name),
            locations=[
                LocationInfo(name=p.name, description=p.description) for p in case.locations
            ],
        ),
        me=SelfInfo(
            name=me.name,
            role=me.role,
            description=me.description,
            cooperative=me.cooperative,
            declared_alibi=AlibiInfo(
                place=alibi.place, start=alibi.start, end=alibi.end, statement=alibi.statement
            ),
            secret=me.secret,
            authorized_facts=list(me.authorized_facts),
            whereabouts=(
                None
                if me.whereabouts is None
                else [StayInfo(place=s.place, start=s.start, end=s.end) for s in me.whereabouts]
            ),
        ),
        others=[OtherInfo(name=o.name, role=o.role) for o in context.others],
        history=[HistoryTurn(player=t.player_message) for t in history_window(history)],
        player_message=message,
        feedback=list(feedback) or None,
    )
    return _fit_history(request)


def _fit_history(request: SuspectReplyRequest) -> SuspectReplyRequest:
    """S2-D-11: drop whole turns, oldest first, until the data block fits its budget.

    Only the history is shaped (case, me, others, feedback and the player message are never
    touched) and only the request sent to the LLM: the persisted history does not change.
    The character budget is approximate (3 characters per token); the real tokens are
    verified in S2-T15 with `prompt_eval_count`.
    """
    history = list(request.history)
    while history and request_data_chars(request) > DATA_BUDGET_CHARS:
        history.pop(0)
        request = request.model_copy(update={"history": list(history)})
    return request


class InvalidSuspectRequestError(Exception):
    """The request could not be built from internal data: no new attempt can fix it."""


class SuspectAgent:
    """One suspect attempt: request -> provider -> parsed (not yet validated) draft."""

    def __init__(self, *, provider: AiProvider) -> None:
        self._provider = provider

    async def reply(
        self,
        context: SuspectContext,
        history: Sequence[Turn],
        message: str,
        *,
        attempt: int,
        timeout_s: float,
        seed: int,
        feedback: Sequence[str] = (),
    ) -> SuspectReplyDraft:
        """Raise `pydantic.ValidationError` when the answer is not a valid draft.

        Raise `InvalidSuspectRequestError` when the internal data cannot build the request.
        """
        try:
            request = _build_request(context, history, message, feedback)
        except ValidationError:
            raise InvalidSuspectRequestError from None
        result = await self._provider.suspect_reply(
            request, timeout_s=timeout_s, attempt=attempt, seed=seed
        )
        return SuspectReplyDraft.model_validate_json(result.content)
