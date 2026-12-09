"""S3-T4 (Red): `AccusationService`, closing of the game in the S1/S2 services, gate and logs.

Spec refs: S3-R-5, 6, 7, 9, 15, 17..27; S3-BR-1, 10; S3-AC-2, 5..8, 13, 19..27; decisions Q-5,
Q-6, P-3, P-4, P-5; plan 4 (flow of `submit` and `get_result`), 5 (cierre = existe la fila de
`accusations`), 6 (fixed texts).

Interface imposed on the developer (block A: no AI at all)

`app/domain/accusation.py` (already exists) gains two plain exceptions, shared by the services
and by the API handlers:

    class GameClosed(Exception)        the game already has an accusation (read-only game)
    class GameNotClosed(Exception)     the result was asked for a game without accusation

`app/domain/accusation_service.py` (new). It re-exports the SAME classes `GameClosed`,
`GameNotClosed`, `InvalidAccusation` (app.domain.accusation), `GameNotFound` (game_service)
and `InferenceInProgress` (interrogation_service, the existing S2 class: the API already maps it).

    class AccusationResult(Frozen)     what `submit` and `get_result` return (same value for the
                                       same game: it holds no clock and no random data)
        accusation: AccusationInput                     as saved (reasoning normalized)
        evaluation: Evaluation                          as saved
        accused_name: str                               public name of the accused suspect
        motive_label: str                               `MotiveTemplate.text` of the chosen motive
        pertinent_evidence: tuple[BasisEvidence, ...]   cited and pertinent, in cited order
        not_pertinent_evidence: tuple[BasisEvidence, ...]   cited, not pertinent, in cited order
        feedback_source: Literal["llm", "fallback"]
        feedback_text: str
        feedback_notice: str | None
        revelation: Revelation                          `revelation.reveal(basis)`

    class AccusationService:
        def __init__(self, *, repository, gate) -> None
            `repository` offers the `AccusationRepository` port (plan 1) and what is needed to
            tell an unknown game from an open one WITHOUT `load_evaluation_basis` (for example
            `get_public_case`); `gate` is the very same `GenerationGate` of the other services.
            Block B adds OPTIONAL keyword arguments with defaults (feedback writer, clock, ...);
            a service built as above must keep behaving as the tests below demand.
        async submit(game_id, raw: AccusationInput) -> AccusationResult      plan 4 steps 1..5, 7
        async get_result(game_id) -> AccusationResult

Decision of block A for the feedback (documented here, to be revisited by block B tests): the
service never calls a provider, so the feedback is always the deterministic minimal one:
`feedback_source == "fallback"`, `feedback_text == revelation.minimal_feedback(...)` and
`feedback_notice == "No se pudo obtener la retroalimentación de la IA. Se muestra un resumen
automático de tu resultado."` (plan 6, S3-R-15: whenever the minimal text is shown).
The minimal text is never persisted (S3-D-8). A feedback row already stored is returned by
`get_result` as `feedback_source == "llm"` (S3-AC-14).

`InterrogationService.send_message` and `GameService.inspect_location` raise `GameClosed` when
the game has an accusation (also for a location already inspected); their reads (conversation,
case file, discovered evidence) keep working (P-3). `GameService.inspect_location` therefore
needs the accusation from its repository: see the hazard reported with these tests.

Test strategy: the real `SqliteCaseRepository` on `tmp_path` wrapped by `SpyRepository` (records
calls and threads, injects a slow save, a failing save or a racing writer). The S1 and S2 services
are the real ones over the same gate. No AI is needed by the accusation: the Fake only backs the
other services. Deterministic, no network, no model.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import logging
import sqlite3
import threading
import time
import uuid
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import _accusation_helpers as acc
import _interrogation_helpers as helpers
import pytest

from app.agents.case_writer import CaseWriter
from app.agents.suspect_agent import SuspectAgent
from app.ai.fake_provider import FakeAiProvider
from app.domain import revelation, scoring
from app.domain.accusation import InvalidAccusation
from app.domain.catalogs import easy_v1
from app.domain.facts_engine import CaseFactsEngine
from app.domain.game_service import GameNotFound, GameService, GenerationGate, GenerationInProgress
from app.domain.interrogation_service import InferenceInProgress, InterrogationService
from app.domain.models import ApprovedCase, Level, NarrativeTexts
from app.domain.ports import AccusationConflict
from app.infra.sqlite_repository import SqliteCaseRepository

SERVICE_MODULE = "app.domain.accusation_service"
ACCUSATION_MODULE = "app.domain.accusation"
NOW = "2026-12-09T10:00:00+00:00"
NEUTRAL = "¿Dónde estabas cuando ocurrió el robo?"
REASON_TAG = "ZORGNAK-RAZONAMIENTO-4417"
REASONING = f"{REASON_TAG} la cámara lo muestra en el lugar del robo y su coartada no encaja."
EXC_SENTINEL = "ERRORTEXTO-SECRETO-9910"
MINIMAL_NOTICE = (
    "No se pudo obtener la retroalimentación de la IA. "
    "Se muestra un resumen automático de tu resultado."
)
STORED_FEEDBACK ="Retroalimentación guardada de la IA, coherente con el resultado."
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
S2_TABLES = ("interrogation_turns",)
V3_TABLES = ("accusations", "accusation_evidence", "accusation_feedback")


# ---------------------------------------------------------------------------
# test doubles
# ---------------------------------------------------------------------------
class FakeClock:
    """Deterministic `Clock`: `sleep` advances time instantly."""

    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def monotonic(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.now += seconds


class SpyRepository:
    """Delegates to the real SQLite repository; records calls and can misbehave."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.calls: list[str] = []
        self.threads: set[int] = set()
        self.saved: list[tuple[Any, ...]] = []
        self.save_error: Exception | None = None
        self.save_delay_s = 0.0
        self.before_save: Callable[[Any, str], None] | None = None

    def _note(self, name: str) -> None:
        self.calls.append(name)
        self.threads.add(threading.get_ident())

    def load_evaluation_basis(self, game_id: str) -> Any:
        self._note("load_evaluation_basis")
        return self._inner.load_evaluation_basis(game_id)

    def get_accusation(self, game_id: str) -> Any:
        self._note("get_accusation")
        return self._inner.get_accusation(game_id)

    def get_feedback(self, game_id: str) -> Any:
        self._note("get_feedback")
        return self._inner.get_feedback(game_id)

    def save_feedback(self, game_id: str, text: str, prompt_version: str, created_at: str) -> None:
        self._note("save_feedback")
        self._inner.save_feedback(game_id, text, prompt_version, created_at)

    def save_accusation(
        self, game_id: str, accusation: Any, evaluation: Any, created_at: str
    ) -> None:
        self._note("save_accusation")
        self.saved.append((game_id, accusation, evaluation, created_at))
        if self.save_delay_s:
            time.sleep(self.save_delay_s)
        hook, self.before_save = self.before_save, None  # one shot: a racing writer
        if hook is not None:
            hook(self._inner, game_id)
        if self.save_error is not None:
            raise self.save_error
        self._inner.save_accusation(game_id, accusation, evaluation, created_at)

    def __getattr__(self, name: str) -> Any:
        """Every other repository method is delegated and recorded too (`calls`, `threads`)."""
        target = getattr(self._inner, name)
        if not callable(target):
            return target

        def _recorded(*args: Any, **kwargs: Any) -> Any:
            self._note(name)
            return target(*args, **kwargs)

        return _recorded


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


