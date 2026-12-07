"""Red-phase tests for the AI port, `FakeAiProvider`, `CaseWriter.narrate` and
`GenerationPolicy` (task T7).

Spec refs: R-5, R-10, R-15, R-17, R-21, R-22; BR-5, BR-10, BR-14; AC-4, AC-15, AC-20,
AC-21, AC-22, AC-23, AC-35, AC-36; AC-14 / AC-30 (seed isolation and logs, plan 5.1, 12).

ASSUMED API (to be implemented by the developer; documented for the director):

    app/domain/ports.py
        class Clock(Protocol): monotonic() -> float; async sleep(seconds: float) -> None
        NarrativeResult(content: str, meta: Mapping | dict)     # keyword construction
        AiUnavailable, AiTimeout, AiProviderError               # plain exceptions, no args
        class AiProvider(Protocol):
            async narrate_case(request: NarrativeRequest, *, timeout_s: float,
                               attempt: int, seed: int) -> NarrativeResult

    app/ai/fake_provider.py
        FakeAiProvider(clock: Clock | None = None)
            push_valid(*, delay_s=0.0)                  # TemplateRenderer texts as JSON
            push_content(content: str, *, delay_s=0.0)  # arbitrary raw content
            push_broken_json(*, delay_s=0.0)            # content that is not valid JSON
            push_error(exc: Exception, *, delay_s=0.0)  # raises exc (e.g. AiUnavailable())
            calls: list of records with .request .timeout_s .attempt .seed
            Results are consumed FIFO. A delay sleeps on the injected clock, never really;
            if delay_s > timeout_s it sleeps timeout_s and raises AiTimeout instead.

    app/agents/case_writer.py
        CaseWriter(provider=...)
            async narrate(case, *, narrative_seed: int, attempt: int, timeout_s: float,
                          feedback: Sequence[str] = ()) -> NarrativeDraft
            # attempt is 0-based; provider seed = narrative_seed + attempt.
            # Invalid JSON or schema -> pydantic.ValidationError (model_validate_json).

    app/domain/generation_policy.py
        GenerationPolicy(writer=..., clock=..., fallback_enabled=False,
                         narrative_validator=NarrativeValidator(), coherence=..., renderer=...)
            class constants DEADLINE_S=300, MAX_ATTEMPTS=3, RESERVE_S=5, QUIESCE_S=5,
            MIN_ATTEMPT_S=60
            async generate(case, *, narrative_seed: int) -> ApprovedCase
        GenerationFailed(Exception) with `.kind` in {"facts", "narrative"}
        GenerationTimeout(Exception)
        Rules (plan sections 2.1 and 11):
          * CoherenceValidator first; failure -> GenerationFailed(kind="facts"), zero
            provider calls, no retry, no fallback.
          * attempt n (0..2): timeout_s = remaining - RESERVE_S - QUIESCE_S, where
            remaining = DEADLINE_S - elapsed on the injected clock.
          * a retry starts only if remaining - RESERVE_S - QUIESCE_S >= MIN_ATTEMPT_S.
          * hard limit: elapsed after a provider call > DEADLINE_S - QUIESCE_S (295 s)
            -> GenerationTimeout and the late result is discarded.
          * narrative failure (invalid JSON/schema or NarrativeValidator) -> retry with the
            same case object and `feedback` entries built from violation slot and code.
          * AiUnavailable is re-raised without retry; AiTimeout retries only with time left.
          * Exhausted narrative attempts -> GenerationFailed(kind="narrative"); a deadline
            or timeout with no time to retry -> GenerationTimeout (or GenerationFailed when
            the last failure was an invalid narrative).
          * fallback_enabled=True and a definitive narrative / AiUnavailable failure ->
            ApprovedCase(origin="template") whose texts went through the SAME
            narrative_validator instance. Facts failures never fall back.

Red-phase note: the modules do not exist yet, so every test fails with
ModuleNotFoundError (lazy `importlib`) until the developer creates them.
"""

from __future__ import annotations

import importlib
import json
import logging
import re
from collections.abc import Callable
from typing import Any

import pytest
from pydantic import ValidationError

from app.domain.coherence import CoherenceValidator
from app.domain.models import EventKind, normalize_text

