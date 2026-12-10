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


# ---------------------------------------------------------------------------
# slice 2 (task S2-T9; plan section 1): the API sees the interrogation only through the service
# ---------------------------------------------------------------------------
# Domain modules the API may not import, except the exception types listed for each one.
# `app.domain.interrogation_service` (the service and its exceptions) is not restricted.
API_RESTRICTED = {
    "app.domain.interrogation": frozenset({"InvalidMessage"}),
    "app.domain.reply_policy": frozenset({"ReplyFailed", "ReplyTimeout"}),
    "app.domain.reply_validator": frozenset(),
    "app.domain.lexicon": frozenset(),
}
S2_MODULES = [
    "contracts/suspect.py",
    "app/domain/interrogation.py",
    "app/domain/interrogation_service.py",
    "app/domain/reply_policy.py",
    "app/domain/reply_validator.py",
    "app/agents/suspect_agent.py",
]


def restricted_imports(source: str, package: str) -> list[str]:
    """Names imported from `API_RESTRICTED` modules that are not on their allow list."""
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found += [alias.name for alias in node.names if alias.name in API_RESTRICTED]
        elif isinstance(node, ast.ImportFrom):
            base = resolve_from(node, package)
            if base in API_RESTRICTED:
                allowed = API_RESTRICTED[base]
                found += [f"{base}.{a.name}" for a in node.names if a.name not in allowed]
            elif base == "app.domain":
                found += [
                    f"app.domain.{a.name}"
                    for a in node.names
                    if f"app.domain.{a.name}" in API_RESTRICTED
                ]
    return sorted(found)


def test_s2_nfr3_restricted_import_checker_flags_everything_but_the_allowed_names():
    source = (
        "from app.domain.interrogation import InvalidMessage, Turn\n"
        "from app.domain.interrogation_service import InterrogationService, SuspectNotFound\n"
        "from app.domain.reply_policy import ReplyFailed, ReplyPolicy\n"
        "from app.domain import reply_validator, game_service\n"
        "import app.domain.lexicon\n"
        "from ..domain.interrogation import SuspectContext\n"
    )
    assert restricted_imports(source, "app.api") == [
        "app.domain.interrogation.SuspectContext",
        "app.domain.interrogation.Turn",
        "app.domain.lexicon",
        "app.domain.reply_policy.ReplyPolicy",
        "app.domain.reply_validator",
    ]
    clean = (
        "from app.domain.interrogation import InvalidMessage\n"
        "from app.domain.interrogation_service import InterrogationService\n"
        "from app.domain.reply_policy import ReplyFailed, ReplyTimeout\n"
    )
    assert restricted_imports(clean, "app.api") == []


@pytest.mark.parametrize("relative", S2_MODULES)
def test_s2_nfr3_slice2_modules_exist(relative: str):
    assert (BACKEND / relative).is_file(), relative


def test_s2_nfr3_the_suspect_contract_does_not_import_the_app():
    path = BACKEND / "contracts" / "suspect.py"
    assert path.is_file()
    source = path.read_text(encoding="utf-8")
    assert banned_in_source(source, "contracts", CONTRACTS_BANNED) == []
    assert banned_in_source(source, "contracts", frozenset({"gateway", "app.gateway"})) == []


def test_s2_nfr3_api_imports_only_the_service_and_exception_types_of_the_interrogation():
    paths = sorted((APP / "api").rglob("*.py"))
    assert paths
    found: list[str] = []
    for path in paths:
        source = path.read_text(encoding="utf-8")
        for name in restricted_imports(source, module_package(path)):
            found.append(f"{path.relative_to(BACKEND).as_posix()} imports {name}")
    assert found == []


def test_s2_nfr3_api_routes_use_the_interrogation_service_and_never_the_infra():
    routes = (APP / "api" / "routes.py").read_text(encoding="utf-8")
    assert "app.domain.interrogation_service" in imported_modules(routes, "app.api")
    assert violations(APP / "api", API_BANNED) == []


