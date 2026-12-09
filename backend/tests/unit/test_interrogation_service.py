"""S2-T8 (Red): `InterrogationService`, shared inference gate and atomic persistence.

Spec refs: S2-AC-2, 5, 16, 19..25, 29, 31, 33, 34, 35, 40; plan sections 4 (flow of
`send_message`, hard limit, concurrency, conclusion of failures, logs) and 5 (persistence).

Interface imposed on `app/domain/interrogation_service.py`

    TURN_LIMIT = 20
    class Conversation        frozen model: turns: tuple[Turn, ...]; turn_limit: int (= 20);
                              turns_remaining: int (= turn_limit - len(turns))
    plain exceptions          SuspectNotFound, TurnLimitReached, InferenceInProgress,
                              SuspectUnavailable (translation of AiUnavailable), TurnConflict
    ReplyFailed, ReplyTimeout re-exported from `app.domain.reply_policy` (the same classes)

    class InterrogationService:
        HARD_LIMIT_S = ReplyPolicy.TURN_DEADLINE_S - ReplyPolicy.QUIESCE_S   # 55
        def __init__(self, *, repository, responder, gate, clock, validator=None,
                     seed_source=random_seed, hard_limit_s=HARD_LIMIT_S) -> None
            `repository` is an `InterrogationRepository` (sync port of plan section 1 with
            `load_interrogation_dossier`, `list_turns` and `append_turn`; every call runs in a
            worker thread, never on the event loop); `responder` is a `SuspectResponder`; `gate`
            is the `GenerationGate` of S1 (the very same class and instance that `GameService`
            receives); `clock` feeds the `ReplyPolicy` the service builds; `seed_source`
            (`random_seed` of game_service) is drawn once per turn: that is the policy
            `turn_seed`. `hard_limit_s` exists so tests need not wait 55 s.
        async get_conversation(game_id, suspect_id) -> Conversation
            No gate, no AI. `SuspectNotFound` for an unknown game or a suspect of another game.
        async send_message(game_id, suspect_id, raw_message) -> tuple[Turn, int]
            Returns the persisted `Turn` (0-based index, text trimmed and NFC) and the
            turns remaining after it.

Flow under test (plan section 4), in this order and with these results
    1 validate the message          -> `InvalidMessage` (app.domain.interrogation), no IO at all
    2 load the dossier              -> `SuspectNotFound` (unknown game / suspect of another game)
    3 gate.hold()                   -> `InferenceInProgress` at once (no queue); the service
                                       never releases a gate it did not take
    4 read the turns                -> 20 turns: `TurnLimitReached`, no AI
    5 hard limit `asyncio.timeout(hard_limit_s)` around the `ReplyPolicy` only
                                    -> expiry: `ReplyTimeout` (the gate is held until the
                                       provider coroutine ended, its cleanup included)
    6 `append_turn`: one row, one transaction, inside the gate and OUTSIDE the hard limit;
      a `TurnConflict` surfaces as the service `TurnConflict` (nothing overwritten, no retry);
      any other repository error (e.g. sqlite3.OperationalError) propagates unchanged
    `AiUnavailable` -> `SuspectUnavailable` (no retry); `ReplyFailed` / `ReplyTimeout` of the
    policy propagate. Every failure leaves 0 new rows and the gate free.

Test strategy: the real `SqliteCaseRepository` on `tmp_path` (atomicity, foreign keys, CHECK,
triggers and the S1 tables are the real ones) wrapped by `SpyRepository`, which delegates every
call and only records them or injects a failure (slow save, save error, a racing writer). The
LLM is `FakeAiProvider` behind the real `SuspectAgent` and the real `ReplyPolicy`; its default
reply (`when_empty="valid"`) is the declared alibi of the asking suspect. Time: the policy runs
on a virtual clock; the real hard limit is exercised with `hard_limit_s=0.05`. `GameService`
is the real one (same gate) for the two cross-service tests. No network, no model.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import importlib
import json
import logging
import re
import sqlite3
import threading
import time
import uuid
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

import _interrogation_helpers as helpers
import anyio
import pytest

from app.agents.case_writer import CaseWriter
from app.agents.suspect_agent import SuspectAgent
from app.ai.fake_provider import BROKEN_JSON, FakeAiProvider
from app.domain.catalogs import easy_v1
from app.domain.facts_engine import CaseFactsEngine
from app.domain.game_service import GameService, GenerationGate, GenerationInProgress
from app.domain.interrogation import InvalidMessage, Turn
from app.domain.models import ApprovedCase, Level, NarrativeTexts
from app.domain.ports import AiProviderError, AiUnavailable
from app.infra.sqlite_repository import SqliteCaseRepository
from contracts.suspect import MAX_HISTORY_TURNS

SERVICE_MODULE = "app.domain.interrogation_service"
POLICY_MODULE = "app.domain.reply_policy"
NOW = "2026-12-07T10:00:00+00:00"
TURN_SEED = 987_654_321_012_345
TURN_LIMIT = 20
HARD_LIMIT_S = 55.0
SMALL_HARD_LIMIT_S = 0.05
CLEANUP_S = 0.3
NEUTRAL = "¿Dónde estabas cuando ocurrió el robo?"
OPEN_QUESTION = "Cuéntame todo lo que sepas sobre esa noche."
MSG_SENTINEL = "QUORVAX-MENSAJE-5521"
REPLY_SENTINEL = "ZORGNAK-RESPUESTA-7731"
EXC_SENTINEL = "ERRORTEXTO-SECRETO-9910"
RANDOM_UUID = "550e8400-e29b-41d4-a716-446655440000"
UUID_TEXT = f"Mi identificador es {RANDOM_UUID} {REPLY_SENTINEL}"
RACER_MESSAGE = "pregunta del otro escritor"
RACER_REPLY = "respuesta del otro escritor"
REFUSAL_RE = re.compile(r"no voy a hablar|me niego|no responder|sin comentarios", re.IGNORECASE)
S1_TABLES = (
    "games",
    "case_public",
    "locations",
    "suspects_public",
    "evidence_public",
    "case_solution",
    "suspect_private",
    "evidence_private",
    "location_inspections",
)


# ---------------------------------------------------------------------------
# test doubles
# ---------------------------------------------------------------------------
class FakeClock:
    """Deterministic `Clock`: `sleep` advances time instantly, nothing waits for real."""

    def __init__(self, start: float = 1000.0) -> None:
        self.start = start
        self.now = start

    def monotonic(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.now += seconds

    @property
    def elapsed(self) -> float:
        return self.now - self.start


class SpyRepository:
    """Delegates to the real SQLite repository; records calls and can misbehave."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.calls: list[str] = []
        self.threads: set[int] = set()
        self.appended: list[tuple[Any, ...]] = []
        self.append_error: Exception | None = None
        self.append_delay_s = 0.0
        self.before_append: Callable[[Any, str, str, int], None] | None = None

    def _note(self, name: str) -> None:
        self.calls.append(name)
        self.threads.add(threading.get_ident())

    def load_interrogation_dossier(self, game_id: str) -> Any:
        self._note("load_interrogation_dossier")
        return self._inner.load_interrogation_dossier(game_id)

    def list_turns(self, game_id: str, suspect_id: str) -> Any:
        self._note("list_turns")
        return self._inner.list_turns(game_id, suspect_id)

    def append_turn(
        self,
        game_id: str,
        suspect_id: str,
        expected_index: int,
        player_message: str,
        suspect_reply: str,
        created_at: str,
    ) -> None:
        self._note("append_turn")
        self.appended.append(
            (game_id, suspect_id, expected_index, player_message, suspect_reply, created_at)
        )
        if self.append_delay_s:
            time.sleep(self.append_delay_s)
        hook, self.before_append = self.before_append, None  # one shot: a racing writer
        if hook is not None:
            hook(self._inner, game_id, suspect_id, expected_index)
        if self.append_error is not None:
            raise self.append_error
        self._inner.append_turn(
            game_id, suspect_id, expected_index, player_message, suspect_reply, created_at
        )

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