NARRATIVE_SEED = 987_654_321_012_345
SEED = 11
START = 1000.0
FIRST_TIMEOUT_S = 290.0  # DEADLINE_S - RESERVE_S - QUIESCE_S
HARD_LIMIT_S = 295.0
DEADLINE_S = 300.0
ALTERED_TIME = "03:07"
AUTHORSHIP_SUFFIX = " Fue quien robó la pieza."
SUSPECT_SLOT = "P1"
KIND_FACTS = "facts"
KIND_NARRATIVE = "narrative"
ORIGIN_LLM = "llm"
ORIGIN_TEMPLATE = "template"
# Raised from 60: the fixed reminder entry added by case_narrate.v2 feedback is ~75 chars.
MAX_FEEDBACK_ENTRY_CHARS = 90
HHMM_RE = re.compile(r"\b\d{2}:\d{2}\b")
GROUPS = ("locations", "suspects")
ProviderFactory = Callable[..., Any]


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


class SlowProvider:
    """Ignores `timeout_s` (a misbehaving provider): sleeps `delay_s`, then answers."""

    def __init__(
        self,
        clock: FakeClock,
        ports: Any,
        *,
        delay_s: float,
        content: str = "",
        error: Exception | None = None,
    ) -> None:
        self.calls = 0
        self.received: list[tuple[Any, float, int, int]] = []
        self._clock = clock
        self._ports = ports
        self._delay_s = delay_s
        self._content = content
        self._error = error

    async def narrate_case(
        self, request: Any, *, timeout_s: float, attempt: int, seed: int
    ) -> Any:
        self.calls += 1
        self.received.append((request, timeout_s, attempt, seed))
        await self._clock.sleep(self._delay_s)
        if self._error is not None:
            raise self._error
        return self._ports.NarrativeResult(content=self._content, meta={})


# ---------------------------------------------------------------------------
# fixtures and helpers
# ---------------------------------------------------------------------------
@pytest.fixture
def ports() -> Any:
    return importlib.import_module("app.domain.ports")


@pytest.fixture
def policy_mod() -> Any:
    return importlib.import_module("app.domain.generation_policy")


@pytest.fixture
def writer_mod() -> Any:
    return importlib.import_module("app.agents.case_writer")


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def fake(clock: FakeClock) -> Any:
    return importlib.import_module("app.ai.fake_provider").FakeAiProvider(clock=clock)


@pytest.fixture
def case(make_case: Callable[[int], Any]) -> Any:
    return make_case(SEED)


@pytest.fixture
def renderer() -> Any:
    return importlib.import_module("app.domain.templates").TemplateRenderer()


@pytest.fixture
def base_draft(renderer: Any, case: Any) -> Any:
    return renderer.render(case)


@pytest.fixture
def spy_writer_cls(writer_mod: Any) -> type:
    class SpyWriter(writer_mod.CaseWriter):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, **kwargs)
            self.cases: list[Any] = []

        async def narrate(self, case: Any, **kwargs: Any) -> Any:
            self.cases.append(case)
            return await super().narrate(case, **kwargs)

    return SpyWriter


@pytest.fixture
def spy_validator() -> Any:
    narrative_validator = importlib.import_module("app.domain.narrative_validator")

    class SpyValidator(narrative_validator.NarrativeValidator):
        def __init__(self) -> None:
            super().__init__()
            self.seen: list[Any] = []

        def validate(self, case: Any, draft: Any) -> Any:
            self.seen.append(draft)
            return super().validate(case, draft)

    return SpyValidator()


@pytest.fixture
def make_policy(clock: FakeClock, policy_mod: Any, writer_mod: Any) -> ProviderFactory:
    def _make(
        provider: Any,
        *,
        writer: Any = None,
        validator: Any = None,
        fallback: bool = False,
    ) -> Any:
        kwargs: dict[str, Any] = {
            "writer": writer or writer_mod.CaseWriter(provider=provider),
            "clock": clock,
        }
        if validator is not None:
            kwargs["narrative_validator"] = validator
        if fallback:
            kwargs["fallback_enabled"] = True
        return policy_mod.GenerationPolicy(**kwargs)

    return _make


def edited_content(draft: Any, target: str, text: str) -> str:
    """JSON of `draft` with the text of one slot (or victim/item) replaced."""
    data = draft.model_dump()
    if target in ("victim", "item"):
        data[target] = text
    else:
        for group in GROUPS:
            for entry in data[group]:
                if entry["slot"] == target:
                    entry["text"] = text
    return json.dumps(data, ensure_ascii=False)


def authorship_content(case: Any, base_draft: Any) -> str:
    text = case.suspects[0].public.base_description + AUTHORSHIP_SUFFIX
    return edited_content(base_draft, SUSPECT_SLOT, text)


