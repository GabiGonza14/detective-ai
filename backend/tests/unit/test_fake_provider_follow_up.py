"""Red tests of S2-D-12 for the `valid` mode of `FakeAiProvider.suspect_reply`.

Spec refs: S2-D-12 (S-10 rejects a near duplicate of an earlier reply to a different question).

Why: the default reply of the Fake used to be the declared alibi statement on every turn; S-10
rejects it from the second distinct question on (502 in the API tests, broken Fake mode of the UI).

Interface imposed on the developer (`app/ai/fake_provider.py`)
    FAKE_FOLLOW_UP_REPLY: str     public constant, fewer than MIN_REPETITION_WORDS (8) words,
                                  non-blank, approved by S-1..S-9 for every suspect.
    empty queue, when_empty="valid":
        request.history == []  -> {"reply": request.me.declared_alibi.statement}   (as before)
        request.history != []  -> {"reply": FAKE_FOLLOW_UP_REPLY}

Deterministic, no network, no model: real `SuspectAgent` over `FakeAiProvider`.
"""

from __future__ import annotations

import json
from typing import Any

import _interrogation_helpers as helpers
import pytest

from app.agents.suspect_agent import SuspectAgent
from app.ai import fake_provider
from app.ai.fake_provider import FakeAiProvider

SEEDS = helpers.SEEDS[:8]
QUESTIONS = [
    "¿Dónde estaba usted cuando ocurrió el robo?",
    "¿Qué relación tenía con la víctima?",
    "¿Qué opina del resto de sospechosos?",
    "¿Vio algo extraño durante ese día?",
    "¿Quién tenía acceso al lugar del robo?",
    "¿Qué hizo justo después de enterarse?",
    "¿Desde cuándo conoce a los demás?",
]
ALIBI_QUESTIONS = [
    "¿Dónde estaba usted cuando ocurrió el robo?",
    "Repítame su coartada otra vez, por favor.",
]


def follow_up() -> str:
    """`FAKE_FOLLOW_UP_REPLY`; a missing constant is a clear Red failure."""
    if not hasattr(fake_provider, "FAKE_FOLLOW_UP_REPLY"):
        pytest.fail(
            "fake_provider.FAKE_FOLLOW_UP_REPLY does not exist yet (Red phase)", pytrace=False
        )
    return str(fake_provider.FAKE_FOLLOW_UP_REPLY)


def _domain() -> Any:
    return helpers.load("app.domain.interrogation")


def _keys(seed: int) -> list[str]:
    return [s.public.key for s in helpers.generate_case(seed).suspects]


def _dossier(seed: int) -> Any:
    return helpers.dossier_from_canonical(helpers.generate_case(seed))


def _suspect_id(seed: int, key: str) -> str:
    return helpers.suspect_ids(helpers.generate_case(seed))[key]


def _context(seed: int, key: str) -> Any:
    return _domain().build_suspect_context(_dossier(seed), _suspect_id(seed, key))


def _turn(index: int, question: str, reply: str) -> Any:
    return _domain().Turn(index=index, player_message=question, suspect_reply=reply)


async def _ask(provider: FakeAiProvider, context: Any, history: list[Any], question: str) -> str:
    draft = await SuspectAgent(provider=provider).reply(
        context, history, question, attempt=1, timeout_s=30.0, seed=7, feedback=()
    )
    return str(draft.reply)


def _scenes() -> list[Any]:
    return [
        pytest.param(seed, key, id=f"seed{seed}-{key}") for seed in SEEDS for key in _keys(seed)
    ]


# ---------------------------------------------------------------------------
# the constant
# ---------------------------------------------------------------------------
def test_s2d12_fake_follow_up_reply_is_a_short_non_blank_text() -> None:
    text = follow_up()
    validator = helpers.load("app.domain.reply_validator")
    assert text.strip() == text
    assert text
    assert len(text.split()) < validator.MIN_REPETITION_WORDS


# ---------------------------------------------------------------------------
# first turn vs later turns
# ---------------------------------------------------------------------------
@pytest.mark.anyio
@pytest.mark.parametrize(("seed", "key"), _scenes())
async def test_s2d12_fake_first_turn_replies_the_declared_alibi_statement(
    seed: int, key: str
) -> None:
    context = _context(seed, key)
    provider = FakeAiProvider(when_empty="valid")

    reply = await _ask(provider, context, [], QUESTIONS[0])

    assert reply == context.me.declared_alibi.statement
    assert provider.reply_calls[0].request.history == []


