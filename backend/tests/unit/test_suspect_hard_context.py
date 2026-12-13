"""Red tests of the Hard-level interrogation context and prompt selection (S4-T17, Issue #50).

Spec refs: S4-AC-22, S4-AC-41, S4-BR-10, S4-R-36, S4-R-18; plan 6.5, 6.6 and 6.7.

The real `SuspectAgent` runs over `FakeAiProvider`, which records the request it receives, so no
network and no model are involved. Two kinds of cases are used:

* the hand-built Hard case of `_hard_cases.py` (the validator already approves it): it exists
  today, so its tests are Red only where the behaviour is missing (the evasive prompt version);
* the 1,000 seeds of the Hard engine (S4-T16, delivered in parallel). RED EXPECTED until the
  engine exists: `CaseFactsEngine.generate(level=Level.HARD, ...)` raises `ValueError`, so the
  tests that use the `engine_cases` fixture fail (error in the fixture), without `skip`.

Interface imposed on the production code (developer, Green phase)
    contracts.suspect.EVASIVE_PROMPT_VERSION == "suspect_reply.evasive.v1"
    app.agents.suspect_agent._build_request: `prompt_version=EVASIVE_PROMPT_VERSION` when
        `me.cooperative` is false; otherwise the default (the request of a cooperative suspect
        is byte for byte the one of today).
    `build_suspect_context` and the validators S-1..S-10 do not change.
"""

from __future__ import annotations

from typing import Any

import _hard_cases as hc
import _interrogation_helpers as helpers
import _window_helpers as win
import pytest
import test_gateway_suspect_reply as gwt

from app.agents.suspect_agent import SuspectAgent
from app.ai.fake_provider import FakeAiProvider
from app.domain import facts_engine
from app.domain.catalogs import easy_v1
from app.domain.interrogation import build_suspect_context
from app.domain.models import Level, normalize_text
from app.domain.reply_validator import SuspectReplyValidator
from contracts.suspect import (
    DATA_BUDGET_CHARS,
    MAX_OTHERS,
    SUSPECT_PROMPT_VERSION,
    SuspectReplyRequest,
    request_data_chars,
    serialize_request_data,
)

SEEDS = range(1000)
HARD_SEED = 4417
HIDDEN = ("s_ana", "s_dario", "s_elena")  # culprit and the two liars (S4-BR-10)
MAX_ALIBI_CHARS = 140
MAX_FACT_CHARS = 120
ACTIVE_PREFIX = '{"prompt_version":"suspect_reply.v4","language":"es","case":'  # Issue #63: v4


def evasive_version() -> str:
    return str(win.contract("EVASIVE_PROMPT_VERSION"))


@pytest.fixture(scope="module")
def engine_cases() -> list[Any]:
    engine = facts_engine.CaseFactsEngine(catalog=easy_v1)
    return [engine.generate(level=Level.HARD, seed=seed) for seed in SEEDS]


def suspect_of(case: Any, key: str) -> Any:
    return next(s for s in case.suspects if s.public.key == key)


def context_of(case: Any, key: str) -> Any:
    dossier = helpers.dossier_from_canonical(case)
    return build_suspect_context(dossier, helpers.suspect_ids(case)[key])


async def request_for(case: Any, key: str) -> SuspectReplyRequest:
    """The request the agent sends when the player asks `key` about the alibi."""
    return await win.sent_request(context_of(case, key), [])


async def first_reply(case: Any, key: str) -> str:
    context = context_of(case, key)
    draft = await SuspectAgent(provider=FakeAiProvider(when_empty="valid")).reply(
        context, [], win.MESSAGE, attempt=1, timeout_s=30.0, seed=7, feedback=()
    )
    return str(draft.reply)


# ---------------------------------------------------------------------------
# context: only the authorized data (S4-BR-10, S4-AC-22)
# ---------------------------------------------------------------------------
def test_s4_br10_hard_hand_case_liars_and_culprit_get_no_whereabouts_honest_do(
    build: Any,
) -> None:
    case = hc.hard_case(build)
    for key in hc.PEOPLE:
        me = context_of(case, key).me
        if key in HIDDEN:
            assert me.whereabouts is None, key
            continue
        place, start, end = hc.REAL[key]
        name = next(loc.name for loc in case.locations if loc.key == place)
        assert [(s.place, s.start, s.end) for s in me.whereabouts] == [
            (name, hc.hhmm(start), hc.hhmm(end))
        ], key