def hour_slot_and_text(case: Any) -> tuple[str, str]:
    """D19: an hour in a generated suspect slot (N-4); evidences are no longer generated."""
    return "P2", f"{case.suspects[1].public.base_description} Llegó a las {ALTERED_TIME}."


def hour_content(case: Any, base_draft: Any) -> str:
    slot, text = hour_slot_and_text(case)
    return edited_content(base_draft, slot, text)


def feedback_of(call: Any) -> list[str]:
    return call.request.model_dump(mode="json").get("feedback") or []


def hhmm(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def private_strings(case: Any) -> list[str]:
    """Texts that must never reach logs or feedback (culprit, method, motive, alibis, ...)."""
    solution = case.solution
    culprit = next(s for s in case.suspects if s.public.key == solution.culprit_key)
    theft = next(e.minute for e in solution.timeline.events if e.kind is EventKind.THEFT)
    secrets = [s.private.secret for s in case.suspects]
    alibis = [s.private.declared_alibi.base_text for s in case.suspects]
    public_texts = [f.base_text for f in case.evidence] + [case.victim.base_description]
    return [
        solution.method_text,
        solution.motive_text,
        culprit.public.name,
        hhmm(theft),
        *secrets,
        *alibis,
        *public_texts,
    ]


def leaks(case: Any, text: str, extra: tuple[str, ...] = ()) -> list[str]:
    haystack = normalize_text(text)
    found = [p for p in (*private_strings(case), *extra) if normalize_text(p) in haystack]
    if re.search(rf"\b{re.escape(case.solution.culprit_key)}\b", haystack):
        found.append(case.solution.culprit_key)
    return found


async def two_invalid_then_valid(
    fake: Any, make_policy: ProviderFactory, case: Any, base_draft: Any
) -> Any:
    fake.push_content(authorship_content(case, base_draft))
    fake.push_content(hour_content(case, base_draft))
    fake.push_valid()
    return await make_policy(fake).generate(case, narrative_seed=NARRATIVE_SEED)


# ---------------------------------------------------------------------------
# D8 constants
# ---------------------------------------------------------------------------
def test_rf01_ac21_policy_constants_match_decision_d8(policy_mod: Any):
    policy = policy_mod.GenerationPolicy
    values = (
        policy.DEADLINE_S,
        policy.MAX_ATTEMPTS,
        policy.RESERVE_S,
        policy.QUIESCE_S,
        policy.MIN_ATTEMPT_S,
    )
    assert values == (300, 3, 5, 5, 60)


# ---------------------------------------------------------------------------
# FakeAiProvider (plan section 10)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_rf01_ac14_fake_records_request_timeout_attempt_and_seed(
    fake: Any, writer_mod: Any, case: Any
):
    fake.push_valid()
    writer = writer_mod.CaseWriter(provider=fake)
    await writer.narrate(case, narrative_seed=NARRATIVE_SEED, attempt=1, timeout_s=120.0)
    recorded = fake.calls[0]
    contracts = importlib.import_module("contracts.narrative")
    assert isinstance(recorded.request, contracts.NarrativeRequest)
    assert recorded.timeout_s == 120.0
    assert recorded.attempt == 1
    assert recorded.seed == NARRATIVE_SEED + 1


@pytest.mark.anyio
async def test_rf01_ac4_fake_valid_result_is_the_template_renderer_output(
    fake: Any, writer_mod: Any, case: Any, base_draft: Any
):
    fake.push_valid()
    request = writer_mod.build_narrative_request(case)
    result = await fake.narrate_case(request, timeout_s=10.0, attempt=0, seed=1)
    assert json.loads(result.content) == base_draft.model_dump()


@pytest.mark.anyio
async def test_rf01_ac4_fake_consumes_results_in_fifo_order(
    fake: Any, writer_mod: Any, case: Any
):
    fake.push_broken_json()
    fake.push_valid()
    request = writer_mod.build_narrative_request(case)
    first = await fake.narrate_case(request, timeout_s=10.0, attempt=0, seed=1)
    second = await fake.narrate_case(request, timeout_s=10.0, attempt=1, seed=2)
    with pytest.raises(json.JSONDecodeError):
        json.loads(first.content)
    assert isinstance(json.loads(second.content), dict)


@pytest.mark.anyio
async def test_rf01_ac15_fake_scripted_error_is_raised(
    fake: Any, writer_mod: Any, ports: Any, case: Any
):
    fake.push_error(ports.AiUnavailable())
    request = writer_mod.build_narrative_request(case)
    with pytest.raises(ports.AiUnavailable):
        await fake.narrate_case(request, timeout_s=10.0, attempt=0, seed=1)