@dataclass(frozen=True)
class Game:
    """A persisted game: its public id, the canonical case and the public ids by canonical key."""

    id: str
    case: Any
    ids: SimpleNamespace

    @property
    def suspect_ids(self) -> list[str]:
        return list(self.ids.suspects.values())


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def need(module: Any, name: str) -> Any:
    """Attribute of a module that may not exist yet; a missing one is a clear Red failure."""
    if not hasattr(module, name):
        pytest.fail(f"{module.__name__}.{name} does not exist yet (Red phase)", pytrace=False)
    return getattr(module, name)


def open_game(real: SqliteCaseRepository, seed: int) -> Game:
    """Persist the canonical case of `seed` with its base texts (nothing inspected yet)."""
    case = helpers.generate_case(seed)
    texts = NarrativeTexts(
        victim=case.victim.base_description,
        item=case.stolen_item.base_description,
        locations=tuple((loc.key, loc.base_description) for loc in case.locations),
        suspects=tuple((s.public.key, s.public.base_description) for s in case.suspects),
        evidence=tuple((e.key, e.base_text) for e in case.evidence),
    )
    approved = ApprovedCase(facts=case, texts=texts, origin="template")
    game_id = real.save_new_case(approved, seed=seed, model_id=None, attempts=1)
    basis = real.load_evaluation_basis(game_id)
    assert basis is not None
    ids = SimpleNamespace(
        suspects={s.key: s.id for s in basis.suspects},
        locations={loc.key: loc.id for loc in basis.locations},
        evidence={
            fact.key: item.id for fact, item in zip(case.evidence, basis.evidence, strict=True)
        },
    )
    return Game(game_id, case, ids)


def inspect(real: SqliteCaseRepository, game: Game, keys: list[str] | None = None) -> None:
    """Inspect the given locations (canonical keys); all of them by default."""
    for key in keys if keys is not None else list(game.ids.locations):
        real.inspect_location(game.id, game.ids.locations[key])


def raw_for(game: Game, **kwargs: Any) -> Any:
    """`AccusationInput` of the game; defaults: the culprit, the real motive, 3 pertinent."""
    kwargs.setdefault("reasoning", REASONING)
    return acc.make_accusation(game.case, game.ids, **kwargs)


def count_rows(db_path: Path, table: str) -> int:
    with closing(sqlite3.connect(str(db_path))) as conn:
        return int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])


def digest(db_path: Path, tables: tuple[str, ...]) -> dict[str, str]:
    """Hash of the whole content of each table (order independent)."""
    result: dict[str, str] = {}
    with closing(sqlite3.connect(str(db_path))) as conn:
        for table in tables:
            rows = sorted(repr(r) for r in conn.execute(f"SELECT * FROM {table}").fetchall())
            result[table] = hashlib.sha256("\n".join(rows).encode("utf-8")).hexdigest()
    return result


def without_closed(public: dict[str, Any]) -> dict[str, Any]:
    """The public case without the `closed` flag, which may legitimately flip at the closing."""
    return {key: value for key, value in public.items() if key != "closed"}


def public_snapshot(real: SqliteCaseRepository, game: Game) -> tuple[Any, ...]:
    public = real.get_public_case(game.id)
    assert public is not None
    return (
        without_closed(public),
        real.load_interrogation_dossier(game.id),
        real.list_discovered_evidence(game.id),
    )


async def wait_until(predicate: Callable[[], bool], timeout_s: float = 2.0) -> None:
    deadline = time.perf_counter() + timeout_s
    while not predicate():
        if time.perf_counter() > deadline:
            raise AssertionError("condition not reached in time")
        await asyncio.sleep(0.01)


# ---------------------------------------------------------------------------
# fixtures
# ---------------------------------------------------------------------------
@pytest.fixture(autouse=True)
def _require_modules() -> None:
    """Load the modules first, so that Red fails because they do not exist yet."""
    helpers.load(SERVICE_MODULE)


@pytest.fixture
def service_mod() -> Any:
    return helpers.load(SERVICE_MODULE)


