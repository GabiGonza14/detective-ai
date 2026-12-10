"""Helpers of the slice 4 tests (S4-T1..S4-T3): games, closing, old databases and SQL spies.

Shared by `tests/unit` and `tests/integration` (the integration tests add this directory to
`sys.path`, as they already do for `_accusation_helpers`). Production modules are loaded lazily:
a missing one is a clear Red failure of each test, not a collection error.

Everything here builds on existing, already approved production code (the S1..S3 repository, the
scoring and the engine); nothing here assumes a slice 4 API.
"""

from __future__ import annotations

import importlib
import sqlite3
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import _accusation_helpers as acc
from _approved_case_helpers import build_texts
from _interrogation_helpers import SEEDS

NOW = "2026-12-10T10:00:00+00:00"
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
V4_TABLES = ("game_notes", "game_hints")
# Trigger names fixed by plan section 3.1.
V4_TRIGGERS = (
    "notes_limit",
    "notes_protect",
    "notes_closed_insert",
    "notes_closed_update",
    "notes_closed_delete",
    "hints_no_update",
    "hints_no_delete",
    "hints_closed",
)
PRIVATE_TABLES = ("case_solution", "suspect_private", "evidence_private")
__all__ = ["SEEDS"]


def repo_module() -> Any:
    return importlib.import_module("app.infra.sqlite_repository")


def open_repo(path: Path) -> Any:
    return repo_module().SqliteCaseRepository(str(path))


def new_game(repo: Any, seed: int) -> SimpleNamespace:
    """Persist the canonical case of `seed` (base texts); ids = what the repository assigned."""
    case = acc.unit_case(seed)
    models = importlib.import_module("app.domain.models")
    texts = build_texts(models, case)
    approved = models.ApprovedCase(facts=case, texts=texts, origin="template")
    game_id = repo.save_new_case(approved, seed=seed, model_id=None, attempts=1)
    basis = repo.load_evaluation_basis(game_id)
    assert basis is not None
    ids = SimpleNamespace(
        suspects={s.key: s.id for s in basis.suspects},
        locations={loc.key: loc.id for loc in basis.locations},
        evidence={f.key: item.id for f, item in zip(case.evidence, basis.evidence, strict=True)},
    )
    return SimpleNamespace(id=game_id, case=case, ids=ids)


def close_game(repo: Any, game: SimpleNamespace, **kwargs: Any) -> tuple[Any, Any]:
    """Save the accusation of the game (the closing row). Defaults: all right (score 100)."""
    accusation = acc.make_accusation(game.case, game.ids, **kwargs)
    basis = acc.expected_basis(game.case, game.ids)
    evaluation = importlib.import_module("app.domain.scoring").evaluate(basis, accusation)
    repo.save_accusation(game.id, accusation, evaluation, NOW)
    return accusation, evaluation


def count_rows(path: Path, table: str) -> int:
    with closing(sqlite3.connect(str(path))) as conn:
        return int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])


def pragma_version(path: Path) -> int:
    with closing(sqlite3.connect(str(path))) as raw:
        return int(raw.execute("PRAGMA user_version").fetchone()[0])


def user_objects(path: Path) -> set[tuple[str, str]]:
    with closing(sqlite3.connect(str(path))) as raw:
        rows = raw.execute(
            "SELECT type, name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"
        ).fetchall()
    return {(row[0], row[1]) for row in rows}


def snapshot(path: Path, tables: tuple[str, ...]) -> dict[str, list[tuple[Any, ...]]]:
    with closing(sqlite3.connect(str(path))) as raw:
        return {t: raw.execute(f"SELECT * FROM {t} ORDER BY rowid").fetchall() for t in tables}


def make_old_db(path: Path, source: Path, version: int) -> tuple[str, ...]:
    """A true database of schema `version` (0..3: only its scripts) filled with `source` rows.

    Returns the tables it holds. Version 0 is an empty file (no schema, `user_version` 0).
    """
    folder = Path(repo_module().__file__).parent
    scripts = ("schema.sql", "schema_v2.sql", "schema_v3.sql")[:version]
    tables: tuple[str, ...] = ()
    if version >= 1:
        tables += S1_TABLES
    if version >= 2:
        tables += S2_TABLES
    if version >= 3:
        tables += V3_TABLES
    with closing(sqlite3.connect(str(path), isolation_level=None)) as raw:
        for name in scripts:
            raw.executescript((folder / name).read_text(encoding="utf-8"))
        assert raw.execute("PRAGMA user_version").fetchone()[0] == version
        if tables:
            _copy_tables(raw, source, tables)
    return tables


def _copy_tables(raw: sqlite3.Connection, source: Path, tables: tuple[str, ...]) -> None:
    """Copy the rows of `tables` from the database `source` into the open one (one transaction)."""
    statements = [
        "PRAGMA foreign_keys = ON",
        "BEGIN",
        *(f"INSERT INTO main.{table} SELECT * FROM src.{table}" for table in tables),
        "COMMIT",
        "DETACH DATABASE src",
    ]
    raw.execute("ATTACH DATABASE ? AS src", (str(source),))
    for statement in statements:
        raw.execute(statement)


def _record_reads(reads: set[tuple[str, str]] | None, action: int, *columns: Any) -> int:
    if reads is not None and action == sqlite3.SQLITE_READ:
        reads.add((columns[0], columns[1]))
    return sqlite3.SQLITE_OK


def spy_statements(
    monkeypatch: Any, reads: set[tuple[str, str]] | None = None
) -> list[str]:
    """Record the SQL (and, if asked, the columns really read) of every connection opened."""
    statements: list[str] = []
    real_connect = sqlite3.connect

    def spy_connect(*args: Any, **kwargs: Any) -> sqlite3.Connection:
        connection = real_connect(*args, **kwargs)
        connection.set_trace_callback(statements.append)
        connection.set_authorizer(lambda action, *rest: _record_reads(reads, action, *rest))
        return connection

    monkeypatch.setattr(repo_module().sqlite3, "connect", spy_connect)
    return statements