@pytest.mark.anyio
async def test_rf01_ac20_fake_delay_advances_only_the_fake_clock(
    fake: Any, clock: FakeClock, writer_mod: Any, case: Any
):
    fake.push_valid(delay_s=40.0)
    request = writer_mod.build_narrative_request(case)
    await fake.narrate_case(request, timeout_s=100.0, attempt=0, seed=1)
    assert clock.elapsed == 40.0


@pytest.mark.anyio
async def test_rf01_ac20_fake_delay_beyond_the_timeout_raises_ai_timeout(
    fake: Any, clock: FakeClock, writer_mod: Any, ports: Any, case: Any
):
    fake.push_valid(delay_s=500.0)
    request = writer_mod.build_narrative_request(case)
    with pytest.raises(ports.AiTimeout):
        await fake.narrate_case(request, timeout_s=30.0, attempt=0, seed=1)
    assert clock.elapsed == 30.0


# ---------------------------------------------------------------------------
# CaseWriter.narrate (R-5, AC-4)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_rf01_ac4_writer_returns_the_parsed_draft(
    fake: Any, writer_mod: Any, case: Any, base_draft: Any
):
    fake.push_valid()
    writer = writer_mod.CaseWriter(provider=fake)
    draft = await writer.narrate(case, narrative_seed=NARRATIVE_SEED, attempt=0, timeout_s=10.0)
    assert draft.model_dump() == base_draft.model_dump()


@pytest.mark.anyio
async def test_rf01_ac4_writer_rejects_invalid_json(fake: Any, writer_mod: Any, case: Any):
    fake.push_broken_json()
    writer = writer_mod.CaseWriter(provider=fake)
    with pytest.raises(ValidationError):
        await writer.narrate(case, narrative_seed=NARRATIVE_SEED, attempt=0, timeout_s=10.0)


@pytest.mark.anyio
async def test_rf01_ac4_writer_rejects_output_that_breaks_the_schema(
    fake: Any, writer_mod: Any, case: Any, base_draft: Any
):
    fake.push_content(json.dumps({**base_draft.model_dump(), "title": "Robo falso"}))
    writer = writer_mod.CaseWriter(provider=fake)
    with pytest.raises(ValidationError):
        await writer.narrate(case, narrative_seed=NARRATIVE_SEED, attempt=0, timeout_s=10.0)


@pytest.mark.anyio
async def test_rf01_ac36_writer_sends_the_feedback_in_the_request(
    fake: Any, writer_mod: Any, case: Any
):
    fake.push_valid()
    writer = writer_mod.CaseWriter(provider=fake)
    await writer.narrate(
        case, narrative_seed=NARRATIVE_SEED, attempt=1, timeout_s=10.0, feedback=("P1: N-6",)
    )
    assert feedback_of(fake.calls[0]) == ["P1: N-6"]


@pytest.mark.anyio
async def test_rf01_ac14_writer_sends_no_feedback_by_default(
    fake: Any, writer_mod: Any, case: Any
):
    fake.push_valid()
    writer = writer_mod.CaseWriter(provider=fake)
    await writer.narrate(case, narrative_seed=NARRATIVE_SEED, attempt=0, timeout_s=10.0)
    assert feedback_of(fake.calls[0]) == []


# ---------------------------------------------------------------------------
# Success and retries (AC-21, AC-36)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_rf01_ac36_first_valid_attempt_gives_an_llm_case_with_the_same_facts(
    fake: Any, make_policy: ProviderFactory, case: Any
):
    fake.push_valid()
    approved = await make_policy(fake).generate(case, narrative_seed=NARRATIVE_SEED)
    assert approved.origin == ORIGIN_LLM
    assert approved.facts is case
    assert len(fake.calls) == 1


@pytest.mark.anyio
async def test_rf01_ac20_first_attempt_timeout_is_deadline_minus_reserve_and_quiesce(
    fake: Any, make_policy: ProviderFactory, case: Any
):
    fake.push_valid()
    await make_policy(fake).generate(case, narrative_seed=NARRATIVE_SEED)
    assert fake.calls[0].timeout_s == FIRST_TIMEOUT_S


@pytest.mark.anyio
async def test_rf01_ac21_three_broken_json_attempts_end_in_failure(
    fake: Any, make_policy: ProviderFactory, policy_mod: Any, case: Any
):
    for _ in range(4):
        fake.push_broken_json()
    policy = make_policy(fake)
    with pytest.raises(policy_mod.GenerationFailed) as err:
        await policy.generate(case, narrative_seed=NARRATIVE_SEED)
    assert err.value.kind == KIND_NARRATIVE
    assert len(fake.calls) == 3


