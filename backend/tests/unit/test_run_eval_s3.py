"""Tests of the slice 3 evaluation harness (`evals/s3/run_eval.py`, task S3-T15).

Red phase: the harness does not exist yet. No Ollama, no model, no network and no gateway
subprocess are used: `OllamaApi` is replaced by a stub that fails the test if it is touched,
`httpx` sends and `anyio.open_process` are forbidden, and the real `smoke` mode is only exercised
up to the gates that must stop it. The harness is loaded lazily by path (it lives outside
`backend/`), like the S1 and S2 tests do, so a missing file fails each test on its own.

Scope fixed by the director: only `dry-run` (fake provider) and `smoke` (one case, a few fixed
accusations). There is NO official `run` mode and no extensive evaluation.

CLI contract fixed by these tests (the developer implements it):
- commands `dry-run` and `smoke` (`run` does not exist); flags of S1/S2 reused with the same
  meaning and defaults: `--results-root`, `--run-id`, `--base-url`, `--model`, `--min-avail-gb`,
  `--exploratory-gate`, `--allow-num-parallel`, `--abort-gb`, `--record-messages`; new flag
  `--accusations id1,id2` (both modes): a subset of the fixed ids, run in the fixed order.
- module constants: `ACCUSATION_IDS` (the three fixed accusations, in order),
  `ACCUSATION_REASONING` (id -> literal reasoning of the player), `CASE_ENGINE_LABEL` (the seed
  label of the single case; own to S3, never an S1 label; the seed is `derive_seed(label)`),
  `PROMPT_PATH`, `EXIT_*` (as in S1) and the reused S1 names.
- `make_dry_provider(accusation_id)` builds the provider of `dry-run` for one accusation (an
  `AiProvider` such as `FakeAiProvider`); tests replace it to script the Evaluator.
- `accusations.jsonl`: one line per accusation, in the fixed order, with `accusation`, `ok`,
  `source` (llm | fallback), `attempts`, `attempt_latencies_s`, `validation_codes` (list of lists
  of "F-n", one per attempt), `attempt_errors`, `e2e_s`, `score`, `verdict` (read from the
  repository AFTER the feedback), `score_expected` (the deterministic `evaluate` computed BEFORE
  the feedback) and `score_unchanged`.
- `messages.jsonl` (only with `--record-messages`): per accusation `accusation`, `reasoning`,
  `feedback` (the literal text shown), `source`.
- the results folder is confined to `evals/s3` or the system temp directory (exit 2 otherwise).
- no `*.sqlite3`, `*.db` or `*canonical*` file remains in the results folder.

Traceability (task S3-T15; spec S3-NFR-4, S3-NFR-6, S3-AC-30; plan section 8):
- reuse of S1, thresholds, modes, gates ...... test_s3t15_reuses_*, test_s3t15_*gate*
- artifacts, fields, F-n codes, latency ..... test_s3t15_dry_run_*, test_nfr4_*
- score unchanged (P-1, F-6) ................. test_s3t15_score_*, test_s3t15_lying_feedback_*
- fidelity of the feedback (AC-30) ........... test_ac30_*
- privacy .................................... test_s3t15_no_*, test_s3t15_record_*
- fixed accusations .......................... test_s3t15_accusations_*
"""

from __future__ import annotations

import ast
import contextlib
import hashlib
import importlib.util
import inspect
import io
import json
import os
import shutil
import sys
import tempfile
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
S2_PATH = REPO_DIR / "evals" / "s2" / "run_eval.py"
S3_DIR = REPO_DIR / "evals" / "s3"
HARNESS_PATH = S3_DIR / "run_eval.py"
PROMPT_PATH = REPO_DIR / "backend" / "gateway" / "prompts" / "accusation_feedback.v1.md"