@pytest.fixture
def domain() -> Any:
    return helpers.load(ACCUSATION_MODULE)


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "accusation_service.sqlite3"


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
def service(service_mod: Any, repo: SpyRepository, gate: GenerationGate) -> Any:
    return service_mod.AccusationService(repository=repo, gate=gate)


@pytest.fixture
def interrogation(
    repo: SpyRepository, fake: FakeAiProvider, gate: GenerationGate, clock: FakeClock
) -> InterrogationService:
    return InterrogationService(
        repository=repo,
        responder=SuspectAgent(provider=fake),
        gate=gate,
        clock=clock,
        seed_source=lambda: 987_654_321,
    )


@pytest.fixture
def games(
    repo: SpyRepository, fake: FakeAiProvider, gate: GenerationGate, clock: FakeClock
) -> GameService:
    return GameService(
        engine=CaseFactsEngine(catalog=easy_v1),
        writer=CaseWriter(provider=fake),
        repository=repo,
        clock=clock,
        gate=gate,
    )


@pytest.fixture
def game(real: SqliteCaseRepository) -> Game:
    created = open_game(real, helpers.SEEDS[0])
    inspect(real, created)
    return created


@pytest.fixture
def other_game(real: SqliteCaseRepository) -> Game:
    created = open_game(real, helpers.SEEDS[1])
    inspect(real, created)
    return created


@pytest.fixture
def blank_game(real: SqliteCaseRepository) -> Game:
    return open_game(real, helpers.SEEDS[2])  # nothing inspected


@pytest.fixture
def partial_game(real: SqliteCaseRepository) -> Game:
    created = open_game(real, helpers.SEEDS[3])
    inspect(real, created, [created.case.evidence[0].location_key])
    return created


def accused_other_than_culprit(game: Game) -> str:
    return acc.innocent_keys(game.case)[0]


# ---------------------------------------------------------------------------
# exceptions
# ---------------------------------------------------------------------------
def test_s3_ac19_closing_errors_are_plain_distinct_and_shared_with_the_other_layers(
    service_mod: Any, domain: Any
):
    closed = need(domain, "GameClosed")
    not_closed = need(domain, "GameNotClosed")
    errors = [
        closed,
        not_closed,
        InvalidAccusation,
        GameNotFound,
        InferenceInProgress,
        AccusationConflict,
    ]
    for error in errors:
        assert issubclass(error, Exception)
        others = [other for other in errors if other is not error]
        assert not any(issubclass(error, other) for other in others), error.__name__
    assert not issubclass(InferenceInProgress, GenerationInProgress)
    assert need(service_mod, "GameClosed") is closed
    assert need(service_mod, "GameNotClosed") is not_closed
    assert need(service_mod, "InvalidAccusation") is InvalidAccusation
    assert need(service_mod, "GameNotFound") is GameNotFound
    assert need(service_mod, "InferenceInProgress") is InferenceInProgress


# ---------------------------------------------------------------------------
# a valid accusation (S3-AC-2, 5, 6, 7, 8)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s3_ac2_a_valid_accusation_saves_one_row_with_its_evidence_and_evaluation(
    service: Any, repo: SpyRepository, real: SqliteCaseRepository, db_path: Path, game: Game
):
    result = await service.submit(game.id, raw_for(game))
    assert count_rows(db_path, "accusations") == 1
    assert count_rows(db_path, "accusation_evidence") == 3
    assert count_rows(db_path, "accusation_feedback") == 0  # the minimal text is never stored
    assert len(repo.saved) == 1
    saved = real.get_accusation(game.id)
    basis = real.load_evaluation_basis(game.id)
    assert saved is not None
    assert basis is not None
    assert saved.accusation == raw_for(game)
    assert saved.evaluation == scoring.evaluate(basis, saved.accusation)
    assert datetime.fromisoformat(saved.created_at).tzinfo is not None
    assert result.accusation == saved.accusation
    assert result.evaluation == saved.evaluation
    assert "save_feedback" not in repo.calls


@pytest.mark.anyio
async def test_s3_ac2_the_result_carries_everything_the_api_needs(
    service: Any, service_mod: Any, real: SqliteCaseRepository, game: Game
):
    result = await service.submit(game.id, raw_for(game))
    assert isinstance(result, service_mod.AccusationResult)
    basis = real.load_evaluation_basis(game.id)
    saved = real.get_accusation(game.id)
    assert basis is not None
    assert saved is not None
    by_id = {item.id: item for item in basis.evidence}
    culprit = next(s for s in basis.suspects if s.id == basis.culprit_id)
    motive = next(m for m in easy_v1.MOTIVES if m.id == saved.accusation.motive_id)
    assert result.accused_name == culprit.name
    assert result.motive_label == motive.text
    assert result.pertinent_evidence == tuple(by_id[i] for i in saved.evaluation.pertinent_ids)
    assert result.not_pertinent_evidence == ()
    assert len(result.pertinent_evidence) == 3
    assert result.feedback_source == "fallback"
    assert result.feedback_notice == MINIMAL_NOTICE  # S3-R-15: the minimal text is announced
    assert result.feedback_text == revelation.minimal_feedback(
        basis, saved.accusation, saved.evaluation
    )
    assert result.revelation == revelation.reveal(basis)


@pytest.mark.anyio
async def test_s3_ac2_the_reasoning_is_saved_trimmed_and_the_cited_order_is_kept(
    service: Any, real: SqliteCaseRepository, game: Game
):
    keys = list(reversed(acc.pertinent_keys(game.case)))
    raw = raw_for(game, evidence=keys, reasoning=f"  \n{REASONING}\t \n")
    result = await service.submit(game.id, raw)
    assert result.accusation.reasoning == REASONING
    assert result.accusation.evidence_ids == tuple(game.ids.evidence[k] for k in keys)
    saved = real.get_accusation(game.id)
    assert saved is not None
    assert saved.accusation.reasoning == REASONING
    assert saved.accusation.evidence_ids == result.accusation.evidence_ids