def test_s4_ac22_hard_hand_case_context_is_exactly_the_authorized_one(build: Any) -> None:
    case = hc.hard_case(build)
    for key in hc.PEOPLE:
        expected = helpers.expected_context(case, key)
        if key in HIDDEN:
            expected["me"].pop("whereabouts", None)
        actual = context_of(case, key).model_dump(mode="json", exclude_none=True)
        assert actual == expected, key


def test_s4_ac22_hard_hand_case_others_are_the_four_other_suspects_by_name_and_role(
    build: Any,
) -> None:
    case = hc.hard_case(build)
    assert MAX_OTHERS == 4
    for key in hc.PEOPLE:
        others = context_of(case, key).others
        expected = [(name, role) for k, (name, role, _) in hc.PEOPLE.items() if k != key]
        assert [(o.name, o.role) for o in others] == expected, key
        assert len(others) == 4
        assert all(set(o.model_dump()) == {"name", "role"} for o in others)


def test_s4_ac22_hard_hand_case_cooperative_flags_follow_the_two_evasive_suspects(
    build: Any,
) -> None:
    case = hc.hard_case(build)
    flags = {key: context_of(case, key).me.cooperative for key in hc.PEOPLE}
    assert {key for key, cooperative in flags.items() if not cooperative} == set(hc.EVASIVE)


@pytest.mark.anyio
async def test_s4_ac22_hard_hand_case_requests_leak_no_solution_and_no_foreign_context(
    build: Any,
) -> None:
    case = hc.hard_case(build)
    for key in hc.PEOPLE:
        request = await request_for(case, key)
        blob = serialize_request_data(request)
        assert helpers.find_leaks(blob, case, key, HARD_SEED) == [], key
        has_whereabouts = '"whereabouts"' in blob
        assert has_whereabouts is (key not in HIDDEN), key


@pytest.mark.anyio
async def test_s4_ac22_hard_hand_case_companion_travels_only_as_text_of_the_own_alibi(
    build: Any,
) -> None:
    case = hc.hard_case(build)
    for key in hc.PEOPLE:
        companion = hc.PEOPLE[hc.DECLARED[key][1]][0]
        request = await request_for(case, key)
        assert companion in request.me.declared_alibi.statement, key
        assert companion in [o.name for o in request.others], key
        own_alibi = request.me.declared_alibi.model_copy(update={"statement": ""})
        trimmed = request.model_copy(
            update={
                "others": [],
                "me": request.me.model_copy(
                    update={"declared_alibi": own_alibi, "authorized_facts": []}
                ),
            }
        )
        rest = normalize_text(serialize_request_data(trimmed))
        assert normalize_text(companion) not in rest, key


# ---------------------------------------------------------------------------
# prompt selection by the agent (S4-AC-41, plan 6.5)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac41_agent_marks_the_evasive_prompt_only_for_non_cooperative_suspects(
    build: Any,
) -> None:
    case = hc.hard_case(build)
    for key in hc.PEOPLE:
        request = await request_for(case, key)
        expected = evasive_version() if key in hc.EVASIVE else SUSPECT_PROMPT_VERSION
        assert request.prompt_version == expected, key
        assert request.me.cooperative is (key not in hc.EVASIVE), key


@pytest.mark.anyio
async def test_s4_ac41_evasive_request_carries_the_declared_alibi_place_span_and_companion(
    build: Any,
) -> None:
    case = hc.hard_case(build)
    for key in hc.EVASIVE:
        place, companion_key, start, end = hc.DECLARED[key]
        request = await request_for(case, key)
        alibi = request.me.declared_alibi
        assert request.prompt_version == evasive_version()
        assert alibi.place == next(loc.name for loc in case.locations if loc.key == place)
        assert (alibi.start, alibi.end) == (hc.hhmm(start), hc.hhmm(end))
        assert hc.PEOPLE[companion_key][0] in alibi.statement
        assert alibi.statement == suspect_of(case, key).private.declared_alibi.base_text


