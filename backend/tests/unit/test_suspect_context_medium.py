"""S4-T12 (Red): authorized suspect context of Medium cases (4 suspects, one innocent liar).

Spec refs: S4-BR-10, S4-R-18; S4-AC-36 (Medium part and Easy regression); plan 5.4
(S4-D-10: `MAX_OTHERS = 3`; `build_suspect_context` rule confirmed by the director, 10/12/2026).

Rule under test (plan 5.4): the real whereabouts are sent only if the suspect is not the culprit
AND every place of his `whereabouts` is the place of his declared alibi. So:

* culprit and Medium liar: `me.whereabouts is None` (the shape does not tell them apart), with
  their declared alibi, their secret and their authorized facts;
* honest innocents (Easy and Medium): their real whereabouts, exactly as in D-2 of S2.

RED today: `build_suspect_context` only hides the whereabouts of the culprit, so the liar receives
his real place; and the contract `SuspectReplyRequest` accepts at most 2 `others`, so the agent
cannot build the request of a 4-suspect case (`InvalidSuspectRequestError`).
"""

from __future__ import annotations

import json
from typing import Any

import _interrogation_helpers as helpers
import _medium_helpers as mh
import pytest

from app.agents.suspect_agent import SuspectAgent
from app.ai.fake_provider import FakeAiProvider
from app.domain.interrogation import build_suspect_context
from app.domain.models import normalize_text

SEEDS = helpers.SEEDS  # 50 three-digit seeds (no clash with HH:MM tokens in the leak search)
NEUTRAL = "¿Dónde estaba usted cuando ocurrió el robo?"


def context_of(seed: int, suspect: Any) -> Any:
    suspect_id = helpers.suspect_ids(mh.medium_case(seed))[suspect.public.key]
    return build_suspect_context(mh.medium_dossier(seed), suspect_id)


def dump(context: Any) -> dict[str, Any]:
    return context.model_dump(mode="json", exclude_none=True)


def expected_medium_context(case: Any, suspect_key: str) -> dict[str, Any]:
    """Authorized content of a Medium suspect: the Easy shape, no whereabouts for the liar too."""
    expected = helpers.expected_context(case, suspect_key)
    if suspect_key == mh.liar_of(case).public.key:
        expected["me"].pop("whereabouts", None)
    return expected


def leaks_of(blob: str, case: Any, suspect_key: str, seed: int) -> list[str]:
    """Values that a suspect must never receive (spec section 6) found in `blob`.

    The hours of the real crime are left out of the search: in Medium the alibi interval of a
    suspect may legitimately start or end at the minute the culprit arrived or left.
    """
    found = helpers.find_leaks(blob, case, suspect_key, seed)
    return [leak for leak in found if not leak.startswith("real crime time")]


# ---------------------------------------------------------------------------
# build_suspect_context in Medium (S4-BR-10)
# ---------------------------------------------------------------------------
def test_s4_br10_medium_cases_have_four_suspects_and_exactly_one_liar() -> None:
    for seed in SEEDS:
        case = mh.medium_case(seed)
        assert len(case.suspects) == 4, seed
        liar = mh.liar_of(case)
        assert liar.public.key != case.solution.culprit_key, seed
        assert len(mh.honest_innocents_of(case)) == 2, seed


def test_s4_br10_liar_gets_no_whereabouts_but_his_declared_alibi_and_secret() -> None:
    for seed in SEEDS:
        case = mh.medium_case(seed)
        liar = mh.liar_of(case)
        context = context_of(seed, liar)
        alibi = liar.private.declared_alibi
        assert context.me.whereabouts is None, seed
        assert "whereabouts" not in dump(context)["me"], seed
        assert context.me.declared_alibi.place == helpers.place_name(case, alibi.location_key)
        assert context.me.declared_alibi.start == helpers.hhmm(alibi.interval.start), seed
        assert context.me.declared_alibi.end == helpers.hhmm(alibi.interval.end), seed
        assert context.me.declared_alibi.statement == alibi.base_text, seed
        assert context.me.secret == liar.private.secret, seed
        assert context.me.authorized_facts == liar.private.authorized_facts, seed


def test_s4_br10_culprit_still_gets_no_whereabouts() -> None:
    for seed in SEEDS:
        case = mh.medium_case(seed)
        culprit = next(s for s in case.suspects if s.public.key == case.solution.culprit_key)
        context = context_of(seed, culprit)
        assert context.me.whereabouts is None, seed
        assert context.me.secret == culprit.private.secret, seed


def test_s4_br10_honest_innocents_of_medium_get_their_real_whereabouts() -> None:
    """D-2: the innocent whose declared place is his real one receives his real stays."""
    for seed in SEEDS:
        case = mh.medium_case(seed)
        for suspect in mh.honest_innocents_of(case):
            context = context_of(seed, suspect)
            expected = [
                {
                    "place": helpers.place_name(case, key),
                    "start": helpers.hhmm(interval.start),
                    "end": helpers.hhmm(interval.end),
                }
                for key, interval in suspect.private.whereabouts
            ]
            assert dump(context)["me"]["whereabouts"] == expected, (seed, suspect.public.key)