# ---------------------------------------------------------------------------
# slice 3 (task S3-T5; plan sections 0 and 1, decision P-5)
# ---------------------------------------------------------------------------
# Domain modules of the accusation the API may not import, except the names listed for each one.
# `app.domain.accusation_service` (the service and its exceptions) is not restricted.
S3_API_RESTRICTED = {
    "app.domain.accusation": frozenset(
        {"AccusationInput", "InvalidAccusation", "GameClosed", "GameNotClosed"}
    ),
    "app.domain.scoring": frozenset(),
    "app.domain.revelation": frozenset({"InconsistentCaseData"}),
    "app.domain.feedback_validator": frozenset(),
    "app.domain.feedback_policy": frozenset(),
}
S3_MODULES = [
    "app/domain/accusation.py",
    "app/domain/scoring.py",
    "app/domain/revelation.py",
    "app/domain/accusation_service.py",
]
ACCUSATION_SERVICE = "app/domain/accusation_service.py"
# P-5: the solution reaches the Evaluator only inside the closing flow of `AccusationService`.
SOLUTION_FLOW_NAMES = frozenset({"load_evaluation_basis", "build_evaluator_input"})
FEEDBACK_WRITER = "FeedbackWriter"
FEEDBACK_WRITER_HOMES = frozenset({"app/domain/ports.py", ACCUSATION_SERVICE})
PRODUCTION_ROOTS = (APP, BACKEND / "gateway", BACKEND / "contracts")


def restricted_imports_of(
    source: str, package: str, restricted: dict[str, frozenset[str]]
) -> list[str]:
    """Names imported from the `restricted` modules that are not on their allow list."""
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found += [alias.name for alias in node.names if alias.name in restricted]
        elif isinstance(node, ast.ImportFrom):
            base = resolve_from(node, package)
            if base in restricted:
                allowed = restricted[base]
                found += [f"{base}.{a.name}" for a in node.names if a.name not in allowed]
            elif base == "app.domain":
                found += [
                    f"app.domain.{a.name}"
                    for a in node.names
                    if f"app.domain.{a.name}" in restricted
                ]
    return sorted(found)


def referenced_names(source: str, names: frozenset[str], *, strings: bool = False) -> set[str]:
    """Names that `source` uses: called, passed as a value, accessed as an attribute or imported.

    A definition (`def name`, `class name`) is not a use. With `strings`, a string constant that
    is exactly one of the names (for example in `__all__` or a quoted annotation) counts too.
    """
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Name) and node.id in names:
            found.add(node.id)
        elif isinstance(node, ast.Attribute) and node.attr in names:
            found.add(node.attr)
        elif isinstance(node, ast.alias) and node.name.rsplit(".", 1)[-1] in names:
            found.add(node.name.rsplit(".", 1)[-1])
        elif strings and isinstance(node, ast.Constant) and node.value in names:
            found.add(str(node.value))
    return found


def production_files() -> list[Path]:
    files: list[Path] = []
    for root in PRODUCTION_ROOTS:
        if root.is_dir():
            files += sorted(root.rglob("*.py"))
    return files


def test_s3_nfr3_restricted_import_checker_flags_everything_but_the_allowed_names():
    source = (
        "from app.domain.accusation import AccusationInput, EvaluationBasis, GameClosed\n"
        "from app.domain.accusation_service import AccusationService, GameClosed\n"
        "from app.domain.scoring import Evaluation\n"
        "from app.domain.revelation import InconsistentCaseData, reveal\n"
        "from app.domain import feedback_policy, game_service\n"
        "import app.domain.feedback_validator\n"
        "from ..domain.accusation import BasisSuspect\n"
    )
    assert restricted_imports_of(source, "app.api", S3_API_RESTRICTED) == [
        "app.domain.accusation.BasisSuspect",
        "app.domain.accusation.EvaluationBasis",
        "app.domain.feedback_policy",
        "app.domain.feedback_validator",
        "app.domain.revelation.reveal",
        "app.domain.scoring.Evaluation",
    ]
    clean = (
        "from app.domain.accusation import AccusationInput, InvalidAccusation\n"
        "from app.domain.accusation_service import AccusationService\n"
    )
    assert restricted_imports_of(clean, "app.api", S3_API_RESTRICTED) == []


def test_s3_p5_checker_sees_calls_values_attributes_and_imports_but_not_definitions():
    source = (
        "from app.domain.accusation import build_evaluator_input\n"
        "def load_evaluation_basis(self):\n"
        "    return 'load_evaluation_basis'\n"
        "class FeedbackWriter:\n"
        "    pass\n"
        "def f(repo):\n"
        "    repo.load_evaluation_basis(1)\n"
        "    return run_sync(repo.load_evaluation_basis, 1)\n"
    )
    assert referenced_names(source, SOLUTION_FLOW_NAMES) == {
        "build_evaluator_input",
        "load_evaluation_basis",
    }
    assert referenced_names(source, frozenset({FEEDBACK_WRITER})) == set()
    mention = "from app.domain.ports import FeedbackWriter\nx: 'FeedbackWriter'\n__all__ = []\n"
    assert referenced_names(mention, frozenset({FEEDBACK_WRITER})) == {FEEDBACK_WRITER}
    quoted = "x: 'FeedbackWriter' = None\n"
    assert referenced_names(quoted, frozenset({FEEDBACK_WRITER})) == set()
    writer = frozenset({FEEDBACK_WRITER})
    assert referenced_names(quoted, writer, strings=True) == {FEEDBACK_WRITER}
    assert referenced_names("import m.FeedbackWriter\n", frozenset({FEEDBACK_WRITER})) == {
        FEEDBACK_WRITER
    }


