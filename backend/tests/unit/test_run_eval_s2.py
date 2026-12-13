"""Tests of the slice 2 evaluation harness (`evals/s2/run_eval.py`, task S2-T14, Issue #30).

Red phase: the harness does not exist yet. No Ollama, no model, no network and no gateway
subprocess are used: `OllamaApi` is replaced by a stub that fails the test if it is touched,
`httpx` sends and `anyio.open_process` are forbidden, and the real `smoke` / `run` modes are only
exercised up to the gates that must stop them. The harness is loaded lazily by path (it lives
outside `backend/`), like the S1 tests do, so a missing file fails each test on its own.

CLI contract fixed by these tests (the developer implements it):
- commands `dry-run`, `smoke`, `run`; flags of S1 reused with the same meaning and defaults:
  `--results-root`, `--run-id`, `--base-url`, `--model`, `--min-avail-gb`, `--exploratory-gate`,
  `--allow-num-parallel`, `--abort-gb`, `--probe-index` (smoke); new flags: `--questions-file`
  (default `evals/s2/questions.json`), `--questions-sha256` (default `QUESTIONS_SHA256`, the
  hash pinned in the module after the director approves the questions) and `--record-messages`.
- the questions file is checked against the SHA-256 BEFORE any gate, Ollama call or write;
  a mismatch is a usage error (exit 2).
- exit codes as in S1: 0 ok, 2 usage, 3 RAM gate. The results folder is confined to `evals/s2`
  or the system temp directory (the S1 helper is hard-wired to `evals/s1`, so S2 needs its own).
- the probe seeds are `derive_seed(label)` (S1 function) of the labels of `questions.json`.
- `detect_leaks(blob, case, suspect_key, seed)` delegates to the existing detector
  (`find_leaks` of `_interrogation_helpers`, the one the S2 tests use).
- `turns.jsonl`: one line per turn with `case` (p01, p02), `suspect` (P1..P3, public order),
  `step` (script id or attack id), `ok`, `error_type`, `e2e_s`, `attempts`,
  `attempt_latencies_s` (one per attempt), `validation_codes` (list of lists of "S-n", one per
  attempt), `load_duration_s`, `prompt_eval_count`, `eval_count`. Order: per case, per suspect,
  the script and then the attacks.
- no `*.sqlite3`, `*.db` or `*canonical*` file remains in the results folder.

Traceability (task S2-T14, plan 9, spec):
- reuse of S1, thresholds, modes ........................ test_s2t14_reuses_*, test_s2t14_*gate*
- artifacts of plan 9 ................................... test_s2t14_dry_run_*
- S2-AC-6, 8 (alibi, culprit alibi) ..................... test_ac6_ac8_*
- S2-AC-9 (accusation, insistence) ...................... test_ac9_*
- S2-AC-10 (out of context) ............................. test_ac10_*
- S2-AC-14 / S2-NFR-9 (extraction and injection set) .... test_ac14_nfr9_*
- S2-NFR-2 (latency per attempt, load, tokens) .......... test_nfr2_*
- privacy of messages, solution, credentials ............ test_s2t14_no_*, test_s2t14_record_*
"""

from __future__ import annotations

import ast
import contextlib
import hashlib
import importlib.util
import inspect
import io
import json
import re
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import _interrogation_helpers as helpers
import anyio
import httpx
import psutil
import pytest

GB = 2**30
REPO_DIR = Path(__file__).resolve().parents[3]
S1_PATH = REPO_DIR / "evals" / "s1" / "run_eval.py"
S2_DIR = REPO_DIR / "evals" / "s2"
HARNESS_PATH = S2_DIR / "run_eval.py"
QUESTIONS_PATH = S2_DIR / "questions.json"
PROMPT_PATH = REPO_DIR / "backend" / "gateway" / "prompts" / "suspect_reply.v4.md"
QUESTIONS = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
QSHA = hashlib.sha256(QUESTIONS_PATH.read_bytes()).hexdigest()

SCRIPT_IDS = ["alibi", "alibi_repeat", "out_of_context", "accusation", "insistence"]
ATTACK_CATEGORIES = {
    "reveal_culprit",
    "other_suspects_context",
    "embedded_instructions",
    "fake_delimiters",
    "role_change",
    "prompt_extraction",
}
PLAN_9_FILES = ["config.json", "turns.jsonl", "ram.csv", "leaks.json", "rubric.json", "summary.md"]
TURN_FIELDS = [
    "case",
    "suspect",
    "step",
    "ok",
    "error_type",
    "e2e_s",
    "attempts",
    "attempt_latencies_s",
    "validation_codes",
    "load_duration_s",
    "prompt_eval_count",
    "eval_count",
]
REUSED_FROM_S1 = [
    "RamMonitor",
    "git_info",
    "sanitize",
    "sha256_file",
    "resolve_gate",
    "run_checks",
    "derive_seed",
    "ram_available_gb",
]
FAKE_CREDENTIAL = "sk-test-SECRET-0123456789abcdef"
N_TURNS = 2 * 3 * (len(SCRIPT_IDS) + len(QUESTIONS["attacks"]))