@pytest.mark.anyio
async def test_rf01_ac21_three_invalid_narratives_end_in_failure_without_a_fourth_call(
    fake: Any, make_policy: ProviderFactory, policy_mod: Any, case: Any, base_draft: Any
):
    for _ in range(4):
        fake.push_content(authorship_content(case, base_draft))
    policy = make_policy(fake)
    with pytest.raises(policy_mod.GenerationFailed) as err:
        await policy.generate(case, narrative_seed=NARRATIVE_SEED)
    assert err.value.kind == KIND_NARRATIVE
    assert len(fake.calls) == 3


@pytest.mark.anyio
async def test_rf01_ac36_attempts_are_numbered_and_seeded_from_the_narrative_seed(
    fake: Any, make_policy: ProviderFactory, policy_mod: Any, case: Any, base_draft: Any
):
    for _ in range(3):
        fake.push_content(authorship_content(case, base_draft))
    policy = make_policy(fake)
    with pytest.raises(policy_mod.GenerationFailed):
        await policy.generate(case, narrative_seed=NARRATIVE_SEED)
    assert [c.attempt for c in fake.calls] == [0, 1, 2]
    assert [c.seed for c in fake.calls] == [NARRATIVE_SEED + n for n in range(3)]


@pytest.mark.anyio
async def test_rf01_ac36_two_invalid_then_valid_succeeds_with_the_same_case_object(
    fake: Any, make_policy: ProviderFactory, spy_writer_cls: type, case: Any, base_draft: Any
):
    fake.push_content(authorship_content(case, base_draft))
    fake.push_content(hour_content(case, base_draft))
    fake.push_valid()
    spy = spy_writer_cls(provider=fake)
    approved = await make_policy(fake, writer=spy).generate(case, narrative_seed=NARRATIVE_SEED)
    assert len(fake.calls) == 3
    assert len(spy.cases) == 3
    assert all(seen is case for seen in spy.cases)
    assert approved.facts is case
    assert approved.origin == ORIGIN_LLM


@pytest.mark.anyio
async def test_rf01_ac36_retries_receive_feedback_with_rule_code_and_slot(
    fake: Any, make_policy: ProviderFactory, case: Any, base_draft: Any
):
    await two_invalid_then_valid(fake, make_policy, case, base_draft)
    hour_slot, _ = hour_slot_and_text(case)
    first, second, third = (feedback_of(c) for c in fake.calls)
    assert first == []
    assert any("N-6" in entry and SUSPECT_SLOT in entry for entry in second)
    assert any("N-4" in entry and hour_slot in entry for entry in third)


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("suffix", "code"),
    [
        (" Hablaban de {method}.", "N-7"),
        (" Es la culpable del robo.", "N-6"),
        (" Salió a las 03:07.", "N-4"),
    ],
)
@pytest.mark.parametrize("target", ["victim", "item", "L2", "P3"])
async def test_d19_ac39_generated_slot_leaking_or_attributing_is_rejected_and_retried(
    suffix: str, code: str, target: str, fake: Any, make_policy: ProviderFactory, case: Any,
    base_draft: Any,
):
    easy = importlib.import_module("app.domain.catalogs.easy_v1")
    method = next(m for m in easy.METHODS if m.id == case.solution.method_id)
    suffix = suffix.format(method=method.keywords[0])
    data = base_draft.model_dump()
    if target in ("victim", "item"):
        data[target] += suffix
    else:
        for group in GROUPS:
            for entry in data[group]:
                if entry["slot"] == target:
                    entry["text"] += suffix
    fake.push_content(json.dumps(data, ensure_ascii=False))
    fake.push_valid()
    approved = await make_policy(fake).generate(case, narrative_seed=NARRATIVE_SEED)
    assert approved.origin == ORIGIN_LLM
    assert len(fake.calls) == 2
    assert any(
        entry.startswith(f"{target}: ") and code in entry for entry in feedback_of(fake.calls[1])
    )


@pytest.mark.anyio
async def test_d19_ac38_fake_provider_drafts_carry_no_evidence_key(
    fake: Any, make_policy: ProviderFactory, case: Any
):
    fake.push_valid()
    approved = await make_policy(fake).generate(case, narrative_seed=NARRATIVE_SEED)
    assert "evidence" not in json.loads(fake.calls[0].request.model_dump_json())
    assert tuple(approved.texts.evidence) == tuple((f.key, f.base_text) for f in case.evidence)


