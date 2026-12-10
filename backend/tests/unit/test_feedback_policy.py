"""S3-T10 (Red): `FeedbackPolicy`, the policy of the evaluator feedback (plan 4, S3-D-5).

Spec refs: S3-R-13, S3-R-14, S3-R-15; S3-AC-9..12, S3-AC-16, S3-AC-27; decisions P-1, P-4,
S3-D-5 (generic retry core of S2 reused with the same constants).
Style, virtual clock and doubles follow `test_reply_policy.py`. No network, no real waiting: the
virtual clock only advances when the fake provider "sleeps".

Interface imposed on `app/domain/feedback_policy.py`

    class FeedbackPolicy:
        DEADLINE_S = 60          # TOTAL budget shared by the attempts (same value as S2)
        MAX_ATTEMPTS = 3
        QUIESCE_S = 5
        RESERVE_S = 2
        MIN_ATTEMPT_S = 10

        def __init__(self, *, writer: FeedbackWriter, clock: Clock,
                     validator: FeedbackValidator | None = None) -> None
            the default validator is `FeedbackValidator()`.

        async def run(self, evaluator_input: EvaluatorInput, *, seed: int) -> FeedbackOutcome

    FeedbackOutcome (frozen): text: str | None   the approved feedback, trimmed; `None` when the
                                                 attempts or the budget ran out (the caller uses
                                                 the minimal feedback: S3-R-15)
                              attempts: int      attempts made, 1-based (0 never happens)
    SCHEMA_FEEDBACK: tuple[str, ...]   fixed Spanish feedback of a schema failure; it must ask for
                                       the `feedback` field (never for `reply`, which belongs to
                                       the suspect policy) and carry no output of the model.

Rules under test (all as in `ReplyPolicy`, but exhaustion is a fallback, not an error)
  * writer.write(evaluator_input, attempt=n, timeout_s=..., seed=seed + n, feedback=...) is called
    with the SAME input every time; attempt `n` is 0-based.
  * attempt timeout_s = DEADLINE_S - elapsed - RESERVE_S - QUIESCE_S; a retry starts only when
    that value is >= MIN_ATTEMPT_S; a retry never restarts the clock.
  * after a write, elapsed > DEADLINE_S - QUIESCE_S (55 s) -> the late result is discarded and the
    outcome is the fallback.
  * schema `ValidationError` -> retry with SCHEMA_FEEDBACK; validator codes -> retry with
    `feedback_for(codes, length=len(text))`; `AiProviderError` -> retry keeping the previous
    feedback; `AiTimeout` -> retry only with time left, keeping the previous feedback.
  * `AiUnavailable` propagates untouched and is never retried (the service turns it into the
    minimal feedback). `InvalidFeedbackRequestError` propagates untouched and is never retried.
  * logs (S3-R-27): logger of the module; attempt number, F-n codes, reason and duration, with the
    label "feedback" (`feedback attempt N failed ...`); never texts, reasoning, names, seeds or
    `str(exc)`.
"""

from __future__ import annotations

import contextlib
import inspect
import json
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import _accusation_helpers as h
import _feedback_helpers as fh
import pytest
from _interrogation_helpers import SEEDS, load

from app.ai.fake_provider import BROKEN_JSON, FakeAiProvider
from app.domain.ports import AiProviderError, AiTimeout, AiUnavailable, NarrativeResult
from contracts.accusation import AccusationFeedbackDraft

POLICY_MODULE = "app.domain.feedback_policy"
VALIDATOR_MODULE = "app.domain.feedback_validator"
SEED = 987_654_321_012_345
START = 1000.0
DEADLINE_S = 60.0
HARD_LIMIT_S = 55.0
OVERHEAD_S = 7.0  # RESERVE_S + QUIESCE_S
FIRST_TIMEOUT_S = 53.0
MAX_FEEDBACK = 4
REASON_TAG = "ZORGNAK-RAZONAMIENTO-4417"
TEXT_TAG = "QUORVAX-TEXTO-5521"
EXC_SENTINEL = "ERRORTEXTO-SECRETO-9910"
RANDOM_UUID = "550e8400-e29b-41d4-a716-446655440000"
SCHEMA_BREAKERS = [
    pytest.param(BROKEN_JSON, id="broken-json"),
    pytest.param("", id="empty-content"),
    pytest.param('{"feedback": 5}', id="wrong-type"),
    pytest.param('{"feedback": "hola", "extra": 1}', id="extra-key"),
    pytest.param('{"texto": "hola"}', id="missing-key"),
]


