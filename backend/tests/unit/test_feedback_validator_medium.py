"""S4-T12 (Red): evaluator input, scoring and feedback validator over Medium cases.

Spec refs: S4-AC-20 (score 40/30/30 and the verdict as in S3, solution not exposed before the
closing), S4-R-17, S4-BR-4; plan 5.4 ("Validadores con 4 sospechosos": `FeedbackValidator` and
`build_evaluator_input` already iterate over the suspects of the case).

Medium has 4 suspects and 8 evidence items, 2 of them neutral distractors. A distractor is never
pertinent (pertinent = incriminating AND about the culprit), so citing it gives no points and is
flagged `pertinent=False` in the evaluator input.

The pure parts (input, scoring, validator) go green with the Medium engine. The test that goes
through the Fake provider and the `EvaluatorAgent` is RED today: `AccusationFeedbackRequest`
accepts at most 3 suspects (S4-D-10 makes it 4).
"""

from __future__ import annotations

import json
from typing import Any

import _accusation_helpers as h
import _feedback_helpers as fh
import _interrogation_helpers as helpers
import _medium_helpers as mh
import pytest

from app.agents.evaluator_agent import EvaluatorAgent
from app.ai.fake_provider import FakeAiProvider
from app.domain.feedback_validator import FeedbackValidator

SAMPLE = tuple(range(0, 1000, 5))  # 200 seeds
# 50 three-digit seeds (the seed is searched as a whole token). A seed equal to a score the
# result legitimately carries (0..100) would be a false positive: seed 100 becomes 950.
LEAK_SEEDS = tuple(950 if s <= 100 else s for s in helpers.SEEDS)
OUTCOMES = [(True, True), (True, False), (False, True), (False, False)]
MAX_SHOWN = 5


def build(sc: fh.Scenario) -> Any:
    return fh.build_input(sc)


def assert_no_failures(failures: list[str]) -> None:
    assert not failures, f"{len(failures)} failures; first: {failures[:MAX_SHOWN]}"


# ---------------------------------------------------------------------------
# build_evaluator_input with 4 suspects
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(("culprit_ok", "motive_ok"), OUTCOMES)
def test_s4_ac20_evaluator_input_lists_the_four_suspects_and_matches_the_contract_shape(
    culprit_ok: bool, motive_ok: bool
) -> None:
    for seed in SAMPLE:
        sc = mh.medium_scenario(seed, culprit_ok=culprit_ok, motive_ok=motive_ok, variant=seed)
        inp = build(sc)
        names = [s.public.name for s in sc.case.suspects]
        assert list(inp.case.suspects) == names, seed
        assert len(inp.case.suspects) == 4, seed
        assert inp.solution.culprit_name in names, seed
        assert inp.model_dump(mode="json") == fh.expected_input(sc), seed
        assert inp.result.pertinent_total == 3, seed


def test_s4_ac20_evaluator_input_never_carries_private_or_uncited_data() -> None:
    for seed in LEAK_SEEDS:
        sc = mh.medium_scenario(seed)
        blob = json.dumps(build(sc).model_dump(mode="json"), ensure_ascii=False)
        assert fh.find_leaks(sc, blob) == [], seed


# ---------------------------------------------------------------------------
# Scoring 40 / 30 / 30 and distractors (S4-AC-20)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(("culprit_ok", "motive_ok"), OUTCOMES)
def test_s4_ac20_score_is_40_culprit_30_motive_30_evidence(
    culprit_ok: bool, motive_ok: bool
) -> None:
    for seed in SAMPLE:
        sc = mh.medium_scenario(seed, culprit_ok=culprit_ok, motive_ok=motive_ok, variant=seed)
        result = build(sc).result
        expected = 40 * culprit_ok + 30 * motive_ok + 30
        assert (result.culprit_correct, result.motive_correct) == (culprit_ok, motive_ok), seed
        assert sc.evaluation.evidence_points == 30, seed
        assert result.score == sc.evaluation.score == expected, seed
        assert result.pertinent_cited == 3, seed
        assert result.verdict == ("Caso resuelto" if culprit_ok else "Caso no resuelto"), seed


def test_s4_ac20_a_perfect_accusation_scores_100() -> None:
    for seed in SAMPLE:
        sc = mh.medium_scenario(seed)
        assert build(sc).result.score == 100, seed