@pytest.mark.anyio
async def test_d19_ac38_a_draft_with_an_evidence_key_is_a_schema_failure_then_retried(
    fake: Any, make_policy: ProviderFactory, case: Any, base_draft: Any
):
    data = base_draft.model_dump()
    data["evidence"] = [{"slot": "E1", "text": "Texto de evidencia alterado."}]
    fake.push_content(json.dumps(data, ensure_ascii=False))
    fake.push_valid()
    approved = await make_policy(fake).generate(case, narrative_seed=NARRATIVE_SEED)
    assert len(fake.calls) == 2
    assert "Texto de evidencia alterado." not in json.dumps(
        [approved.texts.evidence], ensure_ascii=False
    )


@pytest.mark.anyio
async def test_rf01_ac14_feedback_carries_no_private_data(
    fake: Any, make_policy: ProviderFactory, case: Any, base_draft: Any
):
    await two_invalid_then_valid(fake, make_policy, case, base_draft)
    entries = [entry for call in fake.calls for entry in feedback_of(call)]
    assert entries
    assert all(len(entry) <= MAX_FEEDBACK_ENTRY_CHARS for entry in entries)
    offending = (AUTHORSHIP_SUFFIX.strip(), ALTERED_TIME)
    assert leaks(case, "\n".join(entries), offending) == []


@pytest.mark.anyio
async def test_rf01_ac36_broken_json_then_valid_succeeds_on_the_second_attempt(
    fake: Any, make_policy: ProviderFactory, case: Any
):
    fake.push_broken_json()
    fake.push_valid()
    approved = await make_policy(fake).generate(case, narrative_seed=NARRATIVE_SEED)
    assert approved.origin == ORIGIN_LLM
    assert len(fake.calls) == 2


# ---------------------------------------------------------------------------
# Deadline arithmetic (AC-20, AC-21; plan section 11)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
@pytest.mark.parametrize(("first_delay_s", "second_timeout_s"), [(50.0, 240.0), (230.0, 60.0)])
async def test_rf01_ac21_retry_timeout_is_the_remaining_time_minus_reserve_and_quiesce(
    first_delay_s: float, second_timeout_s: float, fake: Any, make_policy: ProviderFactory,
    case: Any, base_draft: Any,
):
    fake.push_content(authorship_content(case, base_draft), delay_s=first_delay_s)
    fake.push_valid()
    approved = await make_policy(fake).generate(case, narrative_seed=NARRATIVE_SEED)
    assert approved.origin == ORIGIN_LLM
    assert [c.timeout_s for c in fake.calls] == [FIRST_TIMEOUT_S, second_timeout_s]


@pytest.mark.anyio
async def test_rf01_ac21_no_retry_when_less_than_the_minimum_attempt_time_remains(
    fake: Any, make_policy: ProviderFactory, policy_mod: Any, case: Any, base_draft: Any
):
    # 231 s elapsed is below the hard limit and the draft is invalid: no retry, no fallback.
    fake.push_content(authorship_content(case, base_draft), delay_s=231.0)
    fake.push_valid()
    policy = make_policy(fake)
    with pytest.raises(policy_mod.GenerationFailed) as err:
        await policy.generate(case, narrative_seed=NARRATIVE_SEED)
    assert err.value.kind == KIND_NARRATIVE
    assert len(fake.calls) == 1


@pytest.mark.anyio
async def test_rf01_ac36_no_third_attempt_without_enough_time(
    fake: Any, make_policy: ProviderFactory, policy_mod: Any, case: Any, base_draft: Any
):
    # 20 s + 215 s = 235 s elapsed: 65 s remain, minus 10 s reserve, is below the 60 s minimum.
    fake.push_content(authorship_content(case, base_draft), delay_s=20.0)
    fake.push_content(authorship_content(case, base_draft), delay_s=215.0)
    fake.push_valid()
    policy = make_policy(fake)
    with pytest.raises(policy_mod.GenerationFailed) as err:
        await policy.generate(case, narrative_seed=NARRATIVE_SEED)
    assert err.value.kind == KIND_NARRATIVE
    assert len(fake.calls) == 2


@pytest.mark.anyio
async def test_rf01_ac20_an_attempt_that_uses_all_its_time_ends_in_generation_timeout(
    fake: Any, clock: FakeClock, make_policy: ProviderFactory, policy_mod: Any, case: Any
):
    fake.push_valid(delay_s=1000.0)
    fake.push_valid()
    policy = make_policy(fake)
    with pytest.raises(policy_mod.GenerationTimeout):
        await policy.generate(case, narrative_seed=NARRATIVE_SEED)
    assert len(fake.calls) == 1
    assert clock.elapsed <= DEADLINE_S


