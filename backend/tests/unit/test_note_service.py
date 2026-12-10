"""S4-T3 (Red): `NoteService` (notes of a game: list, add, edit, delete).

Spec refs: S4-R-1..R-5, R-30; S4-BR-9; S4-NFR-4, S4-NFR-7; S4-AC-1, 2, 3, 4, 5, 6, 32; plan 3.2.

ASSUMED API (the plan fixes the names, the order of the checks and the exceptions; the rest is
chosen here and declared)

`app/domain/note_service.py` (new). It re-exports the SAME classes `GameNotFound`
(app.domain.game_service), `GameClosed` (app.domain.accusation) and `InvalidNote`, `NoteNotFound`,
`NoteLimitReached` (app.domain.notes, task S4-T1).

    class NoteService:
        def __init__(self, *, repository, now: Callable[[], str] | None = None) -> None
            # `repository` offers the `NoteRepository` port plus `get_public_case`; there is NO
            # gate and NO AI parameter. `now` returns an aware ISO-8601 string (default: the
            # current UTC time); it stamps `created_at` and `updated_at`.
        async list_notes(game_id) -> list[dict]
        async add_note(game_id, text) -> dict
        async update_note(game_id, note_id, text) -> dict
        async delete_note(game_id, note_id) -> None
    Every note dict is {"id", "text", "created_at", "updated_at"}.

Order of the checks (plan 3.2; the first failing one wins and nothing is written):
    text (`validate_note`, `InvalidNote`; add and update only; before any I/O) -> game
    (`GameNotFound`) -> note of THAT game (`NoteNotFound`; update and delete) -> closed game
    (`GameClosed`) -> limit (`NoteLimitReached`; add only) -> ONE write. The database triggers
    guarantee the closing and the limit against a race: the service also translates an
    answer of the repository that says so (`GameClosed`, `NoteLimitReached`, or `None`/`False`
    for a note that vanished -> `NoteNotFound`). Reads of the repository run in a worker thread.
    Logs: game id, operation and error code at most; never the text of a note.

Test strategy: the real `SqliteCaseRepository` on `tmp_path`, wrapped by `SpyRepository`, which
records the calls and the threads and can run a one-shot hook right before a write (a racing
writer). Deterministic, no network, no model.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import threading
import uuid
from datetime import datetime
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
from app.infra.sqlite_repository import SqliteCaseRepository

# Shared pytest fixtures, registered in this module by assignment.
db_path = svc.db_path
real = svc.real
game = svc.game
other = svc.other

BACKEND = Path(__file__).resolve().parents[2]
SERVICE_MODULE = "app.domain.note_service"
NOTES_MODULE = "app.domain.notes"
TAG = "ZORGNAK-NOTA-4417"
STAMP = "2026-12-10T12:00:00+00:00"
STAMP_LATER = "2026-12-10T13:00:00+00:00"


class SpyRepository(svc.SpyRepository):
    WRITES = frozenset({"add_note", "update_note", "delete_note"})


# ---------------------------------------------------------------------------
# helpers and fixtures
# ---------------------------------------------------------------------------
def rows(db_path: Path) -> list[tuple[Any, ...]]:
    return s4.snapshot(db_path, ("game_notes",))["game_notes"]


def seed_notes(real: SqliteCaseRepository, game: SimpleNamespace, count: int) -> list[dict]:
    return [real.add_note(game.id, f"nota {i}", STAMP) for i in range(count)]


@pytest.fixture(autouse=True)
def _require_modules() -> None:
    """Load the modules first, so that Red fails because they do not exist yet."""
    helpers.load(SERVICE_MODULE)
    helpers.load(NOTES_MODULE)


@pytest.fixture
def service_mod() -> Any:
    return helpers.load(SERVICE_MODULE)


@pytest.fixture
def notes_mod() -> Any:
    return helpers.load(NOTES_MODULE)


@pytest.fixture
def repo(real: SqliteCaseRepository) -> SpyRepository:
    return SpyRepository(real)


@pytest.fixture
def service(service_mod: Any, repo: SpyRepository) -> Any:
    return service_mod.NoteService(repository=repo)


@pytest.fixture
def closed(real: SqliteCaseRepository) -> SimpleNamespace:
    """A game with 2 notes and its accusation."""
    item = s4.new_game(real, s4.SEEDS[2])
    seed_notes(real, item, 2)
    s4.close_game(real, item)
    return item


# ---------------------------------------------------------------------------
# API and errors
# ---------------------------------------------------------------------------
def test_s4_r1_the_service_module_reexports_the_shared_error_classes(
    service_mod: Any, notes_mod: Any
) -> None:
    assert need(service_mod, "GameNotFound") is GameNotFound
    assert need(service_mod, "GameClosed") is GameClosed
    assert need(service_mod, "InvalidNote") is need(notes_mod, "InvalidNote")
    assert need(service_mod, "NoteNotFound") is need(notes_mod, "NoteNotFound")
    assert need(service_mod, "NoteLimitReached") is need(notes_mod, "NoteLimitReached")


def test_s4_nfr4_the_service_takes_no_gate_and_no_provider(service_mod: Any) -> None:
    svc.assert_takes_no_gate_and_no_provider(need(service_mod, "NoteService"))


# ---------------------------------------------------------------------------
# the happy paths (S4-AC-1, 2, 4)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac1_an_added_note_is_validated_saved_and_returned(
    service: Any, real: SqliteCaseRepository, db_path: Path, game: SimpleNamespace
) -> None:
    note = await service.add_note(game.id, "  Revisar el jardín.\nY el despacho. \t")

    assert set(note) == {"id", "text", "created_at", "updated_at"}
    assert str(uuid.UUID(note["id"])) == note["id"]
    assert note["text"] == "Revisar el jardín.\nY el despacho."  # normalized like S2
    assert datetime.fromisoformat(note["created_at"]).tzinfo is not None
    assert note["updated_at"] == note["created_at"]
    assert real.list_notes(game.id) == [note]
    assert len(rows(db_path)) == 1
    assert await service.list_notes(game.id) == [note]


@pytest.mark.anyio
async def test_s4_ac1_notes_are_listed_in_creation_order(
    service: Any, game: SimpleNamespace
) -> None:
    added = [await service.add_note(game.id, f"nota {i}") for i in range(4)]

    assert await service.list_notes(game.id) == added
    assert await service.list_notes(game.id) == added  # reading changes nothing


@pytest.mark.anyio
async def test_s4_ac1_the_injected_clock_stamps_the_dates(
    service_mod: Any, repo: SpyRepository, game: SimpleNamespace
) -> None:
    stamps = iter([STAMP, STAMP_LATER])
    clocked = service_mod.NoteService(repository=repo, now=lambda: next(stamps))

    added = await clocked.add_note(game.id, "original")
    edited = await clocked.update_note(game.id, added["id"], "editada")

    assert added["created_at"] == added["updated_at"] == STAMP
    assert edited == {
        "id": added["id"],
        "text": "editada",
        "created_at": STAMP,
        "updated_at": STAMP_LATER,
    }


@pytest.mark.anyio
async def test_s4_ac2_editing_changes_only_that_note_and_normalizes_the_text(
    service: Any, game: SimpleNamespace
) -> None:
    first, second, third = [await service.add_note(game.id, f"nota {i}") for i in range(3)]

    edited = await service.update_note(game.id, second["id"], "  nuevá \n")

    assert edited["id"] == second["id"]
    assert edited["text"] == "nuevá"
    assert edited["created_at"] == second["created_at"]
    assert await service.list_notes(game.id) == [first, edited, third]


@pytest.mark.anyio
async def test_s4_ac2_deleting_removes_only_that_note(service: Any, game: SimpleNamespace) -> None:
    first, second, third = [await service.add_note(game.id, f"nota {i}") for i in range(3)]

    assert await service.delete_note(game.id, second["id"]) is None

    assert await service.list_notes(game.id) == [first, third]


@pytest.mark.anyio
async def test_s4_ac4_each_game_keeps_its_own_notes(
    service: Any, game: SimpleNamespace, other: SimpleNamespace
) -> None:
    mine = await service.add_note(game.id, "mía")
    theirs = await service.add_note(other.id, "ajena")
    edited = await service.update_note(game.id, mine["id"], "mía editada")
    await service.delete_note(other.id, theirs["id"])

    assert await service.list_notes(game.id) == [edited]
    assert await service.list_notes(other.id) == []


# ---------------------------------------------------------------------------
# order of the checks, zero writes (S4-AC-3, 5, 32; plan 3.2)
# ---------------------------------------------------------------------------
INVALID_TEXTS = [
    pytest.param("", id="empty"),
    pytest.param("  \n\t ", id="only-spaces"),
    pytest.param("n" * 501, id="501"),
    pytest.param(f"{TAG}\x00", id="control"),
    pytest.param(f"{TAG}\ud800", id="surrogate"),
    pytest.param(f"{TAG}\N{RIGHT-TO-LEFT OVERRIDE}", id="bidi"),
]


@pytest.mark.anyio
@pytest.mark.parametrize("text", INVALID_TEXTS)
async def test_s4_ac3_an_invalid_text_is_rejected_before_any_io_on_add_and_update(
    text: str, service: Any, notes_mod: Any, repo: SpyRepository, db_path: Path,
    game: SimpleNamespace,
) -> None:
    kept = await service.add_note(game.id, "previa")
    repo.calls.clear()
    before = rows(db_path)
    unknown_game, unknown_note = str(uuid.uuid4()), str(uuid.uuid4())

    for call in (
        service.add_note(game.id, text),
        service.add_note(unknown_game, text),  # validation comes before the game lookup
        service.update_note(game.id, kept["id"], text),
        service.update_note(unknown_game, unknown_note, text),  # and before the note lookup
    ):
        with pytest.raises(need(notes_mod, "InvalidNote")) as excinfo:
            await call
        assert TAG not in f"{excinfo.value!s} {excinfo.value!r}"

    assert repo.calls == []  # not even a read
    assert rows(db_path) == before


@pytest.mark.anyio
async def test_s4_ac3_an_invalid_text_wins_over_a_closed_game(
    service: Any, notes_mod: Any, repo: SpyRepository, db_path: Path, closed: SimpleNamespace,
    real: SqliteCaseRepository,
) -> None:
    existing = real.list_notes(closed.id)[0]["id"]
    repo.calls.clear()

    with pytest.raises(need(notes_mod, "InvalidNote")):
        await service.add_note(closed.id, "  ")
    with pytest.raises(need(notes_mod, "InvalidNote")):
        await service.update_note(closed.id, existing, "n" * 501)

    assert repo.calls == []


@pytest.mark.anyio
async def test_s4_ac32_an_unknown_game_is_not_found_in_every_operation(
    service: Any, repo: SpyRepository, db_path: Path
) -> None:
    unknown_game, unknown_note = str(uuid.uuid4()), str(uuid.uuid4())

    for call in (
        service.list_notes(unknown_game),
        service.add_note(unknown_game, "válida"),
        service.update_note(unknown_game, unknown_note, "válida"),  # game before note
        service.delete_note(unknown_game, unknown_note),
    ):
        with pytest.raises(GameNotFound):
            await call

    assert repo.writes == []
    assert rows(db_path) == []


@pytest.mark.anyio
async def test_s4_ac2_a_note_that_is_not_of_the_game_is_not_found_and_nothing_is_written(
    service: Any, notes_mod: Any, repo: SpyRepository, db_path: Path, game: SimpleNamespace,
    other: SimpleNamespace,
) -> None:
    mine = await service.add_note(game.id, "mía")
    theirs = await service.add_note(other.id, "ajena")
    repo.calls.clear()
    before = rows(db_path)
    not_found = need(notes_mod, "NoteNotFound")

    for note_id in (str(uuid.uuid4()), theirs["id"]):  # unknown, and one of another game
        with pytest.raises(not_found):
            await service.update_note(game.id, note_id, "válida")
        with pytest.raises(not_found):
            await service.delete_note(game.id, note_id)

    assert repo.writes == []
    assert rows(db_path) == before
    assert await service.list_notes(game.id) == [mine]
    assert await service.list_notes(other.id) == [theirs]


@pytest.mark.anyio
async def test_s4_ac5_every_write_on_a_closed_game_is_rejected_and_nothing_is_written(
    service: Any, repo: SpyRepository, real: SqliteCaseRepository, db_path: Path,
    closed: SimpleNamespace,
) -> None:
    kept = real.list_notes(closed.id)
    repo.calls.clear()
    before = rows(db_path)

    with pytest.raises(GameClosed):
        await service.add_note(closed.id, "tarde")
    with pytest.raises(GameClosed):
        await service.update_note(closed.id, kept[0]["id"], "tarde")
    with pytest.raises(GameClosed):
        await service.delete_note(closed.id, kept[0]["id"])

    assert repo.writes == []
    assert rows(db_path) == before
    assert await service.list_notes(closed.id) == kept  # S4-BR-9: still consultable


@pytest.mark.anyio
async def test_s4_ac5_the_note_check_comes_before_the_closed_check(
    service: Any, notes_mod: Any, repo: SpyRepository, closed: SimpleNamespace,
    other: SimpleNamespace, real: SqliteCaseRepository,
) -> None:
    foreign = real.add_note(other.id, "ajena", STAMP)["id"]
    not_found = need(notes_mod, "NoteNotFound")

    for note_id in (str(uuid.uuid4()), foreign):
        with pytest.raises(not_found):
            await service.update_note(closed.id, note_id, "válida")
        with pytest.raises(not_found):
            await service.delete_note(closed.id, note_id)

    assert repo.writes == []


@pytest.mark.anyio
async def test_s4_ac5_a_closed_game_with_50_notes_says_closed_not_limit(
    service: Any, real: SqliteCaseRepository, repo: SpyRepository, game: SimpleNamespace
) -> None:
    seed_notes(real, game, 50)
    s4.close_game(real, game)

    with pytest.raises(GameClosed):
        await service.add_note(game.id, "tarde")

    assert repo.writes == []


@pytest.mark.anyio
async def test_s4_ac3_the_51st_note_is_rejected_and_nothing_is_written(
    service: Any, notes_mod: Any, real: SqliteCaseRepository, repo: SpyRepository,
    db_path: Path, game: SimpleNamespace,
) -> None:
    existing = seed_notes(real, game, 50)
    before = rows(db_path)

    with pytest.raises(need(notes_mod, "NoteLimitReached")) as excinfo:
        await service.add_note(game.id, f"{TAG} la 51")

    assert TAG not in f"{excinfo.value!s} {excinfo.value!r}"
    assert repo.writes == []  # the check of the service, before the write
    assert rows(db_path) == before
    # the limit only blocks creating: editing and deleting still work at 50, and free a slot
    edited = await service.update_note(game.id, existing[0]["id"], "editada")
    assert edited["text"] == "editada"
    await service.delete_note(game.id, existing[1]["id"])
    added = await service.add_note(game.id, "ahora sí")
    assert added["text"] == "ahora sí"
    assert len(await service.list_notes(game.id)) == 50


@pytest.mark.anyio
async def test_s4_ac3_the_limit_of_one_game_does_not_block_another(
    service: Any, real: SqliteCaseRepository, game: SimpleNamespace, other: SimpleNamespace
) -> None:
    seed_notes(real, game, 50)

    assert (await service.add_note(other.id, "libre"))["text"] == "libre"


# ---------------------------------------------------------------------------
# races: the check of the service is stale, the database decides (S4-AC-3, 5)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac3_a_note_that_takes_the_slot_during_the_add_makes_the_add_fail(
    service: Any, notes_mod: Any, real: SqliteCaseRepository, repo: SpyRepository,
    db_path: Path, game: SimpleNamespace,
) -> None:
    seed_notes(real, game, 49)
    repo.before_write = lambda inner, name: inner.add_note(game.id, "ganadora", STAMP)

    with pytest.raises(need(notes_mod, "NoteLimitReached")) as excinfo:
        await service.add_note(game.id, f"{TAG} perdedora")

    assert TAG not in f"{excinfo.value!s} {excinfo.value!r}"
    texts = [n["text"] for n in real.list_notes(game.id)]
    assert len(texts) == 50
    assert texts[-1] == "ganadora"
    assert not any(TAG in text for text in texts)


@pytest.mark.anyio
@pytest.mark.parametrize("operation", ["add", "update", "delete"])
async def test_s4_ac5_a_game_closed_during_the_write_makes_the_write_fail_and_changes_nothing(
    operation: str, service: Any, repo: SpyRepository, real: SqliteCaseRepository, db_path: Path,
    game: SimpleNamespace,
) -> None:
    kept = seed_notes(real, game, 1)[0]
    repo.before_write = lambda inner, name: s4.close_game(inner, game)
    before = rows(db_path)

    if operation == "add":
        call = service.add_note(game.id, f"{TAG} tarde")
    elif operation == "update":
        call = service.update_note(game.id, kept["id"], f"{TAG} tarde")
    else:
        call = service.delete_note(game.id, kept["id"])

    with pytest.raises(GameClosed):
        await call

    assert rows(db_path) == before
    assert real.list_notes(game.id) == [kept]


@pytest.mark.anyio
@pytest.mark.parametrize("operation", ["update", "delete"])
async def test_s4_ac2_a_note_deleted_during_the_write_is_reported_as_not_found(
    operation: str, service: Any, notes_mod: Any, repo: SpyRepository,
    real: SqliteCaseRepository, game: SimpleNamespace,
) -> None:
    gone, kept = seed_notes(real, game, 2)
    repo.before_write = lambda inner, name: inner.delete_note(game.id, gone["id"])

    not_found = need(notes_mod, "NoteNotFound")
    if operation == "update":
        call = service.update_note(game.id, gone["id"], "tarde")
    else:
        call = service.delete_note(game.id, gone["id"])

    with pytest.raises(not_found):
        await call

    assert real.list_notes(game.id) == [kept]


@pytest.mark.anyio
async def test_s4_ac3_two_simultaneous_adds_at_note_50_accept_exactly_one(
    service: Any, notes_mod: Any, real: SqliteCaseRepository, db_path: Path,
    game: SimpleNamespace,
) -> None:
    seed_notes(real, game, 49)

    outcomes = await asyncio.gather(
        service.add_note(game.id, "carrera A"),
        service.add_note(game.id, "carrera B"),
        return_exceptions=True,
    )

    accepted, rejected = svc.exactly_one_accepted(outcomes)
    assert isinstance(rejected, need(notes_mod, "NoteLimitReached"))
    assert len(rows(db_path)) == 50
    assert real.list_notes(game.id)[-1] == accepted


# ---------------------------------------------------------------------------
# no gate, no AI, repository off the event loop (S4-NFR-4, S4-AC-6, S4-R-5)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_nfr4_notes_work_while_an_inference_holds_the_gate(
    service: Any, game: SimpleNamespace
) -> None:
    gate = GenerationGate()
    async with gate.hold():
        note = await asyncio.wait_for(service.add_note(game.id, "con el gate tomado"), timeout=5)
        edited = await asyncio.wait_for(service.update_note(game.id, note["id"], "ok"), timeout=5)
        assert await asyncio.wait_for(service.list_notes(game.id), timeout=5) == [edited]
        await asyncio.wait_for(service.delete_note(game.id, note["id"]), timeout=5)
        assert gate.locked() is True


@pytest.mark.anyio
async def test_s4_ac6_notes_never_call_the_ai_provider(
    service: Any, repo: SpyRepository
) -> None:
    fake, game_id, narrations = await svc.create_game_with_fake(repo)

    note = await service.add_note(game_id, f"{TAG} una nota")
    await service.update_note(game_id, note["id"], f"{TAG} editada")
    await service.list_notes(game_id)
    await service.delete_note(game_id, note["id"])
    with contextlib.suppress(Exception):
        await service.add_note(game_id, "")
    with contextlib.suppress(Exception):
        await service.update_note(game_id, str(uuid.uuid4()), "válida")

    svc.assert_no_ai_calls_since(fake, narrations)


@pytest.mark.anyio
async def test_s4_nfr4_the_repository_is_never_called_from_the_event_loop_thread(
    service: Any, repo: SpyRepository, game: SimpleNamespace
) -> None:
    note = await service.add_note(game.id, "nota")
    await service.list_notes(game.id)
    await service.update_note(game.id, note["id"], "editada")
    await service.delete_note(game.id, note["id"])

    assert {"add_note", "list_notes", "update_note", "delete_note"} <= set(repo.calls)
    assert threading.get_ident() not in repo.threads


# ---------------------------------------------------------------------------
# logs (S4-R-5, S4-NFR-7)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_nfr7_logs_never_contain_the_text_of_a_note_or_the_solution(
    service: Any, real: SqliteCaseRepository, repo: SpyRepository, game: SimpleNamespace,
    closed: SimpleNamespace, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    texts = [f"{TAG} primera", f"{TAG} editada\nconfidencial", f"{TAG} rechazada"]

    note = await service.add_note(game.id, texts[0])
    await service.update_note(game.id, note["id"], texts[1])
    await service.list_notes(game.id)
    for failing in (
        service.add_note(game.id, f"{TAG}\x00"),  # invalid
        service.add_note(str(uuid.uuid4()), texts[2]),  # unknown game
        service.update_note(game.id, str(uuid.uuid4()), texts[2]),  # unknown note
        service.add_note(closed.id, texts[2]),  # closed game
        service.delete_note(closed.id, real.list_notes(closed.id)[0]["id"]),
    ):
        with contextlib.suppress(Exception):
            await failing
    seed_notes(real, game, 48)  # 49 notes: the next add fills the game, the one after is refused
    with contextlib.suppress(Exception):
        await service.add_note(game.id, texts[2])
        await service.add_note(game.id, texts[2])
    await service.delete_note(game.id, note["id"])

    svc.assert_log_is_clean(
        caplog, [TAG, *texts, "confidencial", *svc.solution_secrets(game, closed)]
    )


# ---------------------------------------------------------------------------
# architecture: no private reads, no gate, no AI (as in S2 and S3; plan 1)
# ---------------------------------------------------------------------------
NOTE_FILES = ("app/domain/notes.py", "app/domain/note_service.py")


def note_violations(source: str, package: str = "app.domain") -> list[str]:
    """Banned imports, banned names (also as arguments or keywords) and private table names."""
    return svc.module_violations(source, package)


def test_s4_nfr1_the_checker_flags_what_it_must_and_nothing_else() -> None:
    dirty = (
        "from app.infra.sqlite_repository import SqliteCaseRepository\n"
        "from app.ai.fake_provider import FakeAiProvider\n"
        "import app.agents.suspect_agent\n"
        "from ..infra import x\n"
        "from app.domain.ports import AiProvider\n"
        "def f(repo, gate):\n"
        "    repo.load_evaluation_basis(1)\n"
        "    return GenerationGate(), self._gate, repo.load_interrogation_dossier\n"
        "s = 'SELECT * FROM suspect_private'\n"
        "def g(*, gate=None): pass\n"
        "from contracts.suspect import SuspectReplyRequest\n"
    )
    flagged = note_violations(dirty)
    for expected in (
        "import of app.infra.sqlite_repository",
        "import of app.ai.fake_provider",
        "import of app.agents.suspect_agent",
        "import of app.infra",
        "import of contracts.suspect",
        "use of AiProvider",
        "use of gate",
        "use of _gate",
        "use of GenerationGate",
        "use of load_evaluation_basis",
        "use of load_interrogation_dossier",
        "string with suspect_private",
    ):
        assert expected in flagged, expected
    clean = (
        '"""The gate is not used here; no suspect_private either."""\n'
        "from app.domain.accusation import GameClosed\n"
        "from app.domain.game_service import GameNotFound\n"
        "from app.domain.interrogation import normalize_player_text\n"
        "from .notes import validate_note\n"
        "class NoteService:\n"
        "    def __init__(self, *, repository, now=None): self._repository = repository\n"
    )
    assert note_violations(clean) == []


@pytest.mark.parametrize("relative", NOTE_FILES)
def test_s4_nfr1_the_note_modules_exist_and_are_not_empty(relative: str) -> None:
    source = (BACKEND / relative).read_text(encoding="utf-8")
    assert source.strip()
    if relative.endswith("note_service.py"):
        assert "class NoteService" in source  # not vacuous: it is the module under test


@pytest.mark.parametrize("relative", NOTE_FILES)
def test_s4_nfr1_the_note_modules_use_no_gate_no_ai_and_no_private_read(relative: str) -> None:
    path = BACKEND / relative
    assert path.is_file(), relative
    assert note_violations(path.read_text(encoding="utf-8")) == []