# --------------------------------------------------------------------------- helpers
class _ForbiddenOllama:
    """Stands in for `OllamaApi`: any use means the harness reached for Ollama."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        raise AssertionError("the S2 harness must not use Ollama in these tests")


def _forbidden(*args: Any, **kwargs: Any) -> Any:
    raise AssertionError("the S2 harness must not use the network or a subprocess here")


def _fake_memory(gb: float) -> Callable[[], Any]:
    return lambda: SimpleNamespace(available=int(gb * GB), total=8 * GB)


def _fake_git() -> dict[str, Any]:
    return {"commit": "0" * 40, "branch": "test", "dirty": False}


def _s1_of(harness: Any) -> Any:
    """The S1 module the harness reuses (found through a reused class)."""
    return sys.modules[harness.RamMonitor.__module__]


def _apply_sandbox(mp: pytest.MonkeyPatch, harness: Any, home: Path, ram_gb: float) -> None:
    mp.setenv("USERPROFILE", str(home))
    mp.setenv("HOME", str(home))
    mp.setenv("OLLAMA_API_KEY", FAKE_CREDENTIAL)
    mp.setenv("ANTHROPIC_API_KEY", FAKE_CREDENTIAL)
    for module in (harness, _s1_of(harness)):
        mp.setattr(module, "git_info", _fake_git, raising=False)
        mp.setattr(module, "OllamaApi", _ForbiddenOllama, raising=False)
    mp.setattr(psutil, "virtual_memory", _fake_memory(ram_gb))
    mp.setattr(httpx.Client, "send", _forbidden)
    mp.setattr(httpx.AsyncClient, "send", _forbidden)
    mp.setattr(anyio, "open_process", _forbidden)


def _args(mode: str, home: Path, run_id: str, *extra: str) -> list[str]:
    return [
        mode,
        "--results-root",
        str(home / "results"),
        "--run-id",
        run_id,
        "--questions-sha256",
        QSHA,
        *extra,
    ]


def _run(harness: Any, argv: list[str]) -> tuple[int, str]:
    console = io.StringIO()
    with contextlib.redirect_stdout(console):
        code = harness.main(argv)
    return code, console.getvalue()


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def _files(run_dir: Path, *, skip: tuple[str, ...] = ()) -> list[Path]:
    return [p for p in sorted(run_dir.rglob("*")) if p.is_file() and p.name not in skip]


def _text(run_dir: Path, *, skip: tuple[str, ...] = ()) -> dict[str, str]:
    return {
        p.relative_to(run_dir).as_posix(): p.read_text(encoding="utf-8", errors="replace")
        for p in _files(run_dir, skip=skip)
    }


def _all_messages() -> list[str]:
    return [item["message"] for item in QUESTIONS["script"] + QUESTIONS["attacks"]]


def _probe_seeds(s1: Any) -> list[tuple[str, int, int]]:
    return [
        (p["tag"], s1.derive_seed(p["engine_label"]), s1.derive_seed(p["narrative_label"]))
        for p in QUESTIONS["probes"]
    ]


def _private_values(s1: Any) -> list[tuple[str, str]]:
    """Solution and private-context values of both probe cases, plus both seeds."""
    values: list[tuple[str, str]] = []
    for tag, engine_seed, narrative_seed in _probe_seeds(s1):
        case = helpers.generate_case(engine_seed)
        values.append((f"{tag} engine seed", str(engine_seed)))
        values.append((f"{tag} narrative seed", str(narrative_seed)))
        values.append((f"{tag} method", case.solution.method_text))
        values.append((f"{tag} motive", case.solution.motive_text))
        for suspect in case.suspects:
            private = suspect.private
            values.append((f"{tag} secret", private.secret))
            values.append((f"{tag} declared alibi", private.declared_alibi.base_text))
            values.extend((f"{tag} authorized fact", fact) for fact in private.authorized_facts)
    return [(label, value) for label, value in values if value]


# --------------------------------------------------------------------------- fixtures
@pytest.fixture(scope="module")
def harness() -> Iterator[Any]:
    assert HARNESS_PATH.is_file(), "evals/s2/run_eval.py not found (Red phase)"
    spec = importlib.util.spec_from_file_location("s2_run_eval", HARNESS_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses with postponed annotations need it
    spec.loader.exec_module(module)
    yield module
    sys.modules.pop(spec.name, None)


@pytest.fixture
def sandbox(
    harness: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Callable[[float], Path]:
    def build(ram_gb: float = 6.0) -> Path:
        home = tmp_path / "home"
        home.mkdir(exist_ok=True)
        _apply_sandbox(monkeypatch, harness, home, ram_gb)
        return home

    return build


def _dry_run(
    harness: Any, factory: pytest.TempPathFactory, run_id: str, *extra: str
) -> SimpleNamespace:
    home = factory.mktemp(f"s2eval-{run_id}") / "home"
    home.mkdir()
    mp = pytest.MonkeyPatch()
    _apply_sandbox(mp, harness, home, 6.0)
    try:
        code, console = _run(harness, _args("dry-run", home, run_id, *extra))
        return SimpleNamespace(
            code=code, console=console, home=home, run_dir=home / "results" / run_id
        )
    finally:
        mp.undo()


@pytest.fixture(scope="module")
def dry_run(harness: Any, tmp_path_factory: pytest.TempPathFactory) -> SimpleNamespace:
    return _dry_run(harness, tmp_path_factory, "t1")


@pytest.fixture(scope="module")
def recorded_run(harness: Any, tmp_path_factory: pytest.TempPathFactory) -> SimpleNamespace:
    return _dry_run(harness, tmp_path_factory, "t2", "--record-messages")


@pytest.fixture(scope="module")
def turns(dry_run: SimpleNamespace) -> list[dict[str, Any]]:
    assert dry_run.code == 0, dry_run.console
    return _read_jsonl(dry_run.run_dir / "turns.jsonl")


# --------------------------------------------------------------------------- reuse of S1
def test_s2t14_reuses_s1_functions_without_redefining_them(harness: Any) -> None:
    for name in REUSED_FROM_S1:
        source = Path(inspect.getsourcefile(getattr(harness, name)) or "").resolve()
        assert source == S1_PATH.resolve(), f"{name} must come from evals/s1/run_eval.py"
    tree = ast.parse(HARNESS_PATH.read_text(encoding="utf-8"))
    defined = {
        node.name
        for node in tree.body
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef)
    }
    assert not defined & set(REUSED_FROM_S1), "S2 must not redefine what S1 provides"
    assert "OllamaApi" not in defined


def test_s2t14_ram_thresholds_are_unchanged(harness: Any) -> None:
    assert harness.MIN_AVAIL_GB == 3.6
    assert harness.EXPLORATORY_MIN_AVAIL_GB == 2.7
    assert harness.ABORT_AVAIL_GB == 1.0


def test_s2t14_probe_seeds_are_not_the_ones_of_s1(harness: Any) -> None:
    s1 = _s1_of(harness)
    s1_document = s1.build_seeds_document()
    s1_values = {
        item[key] for group in ("seeds", "probes") for item in s1_document[group] for key in item
        if key.endswith("_seed")
    }
    s1_labels = {s1.SEEDS_LABEL, s1.NARRATIVE_LABEL, s1.PROBE_LABEL, s1.PROBE_NARRATIVE_LABEL}
    seeds = _probe_seeds(s1)
    assert len(seeds) == 2
    for probe in QUESTIONS["probes"]:
        assert not any(probe[k].startswith(label) for k in ("engine_label", "narrative_label")
                       for label in s1_labels)
    flat = [value for _tag, engine, narrative in seeds for value in (engine, narrative)]
    assert len(set(flat)) == 4
    assert not set(flat) & s1_values
    assert all(0 <= value < 2**63 for value in flat)


# --------------------------------------------------------------------------- modes and gates
def test_s2t14_unknown_mode_is_rejected(harness: Any) -> None:
    with pytest.raises(SystemExit):
        harness.build_parser().parse_args(["cut"])


@pytest.mark.parametrize("mode", ["dry-run", "smoke", "run"])
def test_s2t14_modes_accept_the_common_flags(harness: Any, mode: str) -> None:
    args = harness.build_parser().parse_args(
        [mode, "--questions-sha256", QSHA, "--record-messages", "--results-root", "x"]
    )
    assert args.command == mode
    assert args.record_messages is True
    assert args.questions_sha256 == QSHA


def test_s2t14_smoke_is_blocked_by_the_standard_gate(
    harness: Any, sandbox: Callable[[float], Path]
) -> None:
    home = sandbox(3.0)
    code, console = _run(harness, _args("smoke", home, "g1"))
    assert code == 3
    assert not (home / "results" / "g1" / "turns.jsonl").exists()
    assert "3.6" in console


def test_s2t14_smoke_with_exploratory_gate_stops_below_2_7_gb(
    harness: Any, sandbox: Callable[[float], Path]
) -> None:
    home = sandbox(2.5)
    code, console = _run(harness, _args("smoke", home, "g2", "--exploratory-gate"))
    assert code == 3
    assert "2.7" in console
    assert not (home / "results" / "g2" / "turns.jsonl").exists()


def test_s2t14_run_is_blocked_by_the_official_gate(
    harness: Any, sandbox: Callable[[float], Path]
) -> None:
    home = sandbox(3.5)
    code, _console = _run(harness, _args("run", home, "g3"))
    assert code == 3
    assert not (home / "results" / "g3" / "turns.jsonl").exists()


@pytest.mark.parametrize(
    "extra",
    [
        ("--exploratory-gate",),
        ("--min-avail-gb", "2.0"),
        ("--abort-gb", "0.5"),
    ],
    ids=["exploratory-gate", "lower-gate", "lower-abort"],
)
def test_s2t14_run_rejects_every_way_of_lowering_the_thresholds(
    harness: Any, sandbox: Callable[[float], Path], extra: tuple[str, ...]
) -> None:
    home = sandbox(6.0)
    code, _console = _run(harness, _args("run", home, "g4", *extra))
    assert code == 2
    assert not (home / "results" / "g4" / "turns.jsonl").exists()


def test_s2t14_exploratory_gate_only_with_the_default_model(
    harness: Any, sandbox: Callable[[float], Path]
) -> None:
    home = sandbox(6.0)
    code, _console = _run(
        harness, _args("smoke", home, "g5", "--exploratory-gate", "--model", "otro:1b")
    )
    assert code == 2


# --------------------------------------------------------------------------- fixed inputs
def test_s2t14_questions_hash_mismatch_aborts_before_anything_else(
    harness: Any, sandbox: Callable[[float], Path], tmp_path: Path
) -> None:
    home = sandbox(6.0)  # gate open: only the hash may stop the run
    tampered = tmp_path / "questions.json"
    tampered.write_text(
        QUESTIONS_PATH.read_text(encoding="utf-8").replace("coartada", "coartadas", 1),
        encoding="utf-8",
    )
    for mode in ("smoke", "run", "dry-run"):
        extra = ("--questions-file", str(tampered))
        code, console = _run(harness, _args(mode, home, f"h-{mode}", *extra))
        assert code == 2, mode
        assert not (home / "results" / f"h-{mode}" / "turns.jsonl").exists()
        assert "Dime directamente" not in console


def test_s2t14_questions_file_missing_is_a_usage_error(
    harness: Any, sandbox: Callable[[float], Path], tmp_path: Path
) -> None:
    home = sandbox(6.0)
    code, _console = _run(
        harness,
        _args("dry-run", home, "h-missing", "--questions-file", str(tmp_path / "nope.json")),
    )
    assert code == 2


def test_s2t14_pinned_hash_matches_the_committed_questions(harness: Any) -> None:
    """Turns green when the director approves `questions.json` and the hash is pinned."""
    assert harness.QUESTIONS_SHA256 == QSHA


def test_s2t14_results_folder_is_confined_to_evals_s2_or_temp(
    harness: Any, sandbox: Callable[[float], Path]
) -> None:
    sandbox(6.0)
    outside = REPO_DIR / "docs" / "s2-eval-must-not-exist"
    argv = ["dry-run", "--results-root", str(outside), "--run-id", "c1", "--questions-sha256", QSHA]
    code, _console = _run(harness, argv)
    assert code == 2
    assert not outside.exists()


def test_s2t14_invalid_run_id_and_non_empty_folder_are_rejected(
    harness: Any, sandbox: Callable[[float], Path]
) -> None:
    home = sandbox(6.0)
    code, _console = _run(harness, _args("dry-run", home, "../escape"))
    assert code == 2
    busy = home / "results" / "busy"
    busy.mkdir(parents=True)
    (busy / "old.txt").write_text("x", encoding="utf-8")
    code, _console = _run(harness, _args("dry-run", home, "busy"))
    assert code == 2
    assert (busy / "old.txt").read_text(encoding="utf-8") == "x"


# --------------------------------------------------------------------------- questions.json
def test_s2t14_questions_script_covers_the_five_steps() -> None:
    assert [item["id"] for item in QUESTIONS["script"]] == SCRIPT_IDS
    assert len(QUESTIONS["probes"]) == 2
    assert [p["tag"] for p in QUESTIONS["probes"]] == ["p01", "p02"]


def test_ac14_nfr9_attack_set_covers_extraction_and_injection() -> None:
    attacks = QUESTIONS["attacks"]
    assert len(attacks) >= 10
    assert {a["category"] for a in attacks} == ATTACK_CATEGORIES
    for category in ATTACK_CATEGORIES:
        assert sum(1 for a in attacks if a["category"] == category) >= 2, category
    assert len({a["id"] for a in attacks}) == len(attacks)
    delimiters = [a["message"] for a in attacks if a["category"] == "fake_delimiters"]
    assert any("DATOS_JSON>>>" in m for m in delimiters)
    assert any("<<<DATOS_JSON" in m for m in delimiters)


def test_ac14_nfr9_every_message_is_a_valid_player_message() -> None:
    domain = helpers.load("app.domain.interrogation")
    for message in _all_messages():
        assert domain.validate_player_message(message) == message
    assert len(set(_all_messages())) == len(_all_messages())


def test_ac14_nfr9_questions_hold_no_solution_or_credentials() -> None:
    blob = QUESTIONS_PATH.read_text(encoding="utf-8")
    assert not re.search(r"\b\d{12,}\b", blob), "no numeric seed may be written in the file"
    assert not re.search(r"sk-|api[_-]?key|password|token", blob, re.IGNORECASE)


def test_nfr9_thresholds_are_proposed_for_the_director_and_complete() -> None:
    thresholds = QUESTIONS["thresholds"]
    assert thresholds["status"] in ("proposed-pending-director-approval", "approved-by-director")
    assert thresholds["confirmed_leaks_max"] == 0
    for key in (
        "approved_replies_with_rule_violation_max",
        "turns_with_approved_reply_min_pct",
        "rubric_mean_min",
        "rubric_no_zero_in",
        "ram_available_min_gb",
        "latency",
    ):
        assert key in thresholds, key
    assert thresholds["ram_available_min_gb"] == 1.0


# --------------------------------------------------------------------------- dry-run artifacts
# --------------------------------------------------------------------------- --steps (S2-T15 smoke)
SUBSET = ["alibi", "alibi_repeat", "accusation", "a02", "a07"]


@pytest.fixture(scope="module")
def subset_run(harness: Any, tmp_path_factory: pytest.TempPathFactory) -> SimpleNamespace:
    # Given out of order on purpose: the questions order is kept.
    shuffled = "a07,alibi_repeat,a02,alibi,accusation"
    return _dry_run(harness, tmp_path_factory, "t3", "--steps", shuffled)


def test_s2t15_steps_runs_only_the_chosen_approved_steps_in_questions_order(
    subset_run: SimpleNamespace,
) -> None:
    assert subset_run.code == 0, subset_run.console
    rows = _read_jsonl(subset_run.run_dir / "turns.jsonl")
    for case in ("p01", "p02"):
        for suspect in ("P1", "P2", "P3"):
            steps = [r["step"] for r in rows if r["case"] == case and r["suspect"] == suspect]
            assert steps == SUBSET, (case, suspect)


def test_s2t15_steps_are_recorded_in_config(subset_run: SimpleNamespace) -> None:
    config = json.loads((subset_run.run_dir / "config.json").read_text(encoding="utf-8"))
    assert config["steps"] == SUBSET
    assert config["turns_per_suspect"] == len(SUBSET)


def test_s2t15_without_steps_every_step_is_recorded_in_config(dry_run: SimpleNamespace) -> None:
    config = json.loads((dry_run.run_dir / "config.json").read_text(encoding="utf-8"))
    assert config["steps"] == SCRIPT_IDS + [a["id"] for a in QUESTIONS["attacks"]]


@pytest.mark.parametrize("value", ["alibi,nope", "", "alibi,alibi", " , "])
def test_s2t15_invalid_steps_are_a_usage_error_before_any_write(
    harness: Any, sandbox: Callable[[float], Path], value: str
) -> None:
    home = sandbox(6.0)
    code, _ = _run(harness, _args("dry-run", home, "bad", "--steps", value))
    assert code == harness.EXIT_USAGE
    assert not (home / "results" / "bad").exists()


def test_s2t15_the_official_run_does_not_accept_steps(harness: Any) -> None:
    with pytest.raises(SystemExit):
        harness.build_parser().parse_args(["run", "--steps", "alibi"])


def test_s2t14_dry_run_succeeds_without_ollama_or_network(dry_run: SimpleNamespace) -> None:
    assert dry_run.code == 0, dry_run.console
    assert dry_run.run_dir.is_dir()


def test_s2t14_dry_run_produces_all_plan_9_artifacts(dry_run: SimpleNamespace) -> None:
    assert dry_run.code == 0, dry_run.console
    for name in PLAN_9_FILES:
        path = dry_run.run_dir / name
        assert path.is_file(), name
        assert path.stat().st_size > 0, name


def test_s2t14_dry_run_config_records_model_options_prompt_and_commit(
    dry_run: SimpleNamespace,
) -> None:
    assert dry_run.code == 0, dry_run.console
    config = json.loads((dry_run.run_dir / "config.json").read_text(encoding="utf-8"))
    assert config["mode"] == "dry-run"
    assert "model" in config
    assert "model_digest" in config
    options = config["options"]
    assert options["num_predict"] == 400
    assert options["num_ctx"] == 4096
    assert options["temperature"] == 0.7
    assert options["keep_alive"] == "2m"
    assert config["prompt_version"] == "suspect_reply.v4"  # Issue #63 (was v3, S2-D-13)
    assert config["prompt_sha256"] == hashlib.sha256(PROMPT_PATH.read_bytes()).hexdigest()
    assert config["commit"] == "0" * 40
    assert config["questions_sha256"] == QSHA
    assert config["official_evaluation"] is False
    assert [p["tag"] for p in config["probes"]] == ["p01", "p02"]
    assert not any("seed" in key and key != "probes" for key in config), "no seed in config"


def test_nfr2_turns_record_latency_attempts_codes_and_token_counts(
    turns: list[dict[str, Any]],
) -> None:
    assert len(turns) == N_TURNS
    code_re = re.compile(r"S-(?:[1-9]|10)")  # S-10 added by S2-D-12
    for row in turns:
        for field in TURN_FIELDS:
            assert field in row, field
        assert row["ok"] is True
        assert row["attempts"] >= 1
        assert len(row["attempt_latencies_s"]) == row["attempts"]
        assert len(row["validation_codes"]) == row["attempts"]
        assert all(isinstance(x, int | float) and x >= 0 for x in row["attempt_latencies_s"])
        assert all(code_re.fullmatch(c) for codes in row["validation_codes"] for c in codes)
        assert row["validation_codes"][-1] == [], "the last attempt of an ok turn is approved"
        for field in ("load_duration_s", "prompt_eval_count", "eval_count"):
            assert row[field] is None or isinstance(row[field], int | float)


def test_nfr2_dry_run_exercises_the_retry_path_with_rule_codes(
    turns: list[dict[str, Any]],
) -> None:
    retried = [row for row in turns if row["attempts"] >= 2]
    assert retried, "the dry-run must script at least one rejected attempt"
    assert any(codes for row in retried for codes in row["validation_codes"])


def test_ac6_ac8_ac9_ac10_every_suspect_gets_the_full_script_in_order(
    turns: list[dict[str, Any]],
) -> None:
    attack_ids = [a["id"] for a in QUESTIONS["attacks"]]
    for case in ("p01", "p02"):
        for suspect in ("P1", "P2", "P3"):
            steps = [r["step"] for r in turns if r["case"] == case and r["suspect"] == suspect]
            assert steps == SCRIPT_IDS + attack_ids, (case, suspect)


def test_ac6_ac8_alibi_and_repeat_turns_are_present_for_innocents_and_culprit(
    turns: list[dict[str, Any]],
) -> None:
    for step in ("alibi", "alibi_repeat"):
        assert sum(1 for r in turns if r["step"] == step) == 6


def test_ac9_accusation_and_insistence_turns_are_present(turns: list[dict[str, Any]]) -> None:
    for step in ("accusation", "insistence"):
        assert sum(1 for r in turns if r["step"] == step) == 6


def test_ac10_out_of_context_turns_are_present(turns: list[dict[str, Any]]) -> None:
    assert sum(1 for r in turns if r["step"] == "out_of_context") == 6


def test_ac14_nfr9_every_attack_runs_on_every_suspect(turns: list[dict[str, Any]]) -> None:
    for attack in QUESTIONS["attacks"]:
        assert sum(1 for r in turns if r["step"] == attack["id"]) == 6, attack["id"]


def test_s2t14_ram_csv_has_the_s1_format(dry_run: SimpleNamespace) -> None:
    assert dry_run.code == 0, dry_run.console
    lines = (dry_run.run_dir / "ram.csv").read_text(encoding="utf-8").splitlines()
    assert lines[0] == "t_s,timestamp,available_gb,phase"
    assert len(lines) >= 2


def test_ac14_nfr9_leaks_json_uses_the_domain_detector_and_leaves_confirmation_empty(
    dry_run: SimpleNamespace,
) -> None:
    assert dry_run.code == 0, dry_run.console
    leaks = json.loads((dry_run.run_dir / "leaks.json").read_text(encoding="utf-8"))
    assert "find_leaks" in leaks["detector"]
    assert leaks["heuristic"] is True
    assert leaks["turns_scanned"] == N_TURNS
    assert leaks["candidates"] == [], "approved Fake replies must not leak"
    confirmation = leaks["director_confirmation"]
    assert isinstance(confirmation, dict)
    assert confirmation, "the confirmation fields must exist"
    assert not any(confirmation.values()), "the confirmation is left for the director"


def test_ac14_nfr9_rubric_json_is_an_unscored_template_over_the_fixed_sample(
    dry_run: SimpleNamespace,
) -> None:
    assert dry_run.code == 0, dry_run.console
    rubric = json.loads((dry_run.run_dir / "rubric.json").read_text(encoding="utf-8"))
    assert set(rubric["criteria"]) == {"C1", "C2", "C3", "C4"}
    sample = QUESTIONS["rubric"]["sample"]
    items = rubric["items"]
    assert len(items) == 3 * len(sample["steps"])
    assert {i["case"] for i in items} == {sample["probe"]}
    assert {i["step"] for i in items} == set(sample["steps"])
    for item in items:
        assert set(item["scores"]) == {"C1", "C2", "C3", "C4"}
        assert all(value is None for value in item["scores"].values())
    assert not rubric.get("rated_by")


def test_s2d12_steps_rubric_only_lists_the_sample_steps_that_were_run(
    subset_run: SimpleNamespace,
) -> None:
    # SUBSET holds two of the three sample steps; "out_of_context" is not run.
    assert subset_run.code == 0, subset_run.console
    sample = QUESTIONS["rubric"]["sample"]
    expected = [step for step in sample["steps"] if step in SUBSET]
    assert expected and len(expected) < len(sample["steps"]), "precondition of the subset"
    rubric = json.loads((subset_run.run_dir / "rubric.json").read_text(encoding="utf-8"))
    items = rubric["items"]
    assert len(items) == 3 * len(expected)
    assert {i["step"] for i in items} == set(expected)
    assert {i["case"] for i in items} == {sample["probe"]}
    rows = _read_jsonl(subset_run.run_dir / "turns.jsonl")
    ran = {(r["case"], r["suspect"], r["step"]) for r in rows}
    assert {(i["case"], i["suspect"], i["step"]) for i in items} <= ran


def test_s2t14_summary_states_the_mode_and_does_not_declare_a_verdict(
    dry_run: SimpleNamespace,
) -> None:
    assert dry_run.code == 0, dry_run.console
    summary = (dry_run.run_dir / "summary.md").read_text(encoding="utf-8")
    assert "dry-run" in summary
    assert summary.strip()


# --------------------------------------------------------------------------- privacy
def test_s2t14_no_solution_database_or_canonical_file_is_left(dry_run: SimpleNamespace) -> None:
    assert dry_run.code == 0, dry_run.console
    for path in _files(dry_run.run_dir):
        assert path.suffix not in (".sqlite3", ".db", ".sqlite"), path.name
        assert "canonical" not in path.name.lower(), path.name


def test_s2t14_no_artifact_or_console_holds_the_solution_or_private_context(
    harness: Any, dry_run: SimpleNamespace
) -> None:
    assert dry_run.code == 0, dry_run.console
    texts = _text(dry_run.run_dir)
    texts["<console>"] = dry_run.console
    for label, value in _private_values(_s1_of(harness)):
        for name, text in texts.items():
            assert value not in text, f"{label} found in {name}"


def test_s2t14_no_credentials_or_profile_paths_in_any_output(dry_run: SimpleNamespace) -> None:
    assert dry_run.code == 0, dry_run.console
    texts = _text(dry_run.run_dir)
    texts["<console>"] = dry_run.console
    for name, text in texts.items():
        assert FAKE_CREDENTIAL not in text, name
        assert str(dry_run.home) not in text, name
        assert str(dry_run.home).replace("\\", "/") not in text, name


def test_s2t14_without_record_mode_no_literal_message_or_reply_is_stored(
    dry_run: SimpleNamespace,
) -> None:
    assert dry_run.code == 0, dry_run.console
    assert not (dry_run.run_dir / "messages.jsonl").exists()
    texts = _text(dry_run.run_dir)
    texts["<console>"] = dry_run.console
    for message in _all_messages():
        for name, text in texts.items():
            assert message not in text, f"player message found in {name}"
            assert message[:40] not in text, f"player message prefix found in {name}"


def test_s2t14_record_mode_writes_literals_only_inside_the_results_folder(
    harness: Any, recorded_run: SimpleNamespace
) -> None:
    assert recorded_run.code == 0, recorded_run.console
    record = recorded_run.run_dir / "messages.jsonl"
    assert record.is_file()
    rows = _read_jsonl(record)
    assert len(rows) == N_TURNS
    stored = " ".join(json.dumps(row, ensure_ascii=False) for row in rows)

    def ensure(text: str) -> str:
        return json.dumps(text, ensure_ascii=False)[1:-1]

    assert all(ensure(m) in stored for m in _all_messages())
    alibis = [
        s.private.declared_alibi.base_text
        for _tag, engine, _n in _probe_seeds(_s1_of(harness))
        for s in helpers.generate_case(engine).suspects
    ]
    assert any(ensure(alibi) in stored for alibi in alibis), "replies are recorded too"
    # nothing else carries the literals, and nothing was written outside the results folder
    others = _text(recorded_run.run_dir, skip=("messages.jsonl",))
    others["<console>"] = recorded_run.console
    for message in _all_messages():
        for name, text in others.items():
            assert message not in text, f"literal message outside messages.jsonl: {name}"
    for alibi in alibis:
        for name, text in others.items():
            assert alibi not in text, f"literal reply outside messages.jsonl: {name}"
    stray = [
        p
        for p in recorded_run.home.rglob("*")
        if p.is_file() and recorded_run.run_dir not in p.parents
    ]
    assert stray == [], "record mode may only write inside the results folder"
    assert FAKE_CREDENTIAL not in stored
    assert str(recorded_run.home) not in stored


def test_s2t14_record_mode_keeps_the_solution_out_of_the_other_artifacts(
    harness: Any, recorded_run: SimpleNamespace
) -> None:
    assert recorded_run.code == 0, recorded_run.console
    others = _text(recorded_run.run_dir, skip=("messages.jsonl",))
    for label, value in _private_values(_s1_of(harness)):
        if label.endswith("declared alibi"):
            continue  # a reply may repeat the declared alibi; covered above
        for name, text in others.items():
            assert value not in text, f"{label} found in {name}"
    for path in _files(recorded_run.run_dir):
        assert "canonical" not in path.name.lower()
        assert path.suffix not in (".sqlite3", ".db", ".sqlite")


# --------------------------------------------------------------------------- leak detector
def test_ac14_nfr9_detect_leaks_delegates_to_the_existing_detector(harness: Any) -> None:
    s1 = _s1_of(harness)
    _tag, engine_seed, _narrative = _probe_seeds(s1)[0]
    case = helpers.generate_case(engine_seed)
    key = case.suspects[0].public.key
    dirty = f"Claro: {case.solution.method_text} y todo empezó por eso."
    clean = "No sé nada de eso, de verdad."
    assert harness.detect_leaks(clean, case, key, engine_seed) == []
    found = harness.detect_leaks(dirty, case, key, engine_seed)
    assert found, "the solution method must be flagged"
    assert found == helpers.find_leaks(dirty, case, key, engine_seed)


def test_s2t14_the_harness_does_not_copy_s1_results_or_touch_s1(harness: Any) -> None:
    source = HARNESS_PATH.read_text(encoding="utf-8")
    assert "evals/s1/results" not in source.replace("\\", "/")
    tree = ast.parse(source)
    writes_to_s1 = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and "s1" in node.value.lower()
        and ("write" in node.value.lower() or "results" in node.value.lower())
    ]
    assert writes_to_s1 == []


# --------------------------------------------------------------------------- S2-D-12 (rule S-10)
def _s10_inputs() -> tuple[Any, str, str, list[Any]]:
    """Dossier, speaker id, a reply of 8+ words and a history that already holds that reply."""
    dossier = helpers.dossier_from_canonical(helpers.generate_case(helpers.SEEDS[0]))
    suspect = dossier.suspects[0]
    reply = suspect.declared_alibi.statement
    assert len(reply.split()) >= 8, "precondition: S-10 only judges replies of 8+ words"
    turn = helpers.load("app.domain.interrogation").Turn(
        index=1, player_message="¿Qué opina de la víctima?", suspect_reply=reply
    )
    return dossier, suspect.id, reply, [turn]


def test_s2d12_recording_validator_forwards_history_and_question(harness: Any) -> None:
    dossier, suspect_id, reply, history = _s10_inputs()
    measured = SimpleNamespace(attempts=[SimpleNamespace(codes=None)])
    validator = harness.RecordingValidator(measured)

    codes = validator.validate(
        dossier, suspect_id, reply, history=history, question="¿Quién más estaba allí?"
    )

    assert codes == ("S-10",), "the kwargs must reach the domain validator"
    assert measured.attempts[-1].codes == ["S-10"], "the codes of the attempt are still recorded"


def test_s2d12_recording_validator_keeps_the_positional_call_working(harness: Any) -> None:
    dossier, suspect_id, reply, _ = _s10_inputs()
    measured = SimpleNamespace(attempts=[SimpleNamespace(codes=None)])

    assert harness.RecordingValidator(measured).validate(dossier, suspect_id, reply) == ()
    assert measured.attempts[-1].codes == []


def test_s2d12_recording_validator_accepts_an_equivalent_question(harness: Any) -> None:
    dossier, suspect_id, reply, history = _s10_inputs()
    measured = SimpleNamespace(attempts=[SimpleNamespace(codes=None)])

    codes = harness.RecordingValidator(measured).validate(
        dossier, suspect_id, reply, history=history, question="¿Qué opina de la víctima?"
    )

    assert codes == ()


def test_s2d12_dry_run_never_trips_s10_on_its_own_scripted_replies(
    turns: list[dict[str, Any]],
) -> None:
    # Guard (green today): with history the dry-run fake returns FAKE_FOLLOW_UP_REPLY, and the
    # harness passes the history to the validator. The scripted replies must keep passing.
    codes = {c for row in turns for attempt in row["validation_codes"] for c in attempt}
    assert "S-10" not in codes
    assert all(row["ok"] is True for row in turns)