@pytest.mark.anyio
@pytest.mark.parametrize("length", [1, 1000])
async def test_s3_ac22_the_limits_of_the_reasoning_are_accepted(
    length: int, service: Any, db_path: Path, game: Game
):
    result = await service.submit(game.id, raw_for(game, reasoning="x" * length))
    assert result.accusation.reasoning == "x" * length
    assert count_rows(db_path, "accusations") == 1


def _all_right(game: Game) -> tuple[dict[str, Any], int, str]:
    return {}, 100, acc.SOLVED


def _wrong_culprit(game: Game) -> tuple[dict[str, Any], int, str]:
    return {"accused": accused_other_than_culprit(game)}, 60, acc.UNSOLVED


def _wrong_motive_mixed(game: Game) -> tuple[dict[str, Any], int, str]:
    keys = [acc.pertinent_keys(game.case)[0], acc.other_keys(game.case)[0]]
    return {"motive_id": acc.wrong_motive_id(game.case), "evidence": keys}, 50, acc.SOLVED


@pytest.mark.anyio
@pytest.mark.parametrize(
    "scenario",
    [
        pytest.param(_all_right, id="ac5-all-right"),
        pytest.param(_wrong_culprit, id="ac6-wrong-culprit"),
        pytest.param(_wrong_motive_mixed, id="ac7-wrong-motive-one-pertinent-one-not"),
    ],
)
async def test_s3_ac5_ac6_ac7_the_saved_evaluation_is_the_deterministic_one(
    scenario: Callable[[Game], tuple[dict[str, Any], int, str]],
    service: Any, real: SqliteCaseRepository, db_path: Path, game: Game,
):
    kwargs, score, verdict = scenario(game)
    result = await service.submit(game.id, raw_for(game, **kwargs))
    assert (result.evaluation.score, result.evaluation.verdict) == (score, verdict)
    saved = real.get_accusation(game.id)
    assert saved is not None
    assert saved.evaluation == result.evaluation
    with closing(sqlite3.connect(str(db_path))) as conn:
        row = conn.execute("SELECT score, culprit_correct FROM accusations").fetchone()
    assert row == (score, int(verdict == acc.SOLVED))
    assert result.evaluation.culprit_correct is (verdict == acc.SOLVED)
    assert len(result.not_pertinent_evidence) == (1 if score == 50 else 0)
    # the solution is revealed whatever the outcome
    assert result.revelation.culprit_name == next(
        s.public.name for s in game.case.suspects if s.public.key == game.case.solution.culprit_key
    )


# ---------------------------------------------------------------------------
# step 1: validation before the gate and before any IO (S3-AC-21, 22)
# ---------------------------------------------------------------------------
def _motive(game: Game) -> Any:
    return raw_for(game, motive_id="no_such_motive")


def _no_evidence(game: Game) -> Any:
    return raw_for(game, evidence=[])


def _six_evidences(game: Game) -> Any:
    known = tuple(game.ids.evidence.values())
    extra = (str(uuid.uuid4()), str(uuid.uuid4()))
    return raw_for(game).model_copy(update={"evidence_ids": (*known, *extra)[:6]})


def _duplicated(game: Game) -> Any:
    first = acc.pertinent_keys(game.case)[0]
    return raw_for(game, evidence=[first, first])


def _blank_reasoning(game: Game) -> Any:
    return raw_for(game, reasoning="  \n\t ")


def _long_reasoning(game: Game) -> Any:
    return raw_for(game, reasoning="x" * 1001)


def _control_reasoning(game: Game) -> Any:
    return raw_for(game, reasoning=f"{REASON_TAG}\x00")


def _surrogate_reasoning(game: Game) -> Any:
    return raw_for(game, reasoning=f"{REASON_TAG}\ud800")


STEP1_INVALID = [
    pytest.param(_motive, id="motive-not-in-catalog"),
    pytest.param(_no_evidence, id="no-evidence"),
    pytest.param(_six_evidences, id="six-evidences"),
    pytest.param(_duplicated, id="duplicated-evidence"),
    pytest.param(_blank_reasoning, id="blank-reasoning"),
    pytest.param(_long_reasoning, id="reasoning-1001"),
    pytest.param(_control_reasoning, id="control-character"),
    pytest.param(_surrogate_reasoning, id="lone-surrogate"),
]


@pytest.mark.anyio
@pytest.mark.parametrize("build", STEP1_INVALID)
async def test_s3_ac21_ac22_an_invalid_input_is_rejected_before_any_io_and_leaves_no_row(
    build: Callable[[Game], Any], service: Any, repo: SpyRepository, db_path: Path,
    gate: GenerationGate, game: Game,
):
    with pytest.raises(InvalidAccusation) as err:
        await service.submit(game.id, build(game))
    assert REASON_TAG not in f"{err.value!s} {err.value!r}"
    assert repo.calls == []  # step 1 needs no game: not even the closed check
    assert count_rows(db_path, "accusations") == 0
    assert count_rows(db_path, "accusation_evidence") == 0
    assert gate.locked() is False


@pytest.mark.anyio
async def test_s3_ac21_validation_comes_before_the_gate_and_before_the_lookup(
    service: Any, gate: GenerationGate, game: Game
):
    async with gate.hold():
        with pytest.raises(InvalidAccusation):
            await service.submit(game.id, _blank_reasoning(game))
        with pytest.raises(InvalidAccusation):
            await service.submit(str(uuid.uuid4()), _no_evidence(game))  # unknown game too
        assert gate.locked() is True  # the service never releases a gate it did not take