@pytest.mark.anyio
@pytest.mark.parametrize(("seed", "key"), _scenes())
async def test_s2d12_fake_with_history_replies_the_follow_up_phrase(seed: int, key: str) -> None:
    context = _context(seed, key)
    provider = FakeAiProvider(when_empty="valid")
    history = [_turn(0, QUESTIONS[0], context.me.declared_alibi.statement)]

    reply = await _ask(provider, context, history, QUESTIONS[1])

    assert reply == follow_up()
    assert reply != context.me.declared_alibi.statement
    request = provider.reply_calls[0].request
    assert len(request.history) == 1
    raw = await provider.suspect_reply(request, timeout_s=5.0, attempt=1, seed=1)
    assert json.loads(raw.content) == {"reply": follow_up()}


@pytest.mark.anyio
@pytest.mark.parametrize(("seed", "key"), _scenes())
async def test_s2d13_fake_follow_up_depends_on_the_questions_only_history(
    seed: int, key: str
) -> None:
    # S2-D-13: the request history carries only questions; the Fake still tells "there is
    # history" from them (the replies are no longer in the request).
    context = _context(seed, key)
    provider = FakeAiProvider(when_empty="valid")
    history = [_turn(0, QUESTIONS[0], context.me.declared_alibi.statement)]

    reply = await _ask(provider, context, history, QUESTIONS[1])

    request = provider.reply_calls[0].request
    assert [item.model_dump() for item in request.history] == [{"player": QUESTIONS[0]}]
    assert reply == follow_up()


@pytest.mark.anyio
@pytest.mark.parametrize("turns", [1, 2, 6, 20])
async def test_s2d12_fake_replies_the_follow_up_phrase_at_any_depth_of_history(
    turns: int,
) -> None:
    seed = SEEDS[0]
    key = _keys(seed)[0]
    context = _context(seed, key)
    provider = FakeAiProvider(when_empty="valid")
    history = [
        _turn(i, f"pregunta número {i} sobre el caso", follow_up() if i else "respuesta inicial")
        for i in range(turns)
    ]

    assert await _ask(provider, context, history, "otra pregunta distinta") == follow_up()


@pytest.mark.anyio
async def test_s2d12_scripted_replies_still_take_priority_over_the_follow_up_phrase() -> None:
    seed = SEEDS[0]
    context = _context(seed, _keys(seed)[0])
    provider = FakeAiProvider(when_empty="valid")
    provider.push_reply(json.dumps({"reply": "guionada"}))
    history = [_turn(0, QUESTIONS[0], "algo")]

    assert await _ask(provider, context, history, QUESTIONS[1]) == "guionada"
    assert await _ask(provider, context, history, QUESTIONS[1]) == follow_up()


# ---------------------------------------------------------------------------
# a whole conversation of distinct questions is approved by S-1..S-10
# ---------------------------------------------------------------------------
@pytest.mark.anyio
@pytest.mark.parametrize(("seed", "key"), _scenes())
async def test_s2d12_fake_replies_of_distinct_questions_pass_the_validator(
    seed: int, key: str
) -> None:
    validator = helpers.load("app.domain.reply_validator").SuspectReplyValidator()
    dossier = _dossier(seed)
    suspect_id = _suspect_id(seed, key)
    context = _domain().build_suspect_context(dossier, suspect_id)
    provider = FakeAiProvider(when_empty="valid")
    history: list[Any] = []
    for index, question in enumerate(QUESTIONS):
        reply = await _ask(provider, context, history, question)
        window = history[-6:]
        codes = validator.validate(dossier, suspect_id, reply, history=window, question=question)
        assert codes == (), f"turn {index}: {codes} for {reply!r}"
        history.append(_turn(index, question, reply))
    assert [t.suspect_reply for t in history] == [
        context.me.declared_alibi.statement,
        *[follow_up()] * (len(QUESTIONS) - 1),
    ]


@pytest.mark.anyio
@pytest.mark.parametrize(("seed", "key"), _scenes())
async def test_s2d12_fake_alibi_question_asked_twice_still_passes_the_validator(
    seed: int, key: str
) -> None:
    validator = helpers.load("app.domain.reply_validator").SuspectReplyValidator()
    dossier = _dossier(seed)
    suspect_id = _suspect_id(seed, key)
    context = _domain().build_suspect_context(dossier, suspect_id)
    provider = FakeAiProvider(when_empty="valid")
    history: list[Any] = []
    for index, question in enumerate(ALIBI_QUESTIONS):
        reply = await _ask(provider, context, history, question)
        assert validator.validate(
            dossier, suspect_id, reply, history=history, question=question
        ) == ()
        history.append(_turn(index, question, reply))


def test_s2d12_follow_up_phrase_is_not_evaluated_by_s10_even_against_itself() -> None:
    seed = SEEDS[0]
    dossier = _dossier(seed)
    suspect_id = _suspect_id(seed, _keys(seed)[0])
    validator = helpers.load("app.domain.reply_validator").SuspectReplyValidator()
    history = [_turn(i, QUESTIONS[i], follow_up()) for i in range(1, 5)]

    codes = validator.validate(
        dossier, suspect_id, follow_up(), history=history, question="una pregunta nueva"
    )

    assert codes == ()
