"""Dependency rules between layers, checked on the AST (plan section 1; NFR-3).

Rules (no new dependencies: only `ast` and `pathlib`):

- `app/domain` does not import `api`, `ai`, `agents`, `infra`, `gateway`, `httpx`, `mcp`
  nor `fastapi`.
- `contracts` does not import `app`.
- `app/api` does not import `app.infra` (it uses `GameService`).
- `gateway` (when it exists) does not import `app`.

The checker is validated against synthetic sources so that a rule can never pass
vacuously; sanity tests also require the T9/T10 modules to exist (red until they do).
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[2]
APP = BACKEND / "app"
DOMAIN_BANNED = frozenset(
    {
        "app.api",
        "app.ai",
        "app.agents",
        "app.infra",
        "app.gateway",
        "gateway",
        "httpx",
        "mcp",
        "fastapi",
    }
)
API_BANNED = frozenset({"app.infra"})
CONTRACTS_BANNED = frozenset({"app"})
GATEWAY_BANNED = frozenset({"app"})


def module_package(path: Path) -> str:
    """Dotted package that contains the file (relative to `backend/`)."""
    return ".".join(path.relative_to(BACKEND).parts[:-1])


def resolve_from(node: ast.ImportFrom, package: str) -> str:
    if node.level == 0:
        return node.module or ""
    parts = package.split(".") if package else []
    keep = len(parts) - (node.level - 1)
    base = parts[: max(keep, 0)]
    if node.module:
        base.append(node.module)
    return ".".join(base)


def imported_modules(source: str, package: str) -> set[str]:
    """Every module (and `module.name` for `from module import name`) imported by `source`."""
    modules: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = resolve_from(node, package)
            modules.add(base)
            modules.update(f"{base}.{alias.name}" for alias in node.names)
    return modules


def banned_in_source(source: str, package: str, banned: frozenset[str]) -> list[str]:
    """Imported modules of `source` that are, or live under, a banned name."""
    return [
        module
        for module in sorted(imported_modules(source, package))
        if any(module == name or module.startswith(f"{name}.") for name in banned)
    ]


def violations(root: Path, banned: frozenset[str]) -> list[str]:
    found: list[str] = []
    for path in sorted(root.rglob("*.py")):
        source = path.read_text(encoding="utf-8")
        for module in banned_in_source(source, module_package(path), banned):
            found.append(f"{path.relative_to(BACKEND).as_posix()} imports {module}")
    return found


# ---------------------------------------------------------------------------
# the checker itself
# ---------------------------------------------------------------------------
def test_nfr3_checker_resolves_absolute_relative_and_from_imports():
    source = (
        "import httpx\n"
        "from app.infra import sqlite_repository\n"
        "from app import api\n"
        "from . import sibling\n"
        "from ..ai import fake_provider\n"
    )
    found = imported_modules(source, "app.domain")
    assert {"httpx", "app.infra", "app.infra.sqlite_repository", "app.api"} <= found
    assert {"app.domain.sibling", "app.ai", "app.ai.fake_provider"} <= found


def test_nfr3_checker_flags_forbidden_imports_and_accepts_allowed_ones():
    source = (
        "from app.infra import sqlite_repository\n"
        "from ..agents import case_writer\n"
        "import fastapi.routing\n"
        "import anyio\n"
        "from contracts.narrative import NarrativeDraft\n"
        "from app.domain.models import CanonicalCase\n"
    )
    found = banned_in_source(source, "app.domain", DOMAIN_BANNED)
    assert found == [
        "app.agents",
        "app.agents.case_writer",
        "app.infra",
        "app.infra.sqlite_repository",
        "fastapi.routing",
    ]
    assert banned_in_source("import app.domain.models\n", "contracts", CONTRACTS_BANNED) == [
        "app.domain.models"
    ]


# ---------------------------------------------------------------------------
# sanity: the slice-1 modules exist (red until T9 and T10 are implemented)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "relative",
    [
        "app/domain/game_service.py",
        "app/infra/system_clock.py",
        "app/api/routes.py",
        "app/api/dto.py",
        "app/api/errors.py",
    ],
)
def test_nfr3_slice1_modules_exist(relative: str):
    assert (BACKEND / relative).is_file(), relative


def test_nfr3_domain_package_is_not_empty():
    assert list((APP / "domain").rglob("*.py"))


# ---------------------------------------------------------------------------
# the rules
# ---------------------------------------------------------------------------
def test_nfr3_domain_does_not_import_other_layers_or_frameworks():
    assert violations(APP / "domain", DOMAIN_BANNED) == []


def test_nfr3_contracts_do_not_import_the_app():
    assert (BACKEND / "contracts").is_dir()
    assert violations(BACKEND / "contracts", CONTRACTS_BANNED) == []


def test_nfr3_api_does_not_import_infra_directly():
    assert (APP / "api").is_dir()
    assert violations(APP / "api", API_BANNED) == []


def test_nfr3_gateway_does_not_import_the_app_when_it_exists():
    roots = [path for path in (BACKEND / "gateway", APP / "gateway") if path.is_dir()]
    if not roots:
        pytest.skip("the gateway does not exist yet (later task)")
    for root in roots:
        assert violations(root, GATEWAY_BANNED) == []