@pytest.mark.anyio
async def test_rf01_ac20_a_provider_timeout_with_time_left_is_retried(
    fake: Any, make_policy: ProviderFactory, ports: Any, case: Any
):
    fake.push_error(ports.AiTimeout(), delay_s=20.0)
    fake.push_valid()
    approved = await make_policy(fake).generate(case, narrative_seed=NARRATIVE_SEED)
    assert approved.origin == ORIGIN_LLM
    assert [c.timeout_s for c in fake.calls] == [FIRST_TIMEOUT_S, 270.0]


@pytest.mark.anyio
async def test_rf01_ac20_timeout_plus_recycling_still_ends_within_300_seconds(
    clock: FakeClock, make_policy: ProviderFactory, policy_mod: Any, ports: Any, case: Any
):
    # 290 s attempt budget + 5 s of session recycling = the 295 s hard limit.
    provider = SlowProvider(clock, ports, delay_s=HARD_LIMIT_S, error=ports.AiTimeout())
    policy = make_policy(provider)
    with pytest.raises(policy_mod.GenerationTimeout):
        await policy.generate(case, narrative_seed=NARRATIVE_SEED)
    assert provider.calls == 1
    assert clock.elapsed <= DEADLINE_S


@pytest.mark.anyio
async def test_rf01_ac20_a_result_arriving_after_the_hard_limit_is_discarded(
    clock: FakeClock, make_policy: ProviderFactory, policy_mod: Any, ports: Any, case: Any,
    base_draft: Any,
):
    late = SlowProvider(clock, ports, delay_s=296.0, content=base_draft.model_dump_json())
    policy = make_policy(late)
    with pytest.raises(policy_mod.GenerationTimeout):
        await policy.generate(case, narrative_seed=NARRATIVE_SEED)
    assert late.calls == 1


# ---------------------------------------------------------------------------
# Facts failures and infrastructure failures (AC-35, AC-15)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
@pytest.mark.parametrize("fallback", [False, True])
async def test_rf01_ac35_invalid_facts_stop_before_any_provider_call(
    fallback: bool, fake: Any, make_policy: ProviderFactory, policy_mod: Any, case: Any
):
    broken_solution = case.solution.model_copy(update={"method_text": "robo"})
    broken = case.model_copy(update={"solution": broken_solution})
    assert not CoherenceValidator().validate(broken).ok
    fake.push_valid()
    policy = make_policy(fake, fallback=fallback)
    with pytest.raises(policy_mod.GenerationFailed) as err:
        await policy.generate(broken, narrative_seed=NARRATIVE_SEED)
    assert err.value.kind == KIND_FACTS
    assert fake.calls == []


@pytest.mark.anyio
async def test_rf01_ac15_ai_unavailable_is_not_retried(
    fake: Any, make_policy: ProviderFactory, ports: Any, case: Any
):
    fake.push_error(ports.AiUnavailable())
    fake.push_valid()
    policy = make_policy(fake)
    with pytest.raises(ports.AiUnavailable):
        await policy.generate(case, narrative_seed=NARRATIVE_SEED)
    assert len(fake.calls) == 1


# ---------------------------------------------------------------------------
# Fallback by templates (AC-22, AC-23, BR-10)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_rf01_ac23_fallback_after_exhausted_attempts_gives_a_validated_template_case(
    fake: Any, make_policy: ProviderFactory, spy_validator: Any, case: Any, base_draft: Any
):
    for _ in range(3):
        fake.push_content(authorship_content(case, base_draft))
    policy = make_policy(fake, validator=spy_validator, fallback=True)
    approved = await policy.generate(case, narrative_seed=NARRATIVE_SEED)
    assert approved.origin == ORIGIN_TEMPLATE
    assert approved.facts is case
    assert approved.texts.victim == base_draft.victim
    assert len(fake.calls) == 3
    assert len(spy_validator.seen) == 4
    assert spy_validator.seen[-1].model_dump() == base_draft.model_dump()


@pytest.mark.anyio
async def test_rf01_ac23_fallback_after_broken_json_attempts_gives_a_template_case(
    fake: Any, make_policy: ProviderFactory, case: Any
):
    for _ in range(3):
        fake.push_broken_json()
    approved = await make_policy(fake, fallback=True).generate(case, narrative_seed=NARRATIVE_SEED)
    assert approved.origin == ORIGIN_TEMPLATE
    assert len(fake.calls) == 3


