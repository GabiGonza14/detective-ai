"""Helpers shared by the slice 4 service tests (`NoteService`, `HintService`, `GameService.list`).

Test doubles (clock, repository spy), the fixtures of a real SQLite repository with games, the
AST checker of the architecture tests (no gate, no AI, no private read) and the assertions both
service suites repeat. Nothing here assumes a slice 4 API beyond what the callers pass in.
"""

from __future__ import annotations

import ast
import inspect
import threading
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import _s4_helpers as s4
import pytest

from app.agents.case_writer import CaseWriter
from app.ai.fake_provider import FakeAiProvider
from app.domain.catalogs import easy_v1
from app.domain.facts_engine import CaseFactsEngine
from app.domain.game_service import GameService, GenerationGate
from app.domain.models import Level
from app.infra.sqlite_repository import SqliteCaseRepository

BANNED_IMPORTS = ("app.api", "app.ai", "app.agents", "app.infra", "gateway", "contracts")
BANNED_NAMES = frozenset(
    {
        "load_interrogation_dossier",
        "load_evaluation_basis",
        "build_evaluator_input",
        "AiProvider",
        "GenerationGate",
        "gate",
        "_gate",
    }
)
BANNED_STRINGS = ("case_solution", "suspect_private", "evidence_private")
NOT_PROVIDERS = frozenset({"gate", "provider", "responder", "writer", "feedback_writer"})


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
    """Delegates to the real SQLite repository; records calls and threads; one-shot write hook.

    A subclass names its write methods in `WRITES`. `level`, when set, overrides the level of the
    public case (the games table is immutable, so a test cannot create a game of another level).
    """

    WRITES: frozenset[str] = frozenset()

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.calls: list[str] = []
        self.threads: set[int] = set()
        self.before_write: Callable[[Any, str], None] | None = None
        self.level: str | None = None

    @property
    def writes(self) -> list[str]:
        return [name for name in self.calls if name in self.WRITES]

    def get_public_case(self, game_id: str) -> dict[str, Any] | None:
        self.calls.append("get_public_case")
        self.threads.add(threading.get_ident())
        public = self._inner.get_public_case(game_id)
        if public is not None and self.level is not None:
            public = {**public, "level": self.level}
        return public

    def __getattr__(self, name: str) -> Any:
        target = getattr(self._inner, name)
        if not callable(target):
            return target

        def _recorded(*args: Any, **kwargs: Any) -> Any:
            self.calls.append(name)
            self.threads.add(threading.get_ident())
            if name in self.WRITES:
                hook, self.before_write = self.before_write, None  # one shot: a racing writer
                if hook is not None:
                    hook(self._inner, name)
            return target(*args, **kwargs)

        return _recorded


# ---------------------------------------------------------------------------
# fixtures (imported by the test modules that use them)
# ---------------------------------------------------------------------------
@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "s4_service.sqlite3"


@pytest.fixture
def real(db_path: Path) -> SqliteCaseRepository:
    return SqliteCaseRepository(str(db_path))


@pytest.fixture
def game(real: SqliteCaseRepository) -> SimpleNamespace:
    return s4.new_game(real, s4.SEEDS[0])


@pytest.fixture
def other(real: SqliteCaseRepository) -> SimpleNamespace:
    return s4.new_game(real, s4.SEEDS[1])


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def need(module: Any, name: str) -> Any:
    """Attribute of a module that may not exist yet; a missing one is a clear Red failure."""
    if not hasattr(module, name):
        pytest.fail(f"{module.__name__}.{name} does not exist yet (Red phase)", pytrace=False)
    return getattr(module, name)


def build_game_service(
    provider: FakeAiProvider, repository: Any, clock: FakeClock, gate: GenerationGate
) -> GameService:
    return GameService(
        engine=CaseFactsEngine(catalog=easy_v1),
        writer=CaseWriter(provider=provider),
        repository=repository,
        clock=clock,
        gate=gate,
    )


