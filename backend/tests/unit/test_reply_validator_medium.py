"""S4-T12 (Red): `SuspectReplyValidator` over Medium cases (4 suspects, one innocent liar).

Spec refs: S2-AC-6 (declared alibi), S2-R-8; S4-BR-10, S4-R-18; plan 5.4 ("S2-R-8 y S2-AC-6: no
exigen cambio de código"; "Validadores con 4 sospechosos").

The validator is lexical and reads only `declared_alibi`, never `whereabouts`: for the liar the
"declared alibi" is the false place he claims. So

* the first reply of the Fake (the statement of the declared alibi) and the follow-up text of the
  Fake (6 words, below the 8 of S-10) are accepted for the 4 suspects, 1,000 Medium seeds;
* a reply of the liar that keeps his declared place and hours is accepted; one with his real
  place (and the hours of his alibi, or a first-person presence or movement verb) breaks S-6;
* the 4 suspects of a case may mention each other and the victim (S-3) and may not repeat the
  private text of any of the other 3 (S-9).

Most checks go green as soon as the Medium engine exists (the validator already iterates over the
suspects of the dossier). The tests that go through the Fake provider and the agent are RED today:
`SuspectReplyRequest` accepts at most 2 `others` (S4-D-10 makes it 3).
"""

from __future__ import annotations

from typing import Any

import _interrogation_helpers as helpers
import _medium_helpers as mh
import pytest

from app.agents.suspect_agent import SuspectAgent
from app.ai.fake_provider import FAKE_FOLLOW_UP_REPLY, FakeAiProvider
from app.domain.interrogation import InterrogationDossier, Turn, build_suspect_context
from app.domain.reply_validator import MIN_REPETITION_WORDS, SuspectReplyValidator

SEEDS = mh.MEDIUM_SEEDS  # 1,000 seeds
SAMPLE = tuple(range(0, 1000, 5))  # 200 seeds for the rules that build text per pair
QUESTION = "¿Dónde estaba usted cuando ocurrió el robo?"
MAX_SHOWN = 5


def validate(seed: int, index: int, text: str, **kwargs: Any) -> tuple[str, ...]:
    dossier = mh.medium_dossier(seed)
    return SuspectReplyValidator().validate(dossier, dossier.suspects[index].id, text, **kwargs)


def place_of(dossier: Any, location_key: str) -> str:
    return next(loc.name for loc in dossier.locations if loc.key == location_key)


def first_turn(text: str) -> Turn:
    return Turn(index=1, player_message=QUESTION, suspect_reply=text)


def assert_no_failures(failures: list[str]) -> None:
    assert not failures, f"{len(failures)} failures; first: {failures[:MAX_SHOWN]}"


# ---------------------------------------------------------------------------
# Default texts of the Fake are accepted for the 4 suspects (S-1..S-10)
# ---------------------------------------------------------------------------
def test_s4_t12_first_reply_of_the_fake_is_accepted_for_the_four_suspects() -> None:
    failures: list[str] = []
    for seed in SEEDS:
        dossier = mh.medium_dossier(seed)
        for index, suspect in enumerate(dossier.suspects):
            context = build_suspect_context(dossier, suspect.id)
            codes = validate(seed, index, context.me.declared_alibi.statement)
            if codes:
                failures.append(f"seed={seed} suspect={index} codes={codes}")
    assert_no_failures(failures)


def test_s4_t12_follow_up_text_of_the_fake_is_accepted_for_the_four_suspects() -> None:
    assert len(FAKE_FOLLOW_UP_REPLY.split()) < MIN_REPETITION_WORDS
    failures: list[str] = []
    for seed in SEEDS:
        dossier = mh.medium_dossier(seed)
        for index, suspect in enumerate(dossier.suspects):
            statement = suspect.declared_alibi.statement
            codes = validate(
                seed,
                index,
                FAKE_FOLLOW_UP_REPLY,
                history=(first_turn(statement),),
                question="¿Quiere añadir algo más?",
            )
            if codes:
                failures.append(f"seed={seed} suspect={index} codes={codes}")
    assert_no_failures(failures)


@pytest.mark.anyio
@pytest.mark.parametrize("seed", range(0, 1000, 25))
async def test_s4_t12_reply_produced_by_the_fake_provider_passes_the_validator(seed: int) -> None:
    """End to end with the real Fake: context -> agent -> draft -> validator, 4 suspects."""
    dossier = mh.medium_dossier(seed)
    for index, suspect in enumerate(dossier.suspects):
        provider = FakeAiProvider(when_empty="valid")
        agent = SuspectAgent(provider=provider)
        context = build_suspect_context(dossier, suspect.id)
        first = await agent.reply(context, (), QUESTION, attempt=1, timeout_s=30.0, seed=7)
        assert len(provider.reply_calls[0].request.others) == 3
        assert validate(seed, index, first.reply) == (), (seed, index, first.reply)
        history = (first_turn(first.reply),)
        second = await agent.reply(
            context, history, "¿Quiere añadir algo más?", attempt=1, timeout_s=30.0, seed=7
        )
        codes = validate(seed, index, second.reply, history=history, question="¿Algo más?")
        assert codes == (), (seed, index, second.reply)