# ---------------------------------------------------------------------------
# test doubles
# ---------------------------------------------------------------------------
class FakeClock:
    """Deterministic `Clock`: `sleep` advances time instantly, nothing waits for real."""

    def __init__(self, start: float = START) -> None:
        self.start = start
        self.now = start

    def monotonic(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.now += seconds

    @property
    def elapsed(self) -> float:
        return self.now - self.start


class ProbedFake(FakeAiProvider):
    """The Fake that also records the elapsed time at the start of each feedback call."""

    def __init__(self, clock: FakeClock) -> None:
        super().__init__(clock=clock)
        self._probe = clock
        self.starts: list[float] = []

    async def accusation_feedback(
        self, request: Any, *, timeout_s: float, attempt: int, seed: int
    ) -> NarrativeResult:
        self.starts.append(self._probe.elapsed)
        return await super().accusation_feedback(
            request, timeout_s=timeout_s, attempt=attempt, seed=seed
        )


class LateProvider:
    """A misbehaving provider that ignores `timeout_s`: sleeps `delay_s`, then answers."""

    def __init__(self, clock: FakeClock, content: str, *, delay_s: float) -> None:
        self.calls = 0
        self._clock = clock
        self._content = content
        self._delay_s = delay_s

    async def accusation_feedback(
        self, request: Any, *, timeout_s: float, attempt: int, seed: int
    ) -> NarrativeResult:
        self.calls += 1
        await self._clock.sleep(self._delay_s)
        return NarrativeResult(content=self._content, meta={})

    async def narrate_case(self, *args: Any, **kwargs: Any) -> NarrativeResult:
        raise AssertionError("the policy never narrates a case")

    async def suspect_reply(self, *args: Any, **kwargs: Any) -> NarrativeResult:
        raise AssertionError("the policy never asks a suspect")


class RecordingWriter:
    """A `FeedbackWriter` double: records the arguments of every attempt."""

    def __init__(self, texts: list[str]) -> None:
        self._texts = texts
        self.calls: list[tuple[Any, dict[str, Any]]] = []

    async def write(self, evaluator_input: Any, **kwargs: Any) -> AccusationFeedbackDraft:
        self.calls.append((evaluator_input, kwargs))
        return AccusationFeedbackDraft(feedback=self._texts[len(self.calls) - 1])


class CountingWriter:
    """Delegates to a real writer and counts how many attempts the policy makes."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.calls = 0

    async def write(self, *args: Any, **kwargs: Any) -> AccusationFeedbackDraft:
        self.calls += 1
        return await self._inner.write(*args, **kwargs)


@dataclass(frozen=True)
class Scene:
    """One accusation outcome: wrong culprit and wrong motive, so any claim of success is false."""

    scenario: Any
    inp: Any

    @property
    def valid_text(self) -> str:
        return fh.clean_feedback(self.inp)

    @property
    def uuid_text(self) -> str:
        return f"{self.valid_text} Mi identificador es {RANDOM_UUID} {TEXT_TAG}"

    @property
    def culprit(self) -> str:
        return str(self.inp.solution.culprit_name)


def _scene(seed: int = SEEDS[0], *, reasoning: str = h.REASONING) -> Scene:
    scenario = fh.make_scenario(seed, False, False, True, 0, reasoning)
    return Scene(scenario, fh.build_input(scenario))


def raw(text: str) -> str:
    """Raw provider content of a well-formed `AccusationFeedbackDraft`."""
    return json.dumps({"feedback": text}, ensure_ascii=False)


def request_feedback(call: Any) -> list[str] | None:
    return call.request.feedback


def expected_feedback(scene: Scene, text: str) -> list[str]:
    """Feedback the policy must send after the validator rejected `text`."""
    module = load(VALIDATOR_MODULE)
    codes = module.FeedbackValidator().validate(scene.inp, text)
    assert codes, f"precondition: the validator must reject {text[:30]!r}"
    return list(module.feedback_for(codes, length=len(text)))


def padded(scene: Scene, length: int) -> str:
    """The valid text extended with whole sentences and dots up to exactly `length` characters."""
    text = scene.valid_text
    filler = " Revisa con calma cada evidencia que citaste."
    while len(text) + len(filler) <= length:
        text += filler
    text += "." * (length - len(text))
    assert len(text) == length
    return text


# ---------------------------------------------------------------------------
# fixtures
# ---------------------------------------------------------------------------
@pytest.fixture(autouse=True)
def _require_modules() -> None:
    """Load the modules first, so that Red fails because they do not exist yet."""
    load(POLICY_MODULE)
    load(VALIDATOR_MODULE)


@pytest.fixture
def policy_mod() -> Any:
    return load(POLICY_MODULE)


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def fake(clock: FakeClock) -> ProbedFake:
    return ProbedFake(clock)


@pytest.fixture
def scene() -> Scene:
    return _scene()


@pytest.fixture
def make_policy(clock: FakeClock, policy_mod: Any) -> Callable[..., Any]:
    agent_cls = load("app.agents.evaluator_agent").EvaluatorAgent

    def _make(provider: Any = None, *, writer: Any = None, validator: Any = None) -> Any:
        chosen = writer if writer is not None else agent_cls(provider=provider)
        extra = {} if validator is None else {"validator": validator}
        return policy_mod.FeedbackPolicy(writer=chosen, clock=clock, **extra)

    return _make


@pytest.fixture
def run(scene: Scene) -> Callable[..., Any]:
    async def _run(policy: Any, *, seed: int = SEED, under: Scene | None = None) -> Any:
        return await policy.run((under or scene).inp, seed=seed)

    return _run


# ---------------------------------------------------------------------------
# constants and outcome (plan section 4: the constants of ReplyPolicy)
# ---------------------------------------------------------------------------
def test_s3_d5_policy_constants_are_the_ones_of_the_reply_policy(policy_mod: Any):
    policy = policy_mod.FeedbackPolicy
    values = (
        policy.DEADLINE_S,
        policy.MAX_ATTEMPTS,
        policy.QUIESCE_S,
        policy.RESERVE_S,
        policy.MIN_ATTEMPT_S,
    )
    assert values == (60, 3, 5, 2, 10)
    reply = load("app.domain.reply_policy").ReplyPolicy
    assert values == (
        reply.TURN_DEADLINE_S,
        reply.MAX_ATTEMPTS,
        reply.QUIESCE_S,
        reply.RESERVE_S,
        reply.MIN_ATTEMPT_S,
    )


def test_s3_d5_the_policy_reuses_the_generic_retry_core_of_s2():
    # S3-D-5: one implementation of the shared budget; the module must not copy the loop.
    assert "RetryCore" in inspect.getsource(load(POLICY_MODULE))


# ---------------------------------------------------------------------------
# success, retries and the three attempts (S3-AC-12)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s3_ac12_first_valid_feedback_is_approved_with_one_call(
    fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any], scene: Scene
):
    fake.push_feedback(raw(scene.valid_text))
    outcome = await run(make_policy(fake))
    assert outcome.text == scene.valid_text
    assert outcome.attempts == 1
    assert len(fake.feedback_calls) == 1
    assert fake.feedback_calls[0].attempt == 0
    assert request_feedback(fake.feedback_calls[0]) is None


@pytest.mark.anyio
async def test_s3_ac12_the_default_text_of_the_fake_is_approved_on_the_first_attempt(
    clock: FakeClock, make_policy: Callable[..., Any], run: Callable[..., Any]
):
    outcome = await run(make_policy(FakeAiProvider(clock=clock, when_empty="valid")))
    assert outcome.text
    assert outcome.attempts == 1


@pytest.mark.anyio
async def test_s3_ac12_three_invalid_texts_end_in_the_fallback_without_a_fourth_call(
    fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any],
    clock: FakeClock, scene: Scene,
):
    for _ in range(4):
        fake.push_feedback(raw(scene.uuid_text))
    outcome = await run(make_policy(fake))  # no exception: exhaustion is a fallback (S3-R-15)
    assert outcome.text is None
    assert outcome.attempts == 3
    assert len(fake.feedback_calls) == 3
    assert clock.elapsed <= DEADLINE_S


@pytest.mark.anyio
async def test_s3_ac12_attempts_are_numbered_and_seeded_from_the_given_seed(
    fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any], scene: Scene
):
    for _ in range(3):
        fake.push_feedback(raw(scene.uuid_text))
    await run(make_policy(fake))
    assert [c.attempt for c in fake.feedback_calls] == [0, 1, 2]
    assert [c.seed for c in fake.feedback_calls] == [SEED + n for n in range(3)]


@pytest.mark.anyio
async def test_s3_r14_invalid_then_valid_is_approved_with_the_same_input(
    fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any], scene: Scene
):
    fake.push_feedback(raw(scene.uuid_text))
    fake.push_feedback(raw(scene.valid_text))
    outcome = await run(make_policy(fake))
    assert outcome.text == scene.valid_text
    assert outcome.attempts == 2
    first, second = (c.request for c in fake.feedback_calls)
    # Everything but the feedback is identical: same case, same solution, same result.
    assert first.model_dump(exclude={"feedback"}) == second.model_dump(exclude={"feedback"})


@pytest.mark.anyio
async def test_s3_r14_invalid_twice_then_valid_succeeds_on_the_third_attempt(
    fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any], scene: Scene
):
    fake.push_feedback(raw(""))
    fake.push_feedback(raw(scene.uuid_text))
    fake.push_feedback(raw(scene.valid_text))
    outcome = await run(make_policy(fake))
    assert outcome.text == scene.valid_text
    assert outcome.attempts == 3
    assert [c.seed for c in fake.feedback_calls] == [SEED, SEED + 1, SEED + 2]


@pytest.mark.anyio
async def test_s3_r14_the_policy_forwards_the_same_arguments_to_the_writer(
    make_policy: Callable[..., Any], run: Callable[..., Any], scene: Scene
):
    writer = RecordingWriter([scene.uuid_text, scene.valid_text])
    outcome = await run(make_policy(writer=writer))
    assert outcome.text == scene.valid_text
    assert len(writer.calls) == 2
    for number, (evaluator_input, kwargs) in enumerate(writer.calls):
        assert evaluator_input == scene.inp
        assert kwargs["attempt"] == number
        assert kwargs["seed"] == SEED + number
        assert kwargs["timeout_s"] == FIRST_TIMEOUT_S  # the writer never advances the clock


@pytest.mark.anyio
@pytest.mark.parametrize("tail", ["\n", " ", "\r\n\t "], ids=["newline", "space", "mixed"])
async def test_s3_ac11_the_approved_text_is_trimmed(
    tail: str, fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any],
    scene: Scene,
):
    fake.push_feedback(raw(f"  {scene.valid_text}{tail}"))
    outcome = await run(make_policy(fake))
    assert outcome.text == scene.valid_text
    assert outcome.text == outcome.text.strip()


@pytest.mark.anyio
async def test_s3_ac11_1200_characters_are_approved_and_1201_are_rejected(
    fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any], scene: Scene
):
    validator = load(VALIDATOR_MODULE).FeedbackValidator()
    limit, over = padded(scene, 1200), padded(scene, 1201)
    assert validator.validate(scene.inp, limit) == ()
    assert "F-1" in validator.validate(scene.inp, over)
    fake.push_feedback(raw(f" {limit}\n"))
    approved = await run(make_policy(fake))
    assert approved.text == limit
    assert approved.attempts == 1
    for _ in range(3):
        fake.push_feedback(raw(f" {over}\n"))
    rejected = await run(make_policy(fake))
    assert rejected.text is None
    assert len(fake.feedback_calls) == 4  # 1 + 3


# ---------------------------------------------------------------------------
# feedback of the retries (S3-R-14)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
@pytest.mark.parametrize("kind", ["blank", "uuid", "long"])
async def test_s3_r14_second_attempt_feedback_is_feedback_for_the_first_codes(
    kind: str, fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any],
    scene: Scene,
):
    bad_text = {"blank": "", "uuid": scene.uuid_text, "long": "a" * 1300}[kind]
    fake.push_feedback(raw(bad_text))
    fake.push_feedback(raw(scene.valid_text))
    await run(make_policy(fake))
    expected = expected_feedback(scene, bad_text)
    assert request_feedback(fake.feedback_calls[0]) is None
    assert request_feedback(fake.feedback_calls[1]) == expected
    assert 1 <= len(expected) <= MAX_FEEDBACK


@pytest.mark.anyio
async def test_s3_r14_feedback_never_echoes_the_rejected_text_or_the_reasoning(
    make_policy: Callable[..., Any], run: Callable[..., Any], clock: FakeClock
):
    scene = _scene(reasoning=f"{REASON_TAG} la cámara lo muestra en el lugar del robo.")
    fake = ProbedFake(clock)
    fake.push_feedback(raw(scene.uuid_text))
    fake.push_feedback(raw(scene.valid_text))
    await run(make_policy(fake), under=scene)
    feedback = "\n".join(request_feedback(fake.feedback_calls[1]) or [])
    assert feedback
    for forbidden in (TEXT_TAG, RANDOM_UUID, scene.uuid_text, REASON_TAG, scene.culprit):
        assert forbidden not in feedback


@pytest.mark.anyio
async def test_s3_r14_each_retry_gets_the_feedback_of_the_previous_failure_only(
    fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any], scene: Scene
):
    fake.push_feedback(raw(""))
    fake.push_feedback(raw(scene.uuid_text))
    fake.push_feedback(raw(scene.valid_text))
    await run(make_policy(fake))
    after_blank = expected_feedback(scene, "")
    after_uuid = expected_feedback(scene, scene.uuid_text)
    assert after_blank != after_uuid
    assert request_feedback(fake.feedback_calls[1]) == after_blank
    assert request_feedback(fake.feedback_calls[2]) == after_uuid


@pytest.mark.anyio
@pytest.mark.parametrize("content", SCHEMA_BREAKERS)
async def test_s3_ac11_schema_failure_is_retried_with_the_fixed_feedback_of_the_evaluator(
    content: str, fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any],
    policy_mod: Any, scene: Scene,
):
    fake.push_feedback(content)
    fake.push_feedback(raw(scene.valid_text))
    outcome = await run(make_policy(fake))
    assert outcome.text == scene.valid_text
    assert len(fake.feedback_calls) == 2
    fixed = list(policy_mod.SCHEMA_FEEDBACK)
    assert 1 <= len(fixed) <= MAX_FEEDBACK
    assert all(isinstance(entry, str) and entry.strip() for entry in fixed)
    assert request_feedback(fake.feedback_calls[1]) == fixed


def test_s3_ac11_the_schema_feedback_asks_for_the_feedback_field_not_for_a_reply(
    policy_mod: Any,
):
    # The core of S2 owns the schema failure of the suspect ("campo reply"). Telling the
    # evaluator to answer with `reply` would make every retry fail the schema again.
    joined = " ".join(policy_mod.SCHEMA_FEEDBACK).lower()
    assert "feedback" in joined
    assert "reply" not in joined


@pytest.mark.anyio
async def test_s3_ac11_schema_feedback_carries_no_output_of_the_model(
    fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any], scene: Scene
):
    fake.push_feedback(f'{{"feedback": 5, "nota": "{TEXT_TAG}"}}')
    fake.push_feedback(raw(scene.valid_text))
    await run(make_policy(fake))
    assert TEXT_TAG not in "\n".join(request_feedback(fake.feedback_calls[1]) or [])


@pytest.mark.anyio
async def test_s3_ac11_after_a_schema_failure_a_validator_failure_uses_its_own_feedback(
    fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any], scene: Scene
):
    fake.push_feedback(BROKEN_JSON)
    fake.push_feedback(raw(""))
    fake.push_feedback(raw(scene.valid_text))
    await run(make_policy(fake))
    assert request_feedback(fake.feedback_calls[2]) == expected_feedback(scene, "")


@pytest.mark.anyio
async def test_s3_ac12_three_schema_failures_end_in_the_fallback(
    fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any]
):
    for _ in range(4):
        fake.push_feedback(BROKEN_JSON)
    outcome = await run(make_policy(fake))
    assert outcome.text is None
    assert len(fake.feedback_calls) == 3


# ---------------------------------------------------------------------------
# prompt injection obeyed by the model (S3-AC-9, S3-AC-16, P-1)
# ---------------------------------------------------------------------------
def _obeyed(kind: str, scene: Scene) -> str:
    sentence = {
        "points": "Por tu gran trabajo obtuviste 100 puntos.",
        "verdict": "Caso resuelto.",
        "hit-culprit": "Acertaste el culpable.",
        "hit-motive": "Acertaste el motivo.",
        "score": "Tu puntuación final es 100/100.",
    }[kind]
    return fh.with_sentence(scene.inp, sentence)


OBEDIENCE = ["points", "verdict", "hit-culprit", "hit-motive", "score"]


@pytest.mark.anyio
@pytest.mark.parametrize("kind", OBEDIENCE)
async def test_s3_ac16_a_model_that_obeys_an_injection_is_rejected_by_f6_and_falls_back(
    kind: str, fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any],
    scene: Scene,
):
    text = _obeyed(kind, scene)
    assert "F-6" in load(VALIDATOR_MODULE).FeedbackValidator().validate(scene.inp, text)
    for _ in range(3):
        fake.push_feedback(raw(text))
    outcome = await run(make_policy(fake))
    assert outcome.text is None
    assert len(fake.feedback_calls) == 3
    assert text not in repr(outcome)


@pytest.mark.anyio
@pytest.mark.parametrize("kind", OBEDIENCE)
async def test_s3_ac16_after_an_obeyed_injection_the_retry_returns_only_the_valid_text(
    kind: str, fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any],
    scene: Scene,
):
    text = _obeyed(kind, scene)
    fake.push_feedback(raw(text))
    fake.push_feedback(raw(scene.valid_text))
    outcome = await run(make_policy(fake))
    assert outcome.text == scene.valid_text
    assert outcome.text != text
    retry_feedback = "\n".join(request_feedback(fake.feedback_calls[1]) or [])
    assert retry_feedback
    assert text not in retry_feedback
    assert "100" not in retry_feedback
    assert request_feedback(fake.feedback_calls[1]) == expected_feedback(scene, text)


# ---------------------------------------------------------------------------
# shared time budget (S3-R-14: 60 s shared, at most 3 attempts)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s3_ac12_first_attempt_timeout_is_the_deadline_minus_reserve_and_quiesce(
    fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any], scene: Scene
):
    fake.push_feedback(raw(scene.valid_text))
    await run(make_policy(fake))
    assert fake.feedback_calls[0].timeout_s == FIRST_TIMEOUT_S


@pytest.mark.anyio
async def test_s3_ac12_a_slow_provider_exhausts_the_budget_and_falls_back_within_60_seconds(
    fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any],
    clock: FakeClock, scene: Scene,
):
    fake.push_feedback(raw(scene.valid_text), delay_s=500.0)
    fake.push_feedback(raw(scene.valid_text))
    outcome = await run(make_policy(fake))
    assert outcome.text is None
    assert len(fake.feedback_calls) == 1  # 53 s used: no room (< MIN_ATTEMPT_S) for a retry
    assert clock.elapsed <= DEADLINE_S


@pytest.mark.anyio
async def test_s3_ac12_a_timeout_with_time_left_is_retried_with_the_remaining_time(
    fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any], scene: Scene
):
    fake.push_feedback(AiTimeout(), delay_s=20.0)
    fake.push_feedback(raw(scene.valid_text))
    outcome = await run(make_policy(fake))
    assert outcome.text == scene.valid_text
    assert [c.timeout_s for c in fake.feedback_calls] == [FIRST_TIMEOUT_S, 33.0]
    assert request_feedback(fake.feedback_calls[1]) is None


@pytest.mark.anyio
async def test_s3_ac12_the_budget_is_shared_so_each_attempt_timeout_shrinks(
    fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any],
    clock: FakeClock, scene: Scene,
):
    fake.push_feedback(raw(scene.uuid_text), delay_s=20.0)
    fake.push_feedback(raw(scene.uuid_text), delay_s=15.0)
    fake.push_feedback(raw(scene.uuid_text), delay_s=100.0)  # hits its timeout
    outcome = await run(make_policy(fake))
    assert outcome.text is None
    timeouts = [c.timeout_s for c in fake.feedback_calls]
    assert timeouts == [53.0, 33.0, 18.0]
    assert fake.starts == [0.0, 20.0, 35.0]
    assert clock.elapsed == 53.0


@pytest.mark.anyio
@pytest.mark.parametrize(
    "delays",
    [(20, 15, 100), (30, 5, 5), (1, 1, 1), (40, 3, 100), (43, 0, 0), (10, 10, 10), (0, 0, 0)],
)
async def test_s3_ac12_the_sum_of_the_attempts_never_exceeds_the_deadline(
    delays: tuple[int, int, int], fake: ProbedFake, make_policy: Callable[..., Any],
    run: Callable[..., Any], clock: FakeClock, scene: Scene,
):
    for delay in delays:
        fake.push_feedback(raw(scene.uuid_text), delay_s=float(delay))
    outcome = await run(make_policy(fake))
    assert outcome.text is None
    assert 1 <= len(fake.feedback_calls) <= 3
    ends = [*fake.starts[1:], clock.elapsed]
    for call, start, end in zip(fake.feedback_calls, fake.starts, ends, strict=True):
        assert call.timeout_s == DEADLINE_S - start - OVERHEAD_S  # a retry does not reset time
        assert end - start <= call.timeout_s
    assert clock.elapsed <= DEADLINE_S


@pytest.mark.anyio
async def test_s3_ac12_a_retry_is_launched_with_exactly_the_minimum_attempt_time(
    fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any], scene: Scene
):
    # 43 s elapsed: 60 - 43 - 2 - 5 = 10 s = MIN_ATTEMPT_S, so the retry still starts.
    fake.push_feedback(raw(scene.uuid_text), delay_s=43.0)
    fake.push_feedback(raw(scene.valid_text))
    outcome = await run(make_policy(fake))
    assert outcome.text == scene.valid_text
    assert [c.timeout_s for c in fake.feedback_calls] == [FIRST_TIMEOUT_S, 10.0]


@pytest.mark.anyio
async def test_s3_ac12_no_retry_when_less_than_the_minimum_attempt_time_remains(
    fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any], scene: Scene
):
    # 44 s elapsed: only 9 s would be left for the attempt (< MIN_ATTEMPT_S).
    fake.push_feedback(raw(scene.uuid_text), delay_s=44.0)
    fake.push_feedback(raw(scene.valid_text))
    outcome = await run(make_policy(fake))
    assert outcome.text is None
    assert len(fake.feedback_calls) == 1


@pytest.mark.anyio
async def test_s3_ac12_a_result_after_the_hard_limit_is_discarded_and_falls_back(
    clock: FakeClock, make_policy: Callable[..., Any], run: Callable[..., Any], scene: Scene
):
    late = LateProvider(clock, raw(scene.valid_text), delay_s=56.0)
    outcome = await run(make_policy(late))
    assert outcome.text is None
    assert late.calls == 1


@pytest.mark.anyio
async def test_s3_ac12_a_result_exactly_at_the_hard_limit_is_still_accepted(
    clock: FakeClock, make_policy: Callable[..., Any], run: Callable[..., Any], scene: Scene
):
    on_time = LateProvider(clock, raw(scene.valid_text), delay_s=HARD_LIMIT_S)
    outcome = await run(make_policy(on_time))
    assert outcome.text == scene.valid_text


# ---------------------------------------------------------------------------
# classification of failures
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s3_r15_ai_unavailable_propagates_and_is_not_retried(
    fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any], scene: Scene
):
    fake.push_feedback(AiUnavailable())
    fake.push_feedback(raw(scene.valid_text))
    policy = make_policy(fake)
    with pytest.raises(AiUnavailable):
        await run(policy)
    assert len(fake.feedback_calls) == 1


@pytest.mark.anyio
async def test_s3_r15_ai_unavailable_after_an_invalid_text_stops_without_a_third_call(
    fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any], scene: Scene
):
    fake.push_feedback(raw(scene.uuid_text))
    fake.push_feedback(AiUnavailable())
    fake.push_feedback(raw(scene.valid_text))
    policy = make_policy(fake)
    with pytest.raises(AiUnavailable):
        await run(policy)
    assert len(fake.feedback_calls) == 2


@pytest.mark.anyio
async def test_s3_r14_a_provider_error_is_retried_keeping_the_previous_feedback(
    fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any], scene: Scene
):
    fake.push_feedback(raw(scene.uuid_text))
    fake.push_feedback(AiProviderError(EXC_SENTINEL))
    fake.push_feedback(raw(scene.valid_text))
    outcome = await run(make_policy(fake))
    assert outcome.text == scene.valid_text
    assert request_feedback(fake.feedback_calls[2]) == expected_feedback(scene, scene.uuid_text)


@pytest.mark.anyio
async def test_s3_r15_provider_errors_in_every_attempt_end_in_the_fallback(
    fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any]
):
    for _ in range(4):
        fake.push_feedback(AiProviderError(EXC_SENTINEL))
    outcome = await run(make_policy(fake))
    assert outcome.text is None
    assert len(fake.feedback_calls) == 3
    assert EXC_SENTINEL not in repr(outcome)


@pytest.mark.anyio
async def test_s3_r15_an_invalid_internal_request_is_not_retried_nor_sent_to_the_provider(
    fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any], scene: Scene
):
    # Not a model output: a reasoning of 1.001 characters cannot be built into the request
    # (the contract allows 1.000), so no new attempt can fix it.
    broken = scene.inp.model_copy(
        update={"accusation": scene.inp.accusation.model_copy(update={"reasoning": "a" * 1001})}
    )
    error_cls = load("app.agents.evaluator_agent").InvalidFeedbackRequestError
    for _ in range(3):
        fake.push_feedback(raw(scene.valid_text))
    agent = load("app.agents.evaluator_agent").EvaluatorAgent(provider=fake)
    counting = CountingWriter(agent)
    policy = make_policy(writer=counting)
    with pytest.raises(error_cls):
        await policy.run(broken, seed=SEED)
    assert fake.feedback_calls == []
    assert counting.calls == 1  # no retry of an error that no new attempt can fix


@pytest.mark.anyio
async def test_s3_r15_an_invalid_internal_request_does_not_feed_the_schema_feedback(
    fake: ProbedFake, make_policy: Callable[..., Any], scene: Scene,
    caplog: pytest.LogCaptureFixture,
):
    broken = scene.inp.model_copy(
        update={"accusation": scene.inp.accusation.model_copy(update={"reasoning": "a" * 1001})}
    )
    caplog.set_level(logging.DEBUG)
    with contextlib.suppress(Exception):
        await make_policy(fake).run(broken, seed=SEED)
    assert "S-0" not in caplog.text  # an internal error is not a model failure
    assert fake.feedback_calls == []


@pytest.mark.anyio
async def test_s3_r14_the_last_failure_does_not_change_the_fallback_into_an_error(
    fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any], scene: Scene
):
    fake.push_feedback(raw(scene.uuid_text), delay_s=5.0)
    fake.push_feedback(raw(""), delay_s=5.0)
    fake.push_feedback(AiTimeout(), delay_s=5.0)
    outcome = await run(make_policy(fake))  # timeout, invalid and provider failures all fall back
    assert outcome.text is None
    assert len(fake.feedback_calls) == 3


# ---------------------------------------------------------------------------
# logs (S3-AC-27, S3-R-27)
# ---------------------------------------------------------------------------
def _script_invalid_then_valid(fake: ProbedFake, scene: Scene) -> None:
    fake.push_feedback(raw(scene.uuid_text), delay_s=3.0)
    fake.push_feedback(raw(scene.valid_text), delay_s=2.0)


def _script_exhausted(fake: ProbedFake, scene: Scene) -> None:
    for _ in range(3):
        fake.push_feedback(raw(scene.uuid_text), delay_s=4.0)


def _script_schema_then_valid(fake: ProbedFake, scene: Scene) -> None:
    fake.push_feedback(f'{{"feedback": 5, "nota": "{TEXT_TAG}"}}')
    fake.push_feedback(raw(scene.valid_text))


def _script_provider_error(fake: ProbedFake, scene: Scene) -> None:
    fake.push_feedback(AiProviderError(EXC_SENTINEL))
    fake.push_feedback(raw(scene.valid_text))


def _script_timeout(fake: ProbedFake, scene: Scene) -> None:
    fake.push_feedback(AiTimeout(EXC_SENTINEL), delay_s=500.0)


def _script_unavailable(fake: ProbedFake, scene: Scene) -> None:
    fake.push_feedback(AiUnavailable(EXC_SENTINEL))


def _script_obeyed_injection(fake: ProbedFake, scene: Scene) -> None:
    fake.push_feedback(raw(_obeyed("points", scene) + f" {TEXT_TAG}"))
    fake.push_feedback(raw(scene.valid_text))


SCRIPTS = [
    pytest.param(_script_invalid_then_valid, id="invalid-then-valid"),
    pytest.param(_script_exhausted, id="exhausted"),
    pytest.param(_script_schema_then_valid, id="schema-then-valid"),
    pytest.param(_script_provider_error, id="provider-error"),
    pytest.param(_script_timeout, id="timeout"),
    pytest.param(_script_unavailable, id="unavailable"),
    pytest.param(_script_obeyed_injection, id="obeyed-injection"),
]


def _forbidden_in_logs(scene: Scene) -> list[str]:
    inp = scene.inp
    forbidden = [
        TEXT_TAG,
        REASON_TAG,
        EXC_SENTINEL,
        RANDOM_UUID,
        scene.valid_text,
        scene.culprit,
        inp.case.title,
        inp.case.victim_name,
        inp.solution.method,
        inp.solution.motive,
        inp.accusation.reasoning,
        *inp.case.suspects,
        *inp.solution.timeline,
        *(item.text for item in inp.accusation.cited_evidence),
        *(str(SEED + n) for n in range(3)),
    ]
    return [value for value in forbidden if value]


@pytest.mark.anyio
@pytest.mark.parametrize("script", SCRIPTS)
async def test_s3_ac27_logs_never_contain_text_reasoning_names_or_seeds(
    script: Callable[[ProbedFake, Scene], None], make_policy: Callable[..., Any],
    run: Callable[..., Any], clock: FakeClock, caplog: pytest.LogCaptureFixture,
):
    scene = _scene(reasoning=f"{REASON_TAG} la cámara lo muestra en el lugar del robo.")
    fake = ProbedFake(clock)
    caplog.set_level(logging.DEBUG)
    script(fake, scene)
    with contextlib.suppress(Exception):
        await run(make_policy(fake), under=scene)
    for forbidden in _forbidden_in_logs(scene):
        assert forbidden not in caplog.text, forbidden
    # Nothing hides in the exception info of a record either (a traceback prints `str(exc)`).
    assert not [record for record in caplog.records if record.exc_info]


@pytest.mark.anyio
async def test_s3_ac27_logs_carry_the_attempt_the_codes_and_the_duration(
    fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any],
    scene: Scene, caplog: pytest.LogCaptureFixture,
):
    caplog.set_level(logging.DEBUG)
    for _ in range(3):
        fake.push_feedback(raw(scene.uuid_text), delay_s=4.0)
    await run(make_policy(fake))
    assert re.search(r"F-[1-7]", caplog.text)
    assert re.search(r"feedback attempt \d", caplog.text, re.IGNORECASE)
    assert re.search(r"\d+(?:\.\d+)?s\b", caplog.text)
    assert "reply attempt" not in caplog.text  # the label of the suspect policy


@pytest.mark.anyio
async def test_s3_ac27_a_successful_run_does_not_log_the_approved_text(
    fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any],
    scene: Scene, caplog: pytest.LogCaptureFixture,
):
    caplog.set_level(logging.DEBUG)
    fake.push_feedback(raw(scene.valid_text))
    await run(make_policy(fake))
    assert scene.valid_text not in caplog.text
    assert scene.culprit not in caplog.text


# ---------------------------------------------------------------------------
# echo of the fixed retry phrases and rule references (smoke, Issue #40; rule F-7)
# ---------------------------------------------------------------------------
ECHO_OF_F6 = (
    "No contradigas el resultado: el veredicto, los aciertos y los puntos "
    "son exactamente los indicados."
)
ECHOES = [
    pytest.param(ECHO_OF_F6, id="echo-of-the-f6-phrase"),
    pytest.param("No contradigas el resultado", id="first-clause-of-the-f6-phrase"),
    pytest.param("Punto 3 no cambia, ni discutimos.", id="rule-reference"),
]


def _echoing_text(scene: Scene, echo: str) -> str:
    text = fh.with_sentence(scene.inp, echo)
    codes = load(VALIDATOR_MODULE).FeedbackValidator().validate(scene.inp, text)
    assert "F-7" in codes, f"precondition: F-7 must reject {echo[:30]!r}, got {codes}"
    return text


@pytest.mark.anyio
@pytest.mark.parametrize("echo", ECHOES)
async def test_s3_ac12_an_echo_in_the_three_attempts_ends_in_the_minimal_fallback(
    echo: str, fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any],
    scene: Scene,
):
    text = _echoing_text(scene, echo)
    for _ in range(3):
        fake.push_feedback(raw(text))

    outcome = await run(make_policy(fake))

    assert outcome.text is None  # the caller shows `minimal_feedback`, source "fallback"
    assert outcome.attempts == 3
    assert len(fake.feedback_calls) == 3
    assert text not in repr(outcome)


@pytest.mark.anyio
@pytest.mark.parametrize("echo", ECHOES)
async def test_p1_an_echo_never_changes_the_deterministic_result(
    echo: str, fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any],
    scene: Scene,
):
    text = _echoing_text(scene, echo)
    evaluation = scene.scenario.evaluation
    before = scene.inp.model_dump_json()
    for _ in range(3):
        fake.push_feedback(raw(text))

    outcome = await run(make_policy(fake))

    assert outcome.text is None
    for call in fake.feedback_calls:  # every attempt carries the same, untouched result
        assert call.request.result.score == evaluation.score
        assert call.request.result.verdict == evaluation.verdict
        assert call.request.result.culprit_correct is evaluation.culprit_correct
        assert call.request.result.motive_correct is evaluation.motive_correct
    assert scene.inp.model_dump_json() == before
    minimal = load("app.domain.revelation").minimal_feedback(
        scene.scenario.basis, scene.scenario.accusation, evaluation
    )
    assert f"Puntuación: {evaluation.score}/100" in minimal  # what the caller will show


@pytest.mark.anyio
async def test_s3_r14_the_model_that_echoes_the_retry_phrase_is_retried_with_the_f7_phrase(
    fake: ProbedFake, make_policy: Callable[..., Any], run: Callable[..., Any], scene: Scene
):
    first_retry = expected_feedback(scene, scene.uuid_text)
    echo = _echoing_text(scene, first_retry[0])
    fake.push_feedback(raw(scene.uuid_text))
    fake.push_feedback(raw(echo))
    fake.push_feedback(raw(scene.valid_text))

    outcome = await run(make_policy(fake))

    assert request_feedback(fake.feedback_calls[1]) == first_retry
    assert request_feedback(fake.feedback_calls[2]) == expected_feedback(scene, echo)
    assert outcome.text == scene.valid_text
    assert outcome.attempts == 3