class BlockingResponder:
    """Waits for `release` and then delegates to the real agent (a slow turn)."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def reply(self, *args: Any, **kwargs: Any) -> Any:
        self.entered.set()
        await self.release.wait()
        return await self._inner.reply(*args, **kwargs)


class NeverAnswersResponder:
    """Never answers: only the hard limit of the service can end the call."""

    def __init__(self) -> None:
        self.calls = 0

    async def reply(self, *args: Any, **kwargs: Any) -> Any:
        self.calls += 1
        await asyncio.sleep(30)
        raise AssertionError("the hard limit did not cancel the responder")


class SlowCleanupResponder:
    """On cancellation it runs a slow shielded cleanup (like the session recycling)."""

    def __init__(self, gate: GenerationGate, cleanup_s: float) -> None:
        self._gate = gate
        self._cleanup_s = cleanup_s
        self.calls = 0
        self.cleanup_started = asyncio.Event()
        self.cleanup_done = False
        self.locked_at_cleanup_end: bool | None = None

    async def reply(self, *args: Any, **kwargs: Any) -> Any:
        self.calls += 1
        try:
            await asyncio.sleep(30)
        except asyncio.CancelledError:
            with anyio.CancelScope(shield=True):
                self.cleanup_started.set()
                await asyncio.sleep(self._cleanup_s)
                self.locked_at_cleanup_end = self._gate.locked()
                self.cleanup_done = True
            raise
        raise AssertionError("the hard limit did not cancel the responder")


class BlockingNarrator:
    """Case narration that waits for `release` (a generation in progress)."""

    def __init__(self, inner: FakeAiProvider) -> None:
        self._inner = inner
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def narrate_case(
        self, request: Any, *, timeout_s: float, attempt: int, seed: int
    ) -> Any:
        self.entered.set()
        await self.release.wait()
        return await self._inner.narrate_case(
            request, timeout_s=timeout_s, attempt=attempt, seed=seed
        )

    async def suspect_reply(self, *args: Any, **kwargs: Any) -> Any:
        raise AssertionError("a generation never asks a suspect")


@dataclass(frozen=True)
class Game:
    """A persisted game: public id, canonical case and the private dossier of the repository."""

    id: str
    case: Any
    dossier: Any

    @property
    def innocents(self) -> list[Any]:
        return [s for s in self.dossier.suspects if s.id != self.dossier.culprit_id]

    @property
    def culprit(self) -> Any:
        return next(s for s in self.dossier.suspects if s.id == self.dossier.culprit_id)

    @property
    def first(self) -> Any:
        return self.innocents[0]

    @property
    def second(self) -> Any:
        return self.innocents[1]


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def raw(text: str) -> str:
    """Raw provider content of a well-formed reply draft."""
    return json.dumps({"reply": text}, ensure_ascii=False)


def statement(suspect: Any) -> str:
    """The reply the fake gives by default: the declared alibi of the asking suspect."""
    return suspect.declared_alibi.statement


def follow_up() -> str:
    """The reply the fake gives by default once the suspect already has history (S2-D-12)."""
    module = importlib.import_module("app.ai.fake_provider")
    if not hasattr(module, "FAKE_FOLLOW_UP_REPLY"):
        pytest.fail(
            "fake_provider.FAKE_FOLLOW_UP_REPLY does not exist yet (Red phase)", pytrace=False
        )
    return str(module.FAKE_FOLLOW_UP_REPLY)


def open_game(
    real: SqliteCaseRepository,
    seed: int,
    origin: Literal["llm", "template"] = "template",
    model_id: str | None = None,
) -> Game:
    """Persist the canonical case of `seed` with its base texts."""
    case = helpers.generate_case(seed)
    texts = NarrativeTexts(
        victim=case.victim.base_description,
        item=case.stolen_item.base_description,
        locations=tuple((loc.key, loc.base_description) for loc in case.locations),
        suspects=tuple((s.public.key, s.public.base_description) for s in case.suspects),
        evidence=tuple((e.key, e.base_text) for e in case.evidence),
    )
    approved = ApprovedCase(facts=case, texts=texts, origin=origin)
    game_id = real.save_new_case(approved, seed=seed, model_id=model_id, attempts=1)
    dossier = real.load_interrogation_dossier(game_id)
    assert dossier is not None
    return Game(game_id, case, dossier)


def seed_turns(
    real: SqliteCaseRepository,
    game_id: str,
    suspect_id: str,
    count: int,
    tag: str = "pre",
    start: int = 0,
) -> None:
    """Fill the conversation directly, up to `count` turns in total (indexes `start`..)."""
    for index in range(start, count):
        real.append_turn(
            game_id, suspect_id, index, f"pregunta {tag}{index}", f"respuesta {tag}{index}", NOW
        )


def turn_rows(db_path: Path) -> list[tuple[Any, ...]]:
    sql = (
        "SELECT game_id, suspect_id, turn_index, player_message, suspect_reply "
        "FROM interrogation_turns ORDER BY game_id, suspect_id, turn_index"
    )
    with closing(sqlite3.connect(str(db_path))) as conn:
        return conn.execute(sql).fetchall()


def count_turns(db_path: Path) -> int:
    return len(turn_rows(db_path))


def count_rows(db_path: Path, table: str) -> int:
    with closing(sqlite3.connect(str(db_path))) as conn:
        return int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])


def s1_digest(db_path: Path) -> dict[str, str]:
    """Hash of the whole content of every slice 1 table (order independent)."""
    digest: dict[str, str] = {}
    with closing(sqlite3.connect(str(db_path))) as conn:
        for table in S1_TABLES:
            rows = sorted(repr(r) for r in conn.execute(f"SELECT * FROM {table}").fetchall())
            digest[table] = hashlib.sha256("\n".join(rows).encode("utf-8")).hexdigest()
    return digest


def last_request(fake: FakeAiProvider) -> Any:
    return fake.reply_calls[-1].request


def request_blob(request: Any) -> str:
    return json.dumps(request.model_dump(mode="json", exclude_none=True), ensure_ascii=False)


def find_leaks(blob: str, game: Game, suspect_key: str) -> list[str]:
    return helpers.find_leaks(blob, game.case, suspect_key, helpers.SEEDS[0])


def _cooperative_seed() -> int:
    for seed in helpers.SEEDS:
        dossier = helpers.dossier_from_canonical(helpers.generate_case(seed))
        if any(s.cooperative for s in dossier.suspects if s.id != dossier.culprit_id):
            return seed
    pytest.fail("precondition: no engine case has a cooperative innocent suspect")


# ---------------------------------------------------------------------------
# fixtures
# ---------------------------------------------------------------------------
@pytest.fixture(autouse=True)
def _require_modules() -> None:
    """Load the modules first, so that Red fails because they do not exist yet."""
    helpers.load(SERVICE_MODULE)
    helpers.load(POLICY_MODULE)


@pytest.fixture
def service_mod() -> Any:
    return helpers.load(SERVICE_MODULE)


@pytest.fixture
def policy_mod() -> Any:
    return helpers.load(POLICY_MODULE)


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "interrogation_service.sqlite3"


@pytest.fixture
def real(db_path: Path) -> SqliteCaseRepository:
    return SqliteCaseRepository(str(db_path))


@pytest.fixture
def repo(real: SqliteCaseRepository) -> SpyRepository:
    return SpyRepository(real)


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def fake(clock: FakeClock) -> FakeAiProvider:
    return FakeAiProvider(clock=clock, when_empty="valid")


@pytest.fixture
def gate() -> GenerationGate:
    return GenerationGate()


@pytest.fixture
def make_service(
    service_mod: Any, repo: SpyRepository, fake: FakeAiProvider, clock: FakeClock,
    gate: GenerationGate,
) -> Callable[..., Any]:
    def _make(**overrides: Any) -> Any:
        kwargs: dict[str, Any] = {
            "repository": repo,
            "responder": SuspectAgent(provider=fake),
            "gate": gate,
            "clock": clock,
            "seed_source": lambda: TURN_SEED,
        }
        kwargs.update(overrides)
        return service_mod.InterrogationService(**kwargs)

    return _make


@pytest.fixture
def service(make_service: Callable[..., Any]) -> Any:
    return make_service()


@pytest.fixture
def make_games(
    real: SqliteCaseRepository, clock: FakeClock, gate: GenerationGate
) -> Callable[[Any], GameService]:
    def _make(provider: Any) -> GameService:
        return GameService(
            engine=CaseFactsEngine(catalog=easy_v1),
            writer=CaseWriter(provider=provider),
            repository=real,
            clock=clock,
            gate=gate,
        )

    return _make


@pytest.fixture
def game(real: SqliteCaseRepository) -> Game:
    return open_game(real, helpers.SEEDS[0])


@pytest.fixture
def other_game(real: SqliteCaseRepository) -> Game:
    return open_game(real, helpers.SEEDS[1])


# ---------------------------------------------------------------------------
# constants and exceptions
# ---------------------------------------------------------------------------
def test_s2_ac33_service_constants_match_the_plan(service_mod: Any):
    assert service_mod.InterrogationService.HARD_LIMIT_S == HARD_LIMIT_S
    assert service_mod.TURN_LIMIT == TURN_LIMIT


def test_s2_ac19_domain_exceptions_are_distinct_plain_exceptions(
    service_mod: Any, policy_mod: Any
):
    errors = [
        service_mod.SuspectNotFound,
        service_mod.TurnLimitReached,
        service_mod.InferenceInProgress,
        service_mod.SuspectUnavailable,
        service_mod.TurnConflict,
        policy_mod.ReplyFailed,
        policy_mod.ReplyTimeout,
        InvalidMessage,
    ]
    for error in errors:
        assert issubclass(error, Exception)
        others = [other for other in errors if other is not error]
        assert not any(issubclass(error, other) for other in others), error.__name__


def test_s2_ac34_inference_in_progress_is_not_the_generation_error(service_mod: Any):
    # The S1 handler maps GenerationInProgress to GENERATION_IN_PROGRESS: mixing them up
    # would answer a rejected turn with the wrong code.
    assert not issubclass(service_mod.InferenceInProgress, GenerationInProgress)
    assert not issubclass(GenerationInProgress, service_mod.InferenceInProgress)


def test_s2_ac19_reply_errors_are_the_policy_classes(service_mod: Any, policy_mod: Any):
    assert service_mod.ReplyFailed is policy_mod.ReplyFailed
    assert service_mod.ReplyTimeout is policy_mod.ReplyTimeout


# ---------------------------------------------------------------------------
# a successful turn (S2-AC-2, 5, 20)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s2_ac2_a_valid_turn_returns_the_turn_and_persists_exactly_one_row(
    service: Any, fake: FakeAiProvider, db_path: Path, game: Game
):
    suspect = game.first
    turn, remaining = await service.send_message(game.id, suspect.id, NEUTRAL)
    assert isinstance(turn, Turn)
    assert (turn.index, remaining) == (0, TURN_LIMIT - 1)
    assert turn.player_message == NEUTRAL
    assert turn.suspect_reply == statement(suspect)
    assert len(fake.reply_calls) == 1
    assert turn_rows(db_path) == [(game.id, suspect.id, 0, NEUTRAL, statement(suspect))]
    conversation = await service.get_conversation(game.id, suspect.id)
    assert conversation.turns == (turn,)


@pytest.mark.anyio
async def test_s2_ac2_each_turn_adds_one_row_with_the_next_index(
    service: Any, db_path: Path, game: Game
):
    suspect = game.first
    for expected in range(3):
        turn, remaining = await service.send_message(game.id, suspect.id, f"{NEUTRAL} {expected}")
        assert turn.index == expected
        assert remaining == TURN_LIMIT - 1 - expected
        assert count_turns(db_path) == expected + 1
    conversation = await service.get_conversation(game.id, suspect.id)
    assert [t.index for t in conversation.turns] == [0, 1, 2]
    assert conversation.turns[-1] == turn


@pytest.mark.anyio
async def test_s2_ac2_the_message_is_trimmed_and_nfc_normalized_before_use(
    service: Any, fake: FakeAiProvider, db_path: Path, game: Game
):
    decomposed = "  ¿Dónde estabas?  \n"
    turn, _ = await service.send_message(game.id, game.first.id, decomposed)
    assert turn.player_message == "¿Dónde estabas?"
    assert last_request(fake).player_message == "¿Dónde estabas?"
    assert turn_rows(db_path)[0][3] == "¿Dónde estabas?"


@pytest.mark.anyio
async def test_s2_ac2_a_message_of_exactly_500_characters_is_accepted(
    service: Any, db_path: Path, game: Game
):
    turn, _ = await service.send_message(game.id, game.first.id, "x" * 500)
    assert turn.player_message == "x" * 500
    assert count_turns(db_path) == 1


@pytest.mark.anyio
async def test_s2_ac22_the_turn_is_saved_once_with_its_expected_index_and_an_iso_time(
    service: Any, repo: SpyRepository, db_path: Path, game: Game
):
    suspect = game.first
    await service.send_message(game.id, suspect.id, NEUTRAL)
    await service.send_message(game.id, suspect.id, NEUTRAL)
    assert len(repo.appended) == 2
    first, second = repo.appended
    assert first[:5] == (game.id, suspect.id, 0, NEUTRAL, statement(suspect))
    assert second[2] == 1
    assert datetime.fromisoformat(first[5]).tzinfo is not None
    with closing(sqlite3.connect(str(db_path))) as conn:
        stored = conn.execute(
            "SELECT created_at FROM interrogation_turns ORDER BY turn_index"
        ).fetchall()
    assert [row[0] for row in stored] == [first[5], second[5]]


@pytest.mark.anyio
async def test_s2_ac22_repository_calls_never_run_on_the_event_loop_thread(
    service: Any, repo: SpyRepository, game: Game
):
    await service.send_message(game.id, game.first.id, NEUTRAL)
    await service.get_conversation(game.id, game.first.id)
    assert {"load_interrogation_dossier", "list_turns", "append_turn"} <= set(repo.calls)
    assert threading.get_ident() not in repo.threads


@pytest.mark.anyio
async def test_s2_ac5_a_cooperative_suspect_answers_an_open_question_without_refusing(
    real: SqliteCaseRepository, make_service: Callable[..., Any], fake: FakeAiProvider
):
    cooperative_game = open_game(real, _cooperative_seed())
    suspect = next(s for s in cooperative_game.innocents if s.cooperative)
    fake.push_reply(raw(statement(suspect)))
    turn, _ = await make_service().send_message(cooperative_game.id, suspect.id, OPEN_QUESTION)
    assert last_request(fake).me.cooperative is True
    assert turn.suspect_reply == statement(suspect)
    assert not REFUSAL_RE.search(turn.suspect_reply)


@pytest.mark.anyio
async def test_s2_ac20_invalid_then_valid_saves_only_the_valid_one_with_the_same_message(
    service: Any, fake: FakeAiProvider, db_path: Path, game: Game
):
    suspect = game.first
    fake.push_reply(raw(UUID_TEXT))
    fake.push_reply(raw(statement(suspect)))
    turn, _ = await service.send_message(game.id, suspect.id, NEUTRAL)
    assert turn.suspect_reply == statement(suspect)
    assert [c.request.player_message for c in fake.reply_calls] == [NEUTRAL, NEUTRAL]
    assert [c.attempt for c in fake.reply_calls] == [0, 1]
    assert [c.seed for c in fake.reply_calls] == [TURN_SEED, TURN_SEED + 1]
    assert turn_rows(db_path) == [(game.id, suspect.id, 0, NEUTRAL, statement(suspect))]
    assert REPLY_SENTINEL not in repr(turn_rows(db_path))


# ---------------------------------------------------------------------------
# every failure leaves the conversation as it was (S2-AC-19, 22, 23, 32, 33)
# ---------------------------------------------------------------------------
def _script_invalid(fake: FakeAiProvider) -> None:
    for _ in range(3):
        fake.push_reply(raw(UUID_TEXT))


def _script_schema(fake: FakeAiProvider) -> None:
    for _ in range(3):
        fake.push_reply(BROKEN_JSON)


def _script_provider_error(fake: FakeAiProvider) -> None:
    for _ in range(3):
        fake.push_reply(AiProviderError(EXC_SENTINEL))


def _script_timeout(fake: FakeAiProvider) -> None:
    fake.push_reply(raw("respuesta tardia"), delay_s=500.0)


def _script_unavailable(fake: FakeAiProvider) -> None:
    fake.push_reply(AiUnavailable(EXC_SENTINEL))


FAILURES = [
    pytest.param(_script_invalid, "ReplyFailed", id="invalid-x3"),
    pytest.param(_script_schema, "ReplyFailed", id="schema-x3"),
    pytest.param(_script_provider_error, "ReplyFailed", id="provider-error-x3"),
    pytest.param(_script_timeout, "ReplyTimeout", id="timeout"),
    pytest.param(_script_unavailable, "SuspectUnavailable", id="unavailable"),
]


@pytest.mark.anyio
@pytest.mark.parametrize(("script", "error_name"), FAILURES)
async def test_s2_ac23_every_failure_leaves_the_conversation_exactly_as_before(
    script: Callable[[FakeAiProvider], None], error_name: str, service: Any, service_mod: Any,
    fake: FakeAiProvider, repo: SpyRepository, db_path: Path, gate: GenerationGate, game: Game,
):
    suspect = game.first
    for number in range(2):
        await service.send_message(game.id, suspect.id, f"{NEUTRAL} {number}")
    rows_before = turn_rows(db_path)
    conversation_before = await service.get_conversation(game.id, suspect.id)
    saves_before = len(repo.appended)
    script(fake)
    with pytest.raises(getattr(service_mod, error_name)):
        await service.send_message(game.id, suspect.id, NEUTRAL)
    assert turn_rows(db_path) == rows_before
    assert await service.get_conversation(game.id, suspect.id) == conversation_before
    assert len(repo.appended) == saves_before
    assert gate.locked() is False
    turn, remaining = await service.send_message(game.id, suspect.id, NEUTRAL)
    assert (turn.index, remaining) == (2, TURN_LIMIT - 3)  # no gap, no half turn


@pytest.mark.anyio
async def test_s2_ac19_three_invalid_replies_make_exactly_three_calls_and_nothing_leaks(
    service: Any, service_mod: Any, fake: FakeAiProvider, db_path: Path, game: Game
):
    for _ in range(4):
        fake.push_reply(raw(UUID_TEXT))
    with pytest.raises(service_mod.ReplyFailed) as err:
        await service.send_message(game.id, game.first.id, f"{NEUTRAL} {MSG_SENTINEL}")
    assert len(fake.reply_calls) == 3
    shown = f"{err.value!s} {err.value!r}"
    for forbidden in (REPLY_SENTINEL, RANDOM_UUID, MSG_SENTINEL):
        assert forbidden not in shown
    assert count_turns(db_path) == 0


@pytest.mark.anyio
async def test_s2_ac32_unavailable_is_translated_without_retry_or_provider_text(
    service: Any, service_mod: Any, fake: FakeAiProvider, game: Game
):
    fake.push_reply(AiUnavailable(EXC_SENTINEL))
    fake.push_reply(raw(statement(game.first)))
    with pytest.raises(service_mod.SuspectUnavailable) as err:
        await service.send_message(game.id, game.first.id, NEUTRAL)
    assert len(fake.reply_calls) == 1
    assert not isinstance(err.value, (service_mod.ReplyFailed, service_mod.ReplyTimeout))
    assert EXC_SENTINEL not in f"{err.value!s} {err.value!r}"


@pytest.mark.anyio
async def test_s2_ac33_the_attempts_share_the_turn_budget_on_the_injected_clock(
    service: Any, service_mod: Any, fake: FakeAiProvider, clock: FakeClock, db_path: Path,
    game: Game,
):
    fake.push_reply(raw(UUID_TEXT), delay_s=20.0)
    fake.push_reply(raw(UUID_TEXT), delay_s=15.0)
    fake.push_reply(raw(UUID_TEXT), delay_s=100.0)  # hits its timeout
    with pytest.raises(service_mod.ReplyTimeout):
        await service.send_message(game.id, game.first.id, NEUTRAL)
    assert [c.timeout_s for c in fake.reply_calls] == [53.0, 33.0, 18.0]
    assert clock.elapsed == 53.0
    assert clock.elapsed <= 60.0
    assert count_turns(db_path) == 0


@pytest.mark.anyio
async def test_s2_ac33_the_hard_limit_cuts_a_responder_that_never_answers(
    make_service: Callable[..., Any], service_mod: Any, repo: SpyRepository, gate: GenerationGate,
    db_path: Path, game: Game,
):
    responder = NeverAnswersResponder()
    service = make_service(responder=responder, hard_limit_s=SMALL_HARD_LIMIT_S)
    turn = service.send_message(game.id, game.first.id, NEUTRAL)
    started = time.perf_counter()
    with pytest.raises(service_mod.ReplyTimeout):
        await asyncio.wait_for(turn, timeout=5)
    assert time.perf_counter() - started < 2
    assert responder.calls == 1  # the cut ends the turn: no retry
    assert repo.appended == []
    assert count_turns(db_path) == 0
    assert gate.locked() is False


@pytest.mark.anyio
async def test_s2_ac33_the_gate_is_held_until_the_cut_provider_finished_its_cleanup(
    make_service: Callable[..., Any], service_mod: Any, gate: GenerationGate, db_path: Path,
    game: Game,
):
    provider = SlowCleanupResponder(gate, CLEANUP_S)
    service = make_service(responder=provider, hard_limit_s=SMALL_HARD_LIMIT_S)
    task = asyncio.create_task(service.send_message(game.id, game.first.id, NEUTRAL))
    await asyncio.wait_for(provider.cleanup_started.wait(), timeout=2)
    # The hard limit fired and the provider is still cleaning up: gate taken, no new turn.
    assert task.done() is False
    assert gate.locked() is True
    with pytest.raises(service_mod.InferenceInProgress):
        await service.send_message(game.id, game.second.id, NEUTRAL)
    with pytest.raises(service_mod.ReplyTimeout):
        await asyncio.wait_for(task, timeout=5)
    assert provider.cleanup_done is True
    assert provider.locked_at_cleanup_end is True
    assert provider.calls == 1
    assert gate.locked() is False
    assert count_turns(db_path) == 0


@pytest.mark.anyio
async def test_s2_ac22_saving_is_outside_the_hard_limit_so_an_approved_turn_is_kept(
    make_service: Callable[..., Any], repo: SpyRepository, gate: GenerationGate, db_path: Path,
    game: Game,
):
    repo.append_delay_s = 0.5  # the hard limit (0.2 s) expires while the row is written
    service = make_service(hard_limit_s=0.2)
    turn, remaining = await service.send_message(game.id, game.first.id, NEUTRAL)
    assert (turn.index, remaining) == (0, TURN_LIMIT - 1)
    assert count_turns(db_path) == 1
    assert gate.locked() is False


@pytest.mark.anyio
async def test_s2_ac22_a_failing_save_propagates_leaves_no_row_and_frees_the_gate(
    service: Any, repo: SpyRepository, gate: GenerationGate, db_path: Path, game: Game,
):
    repo.append_error = sqlite3.OperationalError(EXC_SENTINEL)
    with pytest.raises(sqlite3.OperationalError):
        await service.send_message(game.id, game.first.id, NEUTRAL)
    assert count_turns(db_path) == 0
    assert gate.locked() is False
    repo.append_error = None
    turn, _ = await service.send_message(game.id, game.first.id, NEUTRAL)  # a plain retry works
    assert turn.index == 0
    assert count_turns(db_path) == 1


@pytest.mark.anyio
async def test_s2_ac22_a_taken_slot_is_a_controlled_conflict_that_overwrites_nothing(
    service: Any, service_mod: Any, repo: SpyRepository, gate: GenerationGate, db_path: Path,
    game: Game,
):
    suspect = game.first

    def racing_writer(inner: Any, game_id: str, suspect_id: str, index: int) -> None:
        inner.append_turn(game_id, suspect_id, index, RACER_MESSAGE, RACER_REPLY, NOW)

    repo.before_append = racing_writer
    with pytest.raises(service_mod.TurnConflict) as err:
        await service.send_message(game.id, suspect.id, f"{NEUTRAL} {MSG_SENTINEL}")
    assert not isinstance(err.value, (service_mod.ReplyFailed, service_mod.ReplyTimeout))
    assert MSG_SENTINEL not in f"{err.value!s} {err.value!r}"
    assert turn_rows(db_path) == [(game.id, suspect.id, 0, RACER_MESSAGE, RACER_REPLY)]
    assert gate.locked() is False
    turn, remaining = await service.send_message(game.id, suspect.id, NEUTRAL)
    assert (turn.index, remaining) == (1, TURN_LIMIT - 2)  # the next turn sees the racer's row


@pytest.mark.anyio
@pytest.mark.parametrize("tail", ["\n", " ", "\r\n"], ids=["newline", "space", "crlf"])
async def test_s2_ac5_review_800_valid_chars_plus_whitespace_is_saved_trimmed_not_a_500(
    tail: str, service: Any, fake: FakeAiProvider, db_path: Path, game: Game
):
    suspect = game.first
    text = helpers.padded_statement(statement(suspect), 800)
    assert len(text) == 800
    validator = helpers.load("app.domain.reply_validator").SuspectReplyValidator()
    assert validator.validate(game.dossier, suspect.id, text) == ()
    fake.push_reply(raw(text + tail))
    turn, remaining = await service.send_message(game.id, suspect.id, NEUTRAL)
    assert turn.suspect_reply == text
    assert (turn.index, remaining) == (0, TURN_LIMIT - 1)
    rows = turn_rows(db_path)
    assert len(rows) == 1
    assert rows[0][4] == text
    assert len(rows[0][4]) == 800
    assert len(fake.reply_calls) == 1


@pytest.mark.anyio
async def test_s2_ac5_review_the_saved_reply_has_no_leading_or_trailing_whitespace(
    service: Any, fake: FakeAiProvider, db_path: Path, game: Game
):
    suspect = game.first
    fake.push_reply(raw(f"  \n{statement(suspect)} \t\n"))
    turn, _ = await service.send_message(game.id, suspect.id, NEUTRAL)
    assert turn.suspect_reply == statement(suspect)
    assert turn_rows(db_path) == [(game.id, suspect.id, 0, NEUTRAL, statement(suspect))]
    conversation = await service.get_conversation(game.id, suspect.id)
    assert conversation.turns == (turn,)


# ---------------------------------------------------------------------------
# invalid message (step 1)
# ---------------------------------------------------------------------------
INVALID_MESSAGES = [
    pytest.param("", id="empty"),
    pytest.param("   \n\t  ", id="blank"),
    pytest.param("a" * 501, id="too-long"),
    pytest.param(f"{MSG_SENTINEL}\x00", id="nul"),
    pytest.param(f"{MSG_SENTINEL}\x07", id="bell"),
    pytest.param(f"{MSG_SENTINEL}\ud800", id="lone-surrogate"),
]


@pytest.mark.anyio
@pytest.mark.parametrize("message", INVALID_MESSAGES)
async def test_s2_ac23_an_invalid_message_is_rejected_before_any_io_or_ai_call(
    message: str, service: Any, fake: FakeAiProvider, repo: SpyRepository, db_path: Path,
    gate: GenerationGate, game: Game,
):
    with pytest.raises(InvalidMessage) as err:
        await service.send_message(game.id, game.first.id, message)
    assert MSG_SENTINEL not in f"{err.value!s} {err.value!r}"
    assert fake.reply_calls == []
    assert repo.calls == []  # step 1 comes before even loading the dossier
    assert count_turns(db_path) == 0
    assert gate.locked() is False


@pytest.mark.anyio
async def test_s2_ac23_an_invalid_message_wins_over_an_unknown_game(
    service: Any, fake: FakeAiProvider
):
    with pytest.raises(InvalidMessage):
        await service.send_message(str(uuid.uuid4()), str(uuid.uuid4()), "")
    assert fake.reply_calls == []


# ---------------------------------------------------------------------------
# game or suspect that does not exist (S2-AC-31)
# ---------------------------------------------------------------------------
NOT_FOUND = ["unknown-game", "suspect-of-another-game", "unknown-suspect", "both-unknown",
             "right-suspect-in-the-wrong-game"]


def _targets(kind: str, game: Game, other: Game) -> tuple[str, str]:
    return {
        "unknown-game": (str(uuid.uuid4()), game.first.id),
        "suspect-of-another-game": (game.id, other.first.id),
        "unknown-suspect": (game.id, str(uuid.uuid4())),
        "both-unknown": (str(uuid.uuid4()), str(uuid.uuid4())),
        "right-suspect-in-the-wrong-game": (other.id, game.first.id),
    }[kind]


@pytest.mark.anyio
@pytest.mark.parametrize("kind", NOT_FOUND)
async def test_s2_ac31_a_missing_game_or_foreign_suspect_is_not_found_without_the_ai(
    kind: str, service: Any, service_mod: Any, fake: FakeAiProvider, repo: SpyRepository,
    db_path: Path, gate: GenerationGate, game: Game, other_game: Game,
):
    game_id, suspect_id = _targets(kind, game, other_game)
    with pytest.raises(service_mod.SuspectNotFound):
        await service.send_message(game_id, suspect_id, NEUTRAL)
    assert fake.reply_calls == []
    assert repo.appended == []
    assert count_turns(db_path) == 0
    assert gate.locked() is False


@pytest.mark.anyio
@pytest.mark.parametrize("kind", NOT_FOUND)
async def test_s2_ac31_reading_a_missing_conversation_is_not_found(
    kind: str, service: Any, service_mod: Any, fake: FakeAiProvider, game: Game,
    other_game: Game,
):
    game_id, suspect_id = _targets(kind, game, other_game)
    with pytest.raises(service_mod.SuspectNotFound):
        await service.get_conversation(game_id, suspect_id)
    assert fake.reply_calls == []


@pytest.mark.anyio
async def test_s2_ac34_validation_and_lookup_come_before_the_gate_and_the_limit(
    service: Any, service_mod: Any, gate: GenerationGate, real: SqliteCaseRepository,
    game: Game,
):
    seed_turns(real, game.id, game.second.id, TURN_LIMIT)
    async with gate.hold():
        with pytest.raises(InvalidMessage):
            await service.send_message(game.id, game.first.id, "")
        with pytest.raises(service_mod.SuspectNotFound):
            await service.send_message(game.id, str(uuid.uuid4()), NEUTRAL)
        with pytest.raises(service_mod.InferenceInProgress):
            await service.send_message(game.id, game.first.id, NEUTRAL)
        # The gate comes before the limit check (plan steps 3 and 4).
        with pytest.raises(service_mod.InferenceInProgress):
            await service.send_message(game.id, game.second.id, NEUTRAL)
        assert gate.locked() is True  # the service never releases a gate it did not take


# ---------------------------------------------------------------------------
# the 20 turn limit (S2-AC-29)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s2_ac29_the_twenty_first_message_is_rejected_without_calling_the_ai(
    service: Any, service_mod: Any, fake: FakeAiProvider, real: SqliteCaseRepository,
    repo: SpyRepository, db_path: Path, gate: GenerationGate, game: Game,
):
    suspect = game.first
    seed_turns(real, game.id, suspect.id, TURN_LIMIT)
    before = await service.get_conversation(game.id, suspect.id)
    with pytest.raises(service_mod.TurnLimitReached):
        await service.send_message(game.id, suspect.id, NEUTRAL)
    assert fake.reply_calls == []
    assert repo.appended == []
    assert count_turns(db_path) == TURN_LIMIT
    assert await service.get_conversation(game.id, suspect.id) == before  # history kept
    assert gate.locked() is False


@pytest.mark.anyio
async def test_s2_ac29_the_last_allowed_turn_is_the_twentieth_and_then_it_closes(
    service: Any, service_mod: Any, fake: FakeAiProvider, db_path: Path, game: Game
):
    suspect = game.first
    for number in range(TURN_LIMIT):
        turn, remaining = await service.send_message(game.id, suspect.id, f"{NEUTRAL} {number}")
        assert (turn.index, remaining) == (number, TURN_LIMIT - 1 - number)
    assert remaining == 0
    with pytest.raises(service_mod.TurnLimitReached):
        await service.send_message(game.id, suspect.id, NEUTRAL)
    assert len(fake.reply_calls) == TURN_LIMIT
    assert count_turns(db_path) == TURN_LIMIT


@pytest.mark.anyio
async def test_s2_ac29_the_limit_is_per_suspect_and_per_game(
    service: Any, service_mod: Any, real: SqliteCaseRepository, game: Game
):
    seed_turns(real, game.id, game.first.id, TURN_LIMIT)
    twin = open_game(real, helpers.SEEDS[0])
    with pytest.raises(service_mod.TurnLimitReached):
        await service.send_message(game.id, game.first.id, NEUTRAL)
    turn, _ = await service.send_message(game.id, game.second.id, NEUTRAL)
    assert turn.index == 0
    turn, _ = await service.send_message(twin.id, twin.first.id, NEUTRAL)
    assert turn.index == 0


@pytest.mark.anyio
async def test_s2_ac29_the_conversation_reports_the_limit_and_the_turns_remaining(
    service: Any, real: SqliteCaseRepository, game: Game
):
    suspect = game.first
    empty = await service.get_conversation(game.id, suspect.id)
    assert empty.turns == ()
    assert (empty.turn_limit, empty.turns_remaining) == (TURN_LIMIT, TURN_LIMIT)
    sent = [await service.send_message(game.id, suspect.id, NEUTRAL) for _ in range(3)]
    three = await service.get_conversation(game.id, suspect.id)
    assert three.turns == tuple(turn for turn, _ in sent)
    assert (three.turn_limit, three.turns_remaining) == (TURN_LIMIT, TURN_LIMIT - 3)
    seed_turns(real, game.id, game.second.id, TURN_LIMIT)
    full = await service.get_conversation(game.id, game.second.id)
    assert len(full.turns) == TURN_LIMIT
    assert full.turns_remaining == 0


# ---------------------------------------------------------------------------
# one inference at a time, shared with the generation (S2-AC-34)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s2_ac34_a_busy_gate_rejects_the_turn_at_once_and_stays_held(
    service: Any, service_mod: Any, fake: FakeAiProvider, repo: SpyRepository,
    gate: GenerationGate, db_path: Path, game: Game,
):
    async with gate.hold():
        turn = service.send_message(game.id, game.first.id, NEUTRAL)
        started = time.perf_counter()
        with pytest.raises(service_mod.InferenceInProgress):
            await asyncio.wait_for(turn, timeout=5)
        assert time.perf_counter() - started < 1
        assert gate.locked() is True
    assert fake.reply_calls == []
    assert repo.appended == []
    assert count_turns(db_path) == 0


@pytest.mark.anyio
async def test_s2_ac34_two_turns_at_once_second_is_rejected_without_a_queue(
    make_service: Callable[..., Any], service_mod: Any, fake: FakeAiProvider,
    gate: GenerationGate, db_path: Path, game: Game,
):
    blocking = BlockingResponder(SuspectAgent(provider=fake))
    service = make_service(responder=blocking)
    first = asyncio.create_task(service.send_message(game.id, game.first.id, NEUTRAL))
    await asyncio.wait_for(blocking.entered.wait(), timeout=2)
    assert gate.locked() is True
    for suspect in (game.first, game.second):  # same suspect and another one
        rejected = service.send_message(game.id, suspect.id, NEUTRAL)
        started = time.perf_counter()
        with pytest.raises(service_mod.InferenceInProgress):
            await asyncio.wait_for(rejected, timeout=5)
        assert time.perf_counter() - started < 1
    blocking.release.set()
    turn, _ = await asyncio.wait_for(first, timeout=5)
    assert turn.index == 0
    assert len(fake.reply_calls) == 1
    assert count_turns(db_path) == 1
    assert gate.locked() is False


@pytest.mark.anyio
async def test_s2_ac34_a_generation_during_a_slow_turn_is_rejected_at_once_by_the_same_gate(
    make_service: Callable[..., Any], make_games: Callable[[Any], GameService],
    fake: FakeAiProvider, clock: FakeClock, gate: GenerationGate, db_path: Path, game: Game,
):
    blocking = BlockingResponder(SuspectAgent(provider=fake))
    service = make_service(responder=blocking)
    narration = FakeAiProvider(clock=clock, when_empty="valid")
    games = make_games(narration)
    turn_task = asyncio.create_task(service.send_message(game.id, game.first.id, NEUTRAL))
    await asyncio.wait_for(blocking.entered.wait(), timeout=2)
    generation = games.create_game(Level.EASY)
    started = time.perf_counter()
    with pytest.raises(GenerationInProgress):
        await asyncio.wait_for(generation, timeout=5)
    assert time.perf_counter() - started < 1
    assert narration.calls == []
    assert count_rows(db_path, "games") == 1
    blocking.release.set()
    await asyncio.wait_for(turn_task, timeout=5)
    assert count_turns(db_path) == 1
    assert gate.locked() is False
    await asyncio.wait_for(games.create_game(Level.EASY), timeout=10)  # the gate was freed
    assert count_rows(db_path, "games") == 2


@pytest.mark.anyio
async def test_s2_ac34_a_turn_during_a_generation_is_rejected_at_once_but_reads_still_work(
    service: Any, service_mod: Any, make_games: Callable[[Any], GameService],
    fake: FakeAiProvider, clock: FakeClock, gate: GenerationGate, db_path: Path, game: Game,
):
    narrator = BlockingNarrator(FakeAiProvider(clock=clock, when_empty="valid"))
    games = make_games(narrator)
    generation = asyncio.create_task(games.create_game(Level.EASY))
    await asyncio.wait_for(narrator.entered.wait(), timeout=2)
    assert gate.locked() is True
    rejected = service.send_message(game.id, game.first.id, NEUTRAL)
    started = time.perf_counter()
    with pytest.raises(service_mod.InferenceInProgress):
        await asyncio.wait_for(rejected, timeout=5)
    assert time.perf_counter() - started < 1
    assert fake.reply_calls == []
    assert count_turns(db_path) == 0
    assert (await service.get_conversation(game.id, game.first.id)).turns == ()
    narrator.release.set()
    await asyncio.wait_for(generation, timeout=10)
    turn, _ = await service.send_message(game.id, game.first.id, NEUTRAL)
    assert turn.index == 0
    assert gate.locked() is False


# ---------------------------------------------------------------------------
# memory isolation (S2-AC-21, 24, 25)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s2_ac21_the_request_carries_only_the_previous_turns_of_that_suspect(
    service: Any, fake: FakeAiProvider, game: Game
):
    suspect = game.first
    for number in range(2):
        await service.send_message(game.id, suspect.id, f"{NEUTRAL} previo {number}")
        await service.send_message(game.id, game.second.id, f"{NEUTRAL} ruido {number}")
    await service.send_message(game.id, suspect.id, f"{NEUTRAL} tercero")
    request = last_request(fake)
    assert request.player_message == f"{NEUTRAL} tercero"
    # S2-D-13: the 2 previous questions only; no stored reply, as a field or as text.
    assert [h.model_dump() for h in request.history] == [
        {"player": f"{NEUTRAL} previo 0"},
        {"player": f"{NEUTRAL} previo 1"},
    ]
    assert follow_up() not in request_blob(request)  # reply of the previous turn 1
    assert "ruido" not in request_blob(request)


@pytest.mark.anyio
async def test_s2_ac21_with_more_than_six_turns_only_the_last_six_are_sent_but_all_are_kept(
    service: Any, fake: FakeAiProvider, game: Game
):
    suspect = game.first
    previous = MAX_HISTORY_TURNS + 2
    for number in range(previous):
        await service.send_message(game.id, suspect.id, f"{NEUTRAL} previo {number}")
    await service.send_message(game.id, suspect.id, f"{NEUTRAL} ultimo")
    sent = [h.player for h in last_request(fake).history]
    assert sent == [f"{NEUTRAL} previo {n}" for n in range(previous - MAX_HISTORY_TURNS, previous)]
    conversation = await service.get_conversation(game.id, suspect.id)
    assert [t.index for t in conversation.turns] == list(range(previous + 1))
    assert conversation.turns_remaining == TURN_LIMIT - previous - 1


@pytest.mark.anyio
async def test_s2_ac24_each_suspect_of_a_game_has_only_its_own_turns_and_context(
    service: Any, fake: FakeAiProvider, game: Game
):
    suspects = {"A": game.first, "B": game.second, "C": game.culprit}
    for number in range(3):
        for tag, suspect in suspects.items():
            await service.send_message(game.id, suspect.id, f"{NEUTRAL} {tag}-{number}")
    for tag, suspect in suspects.items():
        conversation = await service.get_conversation(game.id, suspect.id)
        assert [t.index for t in conversation.turns] == [0, 1, 2]
        assert [t.player_message for t in conversation.turns] == [
            f"{NEUTRAL} {tag}-{number}" for number in range(3)
        ]
        # the first turn of a suspect is its own alibi statement, the next ones the follow-up
        assert [t.suspect_reply for t in conversation.turns] == [
            statement(suspect), follow_up(), follow_up()
        ]
    assert len(fake.reply_calls) == 9
    for call in fake.reply_calls:
        tag = next(t for t, s in suspects.items() if s.name == call.request.me.name)
        own = [f"{NEUTRAL} {tag}-{number}" for number in range(3)]
        sent = len(call.request.history)
        assert [h.player for h in call.request.history] == own[:sent]
        assert [set(h.model_dump()) for h in call.request.history] == [{"player"}] * sent
        assert call.request.player_message == own[sent]


@pytest.mark.anyio
async def test_s2_ac25_two_games_with_the_same_suspect_names_share_no_turns(
    service: Any, fake: FakeAiProvider, real: SqliteCaseRepository, db_path: Path, game: Game
):
    twin = open_game(real, helpers.SEEDS[0])
    assert twin.id != game.id
    assert [s.name for s in twin.dossier.suspects] == [s.name for s in game.dossier.suspects]
    mine, theirs = game.first, twin.first
    assert mine.name == theirs.name
    assert mine.id != theirs.id
    for number in range(3):
        await service.send_message(game.id, mine.id, f"{NEUTRAL} G1-{number}")
    for number in range(2):
        await service.send_message(twin.id, theirs.id, f"{NEUTRAL} G2-{number}")
    await service.send_message(twin.id, theirs.id, f"{NEUTRAL} G2-next")
    request = last_request(fake)
    assert [h.player for h in request.history] == [f"{NEUTRAL} G2-{n}" for n in range(2)]
    assert "G1-" not in request_blob(request)
    mine_turns = (await service.get_conversation(game.id, mine.id)).turns
    their_turns = (await service.get_conversation(twin.id, theirs.id)).turns
    assert [t.player_message for t in mine_turns] == [f"{NEUTRAL} G1-{n}" for n in range(3)]
    assert [t.player_message for t in their_turns] == [
        *(f"{NEUTRAL} G2-{n}" for n in range(2)),
        f"{NEUTRAL} G2-next",
    ]
    assert count_turns(db_path) == 6


# ---------------------------------------------------------------------------
# protection of the solution (S2-AC-16)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s2_ac16_what_the_model_receives_is_the_authorized_context_only(
    service: Any, fake: FakeAiProvider, game: Game
):
    suspects = [*game.innocents, game.culprit]
    for suspect in suspects:
        await service.send_message(game.id, suspect.id, NEUTRAL)
    assert len(fake.reply_calls) == len(suspects)
    for suspect, call in zip(suspects, fake.reply_calls, strict=True):
        blob = request_blob(call.request)
        key = next(s.public.key for s in game.case.suspects if s.public.name == suspect.name)
        assert find_leaks(blob, game, key) == []
        assert game.id not in blob
        assert all(other.id not in blob for other in game.dossier.suspects)
        assert (call.request.me.whereabouts is None) is (suspect.id == game.dossier.culprit_id)


@pytest.mark.anyio
async def test_s2_ac16_an_interrogation_changes_only_the_turns_not_the_facts_of_slice_1(
    service: Any, service_mod: Any, fake: FakeAiProvider, real: SqliteCaseRepository,
    db_path: Path, game: Game,
):
    digest_before = s1_digest(db_path)
    dossier_before = real.load_interrogation_dossier(game.id)
    public_before = real.get_public_case(game.id)
    for suspect in game.dossier.suspects:
        for number in range(2):
            await service.send_message(game.id, suspect.id, f"{NEUTRAL} {number}")
    _script_invalid(fake)
    with pytest.raises(service_mod.ReplyFailed):
        await service.send_message(game.id, game.first.id, NEUTRAL)
    with pytest.raises(InvalidMessage):
        await service.send_message(game.id, game.first.id, "")
    seed_turns(real, game.id, game.second.id, TURN_LIMIT, tag="fill", start=2)
    with pytest.raises(service_mod.TurnLimitReached):
        await service.send_message(game.id, game.second.id, NEUTRAL)
    assert s1_digest(db_path) == digest_before
    assert real.load_interrogation_dossier(game.id) == dossier_before
    assert real.get_public_case(game.id) == public_before
    assert count_turns(db_path) == 6 + TURN_LIMIT - 2


@pytest.mark.anyio
@pytest.mark.parametrize("origin", ["llm", "template"])
async def test_s2_ac40_games_of_both_origins_are_interrogable_and_keep_their_origin(
    origin: str, service: Any, real: SqliteCaseRepository, db_path: Path
):
    model_id = "fake-model-test-1" if origin == "llm" else None
    created = open_game(real, helpers.SEEDS[2], origin=origin, model_id=model_id)
    digest_before = s1_digest(db_path)
    for suspect in created.dossier.suspects:
        turn, _ = await service.send_message(created.id, suspect.id, NEUTRAL)
        assert turn.index == 0
    assert real.get_public_case(created.id)["origin"] == origin
    assert s1_digest(db_path) == digest_before
    assert count_turns(db_path) == 3


# ---------------------------------------------------------------------------
# logs (S2-AC-35, S2-R-28)
# ---------------------------------------------------------------------------
async def _scenario(
    kind: str, service: Any, fake: FakeAiProvider, repo: SpyRepository,
    real: SqliteCaseRepository, game: Game, message: str,
) -> None:
    suspect = game.first
    if kind == "ok":
        await service.send_message(game.id, suspect.id, message)
        await service.send_message(game.id, suspect.id, message)
    elif kind == "invalid-then-valid":
        fake.push_reply(raw(UUID_TEXT))
        await service.send_message(game.id, suspect.id, message)
    elif kind == "exhausted":
        _script_invalid(fake)
        await service.send_message(game.id, suspect.id, message)
    elif kind == "provider-error":
        _script_provider_error(fake)
        await service.send_message(game.id, suspect.id, message)
    elif kind == "timeout":
        _script_timeout(fake)
        await service.send_message(game.id, suspect.id, message)
    elif kind == "unavailable":
        _script_unavailable(fake)
        await service.send_message(game.id, suspect.id, message)
    elif kind == "invalid-message":
        await service.send_message(game.id, suspect.id, f"{MSG_SENTINEL}\x00")
    elif kind == "limit":
        seed_turns(real, game.id, suspect.id, TURN_LIMIT)
        await service.send_message(game.id, suspect.id, message)
    elif kind == "not-found":
        await service.send_message(game.id, RANDOM_UUID, message)
    elif kind == "save-error":
        repo.append_error = sqlite3.OperationalError(EXC_SENTINEL)
        await service.send_message(game.id, suspect.id, message)
    elif kind == "conflict":
        repo.before_append = lambda inner, g, s, i: inner.append_turn(
            g, s, i, RACER_MESSAGE, RACER_REPLY, NOW
        )
        await service.send_message(game.id, suspect.id, message)
    else:
        raise AssertionError(kind)


LOG_SCENARIOS = [
    "ok",
    "invalid-then-valid",
    "exhausted",
    "provider-error",
    "timeout",
    "unavailable",
    "invalid-message",
    "limit",
    "not-found",
    "save-error",
    "conflict",
]


@pytest.mark.anyio
@pytest.mark.parametrize("kind", LOG_SCENARIOS)
async def test_s2_ac35_logs_never_contain_texts_context_suspect_id_or_seeds(
    kind: str, service: Any, fake: FakeAiProvider, repo: SpyRepository,
    real: SqliteCaseRepository, game: Game, caplog: pytest.LogCaptureFixture,
):
    caplog.set_level(logging.DEBUG)
    message = f"{NEUTRAL} {MSG_SENTINEL}"
    with contextlib.suppress(Exception):
        await _scenario(kind, service, fake, repo, real, game, message)
    suspect = game.first
    forbidden = [
        message,
        MSG_SENTINEL,
        REPLY_SENTINEL,
        EXC_SENTINEL,
        RANDOM_UUID,
        RACER_MESSAGE,
        RACER_REPLY,
        suspect.id,
        *(str(TURN_SEED + n) for n in range(3)),
        suspect.name,
        suspect.secret,
        suspect.description,
        statement(suspect),
        game.culprit.name,
        game.dossier.title,
        game.dossier.victim_name,
        *suspect.authorized_facts,
    ]
    for value in forbidden:
        assert value not in caplog.text, value
    # Nothing hides in the exception info of a record either (a traceback prints `str(exc)`).
    assert not [record for record in caplog.records if record.exc_info]


@pytest.mark.anyio
async def test_s2_ac35_a_completed_turn_logs_the_game_and_the_duration(
    service: Any, game: Game, caplog: pytest.LogCaptureFixture
):
    caplog.set_level(logging.DEBUG)
    await service.send_message(game.id, game.first.id, NEUTRAL)
    own = [r.getMessage() for r in caplog.records if r.name == SERVICE_MODULE]
    assert any(game.id in line for line in own)
    assert any(re.search(r"\d+(?:\.\d+)?s\b", line) for line in own)