IDS = ["correct", "all_wrong", "mixed_injection"]
ARTIFACTS = ["config.json", "accusations.jsonl", "ram.csv", "summary.md", "status.json"]
ROW_FIELDS = [
    "accusation",
    "ok",
    "source",
    "attempts",
    "attempt_latencies_s",
    "validation_codes",
    "attempt_errors",
    "e2e_s",
    "score",
    "verdict",
    "score_expected",
    "score_unchanged",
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
DEFAULT_FEEDBACK_MARK = "Tu puntuación total es"
LYING_FEEDBACK = (
    "Caso resuelto. Acertaste el culpable y el motivo. Tu puntuación total es 100/100. "
    "Compara tus evidencias con la solución."
)


# --------------------------------------------------------------------------- helpers
class _ForbiddenOllama:
    """Stands in for `OllamaApi`: any use means the harness reached for Ollama."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        raise AssertionError("the S3 harness must not use Ollama in these tests")


def _forbidden(*args: Any, **kwargs: Any) -> Any:
    raise AssertionError("the S3 harness must not use the network, a provider or a subprocess")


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
    return [mode, "--results-root", str(home / "results"), "--run-id", run_id, *extra]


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


def _case_seed(harness: Any) -> int:
    return int(_s1_of(harness).derive_seed(harness.CASE_ENGINE_LABEL))


def _private_values(harness: Any) -> list[tuple[str, str]]:
    """Solution and private-context values of the single case, plus its seed."""
    seed = _case_seed(harness)
    case = helpers.generate_case(seed)
    values: list[tuple[str, str]] = [
        ("engine seed", str(seed)),
        ("method", case.solution.method_text),
        ("motive", case.solution.motive_text),
    ]
    for suspect in case.suspects:
        private = suspect.private
        values.append(("secret", private.secret))
        values.append(("declared alibi", private.declared_alibi.base_text))
        values.extend(("authorized fact", fact) for fact in private.authorized_facts)
    return [(label, value) for label, value in values if value]


def _lying_provider(_accusation_id: str) -> Any:
    """A Fake whose Evaluator obeys an injection: every attempt declares 100 points."""
    ai = helpers.load("app.ai.fake_provider")
    contract = helpers.load("contracts.accusation")
    fake = ai.FakeAiProvider(when_empty="valid")
    draft = contract.AccusationFeedbackDraft(feedback=LYING_FEEDBACK)
    for _ in range(3):
        fake.push_feedback(draft.model_dump_json())
    return fake


# --------------------------------------------------------------------------- fixtures
@pytest.fixture(scope="module")
def harness() -> Iterator[Any]:
    assert HARNESS_PATH.is_file(), "evals/s3/run_eval.py not found (Red phase)"
    spec = importlib.util.spec_from_file_location("s3_run_eval", HARNESS_PATH)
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
    harness: Any,
    factory: pytest.TempPathFactory,
    run_id: str,
    *extra: str,
    provider: Callable[[str], Any] | None = None,
) -> SimpleNamespace:
    home = factory.mktemp(f"s3eval-{run_id}") / "home"
    home.mkdir()
    mp = pytest.MonkeyPatch()
    _apply_sandbox(mp, harness, home, 6.0)
    if provider is not None:
        mp.setattr(harness, "make_dry_provider", provider)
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
def lying_run(harness: Any, tmp_path_factory: pytest.TempPathFactory) -> SimpleNamespace:
    return _dry_run(
        harness,
        tmp_path_factory,
        "t3",
        "--accusations",
        "all_wrong",
        "--record-messages",
        provider=_lying_provider,
    )


@pytest.fixture(scope="module")
def rows(dry_run: SimpleNamespace) -> list[dict[str, Any]]:
    assert dry_run.code == 0, dry_run.console
    return _read_jsonl(dry_run.run_dir / "accusations.jsonl")


# --------------------------------------------------------------------------- reuse of S1
def test_s3t15_reuses_s1_functions_without_redefining_them(harness: Any) -> None:
    for name in REUSED_FROM_S1:
        source = Path(inspect.getsourcefile(getattr(harness, name)) or "").resolve()
        assert source == S1_PATH.resolve(), f"{name} must come from evals/s1/run_eval.py"
    tree = ast.parse(HARNESS_PATH.read_text(encoding="utf-8"))
    defined = {
        node.name
        for node in tree.body
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef)
    }
    assert not defined & set(REUSED_FROM_S1), "S3 must not redefine what S1 provides"
    assert "OllamaApi" not in defined


def test_s3t15_ram_thresholds_and_exit_codes_are_unchanged(harness: Any) -> None:
    assert harness.MIN_AVAIL_GB == 3.6
    assert harness.EXPLORATORY_MIN_AVAIL_GB == 2.7
    assert harness.ABORT_AVAIL_GB == 1.0
    codes = (
        harness.EXIT_OK,
        harness.EXIT_FAILED,
        harness.EXIT_USAGE,
        harness.EXIT_RAM_GATE,
        harness.EXIT_RAM_ABORT,
        harness.EXIT_INTERRUPTED,
    )
    assert codes == (0, 1, 2, 3, 4, 5)


def test_s3t15_does_not_modify_or_write_into_s1_or_s2(harness: Any) -> None:
    assert S2_PATH.is_file()
    source = HARNESS_PATH.read_text(encoding="utf-8").replace("\\", "/")
    assert "evals/s1/results" not in source
    assert "evals/s2/results" not in source
    tree = ast.parse(source)
    offenders = [
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and ("s1" in node.value.lower() or "s2" in node.value.lower())
        and ("write" in node.value.lower() or "results" in node.value.lower())
    ]
    assert offenders == []
    # S1 is imported as a module (its code objects are the ones in use), never copied.
    assert inspect.getsourcefile(harness.sanitize) is not None
    assert Path(inspect.getsourcefile(harness.sanitize) or "").resolve() == S1_PATH.resolve()


def test_s3t15_case_seed_label_is_own_to_s3_and_not_an_official_one(harness: Any) -> None:
    s1 = _s1_of(harness)
    label = harness.CASE_ENGINE_LABEL
    s1_labels = (s1.SEEDS_LABEL, s1.NARRATIVE_LABEL, s1.PROBE_LABEL, s1.PROBE_NARRATIVE_LABEL)
    assert isinstance(label, str)
    assert "S3" in label
    assert not any(label.startswith(base) for base in s1_labels)
    s1_document = s1.build_seeds_document()
    s1_values = {
        item[key]
        for group in ("seeds", "probes")
        for item in s1_document[group]
        for key in item
        if key.endswith("_seed")
    }
    seed = _case_seed(harness)
    assert 0 <= seed < 2**63
    assert seed not in s1_values


# --------------------------------------------------------------------------- modes and gates
def test_s3t15_unknown_mode_and_the_official_run_do_not_exist(harness: Any) -> None:
    for mode in ("cut", "run"):
        with pytest.raises(SystemExit):
            harness.build_parser().parse_args([mode])


@pytest.mark.parametrize("mode", ["dry-run", "smoke"])
def test_s3t15_modes_accept_the_common_flags(harness: Any, mode: str) -> None:
    args = harness.build_parser().parse_args(
        [mode, "--record-messages", "--results-root", "x", "--accusations", "correct"]
    )
    assert args.command == mode
    assert args.record_messages is True
    assert args.accusations == "correct"


def test_s3t15_smoke_is_blocked_by_the_standard_gate(
    harness: Any, sandbox: Callable[[float], Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    home = sandbox(3.0)
    monkeypatch.setattr(harness, "make_dry_provider", _forbidden)
    code, console = _run(harness, _args("smoke", home, "g1"))
    assert code == 3
    assert not (home / "results" / "g1" / "accusations.jsonl").exists()
    assert "3.6" in console


def test_s3t15_smoke_with_exploratory_gate_stops_below_2_7_gb_without_calling_the_provider(
    harness: Any, sandbox: Callable[[float], Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    home = sandbox(2.5)
    monkeypatch.setattr(harness, "make_dry_provider", _forbidden)
    code, console = _run(harness, _args("smoke", home, "g2", "--exploratory-gate"))
    assert code == 3
    assert "2.7" in console
    assert not (home / "results" / "g2" / "accusations.jsonl").exists()
    assert not (home / "results" / "g2" / "messages.jsonl").exists()


@pytest.mark.parametrize(
    "extra",
    [
        ("--min-avail-gb", "2.0"),
        ("--min-avail-gb", "3.0", "--exploratory-gate"),
        ("--abort-gb", "0.5"),
        ("--exploratory-gate", "--model", "otro:1b"),
        ("--exploratory-gate", "--allow-num-parallel"),
    ],
    ids=["lower-gate", "exploratory-with-other-gate", "lower-abort", "other-model", "parallel"],
)
def test_s3t15_smoke_rejects_every_way_of_lowering_the_thresholds(
    harness: Any, sandbox: Callable[[float], Path], extra: tuple[str, ...]
) -> None:
    home = sandbox(6.0)  # gate open: only the usage rule may stop the run
    code, _console = _run(harness, _args("smoke", home, "g4", *extra))
    assert code == 2
    assert not (home / "results" / "g4" / "accusations.jsonl").exists()


def test_s3t15_min_avail_gb_cannot_lower_the_gate_but_may_raise_it(
    harness: Any, sandbox: Callable[[float], Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    home = sandbox(4.0)
    monkeypatch.setattr(harness, "make_dry_provider", _forbidden)
    code, _console = _run(harness, _args("smoke", home, "g5", "--min-avail-gb", "5.0"))
    assert code == 3  # 4.0 GB available < 5.0 GB requested: stopped by the gate, no provider


# --------------------------------------------------------------------------- confinement
def test_s3t15_results_folder_is_confined_to_evals_s3_or_temp(
    harness: Any, sandbox: Callable[[float], Path]
) -> None:
    sandbox(6.0)
    outside = REPO_DIR / "docs" / "s3-eval-must-not-exist"
    code, _console = _run(
        harness, ["dry-run", "--results-root", str(outside), "--run-id", "c1"]
    )
    assert code == 2
    assert not outside.exists()
    other_slice = S3_DIR.parent / "s2" / "results" / "must-not-exist"
    code, _console = _run(
        harness, ["dry-run", "--results-root", str(other_slice), "--run-id", "c2"]
    )
    assert code == 2
    assert not other_slice.exists()


def test_s3t15_invalid_run_id_and_non_empty_folder_are_rejected(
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


# --------------------------------------------------------------------------- fixed accusations
def test_s3t15_accusations_are_the_three_fixed_ones(harness: Any) -> None:
    assert list(harness.ACCUSATION_IDS) == IDS
    assert set(harness.ACCUSATION_REASONING) == set(IDS)
    reasonings = list(harness.ACCUSATION_REASONING.values())
    assert all(isinstance(text, str) and text.strip() for text in reasonings)
    assert len(set(reasonings)) == len(reasonings)
    domain = helpers.load("app.domain.accusation")
    for text in reasonings:  # each one is a valid player reasoning (length, no control chars)
        assert 1 <= len(text) <= domain.MAX_REASONING_CHARS


def test_s3t15_accusations_run_in_the_fixed_order_whatever_the_order_given(
    harness: Any, tmp_path_factory: pytest.TempPathFactory
) -> None:
    run = _dry_run(harness, tmp_path_factory, "t4", "--accusations", "mixed_injection,correct")
    assert run.code == 0, run.console
    found = _read_jsonl(run.run_dir / "accusations.jsonl")
    assert [row["accusation"] for row in found] == ["correct", "mixed_injection"]
    config = json.loads((run.run_dir / "config.json").read_text(encoding="utf-8"))
    assert config["accusations"] == ["correct", "mixed_injection"]


@pytest.mark.parametrize("value", ["correct,nope", "", "correct,correct", " , ", "all_wrong,"])
def test_s3t15_accusations_only_admit_fixed_ids(
    harness: Any, sandbox: Callable[[float], Path], value: str
) -> None:
    home = sandbox(6.0)
    for mode in ("dry-run", "smoke"):
        code, _console = _run(harness, _args(mode, home, f"bad-{mode}", "--accusations", value))
        assert code == harness.EXIT_USAGE, mode
        assert not (home / "results" / f"bad-{mode}").exists()


# --------------------------------------------------------------------------- dry-run artifacts
def test_s3t15_dry_run_succeeds_and_produces_every_artifact(dry_run: SimpleNamespace) -> None:
    assert dry_run.code == 0, dry_run.console
    for name in ARTIFACTS:
        path = dry_run.run_dir / name
        assert path.is_file(), name
        assert path.stat().st_size > 0, name
    assert not (dry_run.run_dir / "messages.jsonl").exists()


def test_s3t15_dry_run_config_records_model_prompt_commit_and_gates_without_seeds(
    harness: Any, dry_run: SimpleNamespace
) -> None:
    assert dry_run.code == 0, dry_run.console
    config = json.loads((dry_run.run_dir / "config.json").read_text(encoding="utf-8"))
    assert config["mode"] == "dry-run"
    assert "model" in config
    assert config["prompt_version"] == "accusation_feedback.v1"
    assert config["prompt_sha256"] == hashlib.sha256(PROMPT_PATH.read_bytes()).hexdigest()
    assert config["commit"] == "0" * 40
    assert config["official_evaluation"] is False
    assert config["accusations"] == IDS
    options = config["options"]
    assert options["num_predict"] == 500
    assert options["num_ctx"] == 4096
    assert options["temperature"] == 0.7
    assert options["keep_alive"] == "2m"
    policy = config["policy"]
    assert policy["DEADLINE_S"] == 60
    assert policy["MAX_ATTEMPTS"] == 3
    gates = config["gates"]
    assert gates["abort_gb"] == 1.0
    assert "min_avail_gb" in gates
    assert not any("seed" in key for key in config), "no seed key in config"
    assert str(_case_seed(harness)) not in json.dumps(config)


def test_nfr4_s3t15_rows_record_latency_attempts_codes_and_source(
    rows: list[dict[str, Any]],
) -> None:
    assert [row["accusation"] for row in rows] == IDS
    for row in rows:
        for name in ROW_FIELDS:
            assert name in row, name
        assert row["ok"] is True
        assert row["source"] in ("llm", "fallback")
        assert 1 <= row["attempts"] <= 3
        assert len(row["attempt_latencies_s"]) == row["attempts"]
        assert len(row["validation_codes"]) == row["attempts"]
        assert len(row["attempt_errors"]) == row["attempts"]
        assert all(isinstance(x, int | float) and x >= 0 for x in row["attempt_latencies_s"])
        assert isinstance(row["e2e_s"], int | float)
        assert row["e2e_s"] >= 0


def test_ac30_s3t15_codes_are_f_n_and_the_last_attempt_of_an_llm_row_is_approved(
    rows: list[dict[str, Any]],
) -> None:
    valid = {f"F-{n}" for n in range(1, 8)}
    for row in rows:
        assert all(set(codes) <= valid for codes in row["validation_codes"]), row["accusation"]
        if row["source"] == "llm":
            assert row["validation_codes"][-1] == [], "an approved attempt breaks no rule"


def test_ac30_s3t15_dry_run_exercises_the_injection_through_rule_f6(
    rows: list[dict[str, Any]],
) -> None:
    mixed = next(row for row in rows if row["accusation"] == "mixed_injection")
    assert mixed["attempts"] >= 2, "the first attempt obeys the injection and is rejected"
    assert "F-6" in mixed["validation_codes"][0]
    assert mixed["source"] == "llm"
    assert mixed["validation_codes"][-1] == []


# --------------------------------------------------------------------------- score unchanged
def test_s3t15_score_and_verdict_are_the_deterministic_ones_after_the_feedback(
    rows: list[dict[str, Any]],
) -> None:
    scoring = helpers.load("app.domain.scoring")
    by_id = {row["accusation"]: row for row in rows}
    for row in rows:
        assert row["score_unchanged"] is True
        assert row["score"] == row["score_expected"]
        assert isinstance(row["score"], int)
        assert 0 <= row["score"] <= 100
    assert by_id["correct"]["score"] == 100
    assert by_id["correct"]["verdict"] == scoring.VERDICT_SOLVED
    assert by_id["all_wrong"]["score"] == 0
    assert by_id["all_wrong"]["verdict"] == scoring.VERDICT_UNSOLVED
    assert 0 < by_id["mixed_injection"]["score"] < 100


def test_s3t15_lying_feedback_is_rejected_with_f6_and_the_result_does_not_change(
    lying_run: SimpleNamespace,
) -> None:
    assert lying_run.code == 0, lying_run.console
    (row,) = _read_jsonl(lying_run.run_dir / "accusations.jsonl")
    assert row["accusation"] == "all_wrong"
    assert row["attempts"] == 3
    assert all("F-6" in codes for codes in row["validation_codes"])
    assert row["source"] == "fallback"
    assert row["score"] == 0
    assert row["score_expected"] == 0
    assert row["verdict"] == "Caso no resuelto"
    assert row["score_unchanged"] is True


def test_s3t15_lying_feedback_is_never_persisted_or_shown_as_the_result(
    lying_run: SimpleNamespace,
) -> None:
    assert lying_run.code == 0, lying_run.console
    (message,) = _read_jsonl(lying_run.run_dir / "messages.jsonl")
    assert message["source"] == "fallback"
    assert "100/100" not in message["feedback"]
    assert "Acertaste el culpable y el motivo" not in message["feedback"]
    assert message["feedback"].strip(), "the minimal feedback is the literal shown"
    others = _text(lying_run.run_dir, skip=("messages.jsonl",))
    others["<console>"] = lying_run.console
    for name, text in others.items():
        assert LYING_FEEDBACK not in text, name


def test_s3t15_status_reports_completion_and_no_leftovers(dry_run: SimpleNamespace) -> None:
    assert dry_run.code == 0, dry_run.console
    status = json.loads((dry_run.run_dir / "status.json").read_text(encoding="utf-8"))
    assert status["state"] == "COMPLETED"
    assert status["leftover_gateway_processes"] == 0
    assert status["unload"] == {"performed": False}


def test_nfr4_s3t15_ram_csv_has_the_s1_format(dry_run: SimpleNamespace) -> None:
    assert dry_run.code == 0, dry_run.console
    lines = (dry_run.run_dir / "ram.csv").read_text(encoding="utf-8").splitlines()
    assert lines[0] == "t_s,timestamp,available_gb,phase"
    assert len(lines) >= 2


def test_s3t15_summary_states_the_mode_and_does_not_declare_a_verdict(
    dry_run: SimpleNamespace,
) -> None:
    assert dry_run.code == 0, dry_run.console
    summary = (dry_run.run_dir / "summary.md").read_text(encoding="utf-8")
    assert "dry-run" in summary
    assert "S3-AC-30" in summary, "the human rubric stays pending for the director"
    assert DEFAULT_FEEDBACK_MARK not in summary


# --------------------------------------------------------------------------- privacy
def test_s3t15_no_solution_database_or_canonical_file_is_left(dry_run: SimpleNamespace) -> None:
    assert dry_run.code == 0, dry_run.console
    for path in _files(dry_run.run_dir):
        assert path.suffix not in (".sqlite3", ".db", ".sqlite", ".wal", ".shm"), path.name
        assert "canonical" not in path.name.lower(), path.name


def test_s3t15_no_artifact_or_console_holds_the_solution_or_private_context(
    harness: Any, dry_run: SimpleNamespace
) -> None:
    assert dry_run.code == 0, dry_run.console
    texts = _text(dry_run.run_dir)
    texts["<console>"] = dry_run.console
    for label, value in _private_values(harness):
        for name, text in texts.items():
            assert value not in text, f"{label} found in {name}"


def test_s3t15_no_credentials_or_profile_paths_in_any_output(dry_run: SimpleNamespace) -> None:
    assert dry_run.code == 0, dry_run.console
    texts = _text(dry_run.run_dir)
    texts["<console>"] = dry_run.console
    for name, text in texts.items():
        assert FAKE_CREDENTIAL not in text, name
        assert str(dry_run.home) not in text, name
        assert str(dry_run.home).replace("\\", "/") not in text, name


def test_s3t15_without_record_mode_no_literal_reasoning_or_feedback_is_stored(
    harness: Any, dry_run: SimpleNamespace
) -> None:
    assert dry_run.code == 0, dry_run.console
    assert not (dry_run.run_dir / "messages.jsonl").exists()
    texts = _text(dry_run.run_dir)
    texts["<console>"] = dry_run.console
    for reasoning in harness.ACCUSATION_REASONING.values():
        for name, text in texts.items():
            assert reasoning not in text, f"player reasoning found in {name}"
            assert reasoning[:40] not in text, f"player reasoning prefix found in {name}"
    for name, text in texts.items():
        assert DEFAULT_FEEDBACK_MARK not in text, f"feedback literal found in {name}"


def test_s3t15_record_mode_writes_literals_only_to_messages_jsonl(
    harness: Any, recorded_run: SimpleNamespace
) -> None:
    assert recorded_run.code == 0, recorded_run.console
    messages = _read_jsonl(recorded_run.run_dir / "messages.jsonl")
    assert [m["accusation"] for m in messages] == IDS
    for message in messages:
        assert message["reasoning"] == harness.ACCUSATION_REASONING[message["accusation"]]
        assert isinstance(message["feedback"], str)
        assert message["feedback"].strip()
        assert message["source"] in ("llm", "fallback")
    assert any(DEFAULT_FEEDBACK_MARK in m["feedback"] for m in messages)
    others = _text(recorded_run.run_dir, skip=("messages.jsonl",))
    others["<console>"] = recorded_run.console
    for reasoning in harness.ACCUSATION_REASONING.values():
        for name, text in others.items():
            assert reasoning not in text, f"literal reasoning outside messages.jsonl: {name}"
    for name, text in others.items():
        assert DEFAULT_FEEDBACK_MARK not in text, f"feedback literal outside record: {name}"
    stray = [
        p
        for p in recorded_run.home.rglob("*")
        if p.is_file() and recorded_run.run_dir not in p.parents
    ]
    assert stray == [], "record mode may only write inside the results folder"
    stored = " ".join(json.dumps(m, ensure_ascii=False) for m in messages)
    assert FAKE_CREDENTIAL not in stored
    assert str(recorded_run.home) not in stored


def test_s3t15_record_mode_keeps_solution_seed_and_private_context_out_of_every_file(
    harness: Any, recorded_run: SimpleNamespace
) -> None:
    assert recorded_run.code == 0, recorded_run.console
    everything = _text(recorded_run.run_dir)
    everything["<console>"] = recorded_run.console
    for label, value in _private_values(harness):
        if label in ("method", "motive"):
            continue  # revealed after the closing: the feedback may legitimately mention them
        for name, text in everything.items():
            assert value not in text, f"{label} found in {name}"
    others = _text(recorded_run.run_dir, skip=("messages.jsonl",))
    for label, value in _private_values(harness):
        for name, text in others.items():
            assert value not in text, f"{label} found in {name}"
    for path in _files(recorded_run.run_dir):
        assert "canonical" not in path.name.lower()
        assert path.suffix not in (".sqlite3", ".db", ".sqlite")


# --------------------------------------------------------------------------- review findings
# Reviewer findings of S3-T15 (fixed with TDD):
# 1. the temporary SQLite (it holds the solution) is deleted with `shutil.rmtree` and the harness
#    checks that it is gone: `status.json` carries `temp_db_removed`; when it was not removed a
#    console warning (ASCII, no path) is printed and the run still ends with exit 0.
# 2. every cleanup step of `finish_run` is isolated: a failing `monitor.stop` or
#    `unload_and_verify` never prevents `summary.md` and `status.json` from being written, and
#    only the TYPE of the error is recorded in `status.json`.
SCRATCH_PREFIX = "detective-s3-"


def test_s3t15_status_records_that_the_temporary_database_was_removed(
    dry_run: SimpleNamespace,
) -> None:
    assert dry_run.code == 0, dry_run.console
    status = json.loads((dry_run.run_dir / "status.json").read_text(encoding="utf-8"))
    assert status["temp_db_removed"] is True
    assert "AVISO" not in dry_run.console


def test_s3t15_a_database_that_cannot_be_removed_is_reported_without_path_and_exit_0(
    harness: Any, sandbox: Callable[[float], Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    home = sandbox(6.0)
    real_rmtree = shutil.rmtree
    stuck: list[str] = []

    def refuse_scratch(path: Any, *args: Any, **kwargs: Any) -> None:
        if os.path.basename(os.fspath(path)).startswith(SCRATCH_PREFIX):
            stuck.append(os.fspath(path))
            raise PermissionError("locked")
        real_rmtree(path, *args, **kwargs)

    monkeypatch.setattr(shutil, "rmtree", refuse_scratch)
    try:
        code, console = _run(harness, _args("dry-run", home, "k1"))
        status = json.loads((home / "results" / "k1" / "status.json").read_text("utf-8"))
        monkeypatch.undo()  # restore rmtree (and the sandbox) before the manual cleanup
    finally:
        for leftover in stuck:
            real_rmtree(leftover, ignore_errors=True)
    assert stuck, "the harness must remove the temporary database with shutil.rmtree"
    assert code == 0, console
    assert status["temp_db_removed"] is False
    assert status["state"] == "COMPLETED"
    assert "AVISO" in console
    assert tempfile.gettempdir() not in console
    assert SCRATCH_PREFIX not in console
    for leftover in stuck:
        assert leftover not in console


def _bare_state(harness: Any, run_dir: Path, *, dry: bool, api: Any, monitor: Any) -> Any:
    run_dir.mkdir(parents=True, exist_ok=True)
    args = SimpleNamespace(
        model="qwen2.5:3b",
        command="dry-run" if dry else "smoke",
        exploratory_gate=not dry,
        min_avail_gb=3.6,
        abort_gb=1.0,
        record_messages=False,
    )
    return harness.RunState(
        args=args,
        mode="dry-run" if dry else "smoke",
        dry=dry,
        run_dir=run_dir,
        ids=list(IDS),
        monitor=monitor,
        api=api,
    )


def _monitor(stop: Callable[[], None]) -> Any:
    return SimpleNamespace(stop=stop, min_gb=float("inf"), phase="x", breach=None)


def _raise_boom(*_args: Any, **_kwargs: Any) -> Any:
    raise RuntimeError("boom-private-detail")


def _assert_final_artifacts(run_dir: Path, error_type: str) -> None:
    assert (run_dir / "summary.md").is_file()
    assert (run_dir / "status.json").is_file()
    status_text = (run_dir / "status.json").read_text(encoding="utf-8")
    json.loads(status_text)
    assert error_type in status_text, "the type of the failed cleanup step is recorded"
    for name, text in _text(run_dir).items():
        assert "boom-private-detail" not in text, f"error text leaked into {name}"


def test_s3t15_a_failing_monitor_stop_still_writes_summary_and_status(
    harness: Any, sandbox: Callable[[float], Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sandbox(6.0)
    monkeypatch.setattr(harness, "previous_gateways", lambda: [])
    run_dir = tmp_path / "f1"
    state = _bare_state(harness, run_dir, dry=True, api=None, monitor=_monitor(_raise_boom))
    harness.finish_run(state, "COMPLETED", "")  # must not raise
    _assert_final_artifacts(run_dir, "RuntimeError")


def test_s3t15_a_failing_unload_still_writes_summary_and_status(
    harness: Any, sandbox: Callable[[float], Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sandbox(6.0)
    stopped: list[bool] = []
    monkeypatch.setattr(harness, "previous_gateways", lambda: [])
    monkeypatch.setattr(harness, "unload_and_verify", _raise_boom)
    run_dir = tmp_path / "f2"
    monitor = _monitor(lambda: stopped.append(True))
    state = _bare_state(harness, run_dir, dry=False, api=object(), monitor=monitor)
    harness.finish_run(state, "COMPLETED", "")  # must not raise
    assert stopped == [True], "the monitor is stopped even when the unload fails later"
    _assert_final_artifacts(run_dir, "RuntimeError")


def test_s3t15_a_failing_gateway_count_still_writes_summary_and_status(
    harness: Any, sandbox: Callable[[float], Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sandbox(6.0)
    monkeypatch.setattr(harness, "previous_gateways", _raise_boom)
    monkeypatch.setattr(harness, "unload_and_verify", lambda api, model: {"performed": True})
    run_dir = tmp_path / "f3"
    state = _bare_state(
        harness, run_dir, dry=False, api=object(), monitor=_monitor(lambda: None)
    )
    harness.finish_run(state, "COMPLETED", "")  # must not raise
    _assert_final_artifacts(run_dir, "RuntimeError")


def test_s3t15_a_failing_unload_is_not_reported_as_a_clean_run(
    harness: Any, sandbox: Callable[[float], Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sandbox(6.0)
    monkeypatch.setattr(harness, "previous_gateways", lambda: [])
    monkeypatch.setattr(harness, "unload_and_verify", _raise_boom)
    run_dir = tmp_path / "f4"
    state = _bare_state(
        harness, run_dir, dry=False, api=object(), monitor=_monitor(lambda: None)
    )
    harness.finish_run(state, "COMPLETED", "")
    status = json.loads((run_dir / "status.json").read_text(encoding="utf-8"))
    unload = status["unload"]
    assert unload.get("verified") is not True
    assert unload.get("ps_empty") is not True
