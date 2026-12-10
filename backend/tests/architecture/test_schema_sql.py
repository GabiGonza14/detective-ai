"""The migration SQL lives in Python constants, not in files read at run time.

Context: SonarCloud BLOCKER pythonsecurity:S3649 ("SQL injection via file content") on
`SqliteCaseRepository._run_script`, which executed `path.read_text()` through `executescript`.
Agreed fix: `app/infra/schema_sql.py` exposes `SCHEMA_V1_SQL` and `SCHEMA_V2_SQL`; the repository
runs those constants and never reads a file. `schema.sql` and `schema_v2.sql` stay in the
repository as a versioned reference, so these tests keep them identical to the constants.

Rules (only `ast`, `importlib` and `pathlib`):

- each constant equals its reference `.sql` file (line endings normalised to "\\n");
- `sqlite_repository.py` does not call `read_text`, `read_bytes` or `open`, and does not refer to
  the reference files as paths (docstrings are documentation, not references).

The checker is validated against synthetic sources so that the rule can never pass vacuously.
"""

from __future__ import annotations

import ast
import importlib
from pathlib import Path
from typing import Any

import pytest

BACKEND = Path(__file__).resolve().parents[2]
INFRA = BACKEND / "app" / "infra"
REPOSITORY = INFRA / "sqlite_repository.py"
FORBIDDEN_CALLS = frozenset({"read_text", "read_bytes", "open"})
SQL_FILE_SUFFIX = ".sql"


def _schema_sql() -> Any:
    try:
        return importlib.import_module("app.infra.schema_sql")
    except ModuleNotFoundError as exc:
        if exc.name == "app.infra.schema_sql":
            pytest.fail("app.infra.schema_sql does not exist yet (Red phase)", pytrace=False)
        raise


def _reference(name: str) -> str:
    text = (INFRA / name).read_text(encoding="utf-8")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _constant(name: str) -> str:
    module = _schema_sql()
    assert hasattr(module, name), f"app.infra.schema_sql must define {name}"
    value = getattr(module, name)
    assert isinstance(value, str), f"{name} must be a str"
    return value.replace("\r\n", "\n").replace("\r", "\n")


def _docstring_nodes(tree: ast.AST) -> set[int]:
    ids: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = node.body
            first = body[0] if body else None
            if (
                isinstance(first, ast.Expr)
                and isinstance(first.value, ast.Constant)
                and isinstance(first.value.value, str)
            ):
                ids.add(id(first.value))
    return ids


def file_access_violations(source: str) -> list[str]:
    """Calls that read files and string literals that name a `.sql` file, outside docstrings."""
    tree = ast.parse(source)
    docstrings = _docstring_nodes(tree)
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
            if name in FORBIDDEN_CALLS:
                found.append(f"line {node.lineno}: call to {name}")
        elif (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in docstrings
            and SQL_FILE_SUFFIX in node.value
        ):
            found.append(f"line {node.lineno}: reference to a {SQL_FILE_SUFFIX} file")
    return found


# ---------------------------------------------------------------------------
# the constants mirror the reference files
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("constant", "reference"),
    [
        ("SCHEMA_V1_SQL", "schema.sql"),
        ("SCHEMA_V2_SQL", "schema_v2.sql"),
        ("SCHEMA_V3_SQL", "schema_v3.sql"),
    ],
)
def test_s3649_schema_constant_is_identical_to_its_reference_file(
    constant: str, reference: str
) -> None:
    expected = _reference(reference)
    assert expected.strip(), f"precondition: {reference} must not be empty"
    assert _constant(constant) == expected


def test_s3649_schema_constants_are_distinct_scripts() -> None:
    assert _constant("SCHEMA_V1_SQL") != _constant("SCHEMA_V2_SQL")
    assert _constant("SCHEMA_V2_SQL") != _constant("SCHEMA_V3_SQL")


# ---------------------------------------------------------------------------
# the repository never reads a file to build its schema
# ---------------------------------------------------------------------------
def test_s3649_repository_runs_the_constants_without_reading_files() -> None:
    assert file_access_violations(REPOSITORY.read_text(encoding="utf-8")) == []


def test_s3649_repository_uses_the_schema_constants() -> None:
    tree = ast.parse(REPOSITORY.read_text(encoding="utf-8"))
    names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    names |= {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    assert {"SCHEMA_V1_SQL", "SCHEMA_V2_SQL", "SCHEMA_V3_SQL"} <= names


# ---------------------------------------------------------------------------
# the checker itself detects what it must (so the rules above cannot pass vacuously)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "source",
    [
        "conn.executescript(path.read_text(encoding='utf-8'))",
        "data = path.read_bytes()",
        "handle = open('x')",
        "handle = path.open()",
        "P = Path(__file__).with_name('schema.sql')",
        "P = 'schema_v2.sql'",
    ],
)
def test_s3649_checker_flags_file_access(source: str) -> None:
    assert file_access_violations(source) != []


@pytest.mark.parametrize(
    "source",
    [
        "conn.executescript(SCHEMA_V1_SQL)",
        '"""Applies schema.sql as reference."""\nx = 1',
        "def f():\n    '''Runs schema_v2.sql.'''\n    return 1",
        "text = 'SELECT 1'",
    ],
)
def test_s3649_checker_accepts_constants_and_docstrings(source: str) -> None:
    assert file_access_violations(source) == []


# ---------------------------------------------------------------------------
# slice 4 (S4-T2): schema v4 follows the same rules (plan 3.1, S4-D-2)
# ---------------------------------------------------------------------------
V4_OBJECTS = (
    "CREATE TABLE game_notes",
    "CREATE TABLE game_hints",
    "notes_limit",
    "notes_protect",
    "notes_closed_insert",
    "notes_closed_update",
    "notes_closed_delete",
    "hints_no_update",
    "hints_no_delete",
    "hints_closed",
)


def test_s4_schema_v4_constant_is_identical_to_its_reference_file() -> None:
    expected = _reference("schema_v4.sql")
    assert expected.strip(), "precondition: schema_v4.sql must not be empty"
    assert _constant("SCHEMA_V4_SQL") == expected


def test_s4_schema_v4_is_a_distinct_script_from_the_earlier_ones() -> None:
    v4 = _constant("SCHEMA_V4_SQL")
    for name in ("SCHEMA_V1_SQL", "SCHEMA_V2_SQL", "SCHEMA_V3_SQL"):
        assert v4 != _constant(name)


def test_s4_schema_v4_script_is_one_atomic_transaction_that_sets_version_4() -> None:
    script = _constant("SCHEMA_V4_SQL")
    lines = [line.strip() for line in script.splitlines() if not line.strip().startswith("--")]
    statements = [line for line in lines if line]
    assert statements[0].upper() == "BEGIN;"
    assert statements[-1].upper() == "COMMIT;"
    assert "PRAGMA user_version = 4;" in statements
    for name in V4_OBJECTS:
        assert name in script, name


def test_s4_repository_uses_the_v4_schema_constant() -> None:
    tree = ast.parse(REPOSITORY.read_text(encoding="utf-8"))
    names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    names |= {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    assert "SCHEMA_V4_SQL" in names
