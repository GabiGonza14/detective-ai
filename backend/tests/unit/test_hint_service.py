"""S4-T5 (Red): `HintService` (list and request hints of a game).

Spec refs: S4-R-21..R-29, R-30; S4-BR-4, BR-5, BR-11; S4-NFR-1, NFR-4, NFR-7;
S4-AC-23, 24b, 25, 27, 28, 29, 30, 32; plan 4.3.

ASSUMED API (the plan fixes the order of the checks; the rest is chosen here and declared)

`app/domain/hint_service.py` (new). It exposes `HintLimitReached` and `NoUsefulHint` (defined there
or re-exported; the tests only import them from this module) and re-exports the SAME classes
`GameNotFound` (app.domain.game_service) and `GameClosed` (app.domain.accusation). It imports
`select_hint` by name (`from app.domain.hints import select_hint`) so a test can spy on it.

    class HintService:
        def __init__(self, *, repository, now: Callable[[], str] | None = None) -> None
            # `repository`: HintRepository port + get_public_case + list_turns. NO gate, NO AI.
            # `now` returns an aware ISO-8601 string (default: current UTC); it stamps `created_at`.
        async list_hints(game_id) -> {"hints": [{"index", "text"}], "limit", "remaining"}
        async request(game_id) -> {"index", "text", "remaining"}

Order (plan 4.3; the first failing one wins and nothing is written): game (`GameNotFound`) ->
closed (`GameClosed`) -> used >= limit of the level (`HintLimitReached`, also with limit 0) ->
`select_hint` over public data (`get_public_case` + `list_turns` per suspect + `list_hints`);
`None` -> `NoUsefulHint` -> ONE `append_hint(index=used)`. A primary key / unique violation of the
write -> `HintLimitReached`; `GameClosed` raised by the repository propagates. The level is read
from `get_public_case(...)["level"]`. The service owns an asyncio.Lock that serializes requests.
Repository calls run in a worker thread. Logs: game id and operation, never a hint text.

Strategy: the real `SqliteCaseRepository` on `tmp_path` behind `SpyRepository`, which records the
calls and threads, can override the level (the games table is immutable: S4-AC-24b needs a HARD game
that the API cannot create) and can run a one-shot hook right before a write (a racing writer).
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import threading
import uuid
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import _interrogation_helpers as helpers
import _s4_helpers as s4
import _s4_service_helpers as svc
import pytest
from _s4_service_helpers import need

from app.domain.accusation import GameClosed
from app.domain.game_service import GameNotFound, GenerationGate
from app.domain.models import Level
from app.infra.sqlite_repository import SqliteCaseRepository

# Shared pytest fixtures, registered in this module by assignment.
db_path = svc.db_path
real = svc.real
game = svc.game
other = svc.other

BACKEND = Path(__file__).resolve().parents[2]
SERVICE_MODULE = "app.domain.hint_service"
STAMP = "2026-12-10T12:00:00+00:00"
ALLOWED_CALLS = frozenset({"get_public_case", "list_hints", "list_turns", "append_hint"})


class SpyRepository(svc.SpyRepository):
    WRITES = frozenset({"append_hint"})


# ---------------------------------------------------------------------------
# helpers and fixtures
# ---------------------------------------------------------------------------
def hint_rows(db_path: Path) -> list[tuple[Any, ...]]:
    return s4.snapshot(db_path, ("game_hints",))["game_hints"]


def seed_hint(real: SqliteCaseRepository, game: SimpleNamespace, index: int, key: str) -> None:
    real.append_hint(game.id, index, key, f"texto {key}", STAMP)


def inspect_all(real: SqliteCaseRepository, game: SimpleNamespace) -> None:
    for location_id in game.ids.locations.values():
        real.inspect_location(game.id, location_id)


def interrogate(real: SqliteCaseRepository, game: SimpleNamespace, suspect_id: str) -> None:
    real.append_turn(game.id, suspect_id, 0, "¿Dónde estabas?", "En casa.", STAMP)


@pytest.fixture(autouse=True)
def _require_module() -> None:
    """Load the module first, so that Red fails because it does not exist yet."""
    helpers.load(SERVICE_MODULE)


@pytest.fixture
def service_mod() -> Any:
    return helpers.load(SERVICE_MODULE)


@pytest.fixture
def repo(real: SqliteCaseRepository) -> SpyRepository:
    return SpyRepository(real)


@pytest.fixture
def service(service_mod: Any, repo: SpyRepository) -> Any:
    return service_mod.HintService(repository=repo)


@pytest.fixture
def closed(real: SqliteCaseRepository) -> SimpleNamespace:
    """A game with 1 hint and its accusation."""
    item = s4.new_game(real, s4.SEEDS[2])
    seed_hint(real, item, 0, "inspect:previa")
    s4.close_game(real, item)
    return item


# ---------------------------------------------------------------------------
# API and errors
# ---------------------------------------------------------------------------
def test_s4_r21_the_service_module_exposes_the_errors_and_shares_the_common_ones(
    service_mod: Any,
) -> None:
    assert need(service_mod, "GameNotFound") is GameNotFound
    assert need(service_mod, "GameClosed") is GameClosed
    for name in ("HintLimitReached", "NoUsefulHint"):
        assert issubclass(need(service_mod, name), Exception)
    assert service_mod.HintLimitReached is not service_mod.NoUsefulHint


def test_s4_nfr4_the_service_takes_no_gate_and_no_provider(service_mod: Any) -> None:
    svc.assert_takes_no_gate_and_no_provider(need(service_mod, "HintService"))


# ---------------------------------------------------------------------------
# S4-AC-23: easy, limit 3
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac23_a_fresh_easy_game_lists_no_hints_and_three_remaining(
    service: Any, game: SimpleNamespace
) -> None:
    assert await service.list_hints(game.id) == {"hints": [], "limit": 3, "remaining": 3}


@pytest.mark.anyio
async def test_s4_ac23_easy_delivers_three_distinct_hints_and_refuses_the_fourth(
    service: Any, service_mod: Any, real: SqliteCaseRepository, db_path: Path,
    game: SimpleNamespace,
) -> None:
    given = [await service.request(game.id) for _ in range(3)]

    assert [set(h) for h in given] == [{"index", "text", "remaining"}] * 3
    assert [h["index"] for h in given] == [0, 1, 2]
    assert [h["remaining"] for h in given] == [2, 1, 0]
    assert len({h["text"] for h in given}) == 3  # distinct (S4-R-25: never repeated)
    assert all(isinstance(h["text"], str) and h["text"].strip() for h in given)
    assert len({row["key"] for row in real.list_hints(game.id)}) == 3
    before = hint_rows(db_path)

    with pytest.raises(need(service_mod, "HintLimitReached")):
        await service.request(game.id)

    assert hint_rows(db_path) == before
    listed = await service.list_hints(game.id)
    assert listed == {
        "hints": [{"index": h["index"], "text": h["text"]} for h in given],
        "limit": 3,
        "remaining": 0,
    }


@pytest.mark.anyio
async def test_s4_r25_the_hint_is_saved_with_the_injected_clock_and_listed_in_order(
    service_mod: Any, repo: SpyRepository, real: SqliteCaseRepository, game: SimpleNamespace
) -> None:
    clocked = service_mod.HintService(repository=repo, now=lambda: STAMP)

    first = await clocked.request(game.id)
    second = await clocked.request(game.id)

    saved = real.list_hints(game.id)
    assert [row["created_at"] for row in saved] == [STAMP, STAMP]
    assert [row["text"] for row in saved] == [first["text"], second["text"]]
    assert (await clocked.list_hints(game.id))["hints"] == [
        {"index": 0, "text": first["text"]},
        {"index": 1, "text": second["text"]},
    ]


@pytest.mark.anyio
async def test_s4_ac28_a_reopened_game_shows_the_same_hints_and_the_right_remaining(
    service: Any, service_mod: Any, db_path: Path, game: SimpleNamespace
) -> None:
    await service.request(game.id)
    await service.request(game.id)
    before = await service.list_hints(game.id)

    reopened = service_mod.HintService(repository=SpyRepository(SqliteCaseRepository(str(db_path))))

    assert await reopened.list_hints(game.id) == before
    assert before["remaining"] == 1
    last = await reopened.request(game.id)
    assert last["index"] == 2
    assert last["remaining"] == 0


@pytest.mark.anyio
async def test_s4_r25_hints_of_one_game_do_not_count_for_another(
    service: Any, game: SimpleNamespace, other: SimpleNamespace
) -> None:
    for _ in range(3):
        await service.request(game.id)

    assert (await service.list_hints(other.id))["remaining"] == 3
    assert (await service.request(other.id))["index"] == 0


# ---------------------------------------------------------------------------
# S4-AC-24b: the limit comes from the level table (hard 0, medium 1)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac24b_a_hard_game_has_limit_zero_and_every_request_is_refused(
    service: Any, service_mod: Any, repo: SpyRepository, db_path: Path, game: SimpleNamespace
) -> None:
    repo.level = Level.HARD.value  # a test game with the level fixed in the repository

    assert await service.list_hints(game.id) == {"hints": [], "limit": 0, "remaining": 0}
    for _ in range(2):
        with pytest.raises(need(service_mod, "HintLimitReached")):
            await service.request(game.id)

    assert repo.writes == []
    assert hint_rows(db_path) == []
    assert "list_turns" not in repo.calls  # limit before select_hint: no progress read


@pytest.mark.anyio
async def test_s4_ac24b_a_medium_game_has_limit_one_and_refuses_the_second_hint(
    service: Any, service_mod: Any, repo: SpyRepository, real: SqliteCaseRepository,
    game: SimpleNamespace,
) -> None:
    repo.level = Level.MEDIUM.value

    assert (await service.list_hints(game.id))["limit"] == 1
    first = await service.request(game.id)
    assert first["remaining"] == 0
    with pytest.raises(need(service_mod, "HintLimitReached")):
        await service.request(game.id)

    assert len(real.list_hints(game.id)) == 1
    assert await service.list_hints(game.id) == {
        "hints": [{"index": 0, "text": first["text"]}],
        "limit": 1,
        "remaining": 0,
    }


# ---------------------------------------------------------------------------
# S4-AC-27 / S4-R-26: nothing new to say
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac27_no_useful_hint_is_reported_without_writing_or_spending_the_limit(
    service: Any, service_mod: Any, repo: SpyRepository, db_path: Path, game: SimpleNamespace,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(service_mod, "select_hint", lambda progress, used_keys: None)
    before = hint_rows(db_path)

    with pytest.raises(need(service_mod, "NoUsefulHint")):
        await service.request(game.id)

    assert repo.writes == []
    assert hint_rows(db_path) == before
    assert await service.list_hints(game.id) == {"hints": [], "limit": 3, "remaining": 3}


@pytest.mark.anyio
async def test_s4_ac27_with_everything_done_the_fixed_reasoning_hints_come_next(
    service: Any, real: SqliteCaseRepository, game: SimpleNamespace
) -> None:
    inspect_all(real, game)
    for suspect_id in game.ids.suspects.values():
        interrogate(real, game, suspect_id)

    texts = [(await service.request(game.id))["text"] for _ in range(3)]

    keys = [row["key"] for row in real.list_hints(game.id)]
    assert keys == ["reason:1", "reason:2", "reason:3"]
    assert len(set(texts)) == 3


# ---------------------------------------------------------------------------
# "interrogated" = at least one saved turn (S4-R-23)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_r23_a_suspect_with_saved_turns_counts_as_interrogated(
    service: Any, real: SqliteCaseRepository, game: SimpleNamespace
) -> None:
    inspect_all(real, game)
    public = real.get_public_case(game.id)
    first, second = public["suspects"][0], public["suspects"][1]
    interrogate(real, game, first["id"])

    hint = await service.request(game.id)

    assert real.list_hints(game.id)[0]["key"] == f"interrogate:{second['id']}"
    assert second["name"] in hint["text"]
    assert first["name"] not in hint["text"] or first["name"] in second["name"]


@pytest.mark.anyio
async def test_s4_r23_the_progress_passed_to_the_selector_is_public_and_counts_saved_turns(
    service: Any, service_mod: Any, real: SqliteCaseRepository, game: SimpleNamespace,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[Any] = []
    real_select = need(service_mod, "select_hint")

    def spy(progress: Any, used_keys: Any) -> Any:
        seen.append((progress, set(used_keys)))
        return real_select(progress, used_keys)

    monkeypatch.setattr(service_mod, "select_hint", spy)
    public = real.get_public_case(game.id)
    first = public["suspects"][0]["id"]
    interrogate(real, game, first)
    real.inspect_location(game.id, public["locations"][0]["id"])

    await service.request(game.id)
    await service.request(game.id)

    progress, used = seen[0]
    assert used == set()
    assert [(loc.id, loc.name, loc.inspected) for loc in progress.locations] == [
        (loc["id"], loc["name"], loc["id"] == public["locations"][0]["id"])
        for loc in public["locations"]
    ]
    assert [(s.id, s.name, s.turns) for s in progress.suspects] == [
        (s["id"], s["name"], 1 if s["id"] == first else 0) for s in public["suspects"]
    ]
    assert len(seen[1][1]) == 1  # the key of the first hint is already used


# ---------------------------------------------------------------------------
# S4-AC-29 / S4-R-27: closed game
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac29_a_closed_game_refuses_hints_and_keeps_the_used_ones_readable(
    service: Any, service_mod: Any, repo: SpyRepository, real: SqliteCaseRepository,
    db_path: Path, closed: SimpleNamespace,
) -> None:
    before = hint_rows(db_path)
    repo.calls.clear()

    with pytest.raises(GameClosed):
        await service.request(closed.id)

    assert repo.writes == []
    assert "list_turns" not in repo.calls
    assert hint_rows(db_path) == before
    listed = await service.list_hints(closed.id)
    assert listed == {
        "hints": [{"index": 0, "text": "texto inspect:previa"}],
        "limit": 3,
        "remaining": 2,
    }


@pytest.mark.anyio
async def test_s4_ac29_closed_wins_over_the_limit(
    service: Any, real: SqliteCaseRepository, repo: SpyRepository, game: SimpleNamespace
) -> None:
    for index, key in enumerate(("inspect:a", "inspect:b", "inspect:c")):
        seed_hint(real, game, index, key)
    s4.close_game(real, game)

    with pytest.raises(GameClosed):
        await service.request(game.id)

    assert repo.writes == []
    assert (await service.list_hints(game.id))["remaining"] == 0


@pytest.mark.anyio
async def test_s4_ac29_a_game_closed_during_the_write_makes_the_request_fail(
    service: Any, repo: SpyRepository, real: SqliteCaseRepository, db_path: Path,
    game: SimpleNamespace,
) -> None:
    repo.before_write = lambda inner, name: s4.close_game(inner, game)
    before = hint_rows(db_path)

    with pytest.raises(GameClosed):
        await service.request(game.id)

    assert hint_rows(db_path) == before
    assert real.list_hints(game.id) == []


# ---------------------------------------------------------------------------
# S4-AC-32: unknown game
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac32_an_unknown_game_is_not_found_and_nothing_is_written(
    service: Any, repo: SpyRepository, db_path: Path
) -> None:
    unknown = str(uuid.uuid4())

    with pytest.raises(GameNotFound):
        await service.list_hints(unknown)
    with pytest.raises(GameNotFound):
        await service.request(unknown)

    assert repo.writes == []
    assert hint_rows(db_path) == []
    assert set(repo.calls) == {"get_public_case"}


# ---------------------------------------------------------------------------
# S4-AC-30 / S4-R-28: races
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac30_two_simultaneous_requests_with_one_remaining_deliver_exactly_one(
    service: Any, service_mod: Any, repo: SpyRepository, real: SqliteCaseRepository,
    game: SimpleNamespace,
) -> None:
    repo.level = Level.MEDIUM.value  # limit 1

    outcomes = await asyncio.gather(
        service.request(game.id), service.request(game.id), return_exceptions=True
    )

    accepted, rejected = svc.exactly_one_accepted(outcomes)
    assert isinstance(rejected, need(service_mod, "HintLimitReached"))
    assert len(real.list_hints(game.id)) == 1
    assert accepted["remaining"] == 0


@pytest.mark.anyio
async def test_s4_ac30_two_simultaneous_requests_with_two_remaining_deliver_two_distinct(
    service: Any, real: SqliteCaseRepository, game: SimpleNamespace
) -> None:
    seed_hint(real, game, 0, "inspect:previa")

    first, second = await asyncio.gather(service.request(game.id), service.request(game.id))

    assert sorted([first["index"], second["index"]]) == [1, 2]
    assert first["text"] != second["text"]
    assert len(real.list_hints(game.id)) == 3


@pytest.mark.anyio
async def test_s4_ac30_two_services_racing_on_one_database_deliver_exactly_one(
    service_mod: Any, db_path: Path, game: SimpleNamespace
) -> None:
    """No shared lock: the database (PK of the index) is the second barrier."""
    limited = []
    for _ in range(2):
        spy = SpyRepository(SqliteCaseRepository(str(db_path)))
        spy.level = Level.MEDIUM.value
        limited.append(service_mod.HintService(repository=spy))

    outcomes = await asyncio.gather(
        limited[0].request(game.id), limited[1].request(game.id), return_exceptions=True
    )

    _, rejected = svc.exactly_one_accepted(outcomes)
    assert isinstance(rejected, service_mod.HintLimitReached)
    assert len(hint_rows(db_path)) == 1


@pytest.mark.anyio
async def test_s4_ac30_a_slot_taken_during_the_write_is_reported_as_limit_reached(
    service: Any, service_mod: Any, repo: SpyRepository, real: SqliteCaseRepository,
    game: SimpleNamespace,
) -> None:
    repo.before_write = lambda inner, name: inner.append_hint(
        game.id, 0, "reason:1", "ganadora", STAMP
    )

    with pytest.raises(need(service_mod, "HintLimitReached")):
        await service.request(game.id)

    assert [row["text"] for row in real.list_hints(game.id)] == ["ganadora"]


# ---------------------------------------------------------------------------
# S4-R-23, S4-BR-5 / S4-AC-25: the hint does not depend on the solution
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac25_the_same_public_progress_gives_the_same_hint_shape_in_two_cases(
    service: Any, real: SqliteCaseRepository, game: SimpleNamespace, other: SimpleNamespace
) -> None:
    a, b = game.case.solution, other.case.solution
    assert (a.method_text, a.motive_text) != (b.method_text, b.motive_text)

    def shape(item: SimpleNamespace) -> list[tuple[str, int | None]]:
        public = real.get_public_case(item.id)
        positions = {x["id"]: n for n, x in enumerate([*public["locations"], *public["suspects"]])}
        result: list[tuple[str, int | None]] = []
        for row in real.list_hints(item.id):
            kind, _, target = row["key"].partition(":")
            result.append((kind, positions.get(target) if kind != "reason" else int(target)))
        return result

    for item in (game, other):
        for _ in range(3):
            await service.request(item.id)

    assert shape(game) == shape(other)


# ---------------------------------------------------------------------------
# no gate, no AI, no private read, repository off the event loop (S4-NFR-1, NFR-4, S4-R-23)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_nfr4_hints_work_while_an_inference_holds_the_gate(
    service: Any, game: SimpleNamespace
) -> None:
    gate = GenerationGate()
    async with gate.hold():
        hint = await asyncio.wait_for(service.request(game.id), timeout=5)
        listed = await asyncio.wait_for(service.list_hints(game.id), timeout=5)
        assert listed["hints"] == [{"index": 0, "text": hint["text"]}]
        assert gate.locked() is True


@pytest.mark.anyio
async def test_s4_r23_hints_never_call_the_ai_provider(service: Any, repo: SpyRepository) -> None:
    fake, game_id, narrations = await svc.create_game_with_fake(repo)

    for _ in range(3):
        await service.request(game_id)
    await service.list_hints(game_id)
    with contextlib.suppress(Exception):
        await service.request(game_id)
    with contextlib.suppress(Exception):
        await service.request(str(uuid.uuid4()))

    svc.assert_no_ai_calls_since(fake, narrations)


@pytest.mark.anyio
async def test_s4_nfr1_the_service_only_touches_public_reads_and_the_hint_write(
    service: Any, repo: SpyRepository, closed: SimpleNamespace, game: SimpleNamespace
) -> None:
    for _ in range(3):
        await service.request(game.id)
    await service.list_hints(game.id)
    with contextlib.suppress(Exception):
        await service.request(game.id)
    with contextlib.suppress(Exception):
        await service.request(closed.id)

    assert {"get_public_case", "list_hints", "list_turns", "append_hint"} <= set(repo.calls)
    assert set(repo.calls) <= ALLOWED_CALLS
    assert threading.get_ident() not in repo.threads  # all of it in a worker thread


@pytest.mark.anyio
async def test_s4_nfr7_logs_never_contain_a_hint_text_or_the_solution(
    service: Any, real: SqliteCaseRepository, repo: SpyRepository, game: SimpleNamespace,
    closed: SimpleNamespace, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    texts: list[str] = []
    for _ in range(3):
        texts.append((await service.request(game.id))["text"])
    for failing in (
        service.request(game.id),  # limit
        service.request(closed.id),  # closed
        service.request(str(uuid.uuid4())),  # unknown
    ):
        with contextlib.suppress(Exception):
            await failing
    listed = await service.list_hints(closed.id)
    texts += [h["text"] for h in listed["hints"]]

    svc.assert_log_is_clean(caplog, [*texts, *svc.solution_secrets(game, closed)])


# ---------------------------------------------------------------------------
# architecture: no private reads, no gate, no AI (as in S2, S3 and the notes; plan 1)
# ---------------------------------------------------------------------------
HINT_FILES = ("app/domain/hints.py", "app/domain/hint_service.py")
BANNED_FRAGMENTS = ("canonical", "solution", "dossier", "evaluation_basis")


def hint_violations(source: str, package: str = "app.domain") -> list[str]:
    """Banned imports, banned names (also as arguments, keywords or aliases) and private tables."""
    return svc.module_violations(source, package, BANNED_FRAGMENTS)


def test_s4_nfr1_the_checker_flags_what_it_must_and_nothing_else() -> None:
    dirty = (
        "from app.infra.sqlite_repository import SqliteCaseRepository\n"
        "from app.ai.fake_provider import FakeAiProvider\n"
        "from ..agents import x\n"
        "from app.domain.ports import AiProvider\n"
        "def f(repo, gate):\n"
        "    repo.load_evaluation_basis(1)\n"
        "    repo.get_canonical_case(1)\n"
        "    return GenerationGate(), self._gate, repo.load_interrogation_dossier\n"
        "s = 'SELECT * FROM suspect_private'\n"
        "def g(*, solution=None): pass\n"
    )
    flagged = hint_violations(dirty)
    for expected in (
        "import of app.infra.sqlite_repository",
        "import of app.ai.fake_provider",
        "import of app.agents",
        "use of AiProvider",
        "use of gate",
        "use of _gate",
        "use of GenerationGate",
        "use of load_evaluation_basis",
        "use of load_interrogation_dossier",
        "use of get_canonical_case",
        "use of solution",
        "string with suspect_private",
    ):
        assert expected in flagged, expected
    clean = (
        '"""No solution, no gate and no suspect_private here."""\n'
        "from app.domain.accusation import GameClosed\n"
        "from app.domain.game_service import GameNotFound\n"
        "from app.domain.hints import HintProgress, select_hint\n"
        "from app.domain.levels import LEVEL_RULES\n"
        "class HintService:\n"
        "    def __init__(self, *, repository, now=None): self._repository = repository\n"
    )
    assert hint_violations(clean) == []


def test_s4_nfr1_the_hint_service_module_exists_and_is_not_vacuous() -> None:
    source = (BACKEND / "app/domain/hint_service.py").read_text(encoding="utf-8")
    assert "class HintService" in source
    assert "select_hint" in source


@pytest.mark.parametrize("relative", HINT_FILES)
def test_s4_nfr1_the_hint_modules_use_no_gate_no_ai_and_no_private_read(relative: str) -> None:
    path = BACKEND / relative
    assert path.is_file(), relative
    assert hint_violations(path.read_text(encoding="utf-8")) == []