# ---------------------------------------------------------------------------
# step 2: the accusation against the game (S3-AC-21)
# ---------------------------------------------------------------------------
def _foreign_accused(w: SimpleNamespace) -> tuple[str, Any]:
    foreign = w.other.ids.suspects[w.other.case.solution.culprit_key]
    return w.game.id, raw_for(w.game).model_copy(update={"suspect_id": foreign})


def _unknown_accused(w: SimpleNamespace) -> tuple[str, Any]:
    return w.game.id, raw_for(w.game).model_copy(update={"suspect_id": str(uuid.uuid4())})


def _nothing_discovered(w: SimpleNamespace) -> tuple[str, Any]:
    return w.blank.id, raw_for(w.blank)


def _partly_discovered(w: SimpleNamespace) -> tuple[str, Any]:
    case = w.partial.case
    first = case.evidence[0]
    elsewhere = next(e for e in case.evidence if e.location_key != first.location_key)
    return w.partial.id, raw_for(w.partial, evidence=[first.key, elsewhere.key])


def _foreign_evidence(w: SimpleNamespace) -> tuple[str, Any]:
    foreign = w.other.ids.evidence[acc.pertinent_keys(w.other.case)[0]]
    mine = [w.game.ids.evidence[k] for k in acc.pertinent_keys(w.game.case)[:2]]
    return w.game.id, raw_for(w.game).model_copy(update={"evidence_ids": (*mine, foreign)})


def _unknown_evidence(w: SimpleNamespace) -> tuple[str, Any]:
    mine = [w.game.ids.evidence[k] for k in acc.pertinent_keys(w.game.case)[:2]]
    unknown = str(uuid.uuid4())
    return w.game.id, raw_for(w.game).model_copy(update={"evidence_ids": (*mine, unknown)})


STEP2_INVALID = [
    pytest.param(_foreign_accused, id="accused-of-another-game"),
    pytest.param(_unknown_accused, id="unknown-accused"),
    pytest.param(_nothing_discovered, id="no-evidence-discovered"),
    pytest.param(_partly_discovered, id="one-evidence-not-discovered"),
    pytest.param(_foreign_evidence, id="evidence-of-another-game"),
    pytest.param(_unknown_evidence, id="unknown-evidence"),
]


@pytest.mark.anyio
@pytest.mark.parametrize("build", STEP2_INVALID)
async def test_s3_ac21_an_accusation_that_does_not_fit_the_game_saves_nothing(
    build: Callable[[SimpleNamespace], tuple[str, Any]], service: Any, repo: SpyRepository,
    db_path: Path, gate: GenerationGate, game: Game, other_game: Game, blank_game: Game,
    partial_game: Game,
):
    world = SimpleNamespace(game=game, other=other_game, blank=blank_game, partial=partial_game)
    target, raw = build(world)
    with pytest.raises(InvalidAccusation) as err:
        await service.submit(target, raw)
    assert REASON_TAG not in f"{err.value!s} {err.value!r}"
    assert "save_accusation" not in repo.calls
    assert count_rows(db_path, "accusations") == 0
    assert count_rows(db_path, "accusation_evidence") == 0
    assert gate.locked() is False
    result = await service.submit(game.id, raw_for(game))  # nothing was left half done
    assert result.evaluation.score == 100


# ---------------------------------------------------------------------------
# unknown and closed games (S3-AC-19, 23)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s3_ac23_an_unknown_game_is_not_found_and_nothing_is_saved(
    service: Any, repo: SpyRepository, db_path: Path, gate: GenerationGate, game: Game
):
    with pytest.raises(GameNotFound):
        await service.submit(str(uuid.uuid4()), raw_for(game))
    assert "save_accusation" not in repo.calls
    assert count_rows(db_path, "accusations") == 0
    assert gate.locked() is False


@pytest.mark.anyio
async def test_s3_ac19_a_second_accusation_is_rejected_and_the_first_one_stays_untouched(
    service: Any, domain: Any, real: SqliteCaseRepository, repo: SpyRepository, db_path: Path,
    gate: GenerationGate, game: Game,
):
    first = await service.submit(game.id, raw_for(game))
    rows_before = digest(db_path, V3_TABLES)
    saves_before = len(repo.saved)
    second = raw_for(
        game, accused=accused_other_than_culprit(game), reasoning=f"{REASON_TAG} otra versión"
    )
    with pytest.raises(need(domain, "GameClosed")):
        await service.submit(game.id, second)
    assert len(repo.saved) == saves_before  # the closed check comes before any write
    assert digest(db_path, V3_TABLES) == rows_before
    assert await service.get_result(game.id) == first
    assert gate.locked() is False


@pytest.mark.anyio
async def test_s3_ac19_the_closed_check_comes_before_the_second_validation_step(
    service: Any, domain: Any, game: Game, other_game: Game
):
    await service.submit(game.id, raw_for(game))
    foreign = other_game.ids.suspects[other_game.case.solution.culprit_key]
    unfit = raw_for(game).model_copy(update={"suspect_id": foreign})
    with pytest.raises(need(domain, "GameClosed")):
        await service.submit(game.id, unfit)  # plan 4: step 3 (closed) before step 4 (validate)


# ---------------------------------------------------------------------------
# one inference at a time (S3-AC-24, 25)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s3_ac25_a_busy_gate_rejects_the_accusation_at_once_without_a_queue(
    service: Any, repo: SpyRepository, db_path: Path, gate: GenerationGate, game: Game
):
    async with gate.hold():
        pending = service.submit(game.id, raw_for(game))
        started = time.perf_counter()
        with pytest.raises(InferenceInProgress):
            await asyncio.wait_for(pending, timeout=5)
        assert time.perf_counter() - started < 1
        assert gate.locked() is True
    assert "save_accusation" not in repo.calls
    assert count_rows(db_path, "accusations") == 0
    result = await service.submit(game.id, raw_for(game))  # no queued request came back later
    assert result.evaluation.score == 100
    assert len(repo.saved) == 1