@pytest.mark.anyio
async def test_s4_ac41_cooperative_request_of_hard_is_byte_for_byte_the_current_one(
    build: Any,
) -> None:
    case = hc.hard_case(build)
    for key in hc.HONEST:
        request = await request_for(case, key)
        assert request.prompt_version == "suspect_reply.v4"
        assert serialize_request_data(request).startswith(ACTIVE_PREFIX)


@pytest.mark.anyio
@pytest.mark.parametrize("level", [Level.EASY, Level.MEDIUM], ids=["easy", "medium"])
async def test_s4_ac41_easy_and_medium_requests_use_the_active_cooperative_prompt_byte_for_byte(
    level: Level,
) -> None:
    engine = facts_engine.CaseFactsEngine(catalog=easy_v1)
    for seed in range(5):
        case = engine.generate(level=level, seed=seed)
        for suspect in case.suspects:
            request = await request_for(case, suspect.public.key)
            assert request.me.cooperative is True
            assert request.prompt_version == "suspect_reply.v4"
            assert serialize_request_data(request).startswith(ACTIVE_PREFIX)


# ---------------------------------------------------------------------------
# the Fake: first reply repeats the declared alibi and passes S-1..S-10 (plan 6.5)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_t17_fake_first_reply_of_the_hand_built_hard_case_passes_s1_to_s10(
    build: Any,
) -> None:
    case = hc.hard_case(build)
    dossier = helpers.dossier_from_canonical(case)
    ids = helpers.suspect_ids(case)
    validator = SuspectReplyValidator()
    for suspect in case.suspects:
        key = suspect.public.key
        reply = await first_reply(case, key)
        assert reply == suspect.private.declared_alibi.base_text, key
        assert validator.validate(dossier, ids[key], reply, question=win.MESSAGE) == (), key


@pytest.mark.anyio
async def test_s4_t17_fake_first_reply_passes_s1_to_s10_for_all_five_suspects_of_1000_seeds(
    engine_cases: list[Any],
) -> None:
    validator = SuspectReplyValidator()
    failures: list[str] = []
    for seed, case in enumerate(engine_cases):
        assert len(case.suspects) == 5
        dossier = helpers.dossier_from_canonical(case)
        ids = helpers.suspect_ids(case)
        for suspect in case.suspects:
            key = suspect.public.key
            reply = await first_reply(case, key)
            codes = validator.validate(dossier, ids[key], reply, question=win.MESSAGE)
            if codes:
                failures.append(f"seed {seed} {key}: {codes}")
    assert failures == [], failures[:10]


# ---------------------------------------------------------------------------
# bounds of the worst case are derived from the engine (plan 6.6, test 3)
# ---------------------------------------------------------------------------
def test_s4_t17_real_hard_alibis_and_authorized_facts_stay_within_the_worst_case_bounds(
    engine_cases: list[Any],
) -> None:
    too_long: list[str] = []
    for seed, case in enumerate(engine_cases):
        for suspect in case.suspects:
            private = suspect.private
            if len(private.declared_alibi.base_text) > MAX_ALIBI_CHARS:
                too_long.append(f"seed {seed} {suspect.public.key} alibi")
            too_long += [
                f"seed {seed} {suspect.public.key} fact {i}"
                for i, fact in enumerate(private.authorized_facts)
                if len(fact) > MAX_FACT_CHARS
            ]
    assert too_long == [], too_long[:10]


@pytest.mark.anyio
async def test_s4_t17_real_hard_requests_never_exceed_the_data_of_the_worst_case_fixture(
    engine_cases: list[Any],
) -> None:
    worst = SuspectReplyRequest.model_validate(gwt.worst_case_request(cooperative=False))
    assert request_data_chars(worst) <= DATA_BUDGET_CHARS
    bare = {"history": [], "feedback": None, "player_message": "x"}
    ceiling = request_data_chars(worst.model_copy(update=bare))
    over: list[str] = []
    for seed, case in enumerate(engine_cases):
        for suspect in case.suspects:
            request = await request_for(case, suspect.public.key)
            assert len(request.others) == 4
            size = request_data_chars(request.model_copy(update=bare))
            if size > ceiling:
                over.append(f"seed {seed} {suspect.public.key}: {size} > {ceiling}")
    assert over == [], over[:10]