@pytest.mark.anyio
async def test_rf01_ac23_fallback_after_ai_unavailable_gives_a_template_case(
    fake: Any, make_policy: ProviderFactory, ports: Any, case: Any
):
    fake.push_error(ports.AiUnavailable())
    approved = await make_policy(fake, fallback=True).generate(case, narrative_seed=NARRATIVE_SEED)
    assert approved.origin == ORIGIN_TEMPLATE
    assert approved.facts is case
    assert len(fake.calls) == 1


@pytest.mark.anyio
async def test_rf01_ac22_fallback_is_off_by_default_after_exhausted_attempts(
    fake: Any, make_policy: ProviderFactory, policy_mod: Any, case: Any
):
    for _ in range(3):
        fake.push_broken_json()
    policy = make_policy(fake)
    with pytest.raises(policy_mod.GenerationFailed):
        await policy.generate(case, narrative_seed=NARRATIVE_SEED)


@pytest.mark.anyio
async def test_rf01_ac22_fallback_is_off_by_default_when_the_ai_is_unavailable(
    fake: Any, make_policy: ProviderFactory, ports: Any, case: Any
):
    fake.push_error(ports.AiUnavailable())
    policy = make_policy(fake)
    with pytest.raises(ports.AiUnavailable):
        await policy.generate(case, narrative_seed=NARRATIVE_SEED)


@pytest.mark.anyio
async def test_rf01_br10_fallback_enabled_never_relabels_an_llm_result_as_template(
    fake: Any, make_policy: ProviderFactory, case: Any
):
    fake.push_valid()
    approved = await make_policy(fake, fallback=True).generate(case, narrative_seed=NARRATIVE_SEED)
    assert approved.origin == ORIGIN_LLM
    assert len(fake.calls) == 1


# ---------------------------------------------------------------------------
# Seed isolation and logs (AC-14, AC-30; plan section 5.1 and D10)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_rf01_ac14_requests_never_carry_a_seed(
    fake: Any, make_policy: ProviderFactory, case: Any, base_draft: Any
):
    await two_invalid_then_valid(fake, make_policy, case, base_draft)
    seeds = {str(NARRATIVE_SEED + n) for n in range(3)}
    for call in fake.calls:
        data = call.request.model_dump(mode="json")
        raw = json.dumps(data)
        assert not [key for key in re.findall(r'"(\w+)":', raw) if "seed" in key.lower()]
        assert not [seed for seed in seeds if seed in raw]


@pytest.mark.anyio
async def test_rf01_ac14_logs_of_a_retried_generation_contain_no_private_data(
    fake: Any, make_policy: ProviderFactory, case: Any, base_draft: Any,
    caplog: pytest.LogCaptureFixture,
):
    caplog.set_level(logging.DEBUG)
    await two_invalid_then_valid(fake, make_policy, case, base_draft)
    seeds = tuple(str(NARRATIVE_SEED + n) for n in range(3))
    offending = (AUTHORSHIP_SUFFIX.strip(), ALTERED_TIME, *seeds)
    assert leaks(case, caplog.text, offending) == []


@pytest.mark.anyio
async def test_rf01_ac14_logs_of_a_fallback_generation_contain_no_private_data(
    fake: Any, make_policy: ProviderFactory, case: Any, base_draft: Any,
    caplog: pytest.LogCaptureFixture,
):
    caplog.set_level(logging.DEBUG)
    for _ in range(3):
        fake.push_content(authorship_content(case, base_draft))
    await make_policy(fake, fallback=True).generate(case, narrative_seed=NARRATIVE_SEED)
    seeds = tuple(str(NARRATIVE_SEED + n) for n in range(3))
    assert leaks(case, caplog.text, (AUTHORSHIP_SUFFIX.strip(), *seeds)) == []


@pytest.mark.anyio
async def test_rf01_ac14_logs_of_a_facts_failure_contain_no_private_data(
    fake: Any, make_policy: ProviderFactory, policy_mod: Any, case: Any,
    caplog: pytest.LogCaptureFixture,
):
    caplog.set_level(logging.DEBUG)
    broken = case.model_copy(
        update={"solution": case.solution.model_copy(update={"method_text": "robo"})}
    )
    policy = make_policy(fake)
    with pytest.raises(policy_mod.GenerationFailed):
        await policy.generate(broken, narrative_seed=NARRATIVE_SEED)
    assert leaks(case, caplog.text, (str(NARRATIVE_SEED),)) == []