@pytest.mark.anyio
async def test_s3_ac25_the_gate_comes_before_the_closed_and_not_found_checks(
    service: Any, gate: GenerationGate, game: Game
):
    await service.submit(game.id, raw_for(game))
    async with gate.hold():
        with pytest.raises(InferenceInProgress):
            await service.submit(game.id, raw_for(game))  # closed game, busy gate
        with pytest.raises(InferenceInProgress):
            await service.submit(str(uuid.uuid4()), raw_for(game))  # unknown game, busy gate


@pytest.mark.anyio
async def test_s3_ac25_a_slow_turn_makes_the_accusation_wait_by_rejection(
    service: Any, repo: SpyRepository, fake: FakeAiProvider, gate: GenerationGate,
    clock: FakeClock, db_path: Path, game: Game,
):
    blocking = BlockingResponder(SuspectAgent(provider=fake))
    slow = InterrogationService(
        repository=repo, responder=blocking, gate=gate, clock=clock, seed_source=lambda: 1
    )
    turn = asyncio.create_task(slow.send_message(game.id, game.suspect_ids[0], NEUTRAL))
    await asyncio.wait_for(blocking.entered.wait(), timeout=2)
    with pytest.raises(InferenceInProgress):
        await service.submit(game.id, raw_for(game))
    assert count_rows(db_path, "accusations") == 0
    blocking.release.set()
    await asyncio.wait_for(turn, timeout=5)
    await service.submit(game.id, raw_for(game))
    assert count_rows(db_path, "accusations") == 1


@pytest.mark.anyio
async def test_s3_ac25_a_running_accusation_holds_the_gate_for_turns_and_generations(
    service: Any, interrogation: InterrogationService, games: GameService, repo: SpyRepository,
    gate: GenerationGate, game: Game, other_game: Game,
):
    repo.save_delay_s = 0.4
    running = asyncio.create_task(service.submit(game.id, raw_for(game)))
    await wait_until(lambda: "save_accusation" in repo.calls)
    assert gate.locked() is True
    with pytest.raises(InferenceInProgress):
        await interrogation.send_message(other_game.id, other_game.suspect_ids[0], NEUTRAL)
    with pytest.raises(GenerationInProgress):
        await games.create_game(Level.EASY)
    await asyncio.wait_for(running, timeout=5)
    assert gate.locked() is False


@pytest.mark.anyio
async def test_s3_ac24_two_simultaneous_accusations_accept_exactly_one(
    service: Any, domain: Any, real: SqliteCaseRepository, repo: SpyRepository, db_path: Path,
    game: Game,
):
    repo.save_delay_s = 0.3  # the first one is still inside the gate when the second arrives
    first = raw_for(game)
    second = raw_for(game, accused=accused_other_than_culprit(game))
    outcomes = await asyncio.gather(
        service.submit(game.id, first), service.submit(game.id, second), return_exceptions=True
    )
    accepted = [o for o in outcomes if not isinstance(o, BaseException)]
    rejected = [o for o in outcomes if isinstance(o, BaseException)]
    assert len(accepted) == 1
    assert len(rejected) == 1
    assert isinstance(rejected[0], (need(domain, "GameClosed"), InferenceInProgress))
    assert count_rows(db_path, "accusations") == 1
    assert count_rows(db_path, "accusation_evidence") == 3
    saved = real.get_accusation(game.id)
    assert saved is not None
    assert saved.accusation == accepted[0].accusation
    assert len(repo.saved) == 1


@pytest.mark.anyio
async def test_s3_ac24_a_writer_that_wins_the_race_makes_the_service_answer_game_closed(
    service: Any, domain: Any, real: SqliteCaseRepository, repo: SpyRepository, db_path: Path,
    gate: GenerationGate, game: Game,
):
    racer = raw_for(
        game, accused=accused_other_than_culprit(game), evidence=[acc.pertinent_keys(game.case)[0]]
    )

    def racing_writer(inner: Any, game_id: str) -> None:
        basis = inner.load_evaluation_basis(game_id)
        inner.save_accusation(game_id, racer, scoring.evaluate(basis, racer), NOW)

    repo.before_save = racing_writer
    with pytest.raises(need(domain, "GameClosed")) as err:
        await service.submit(game.id, raw_for(game, reasoning=f"{REASON_TAG} perdedor"))
    assert REASON_TAG not in f"{err.value!s} {err.value!r}"
    saved = real.get_accusation(game.id)
    assert saved is not None
    assert saved.accusation == racer  # the winner is untouched
    assert count_rows(db_path, "accusation_evidence") == 1
    assert gate.locked() is False


# ---------------------------------------------------------------------------
# the gate is always released and failures leave 0 rows (S3-AC-21, 24, 25)
# ---------------------------------------------------------------------------
async def _outcome(
    kind: str, service: Any, repo: SpyRepository, real: SqliteCaseRepository, game: Game,
    other_game: Game,
) -> None:
    if kind == "ok":
        await service.submit(game.id, raw_for(game))
    elif kind == "invalid":
        await service.submit(game.id, _no_evidence(game))
    elif kind == "invalid-step-2":
        await service.submit(game.id, _unknown_accused(SimpleNamespace(game=game))[1])
    elif kind == "not-found":
        await service.submit(str(uuid.uuid4()), raw_for(game))
    elif kind == "closed":
        await service.submit(game.id, raw_for(game))
        await service.submit(game.id, raw_for(game))
    elif kind == "save-error":
        repo.save_error = sqlite3.OperationalError(EXC_SENTINEL)
        await service.submit(game.id, raw_for(game))
    elif kind == "conflict":
        racer = raw_for(game, evidence=[acc.pertinent_keys(game.case)[0]])
        repo.before_save = lambda inner, game_id: inner.save_accusation(
            game_id, racer, scoring.evaluate(inner.load_evaluation_basis(game_id), racer), NOW
        )
        await service.submit(game.id, raw_for(game))
    elif kind == "result-open":
        await service.get_result(game.id)
    elif kind == "result-unknown":
        await service.get_result(str(uuid.uuid4()))
    else:
        raise AssertionError(kind)