def test_s4_r18_medium_others_are_the_three_other_suspects_with_name_and_role() -> None:
    for seed in SEEDS:
        case = mh.medium_case(seed)
        for suspect in case.suspects:
            context = context_of(seed, suspect)
            expected = [
                {"name": s.public.name, "role": s.public.role}
                for s in case.suspects
                if s.public.key != suspect.public.key
            ]
            assert len(context.others) == 3, (seed, suspect.public.key)
            assert dump(context)["others"] == expected, (seed, suspect.public.key)


def test_s4_r18_medium_context_is_exactly_the_authorized_one_for_the_four_suspects() -> None:
    for seed in SEEDS:
        case = mh.medium_case(seed)
        for suspect in case.suspects:
            key = suspect.public.key
            assert dump(context_of(seed, suspect)) == expected_medium_context(case, key), (
                seed,
                key,
            )


def test_s4_r18_medium_context_never_carries_the_solution_or_private_data_of_others() -> None:
    for seed in SEEDS:
        case = mh.medium_case(seed)
        for suspect in case.suspects:
            blob = json.dumps(dump(context_of(seed, suspect)), ensure_ascii=False)
            found = leaks_of(blob, case, suspect.public.key, seed)
            assert found == [], (seed, suspect.public.key, found)


# ---------------------------------------------------------------------------
# Easy keeps D-2 of S2 (S4-AC-36)
# ---------------------------------------------------------------------------
def test_s4_ac36_easy_context_is_exactly_d2_of_s2_for_every_suspect() -> None:
    for seed in SEEDS:
        case = helpers.generate_case(seed)
        dossier = helpers.dossier_from_canonical(case)
        ids = helpers.suspect_ids(case)
        for suspect in case.suspects:
            key = suspect.public.key
            context = build_suspect_context(dossier, ids[key])
            assert dump(context) == helpers.expected_context(case, key), (seed, key)
            assert len(context.others) == 2, (seed, key)
            culprit = key == case.solution.culprit_key
            assert (context.me.whereabouts is None) == culprit, (seed, key)


# ---------------------------------------------------------------------------
# Fake provider that records the requests (S4-AC-36)
# ---------------------------------------------------------------------------
async def request_sent(seed: int, suspect: Any) -> Any:
    provider = FakeAiProvider(when_empty="valid")
    await SuspectAgent(provider=provider).reply(
        context_of(seed, suspect), (), NEUTRAL, attempt=1, timeout_s=30.0, seed=7
    )
    assert len(provider.reply_calls) == 1
    return provider.reply_calls[0].request


@pytest.mark.anyio
@pytest.mark.parametrize("seed", SEEDS[:12])
async def test_s4_ac36_request_of_the_liar_does_not_contain_his_real_place(seed: int) -> None:
    case = mh.medium_case(seed)
    liar = mh.liar_of(case)
    request = await request_sent(seed, liar)
    data = request.model_dump(mode="json", exclude_none=True)
    declared = helpers.place_name(case, liar.private.declared_alibi.location_key)
    real_keys = mh.real_place_keys(liar)
    assert liar.private.declared_alibi.location_key not in real_keys
    real_names = [helpers.place_name(case, key) for key in sorted(real_keys)]

    assert "whereabouts" not in data["me"]
    assert data["me"]["declared_alibi"]["place"] == declared
    # The public list of the 4 places of the case is the only place where the real name may appear.
    public_places = {p["name"] for p in data["case"]["locations"]}
    assert set(real_names) <= public_places
    data["case"].pop("locations")
    rest = normalize_text(json.dumps(data, ensure_ascii=False))
    for name in real_names:
        assert normalize_text(name) not in rest, f"real place {name!r} reached the request"


@pytest.mark.anyio
@pytest.mark.parametrize("seed", SEEDS[:12])
async def test_s4_ac36_request_has_three_others_and_only_authorized_data_for_every_suspect(
    seed: int,
) -> None:
    case = mh.medium_case(seed)
    liar_key = mh.liar_of(case).public.key
    for suspect in case.suspects:
        key = suspect.public.key
        request = await request_sent(seed, suspect)
        data = request.model_dump(mode="json", exclude_none=True)
        assert len(request.others) == 3, (seed, key)
        assert {tuple(o) for o in data["others"]} == {("name", "role")}, (seed, key)
        culprit = key == case.solution.culprit_key
        hidden = culprit or key == liar_key
        assert (request.me.whereabouts is None) == hidden, (seed, key)
        found = leaks_of(json.dumps(data, ensure_ascii=False), case, key, seed)
        assert found == [], (seed, key, found)


@pytest.mark.anyio
@pytest.mark.parametrize("seed", SEEDS[:12])
async def test_s4_ac36_request_of_an_honest_innocent_has_his_real_whereabouts(seed: int) -> None:
    case = mh.medium_case(seed)
    for suspect in mh.honest_innocents_of(case):
        request = await request_sent(seed, suspect)
        assert request.me.whereabouts is not None
        assert [(s.place, s.start, s.end) for s in request.me.whereabouts] == [
            (helpers.place_name(case, key), helpers.hhmm(iv.start), helpers.hhmm(iv.end))
            for key, iv in suspect.private.whereabouts
        ]