async def create_game_with_fake(repository: Any) -> tuple[FakeAiProvider, str, int]:
    """Create a game through the real `GameService` over a Fake; returns (fake, id, narrations)."""
    clock = FakeClock()
    fake = FakeAiProvider(clock=clock, when_empty="valid")
    games = build_game_service(fake, repository, clock, GenerationGate())
    game_id = await games.create_game(Level.EASY)
    narrations = len(fake.calls)
    assert narrations >= 1  # the game itself did use the Fake: the counters are alive
    return fake, game_id, narrations


def assert_no_ai_calls_since(fake: FakeAiProvider, narrations: int) -> None:
    assert len(fake.calls) == narrations
    assert fake.reply_calls == []
    assert fake.feedback_calls == []


def assert_takes_no_gate_and_no_provider(service_class: Any) -> None:
    parameters = inspect.signature(service_class).parameters
    assert "repository" in parameters
    assert not NOT_PROVIDERS & set(parameters)


def exactly_one_accepted(outcomes: list[Any]) -> tuple[Any, Any]:
    """Two outcomes of `gather(..., return_exceptions=True)`: one value and one exception."""
    accepted = [o for o in outcomes if not isinstance(o, BaseException)]
    rejected = [o for o in outcomes if isinstance(o, BaseException)]
    assert len(accepted) == 1
    assert len(rejected) == 1
    return accepted[0], rejected[0]


def solution_secrets(*games: SimpleNamespace) -> list[str]:
    """Texts of the solution and the secrets of the games: none may reach a log."""
    secrets: list[str] = []
    for item in games:
        solution = item.case.solution
        secrets += [solution.method_text, solution.motive_text]
        secrets += [s.private.secret for s in item.case.suspects]
    return secrets


def assert_log_is_clean(caplog: pytest.LogCaptureFixture, forbidden: list[str]) -> None:
    for value in forbidden:
        assert value not in caplog.text, value
    assert not [record for record in caplog.records if record.exc_info]


# ---------------------------------------------------------------------------
# architecture checker: no private reads, no gate, no AI
# ---------------------------------------------------------------------------
def _imported(node: ast.AST, package: str) -> list[str]:
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    if isinstance(node, ast.ImportFrom):
        base = package.split(".")
        if node.level:
            base = base[: len(base) - node.level + 1]
            module = ".".join([*base, *([node.module] if node.module else [])])
        else:
            module = node.module or ""
        return [module]
    return []


def _docstrings(tree: ast.AST) -> set[int]:
    ids: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            first = node.body[0] if node.body else None
            if (
                isinstance(first, ast.Expr)
                and isinstance(first.value, ast.Constant)
                and isinstance(first.value.value, str)
            ):
                ids.add(id(first.value))
    return ids


def _used_names(node: ast.AST) -> list[str]:
    if isinstance(node, ast.Name):
        return [node.id]
    if isinstance(node, ast.Attribute):
        return [node.attr]
    if isinstance(node, (ast.arg, ast.keyword)) and node.arg:
        return [node.arg]
    if isinstance(node, ast.alias):
        return [node.name.rsplit(".", 1)[-1]]
    return []


def module_violations(
    source: str, package: str = "app.domain", fragments: tuple[str, ...] = ()
) -> list[str]:
    """Banned imports, banned names (also as arguments, keywords or aliases) and private tables.

    Docstrings are documentation, not code: they may mention what the module does not do. A name
    that contains one of `fragments` (case-insensitive) is banned too.
    """
    tree = ast.parse(source)
    docstrings = _docstrings(tree)
    found: list[str] = []
    for node in ast.walk(tree):
        for module in _imported(node, package):
            if any(module == p or module.startswith(f"{p}.") for p in BANNED_IMPORTS):
                found.append(f"import of {module}")
        for name in _used_names(node):
            if name in BANNED_NAMES or any(f in name.lower() for f in fragments):
                found.append(f"use of {name}")
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in docstrings
        ):
            found += [f"string with {t}" for t in BANNED_STRINGS if t in node.value]
    return sorted(set(found))