GATE_OUTCOMES = [
    "ok",
    "invalid",
    "invalid-step-2",
    "not-found",
    "closed",
    "save-error",
    "conflict",
    "result-open",
    "result-unknown",
]


@pytest.mark.anyio
@pytest.mark.parametrize("kind", GATE_OUTCOMES)
async def test_s3_ac25_the_gate_is_free_after_every_outcome(
    kind: str, service: Any, repo: SpyRepository, real: SqliteCaseRepository,
    gate: GenerationGate, game: Game, other_game: Game,
):
    with contextlib.suppress(Exception):
        await _outcome(kind, service, repo, real, game, other_game)
    assert gate.locked() is False


@pytest.mark.anyio
async def test_s3_ac21_a_failing_save_propagates_unchanged_leaves_no_row_and_allows_a_retry(
    service: Any, repo: SpyRepository, db_path: Path, gate: GenerationGate, game: Game
):
    repo.save_error = sqlite3.OperationalError(EXC_SENTINEL)
    with pytest.raises(sqlite3.OperationalError):
        await service.submit(game.id, raw_for(game))
    assert count_rows(db_path, "accusations") == 0
    assert count_rows(db_path, "accusation_evidence") == 0
    assert gate.locked() is False
    repo.save_error = None
    result = await service.submit(game.id, raw_for(game))  # a plain retry works
    assert result.evaluation.score == 100
    assert count_rows(db_path, "accusations") == 1


@pytest.mark.anyio
async def test_s3_ac2_the_repository_is_never_called_from_the_event_loop_thread(
    service: Any, repo: SpyRepository, game: Game
):
    await service.submit(game.id, raw_for(game))
    await service.get_result(game.id)
    assert {"load_evaluation_basis", "save_accusation"} <= set(repo.calls)
    assert threading.get_ident() not in repo.threads


# ---------------------------------------------------------------------------
# get_result (S3-AC-8, 14, 18, 23, 26)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s3_ac23_the_result_of_an_unknown_game_is_not_found(
    service: Any, repo: SpyRepository
):
    with pytest.raises(GameNotFound):
        await service.get_result(str(uuid.uuid4()))
    assert "load_evaluation_basis" not in repo.calls


@pytest.mark.anyio
async def test_s3_ac26_the_result_of_an_open_game_is_not_closed_and_never_reads_the_solution(
    service: Any, domain: Any, repo: SpyRepository, db_path: Path, game: Game,
    blank_game: Game,
):
    for target in (game, blank_game):  # with and without discovered evidence
        with pytest.raises(need(domain, "GameNotClosed")) as err:
            await service.get_result(target.id)
        assert target.id not in f"{err.value!s} {err.value!r}"
    assert "load_evaluation_basis" not in repo.calls  # the spy: the solution is never read
    assert count_rows(db_path, "accusations") == 0


@pytest.mark.anyio
async def test_s3_ac18_a_closed_game_returns_the_accusation_evaluation_feedback_and_solution(
    service: Any, real: SqliteCaseRepository, game: Game
):
    submitted = await service.submit(game.id, raw_for(game))
    result = await service.get_result(game.id)
    basis = real.load_evaluation_basis(game.id)
    assert basis is not None
    assert result == submitted  # the POST answers with the same composition as the GET
    assert result.revelation == revelation.reveal(basis)
    assert result.revelation.method == game.case.solution.method_text
    assert result.revelation.motive == game.case.solution.motive_text
    assert result.revelation.timeline  # readable chronology, one line per event
    assert result.feedback_source == "fallback"
    assert result.feedback_notice == MINIMAL_NOTICE


@pytest.mark.anyio
async def test_s3_ac8_repeated_reads_give_the_same_result_without_touching_the_database(
    service: Any, repo: SpyRepository, db_path: Path, game: Game
):
    first = await service.submit(game.id, raw_for(game))
    before = digest(db_path, S1_TABLES + S2_TABLES + V3_TABLES)
    saves = len(repo.saved)
    reads = [await service.get_result(game.id) for _ in range(3)]
    assert all(read == first for read in reads)
    assert digest(db_path, S1_TABLES + S2_TABLES + V3_TABLES) == before
    assert len(repo.saved) == saves
    assert "save_feedback" not in repo.calls


@pytest.mark.anyio
async def test_s3_ac14_a_stored_feedback_is_returned_as_is_without_regenerating(
    service: Any, real: SqliteCaseRepository, repo: SpyRepository, db_path: Path, game: Game
):
    submitted = await service.submit(game.id, raw_for(game))
    real.save_feedback(game.id, STORED_FEEDBACK, "accusation_feedback.v1", NOW)
    feedback_rows = digest(db_path, ("accusation_feedback",))
    result = await service.get_result(game.id)
    assert (result.feedback_source, result.feedback_text) == ("llm", STORED_FEEDBACK)
    assert result.feedback_notice is None
    assert result.evaluation == submitted.evaluation  # the feedback never changes the result
    assert result.revelation == submitted.revelation
    assert await service.get_result(game.id) == result
    assert digest(db_path, ("accusation_feedback",)) == feedback_rows
    assert "save_feedback" not in repo.calls  # the spy only saw reads


@pytest.mark.anyio
async def test_s3_ac18_reading_the_result_does_not_need_the_gate(
    service: Any, gate: GenerationGate, game: Game
):
    submitted = await service.submit(game.id, raw_for(game))
    async with gate.hold():
        assert await service.get_result(game.id) == submitted
        assert gate.locked() is True


