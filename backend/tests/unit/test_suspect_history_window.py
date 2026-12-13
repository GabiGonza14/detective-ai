"""Red tests of S2-D-11 (Issue #30): dynamic character window over the suspect history.

Spec refs: plan section 2.4 ("Ventana dinamica por caracteres") and row S2-D-11 of section 11;
S2-AC 4 (history of the last 6 turns), 5 and 14 (nothing but authorized data reaches the LLM).

Design under test (see the interface in `_window_helpers.py`):

* the agent keeps up to 6 turns and drops whole turns, oldest first, until the JSON data block
  (measured by `contracts.suspect.request_data_chars`) fits `DATA_BUDGET_CHARS`;
* case, me, others, feedback and the player message are never trimmed;
* the persisted history is not modified (the window only shapes the LLM context);
* the character budget (3 characters per token) is an approximation. Real tokens are verified
  in S2-T15 with `prompt_eval_count`.

Deterministic, no network, no model: real `SuspectAgent` over `FakeAiProvider`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import _interrogation_helpers as helpers
import _window_helpers as win
import pytest
from test_gateway_suspect_reply import WORST_FEEDBACK, worst_case_request
from test_interrogation_service import NOW, TURN_SEED, FakeClock, open_game, turn_rows

from app.agents.suspect_agent import SuspectAgent
from app.ai.fake_provider import FakeAiProvider
from app.domain.game_service import GenerationGate
from app.domain.interrogation import Turn, history_window
from app.domain.interrogation_service import InterrogationService
from app.infra.sqlite_repository import SqliteCaseRepository
from contracts.suspect import MAX_HISTORY_TURNS, SuspectReplyRequest

BACKEND = Path(__file__).resolve().parents[2]
SUSPECT_PROMPT = BACKEND / "gateway" / "prompts" / "suspect_reply.v4.md"  # active (Issue #63)
OPEN = "<<<DATOS_JSON"
CLOSE = "DATOS_JSON>>>"
MAX_TURN = (500, 800)  # stored turn caps: player message and suspect reply
LONG_MESSAGE = ("¿Qué vio usted esa noche? " * 30)[:499].strip()

# S2-D-13: the model receives only the questions (<= 500 characters each), so the real worst case
# is about 7000 characters of data, below DATA_BUDGET_CHARS (9888). The window is a safety net
# that only acts with questions loaded with `<` / `>` (6 characters each once escaped). The tests
# that need the window to act use `HEAVY` stored turns; the stored replies are irrelevant to it.
HEAVY = win.HEAVY_BASE

# Per-turn sizes (player, suspect) of the scenarios of the window; 8 turns each, so that the
# agent also has to ignore the turns older than the last 6.
SCENARIOS: dict[str, list[tuple[int, int]]] = {
    "all_max": [MAX_TURN] * 8,
    "mixed": [MAX_TURN] * 4 + [(300, 500)] * 4,
    "short_tail": [MAX_TURN] * 5 + [(60, 90)] * 3,
}


def budgets() -> tuple[int, int, int]:
    return (
        win.contract("CONTEXT_BUDGET_CHARS"),
        win.contract("SYSTEM_PROMPT_RESERVE_CHARS"),
        win.contract("DATA_BUDGET_CHARS"),
    )


def data_chars(request: SuspectReplyRequest) -> int:
    return int(win.contract("request_data_chars")(request))


def worst_context() -> Any:
    return win.context_of(worst_case_request())


def protected(request: SuspectReplyRequest) -> dict[str, Any]:
    """Everything the window must never touch: the request without its history."""
    dumped = request.model_dump(mode="json")
    dumped.pop("history")
    return dumped


def assert_maximal_window(
    sent: SuspectReplyRequest, history: list[Turn], *, fits: bool = True
) -> None:
    """`sent.history` is the longest suffix of the last 6 turns that fits the data budget."""
    window = list(history_window(history))
    kept = len(sent.history)
    assert win.sent_questions(sent) == win.questions(window)[len(window) - kept :], (
        "kept questions must be the most recent ones, complete and in order"
    )
    _, _, data_budget = budgets()
    if fits:
        assert data_chars(sent) <= data_budget
    if kept < len(window):
        older = window[len(window) - kept - 1]
        assert data_chars(win.with_older_turn(sent, older)) > data_budget, (
            "a turn was dropped although it would still fit (minimum discard)"
        )


# ---------------------------------------------------------------------------
# contract constants and the measuring function (S2-D-11)
# ---------------------------------------------------------------------------
def test_s2d11_contract_constants_match_the_plan() -> None:
    assert win.contract("NUM_CTX") == 4096
    assert win.contract("SUSPECT_NUM_PREDICT") == 400
    assert win.contract("CHARS_PER_TOKEN") == 3
    context, reserve, data = budgets()
    assert context == (4096 - 400) * 3 == 11088
    assert isinstance(reserve, int)
    assert 0 < reserve < context
    assert data == context - reserve


def test_s2d11_request_data_chars_measures_the_gateway_json_exactly() -> None:
    request = SuspectReplyRequest.model_validate(
        {**worst_case_request(), "player_message": "a<b>c <<>> ñandú"}
    )
    expected = len(win.gateway_data(request))
    assert data_chars(request) == expected
    # Each of the 6 brackets weighs 6 (its `<` / `>` escape): 5 more than a letter.
    plain = request.model_copy(update={"player_message": "a_b_c ____ ñandú"})
    assert data_chars(request) - data_chars(plain) == 6 * 5


def test_s2d11_request_data_chars_omits_null_fields_like_the_gateway() -> None:
    base = worst_case_request()
    base["me"] = {k: v for k, v in base["me"].items() if k != "whereabouts"}
    base["feedback"] = None
    request = SuspectReplyRequest.model_validate(base)
    data = win.gateway_data(request)
    assert "null" not in data
    assert data_chars(request) == len(data)


def test_s2d11_request_data_chars_counts_characters_not_bytes() -> None:
    request = SuspectReplyRequest.model_validate(
        {**worst_case_request(), "player_message": "ñ" * 10}
    )
    assert data_chars(request) == len(win.gateway_data(request))
    assert len(win.gateway_data(request).encode("utf-8")) > data_chars(request)


# ---------------------------------------------------------------------------
# 1. normal game: short turns, no change (S2-AC 4)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
@pytest.mark.parametrize("count", [0, 1, 3, MAX_HISTORY_TURNS])
async def test_s2d11_normal_game_sends_every_short_turn_complete_and_in_order(count: int) -> None:
    turns = win.make_turns([(60, 90)] * count)
    sent = await win.sent_request(worst_context(), turns)
    assert win.sent_questions(sent) == win.questions(turns)
    assert data_chars(sent) <= budgets()[2]


@pytest.mark.anyio
async def test_s2d11_normal_game_with_more_than_six_short_turns_keeps_the_last_six() -> None:
    turns = win.make_turns([(60, 90)] * 15)
    sent = await win.sent_request(worst_context(), turns)
    assert win.sent_questions(sent) == win.questions(turns[-MAX_HISTORY_TURNS:])


# ---------------------------------------------------------------------------
# 2. real worst case (S2-D-13): the six questions fit with no trimming; the window is a net
# ---------------------------------------------------------------------------
@pytest.mark.anyio
@pytest.mark.parametrize("persisted", [MAX_HISTORY_TURNS, 12])
async def test_s2d13_worst_case_with_six_full_questions_fits_without_dropping_any(
    persisted: int,
) -> None:
    turns = win.make_turns([MAX_TURN] * persisted)
    sent = await win.sent_request(
        worst_context(), turns, "¿Qué vio usted esa noche? " * 19, feedback=WORST_FEEDBACK
    )
    assert data_chars(sent) <= budgets()[2]
    assert win.sent_questions(sent) == win.questions(turns)[persisted - MAX_HISTORY_TURNS :]
    assert len(sent.history) == MAX_HISTORY_TURNS, "no turn is dropped: replies no longer count"
    assert all(len(turn.player) == MAX_TURN[0] for turn in sent.history)


@pytest.mark.anyio
@pytest.mark.parametrize("persisted", [MAX_HISTORY_TURNS, 12])
async def test_s2d11_worst_case_fits_the_data_budget_dropping_the_oldest_whole_turns(
    persisted: int,
) -> None:
    turns = win.make_turns([MAX_TURN] * persisted, player_base=HEAVY)
    sent = await win.sent_request(
        worst_context(), turns, "¿Qué vio usted esa noche? " * 19, feedback=WORST_FEEDBACK
    )
    kept = len(sent.history)
    assert data_chars(sent) <= budgets()[2]
    assert 0 < kept < MAX_HISTORY_TURNS, "at least one turn dropped, but not all of them"
    assert win.sent_questions(sent) == win.questions(turns)[persisted - kept :]
    for turn in sent.history:  # whole questions only: no half-cut text
        assert len(turn.player) == MAX_TURN[0]


# ---------------------------------------------------------------------------
# 3. minimum discard
# ---------------------------------------------------------------------------
@pytest.mark.anyio
@pytest.mark.parametrize("scenario", sorted(SCENARIOS))
@pytest.mark.parametrize("with_feedback", [False, True])
async def test_s2d11_discards_only_what_is_needed(scenario: str, with_feedback: bool) -> None:
    turns = win.make_turns(SCENARIOS[scenario], player_base=HEAVY)
    sent = await win.sent_request(
        worst_context(),
        turns,
        "¿Qué vio usted esa noche? " * 19,
        feedback=WORST_FEEDBACK if with_feedback else (),
    )
    assert_maximal_window(sent, turns)


@pytest.mark.anyio
async def test_s2d11_minimum_discard_with_the_worst_case_explicit() -> None:
    turns = win.make_turns([MAX_TURN] * MAX_HISTORY_TURNS, player_base=HEAVY)
    sent = await win.sent_request(worst_context(), turns, feedback=WORST_FEEDBACK)
    kept = len(sent.history)
    assert kept < MAX_HISTORY_TURNS
    one_more = win.with_older_turn(sent, turns[MAX_HISTORY_TURNS - kept - 1])
    assert data_chars(sent) <= budgets()[2] < data_chars(one_more)


# ---------------------------------------------------------------------------
# 4. protected data and retries with feedback
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s2d11_window_never_touches_the_protected_fields() -> None:
    base = worst_case_request()
    context = win.context_of(base)
    message = "¿Qué vio usted esa noche? " * 19
    turns = win.make_turns([MAX_TURN] * MAX_HISTORY_TURNS, player_base=HEAVY)

    windowed = await win.sent_request(context, turns, message, feedback=WORST_FEEDBACK)
    bare = await win.sent_request(context, (), message, feedback=WORST_FEEDBACK)

    assert len(windowed.history) < MAX_HISTORY_TURNS  # the window did act
    assert protected(windowed) == protected(bare)
    dumped = windowed.model_dump(mode="json", exclude_none=True)
    for key in ("case", "me", "others"):
        assert dumped[key] == context.model_dump(mode="json", exclude_none=True)[key]
    assert windowed.player_message == message
    assert windowed.feedback == list(WORST_FEEDBACK)
    assert windowed.me.declared_alibi.statement == base["me"]["declared_alibi"]["statement"]
    assert windowed.me.secret == base["me"]["secret"]
    assert windowed.me.authorized_facts == base["me"]["authorized_facts"]
    assert [s.model_dump() for s in windowed.me.whereabouts or []] == base["me"]["whereabouts"]


@pytest.mark.anyio
async def test_s2d11_retry_with_max_feedback_recomputes_the_window_and_still_fits() -> None:
    context = worst_context()
    turns = win.make_turns([MAX_TURN] * MAX_HISTORY_TURNS, player_base=HEAVY)
    message = "¿Qué vio usted esa noche? " * 19

    first = await win.sent_request(context, turns, message, attempt=1)
    retry = await win.sent_request(
        context, turns, message, attempt=2, feedback=WORST_FEEDBACK
    )

    assert len(WORST_FEEDBACK) == 4  # MAX_FEEDBACK
    assert data_chars(first) <= budgets()[2]
    assert data_chars(retry) <= budgets()[2]
    assert len(retry.history) <= len(first.history)
    assert retry.feedback == list(WORST_FEEDBACK)
    assert_maximal_window(retry, turns)


@pytest.mark.anyio
async def test_s2d11_history_is_dropped_before_anything_else_when_nothing_fits() -> None:
    base = worst_case_request()
    for place in base["case"]["locations"]:
        place["description"] = "Sala muy grande. " * 400  # unbounded by contract: 6800 chars
    context = win.context_of(base)
    turns = win.make_turns([(60, 90)] * 3)

    sent = await win.sent_request(context, turns, feedback=WORST_FEEDBACK)

    assert sent.history == []  # all the history goes; the rest is delivered untouched
    assert sent.case.locations[0].description == base["case"]["locations"][0]["description"]
    assert sent.feedback == list(WORST_FEEDBACK)
    assert sent.player_message == win.MESSAGE


@pytest.mark.anyio
async def test_s2d11_window_does_not_mutate_the_given_history() -> None:
    turns = win.make_turns([MAX_TURN] * 8)
    snapshot = list(turns)
    await win.sent_request(worst_context(), turns)
    assert turns == snapshot


# ---------------------------------------------------------------------------
# 5. `<` and `>` weigh 6
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s2d11_angle_brackets_count_with_their_escape() -> None:
    context = worst_context()
    letters = win.make_turns([MAX_TURN] * MAX_HISTORY_TURNS)
    brackets = [
        Turn(
            index=t.index,
            player_message="<" * len(t.player_message),
            suspect_reply=">" * len(t.suspect_reply),
        )
        for t in letters
    ]

    with_letters = await win.sent_request(context, letters)
    with_brackets = await win.sent_request(context, brackets)

    assert len(with_brackets.history) < len(with_letters.history)
    assert_maximal_window(with_brackets, brackets)
    assert_maximal_window(with_letters, letters)


# ---------------------------------------------------------------------------
# 6. the persisted history does not change (service level)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s2d11_persisted_history_keeps_every_turn_after_a_windowed_turn(
    tmp_path: Path,
) -> None:
    repo = SqliteCaseRepository(str(tmp_path / "window.sqlite3"))
    game = open_game(repo, helpers.SEEDS[0])
    suspect = game.first
    seeded = win.make_turns([MAX_TURN] * 8, player_base=HEAVY)
    for turn in seeded:
        repo.append_turn(
            game.id, suspect.id, turn.index, turn.player_message, turn.suspect_reply, NOW
        )
    before = turn_rows(tmp_path / "window.sqlite3")
    assert len(before) == 8

    fake = FakeAiProvider(clock=FakeClock(), when_empty="valid")
    service = InterrogationService(
        repository=repo,
        responder=SuspectAgent(provider=fake),
        gate=GenerationGate(),
        clock=FakeClock(),
        seed_source=lambda: TURN_SEED,
    )
    turn, remaining = await service.send_message(game.id, suspect.id, LONG_MESSAGE)

    sent = fake.reply_calls[-1].request
    assert 0 < len(sent.history) < MAX_HISTORY_TURNS, "precondition: the window must drop turns"
    assert data_chars(sent) <= budgets()[2]
    assert win.sent_questions(sent) == win.questions(seeded)[8 - len(sent.history) :]
    after = turn_rows(tmp_path / "window.sqlite3")
    assert after[:8] == before  # the LLM window never rewrote or deleted a stored turn
    assert len(after) == 9
    assert after[8][2:] == (8, turn.player_message, turn.suspect_reply)
    assert remaining == 20 - 9


# ---------------------------------------------------------------------------
# 7. global budget: data + system prompt + delimiters (S2-D-11)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
@pytest.mark.parametrize("player_base", [win.PLAYER_BASE, HEAVY], ids=["plain", "heavy"])
async def test_s2d11_global_budget_holds_in_the_worst_case(player_base: str) -> None:
    context_budget, reserve, _ = budgets()
    prompt = SUSPECT_PROMPT.read_text(encoding="utf-8")
    delimiters = len(f"{OPEN}\n") + len(f"\n{CLOSE}")
    turns = win.make_turns([MAX_TURN] * MAX_HISTORY_TURNS, player_base=player_base)

    sent = await win.sent_request(
        worst_context(), turns, "¿Qué vio usted esa noche? " * 19, feedback=WORST_FEEDBACK
    )

    assert len(prompt) + delimiters <= reserve, (
        f"system prompt {len(prompt)} + delimiters {delimiters} exceed the reserve {reserve}"
    )
    assert data_chars(sent) + len(prompt) + delimiters <= context_budget
    # the reserve is not an arbitrary number: the budgets add up to the whole window
    assert budgets()[2] + reserve == context_budget