@pytest.mark.parametrize("relative", S3_MODULES)
def test_s3_nfr3_slice3_modules_exist(relative: str):
    assert (BACKEND / relative).is_file(), relative


def test_s3_nfr3_api_imports_only_the_service_and_exception_types_of_the_accusation():
    paths = sorted((APP / "api").rglob("*.py"))
    assert paths
    found: list[str] = []
    for path in paths:
        source = path.read_text(encoding="utf-8")
        for name in restricted_imports_of(source, module_package(path), S3_API_RESTRICTED):
            found.append(f"{path.relative_to(BACKEND).as_posix()} imports {name}")
    assert found == []


def test_s3_nfr3_api_routes_use_the_accusation_service_and_never_the_infra():
    routes = (APP / "api" / "routes.py").read_text(encoding="utf-8")
    assert "app.domain.accusation_service" in imported_modules(routes, "app.api")
    assert violations(APP / "api", API_BANNED) == []


def test_s3_p5_only_the_accusation_service_uses_the_solution_loader_and_the_evaluator_input():
    offenders: list[str] = []
    for path in production_files():
        relative = path.relative_to(BACKEND).as_posix()
        if relative == ACCUSATION_SERVICE:
            continue
        used = referenced_names(path.read_text(encoding="utf-8"), SOLUTION_FLOW_NAMES)
        offenders += [f"{relative} uses {name}" for name in sorted(used)]
    assert offenders == []


def test_s3_p5_only_the_ports_and_the_accusation_service_mention_the_feedback_writer():
    offenders: list[str] = []
    for path in production_files():
        relative = path.relative_to(BACKEND).as_posix()
        if relative in FEEDBACK_WRITER_HOMES:
            continue
        source = path.read_text(encoding="utf-8")
        if referenced_names(source, frozenset({FEEDBACK_WRITER}), strings=True):
            offenders.append(f"{relative} mentions {FEEDBACK_WRITER}")
    assert offenders == []


def test_s3_p5_the_accusation_service_reads_the_solution_only_through_the_loader():
    path = BACKEND / ACCUSATION_SERVICE
    assert path.is_file()
    used = referenced_names(path.read_text(encoding="utf-8"), SOLUTION_FLOW_NAMES)
    assert "load_evaluation_basis" in used  # not vacuous: the one allowed caller really calls it


# ---------------------------------------------------------------------------
# slice 4 (task S4-T6): the new domain modules stay free of infra, agents, API, SQLite, AI and MCP
# ---------------------------------------------------------------------------
S4_DOMAIN_MODULES = [
    "app/domain/levels.py",
    "app/domain/notes.py",
    "app/domain/note_service.py",
    "app/domain/hints.py",
    "app/domain/hint_service.py",
]
S4_DOMAIN_BANNED = DOMAIN_BANNED | frozenset({"sqlite3"})


def test_s4_nfr3_checker_flags_sqlite3_and_the_other_banned_modules():
    source = (
        "import sqlite3\n"
        "from app.infra import sqlite_repository\n"
        "from app.agents import suspect_agent\n"
        "from app.api import routes\n"
        "import httpx\n"
        "from app.ai import provider\n"
        "import mcp\n"
        "from app.domain.models import CanonicalCase\n"
    )
    found = banned_in_source(source, "app.domain", S4_DOMAIN_BANNED)
    assert {"sqlite3", "app.infra", "app.agents", "app.api", "httpx", "app.ai", "mcp"} <= set(found)
    assert "app.domain.models" not in found


@pytest.mark.parametrize("relative", S4_DOMAIN_MODULES)
def test_s4_nfr3_slice4_domain_modules_exist(relative: str):
    assert (BACKEND / relative).is_file(), relative


@pytest.mark.parametrize("relative", S4_DOMAIN_MODULES)
def test_s4_nfr3_slice4_domain_modules_do_not_import_other_layers_or_drivers(relative: str):
    path = BACKEND / relative
    assert path.is_file(), relative  # not vacuous: the module must exist to be checked
    source = path.read_text(encoding="utf-8")
    assert banned_in_source(source, module_package(path), S4_DOMAIN_BANNED) == []