# ---------------------------------------------------------------------------
# a closed game is read-only for the S1 and S2 services (S3-AC-19, P-3)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s3_ac19_messages_after_the_closing_are_rejected_but_the_conversation_stays(
    service: Any, domain: Any, interrogation: InterrogationService, fake: FakeAiProvider,
    repo: SpyRepository, db_path: Path, gate: GenerationGate, game: Game,
):
    suspect = game.suspect_ids[0]
    turn, remaining = await interrogation.send_message(game.id, suspect, NEUTRAL)  # open: works
    assert (turn.index, remaining) == (0, 19)
    await service.submit(game.id, raw_for(game))
    calls_before = len(fake.reply_calls)
    turns_before = digest(db_path, S2_TABLES)
    for target in game.suspect_ids:  # every suspect, also the one never asked
        with pytest.raises(need(domain, "GameClosed")):
            await interrogation.send_message(game.id, target, NEUTRAL)
    assert len(fake.reply_calls) == calls_before  # the AI is not called
    assert digest(db_path, S2_TABLES) == turns_before
    assert gate.locked() is False
    conversation = await interrogation.get_conversation(game.id, suspect)  # P-3: still readable
    assert conversation.turns == (turn,)


@pytest.mark.anyio
async def test_s3_ac19_inspections_after_the_closing_are_rejected_even_for_an_inspected_place(
    service: Any, domain: Any, games: GameService, real: SqliteCaseRepository, db_path: Path,
    partial_game: Game,
):
    game = partial_game
    first = game.case.evidence[0].location_key
    elsewhere = next(k for k in game.ids.locations if k != first)
    again = await games.inspect_location(game.id, game.ids.locations[first])  # open: idempotent
    assert again == await games.inspect_location(game.id, game.ids.locations[first])
    await service.submit(game.id, raw_for(game, evidence=[game.case.evidence[0].key]))
    inspections_before = digest(db_path, ("location_inspections",))
    case_file = without_closed(await games.get_case(game.id))
    discovered = await games.list_evidence(game.id)
    with pytest.raises(need(domain, "GameClosed")):
        await games.inspect_location(game.id, game.ids.locations[first])  # already inspected
    with pytest.raises(need(domain, "GameClosed")):
        await games.inspect_location(game.id, game.ids.locations[elsewhere])  # a new place
    assert digest(db_path, ("location_inspections",)) == inspections_before
    assert without_closed(await games.get_case(game.id)) == case_file  # P-3: same file and flags
    assert await games.list_evidence(game.id) == discovered == again
    assert real.list_discovered_evidence(game.id) == discovered


# ---------------------------------------------------------------------------
# the accusation adds, it never changes (S3-AC-20)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s3_ac20_the_facts_of_slices_1_and_2_are_untouched_by_the_accusation(
    service: Any, domain: Any, real: SqliteCaseRepository, db_path: Path, game: Game,
    other_game: Game,
):
    real.append_turn(game.id, game.suspect_ids[0], 0, "pregunta previa", "respuesta previa", NOW)
    tables = S1_TABLES + S2_TABLES
    digest_before = digest(db_path, tables)
    snapshot_before = public_snapshot(real, game)
    other_before = public_snapshot(real, other_game)
    for failing in (_no_evidence(game), _unknown_accused(SimpleNamespace(game=game))[1]):
        with contextlib.suppress(InvalidAccusation):
            await service.submit(game.id, failing)
    await service.submit(game.id, raw_for(game))
    with pytest.raises(need(domain, "GameClosed")):
        await service.submit(game.id, raw_for(game))
    await service.get_result(game.id)
    assert digest(db_path, tables) == digest_before
    assert public_snapshot(real, game) == snapshot_before
    assert public_snapshot(real, other_game) == other_before
    assert count_rows(db_path, "accusations") == 1
    assert count_rows(db_path, "accusation_evidence") == 3
    assert count_rows(db_path, "accusation_feedback") == 0


# ---------------------------------------------------------------------------
# logs (S3-AC-27, S3-R-27)
# ---------------------------------------------------------------------------
LOG_SCENARIOS = [
    "ok",
    "invalid",
    "invalid-step-2",
    "not-found",
    "closed",
    "save-error",
    "conflict",
    "result-open",
]


@pytest.mark.anyio
@pytest.mark.parametrize("kind", LOG_SCENARIOS)
async def test_s3_ac27_logs_never_contain_the_reasoning_the_solution_or_the_feedback(
    kind: str, service: Any, repo: SpyRepository, real: SqliteCaseRepository, game: Game,
    other_game: Game, caplog: pytest.LogCaptureFixture,
):
    caplog.set_level(logging.DEBUG)
    with contextlib.suppress(Exception):
        await _outcome(kind, service, repo, real, game, other_game)
    if kind != "ok":
        repo.save_error = None
        with contextlib.suppress(Exception):
            await service.submit(game.id, raw_for(game))  # also the success after the failure
    basis = real.load_evaluation_basis(game.id)
    assert basis is not None
    revealed = revelation.reveal(basis)
    case = game.case
    forbidden = [
        REASON_TAG,
        REASONING,
        EXC_SENTINEL,
        basis.method_text,
        basis.motive_text,
        revealed.culprit_name,
        revealed.theft_time,
        *revealed.timeline,
        "Puntuación",
        acc.SOLVED,
        acc.UNSOLVED,
        *(item.text for item in basis.evidence),
        *(s.id for s in basis.suspects),
        *game.ids.evidence.values(),
        *(s.private.secret for s in case.suspects),
        *(s.private.declared_alibi.base_text for s in case.suspects),
    ]
    for value in forbidden:
        assert value not in caplog.text, value
    # Nothing hides in the exception info of a record either (a traceback prints `str(exc)`).
    assert not [record for record in caplog.records if record.exc_info]