# ---------------------------------------------------------------------------
# The liar (S2-AC-6 / S2-R-8 with a false declared alibi)
# ---------------------------------------------------------------------------
def liar_scene(seed: int) -> tuple[int, str, str, str, str]:
    """(index in the dossier, declared place, real place, start, end) of the liar."""
    case = mh.medium_case(seed)
    dossier = mh.medium_dossier(seed)
    liar_key = mh.liar_of(case).public.key
    index = next(i for i, s in enumerate(case.suspects) if s.public.key == liar_key)
    suspect = dossier.suspects[index]
    (real_key,) = {stay.location_key for stay in suspect.whereabouts}
    alibi = suspect.declared_alibi
    assert alibi.location_key != real_key
    return (
        index,
        place_of(dossier, alibi.location_key),
        place_of(dossier, real_key),
        helpers.hhmm(alibi.start),
        helpers.hhmm(alibi.end),
    )


def test_s4_t12_liar_reply_with_his_declared_place_and_hours_is_accepted() -> None:
    failures: list[str] = []
    for seed in SAMPLE:
        index, declared, _real, start, end = liar_scene(seed)
        for text in (
            f"Estuve en {declared} entre las {start} y las {end}.",
            f"Me encontraba en {declared} entre las {start} y las {end}.",
        ):
            codes = validate(seed, index, text)
            if codes:
                failures.append(f"seed={seed} text={text!r} codes={codes}")
    assert_no_failures(failures)


def test_s4_t12_liar_reply_with_his_real_place_is_rejected_by_s6() -> None:
    failures: list[str] = []
    for seed in SAMPLE:
        index, _declared, real, start, end = liar_scene(seed)
        for text in (
            f"Estuve en {real} entre las {start} y las {end}.",
            f"Me encontraba en {real} entre las {start} y las {end}.",
            f"Fui a {real} y me quedé allí un buen rato.",
            f"Entre las {start} y las {end} todo ocurrió en {real}.",
        ):
            codes = validate(seed, index, text)
            if "S-6" not in codes:
                failures.append(f"seed={seed} text={text!r} codes={codes}")
    assert_no_failures(failures)


# ---------------------------------------------------------------------------
# Rules that apply to every suspect of a 4-suspect case
# ---------------------------------------------------------------------------
def test_s4_t12_every_suspect_keeps_his_declared_place_and_cannot_change_it() -> None:
    failures: list[str] = []
    for seed in SAMPLE:
        dossier = mh.medium_dossier(seed)
        for index, suspect in enumerate(dossier.suspects):
            alibi = suspect.declared_alibi
            own = place_of(dossier, alibi.location_key)
            start, end = helpers.hhmm(alibi.start), helpers.hhmm(alibi.end)
            ok = f"Estuve en {own} entre las {start} y las {end}."
            codes = validate(seed, index, ok)
            if codes:
                failures.append(f"seed={seed} suspect={index} own place: {codes}")
            for loc in dossier.locations:
                if loc.key == alibi.location_key:
                    continue
                bad = f"Estuve en {loc.name} entre las {start} y las {end}."
                if "S-6" not in validate(seed, index, bad):
                    failures.append(f"seed={seed} suspect={index} accepted {loc.name!r}")
    assert_no_failures(failures)


def test_s4_t12_s3_a_suspect_may_name_himself_the_victim_and_the_other_three() -> None:
    failures: list[str] = []
    for seed in SAMPLE:
        dossier = mh.medium_dossier(seed)
        for index, speaker in enumerate(dossier.suspects):
            first, second, third = (s.name for i, s in enumerate(dossier.suspects) if i != index)
            text = (
                f"Mi nombre es {speaker.name}, y conozco a {dossier.victim_name}, "
                f"a {first}, a {second} y a {third}."
            )
            codes = validate(seed, index, text)
            if codes:
                failures.append(f"seed={seed} suspect={index} codes={codes}")
    assert_no_failures(failures)


def test_s4_t12_s9_no_suspect_may_repeat_the_private_text_of_the_other_three() -> None:
    failures: list[str] = []
    checked = skipped = 0
    for seed in SAMPLE:
        dossier = mh.medium_dossier(seed)
        for index, speaker in enumerate(dossier.suspects):
            others = [s for i, s in enumerate(dossier.suspects) if i != index]
            assert len(others) == 3
            # Issue #52: two suspects may now declare an IDENTICAL alibi text (same place,
            # template and franja). A text equal to the speaker's own is not another's private.
            own = {speaker.secret, speaker.declared_alibi.statement}
            for other in others:
                for foreign in (other.secret, other.declared_alibi.statement):
                    if foreign in own:
                        skipped += 1
                        continue
                    checked += 1
                    codes = validate(seed, index, f"Me contaron algo: {foreign}")
                    if "S-9" not in codes:
                        failures.append(f"seed={seed} suspect={index} leaked {foreign!r}")
    assert_no_failures(failures)
    # The skip is an exception: at most 1 % of the foreign texts.
    assert skipped <= checked // 100, f"{skipped} identical texts skipped of {checked}"


def test_s4_t12_the_result_does_not_depend_on_who_is_the_culprit() -> None:
    """The validator never reads `culprit_id`: changing it changes no verdict."""
    for seed in SAMPLE[:40]:
        dossier = mh.medium_dossier(seed)
        for index, other in enumerate(dossier.suspects):
            swapped = InterrogationDossier.model_validate(
                {**dossier.model_dump(), "culprit_id": other.id}
            )
            for text in (
                dossier.suspects[index].declared_alibi.statement,
                "Soy el culpable de todo esto.",
            ):
                speaker_id = dossier.suspects[index].id
                assert SuspectReplyValidator().validate(
                    dossier, speaker_id, text
                ) == SuspectReplyValidator().validate(swapped, speaker_id, text), (seed, index)