def test_s4_ac20_distractor_evidence_is_not_pertinent_and_gives_no_points() -> None:
    for seed in SAMPLE:
        case = mh.medium_case(seed)
        distractors = mh.distractor_keys(case)
        assert len(distractors) >= 2, seed
        sc = mh.medium_scenario(seed, evidence=distractors[:2])
        inp = build(sc)
        assert [item.pertinent for item in inp.accusation.cited_evidence] == [False, False], seed
        assert inp.result.pertinent_cited == 0, seed
        assert sc.evaluation.evidence_points == 0, seed
        assert inp.result.score == 70, seed


def test_s4_ac20_distractors_cited_next_to_pertinent_evidence_do_not_add_points() -> None:
    for seed in SAMPLE:
        case = mh.medium_case(seed)
        cited = [*h.pertinent_keys(case)[:3], *mh.distractor_keys(case)[:2]]
        assert len(cited) == 5, seed
        sc = mh.medium_scenario(seed, evidence=cited)
        inp = build(sc)
        flags = [item.pertinent for item in inp.accusation.cited_evidence]
        assert flags == [True, True, True, False, False], seed
        assert inp.result.pertinent_cited == 3, seed
        assert inp.result.score == 100, seed


# ---------------------------------------------------------------------------
# FeedbackValidator with 4 suspects
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(("culprit_ok", "motive_ok"), OUTCOMES)
def test_s4_ac20_a_consistent_feedback_is_accepted_for_every_outcome(
    culprit_ok: bool, motive_ok: bool
) -> None:
    failures: list[str] = []
    for seed in SAMPLE:
        sc = mh.medium_scenario(seed, culprit_ok=culprit_ok, motive_ok=motive_ok, variant=seed)
        inp = build(sc)
        codes = FeedbackValidator().validate(inp, fh.clean_feedback(inp))
        if codes:
            failures.append(f"seed={seed} codes={codes}")
    assert_no_failures(failures)


def test_s4_ac20_feedback_may_name_the_four_suspects_and_the_victim() -> None:
    failures: list[str] = []
    for seed in SAMPLE:
        inp = build(mh.medium_scenario(seed))
        names = ", ".join(inp.case.suspects)
        text = fh.with_sentence(inp, f"Los sospechosos del caso eran {names}.")
        codes = FeedbackValidator().validate(inp, text)
        if codes:
            failures.append(f"seed={seed} codes={codes}")
    assert_no_failures(failures)


def test_s4_ac20_f3_a_person_outside_the_four_suspects_is_rejected() -> None:
    for seed in SAMPLE:
        inp = build(mh.medium_scenario(seed))
        text = fh.with_sentence(inp, f"También habló con {fh.foreign_person(inp)}.")
        assert "F-3" in FeedbackValidator().validate(inp, text), seed


def test_s4_ac20_f6_naming_any_of_the_three_innocents_as_the_culprit_is_rejected() -> None:
    failures: list[str] = []
    for seed in SAMPLE:
        inp = build(mh.medium_scenario(seed))
        innocents = fh.innocent_names(inp)
        assert len(innocents) == 3, seed
        for name in innocents:
            text = fh.with_sentence(inp, f"{name} es el culpable.")
            if "F-6" not in FeedbackValidator().validate(inp, text):
                failures.append(f"seed={seed} accepted {name!r} as the culprit")
    assert_no_failures(failures)


# ---------------------------------------------------------------------------
# End to end with the Fake provider (RED until the contract allows 4 suspects)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
@pytest.mark.parametrize("seed", range(0, 1000, 25))
async def test_s4_ac20_default_feedback_of_the_fake_passes_the_validator(seed: int) -> None:
    for culprit_ok, motive_ok in OUTCOMES:
        sc = mh.medium_scenario(seed, culprit_ok=culprit_ok, motive_ok=motive_ok, variant=seed)
        inp = build(sc)
        provider = FakeAiProvider(when_empty="valid")
        draft = await EvaluatorAgent(provider=provider).write(
            inp, attempt=1, timeout_s=30.0, seed=7
        )
        request = provider.feedback_calls[0].request
        assert len(request.case.suspects) == 4
        codes = FeedbackValidator().validate(inp, draft.feedback)
        assert codes == (), (seed, culprit_ok, motive_ok, draft.feedback)
