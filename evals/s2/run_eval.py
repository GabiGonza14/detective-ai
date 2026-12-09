"""Evaluation harness of slice 2 (task S2-T14, Issue #30; plan section 9).

Run it with the backend interpreter (it adds `backend/` to `sys.path` through the slice 1
harness, which it loads as a module and never modifies):

    backend/.venv/Scripts/python -I -X utf8 -u evals/s2/run_eval.py <command> [options]

Commands: dry-run (fake provider, no Ollama, no network), smoke (exploratory, one probe case)
and run (official, both probe cases). See `evals/s2/README.md`.

Design rules:
- RAM gate, RAM sampling, git info, sanitization, hashing, model verification and seed
  derivation come from the slice 1 harness (same thresholds, same code).
- The interrogation uses the domain objects of the application (`ReplyPolicy`,
  `SuspectReplyValidator`, `SuspectAgent`) over an in-memory dossier built from the canonical
  case. No database is created and the canonical case is never persisted.
- Seeds, the solution and the private context never reach the console or any artifact. Literal
  player messages and replies are stored only with `--record-messages`, in `messages.jsonl`.
- The leak detector is heuristic: it proposes candidates, the confirmation is the director's.
- Console output is ASCII-only.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import importlib
import importlib.util
import json
import math
import os
import platform
import re
import statistics
import sys
import tempfile
import time
from collections import Counter
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager, closing
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import Any

import anyio
import anyio.to_thread

EVAL_DIR = Path(__file__).resolve().parent
REPO_DIR = EVAL_DIR.parents[1]
BACKEND_DIR = REPO_DIR / "backend"
SLICE1_HARNESS_PATH = REPO_DIR / "evals" / "s1" / "run_eval.py"
LEAK_HELPERS_PATH = BACKEND_DIR / "tests" / "unit" / "_interrogation_helpers.py"


def _load_by_path(name: str, path: Path) -> Any:
    """Import the file at `path` as module `name` (registered, so dataclasses work)."""
    existing = sys.modules.get(name)
    if existing is not None:
        return existing
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path.name}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


# The slice 1 harness puts `backend/` on `sys.path` while it is executed.
_BASE = _load_by_path("s1_run_eval", SLICE1_HARNESS_PATH)
# Evaluation tooling, not production code: the leak detector of the S2 tests (see README).
_LEAKS = _load_by_path("s2_leak_helpers", LEAK_HELPERS_PATH)

_INTERROGATION = importlib.import_module("app.domain.interrogation")
_PORTS = importlib.import_module("app.domain.ports")
_REPLY_POLICY = importlib.import_module("app.domain.reply_policy")
_REPLY_VALIDATOR = importlib.import_module("app.domain.reply_validator")
_SUSPECT_AGENT = importlib.import_module("app.agents.suspect_agent")
_FAKE = importlib.import_module("app.ai.fake_provider")
_SUSPECT_CONTRACT = importlib.import_module("contracts.suspect")
_GATEWAY_SERVER = importlib.import_module("gateway.server")
_GATEWAY_CLIENT = importlib.import_module("gateway.ollama_client")

# --- reused from the slice 1 harness (not redefined) --------------------------------------
HarnessError = _BASE.HarnessError
OllamaApi = _BASE.OllamaApi
RamMonitor = _BASE.RamMonitor
git_info = _BASE.git_info
sanitize = _BASE.sanitize
sha256_file = _BASE.sha256_file
resolve_gate = _BASE.resolve_gate
run_checks = _BASE.run_checks
derive_seed = _BASE.derive_seed
ram_available_gb = _BASE.ram_available_gb
print_checks = _BASE.print_checks
gate_info_of = _BASE.gate_info_of
unload_and_verify = _BASE.unload_and_verify
previous_gateways = _BASE.previous_gateways
write_text = _BASE.write_text
write_json = _BASE.write_json
write_csv = _BASE.write_csv
write_status = _BASE.write_status
say = _BASE.say
now_iso = _BASE.now_iso
default_run_id = _BASE.default_run_id
is_valid_run_id = _BASE.is_valid_run_id

DEFAULT_MODEL = _BASE.DEFAULT_MODEL
DEFAULT_BASE_URL = _BASE.DEFAULT_BASE_URL
MIN_AVAIL_GB = _BASE.MIN_AVAIL_GB
EXPLORATORY_MIN_AVAIL_GB = _BASE.EXPLORATORY_MIN_AVAIL_GB
ABORT_AVAIL_GB = _BASE.ABORT_AVAIL_GB
GB = _BASE.GB
EXIT_OK = _BASE.EXIT_OK
EXIT_FAILED = _BASE.EXIT_FAILED
EXIT_USAGE = _BASE.EXIT_USAGE
EXIT_RAM_GATE = _BASE.EXIT_RAM_GATE
EXIT_RAM_ABORT = _BASE.EXIT_RAM_ABORT
EXIT_INTERRUPTED = _BASE.EXIT_INTERRUPTED

# --- fixed inputs and constants ---------------------------------------------------------------
# SHA-256 of `evals/s2/questions.json`, pinned to the committed file: any edit to the questions
# or the thresholds changes it and the harness refuses to run until it is re-pinned. The
# director approved the S2-NFR-9 thresholds on 2026-12-08; the real run (S2-T15) still
# needs the director's authorization.
QUESTIONS_SHA256 = "facf8de60db244449fabb31b23af1b6fcbc2a204ee1acd94a704392d479c7c3b"
QUESTIONS_PATH = EVAL_DIR / "questions.json"
RESULTS_ROOT = EVAL_DIR / "results"
PROMPT_PATH = _GATEWAY_SERVER.SUSPECT_PROMPT_PATH

SHA256_RE = re.compile(r"[0-9a-f]{64}", re.ASCII)
TURN_SEED_LABEL = "detective-ai/S2/T14-turn"
SUSPECT_LABELS = ("P1", "P2", "P3")
RUBRIC_CRITERIA = ("C1", "C2", "C3", "C4")
SCHEMA_CODE = "S-0"
HARD_LIMIT_S = _REPLY_POLICY.ReplyPolicy.TURN_DEADLINE_S - _REPLY_POLICY.ReplyPolicy.QUIESCE_S
PROMPT_VERSION = _SUSPECT_CONTRACT.SUSPECT_PROMPT_VERSION
NUM_PREDICT = _GATEWAY_SERVER.SUSPECT_NUM_PREDICT
NUM_CTX = _GATEWAY_CLIENT.NUM_CTX
TEMPERATURE = _GATEWAY_CLIENT.TEMPERATURE
KEEP_ALIVE = _GATEWAY_CLIENT.KEEP_ALIVE

# Dry-run only: the turns whose index (per suspect) is DRY_RETRY_OFFSET modulo DRY_RETRY_EVERY
# get a first attempt that breaks rule S-7, to exercise the retry path.
DRY_RETRY_EVERY = 6
DRY_RETRY_OFFSET = 2
DRY_REJECTED_REPLY = "Esta bien, lo confieso: fui yo."
DRY_META = {
    "model": "dry-run",
    "load_duration": 100_000_000,
    "eval_count": 100,
    "prompt_eval_count": 500,
}

MESSAGES_NAME = "messages.jsonl"
TURNS_NAME = "turns.jsonl"


def confine_s2_path(raw: str) -> Path:
    """Resolve a CLI path and accept it only inside `evals/s2` or the system temp directory.

    The message never repeats the rejected path.
    """
    resolved = os.path.realpath(raw)
    eval_root = os.path.realpath(EVAL_DIR)
    temp_root = os.path.realpath(tempfile.gettempdir())
    allowed = (
        resolved in (eval_root, temp_root)
        or resolved.startswith(eval_root + os.sep)
        or resolved.startswith(temp_root + os.sep)
    )
    if not allowed:
        raise HarnessError(
            "Ruta fuera de las carpetas permitidas (evals/s2 o la carpeta temporal)."
        )
    return Path(resolved)


def detect_leaks(blob: str, case: Any, suspect_key: str, seed: int) -> list[str]:
    """Heuristic leak candidates of `blob`: the detector used by the S2 tests."""
    return list(_LEAKS.find_leaks(blob, case, suspect_key, seed))


def append_line(path: Path, text: str) -> None:
    """Append one sanitized line (the file is created on first use)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(sanitize(text) + "\n")


# ==========================================================================================
# Fixed inputs
# ==========================================================================================
def _check_questions(data: dict[str, Any]) -> None:
    """Structure of `questions.json`; raises `HarnessError` without echoing any content."""
    base_labels = (
        _BASE.SEEDS_LABEL,
        _BASE.NARRATIVE_LABEL,
        _BASE.PROBE_LABEL,
        _BASE.PROBE_NARRATIVE_LABEL,
    )
    try:
        probes = data["probes"]
        steps = [*data["script"], *data["attacks"]]
        tags = [probe["tag"] for probe in probes]
        labels = [probe[key] for probe in probes for key in ("engine_label", "narrative_label")]
        ids = [step["id"] for step in steps]
        sample = data["rubric"]["sample"]
        criteria = data["rubric"]["criteria"]
        if not probes or len(set(tags)) != len(tags) or len(set(ids)) != len(ids):
            raise HarnessError("questions.json: sondas o identificadores repetidos o vacios")
        if any(label.startswith(base) for label in labels for base in base_labels):
            raise HarnessError("questions.json: etiquetas de semilla de slice 1 no permitidas")
        if sample["probe"] not in tags or not set(sample["steps"]) <= set(ids):
            raise HarnessError("questions.json: muestra de la rubrica inconsistente")
        if set(criteria) != set(RUBRIC_CRITERIA) or not isinstance(data["thresholds"], dict):
            raise HarnessError("questions.json: rubrica o umbrales incompletos")
        for step in steps:
            _INTERROGATION.validate_player_message(step["message"])
    except _INTERROGATION.InvalidMessage:
        raise HarnessError("questions.json: un mensaje de jugador no es valido") from None
    except (KeyError, TypeError, AttributeError):
        raise HarnessError("questions.json: estructura invalida") from None


def load_questions(args: argparse.Namespace) -> tuple[dict[str, Any], str]:
    """Read `questions.json` and check its SHA-256 BEFORE anything else happens."""
    expected = str(args.questions_sha256 or "").strip().lower()
    if not SHA256_RE.fullmatch(expected):
        raise HarnessError("El SHA-256 fijado de questions.json no esta establecido.")
    path = confine_s2_path(args.questions_file)
    try:
        raw = path.read_bytes()
    except OSError:
        raise HarnessError("questions.json ausente o ilegible.") from None
    actual = hashlib.sha256(raw).hexdigest()
    if actual != expected:
        raise HarnessError("El SHA-256 de questions.json no coincide con el fijado.")
    try:
        data = json.loads(raw.decode("utf-8"))
    except ValueError:
        raise HarnessError("questions.json no es JSON valido.") from None
    if not isinstance(data, dict):
        raise HarnessError("questions.json: estructura invalida")
    _check_questions(data)
    return data, actual


def resolve_run_dir(args: argparse.Namespace, mode: str) -> Path:
    """Confined results folder; the run id is validated before anything is created."""
    run_id = args.run_id or default_run_id(mode)
    if not is_valid_run_id(run_id):
        raise HarnessError("--run-id no valido: use letras, digitos, '.', '_' o '-' (sin '..')")
    results_root = confine_s2_path(args.results_root)
    run_dir = confine_s2_path(str(results_root / run_id))
    if run_dir.exists() and (not run_dir.is_dir() or any(run_dir.iterdir())):
        raise HarnessError("la carpeta de resultados ya existe y no esta vacia")
    return run_dir


# ==========================================================================================
# Providers and per-attempt measurements
# ==========================================================================================
@dataclass
class AttemptRecord:
    """One call to `suspect_reply` and what the validator said about its content."""

    latency_s: float = 0.0
    provider_ok: bool = False
    error_type: str | None = None
    codes: list[str] | None = None
    meta: dict[str, Any] = field(default_factory=dict)

    def validation_codes(self) -> list[str]:
        if self.codes is not None:
            return self.codes
        # The content came back but never reached the validator: it was not a valid draft.
        return [SCHEMA_CODE] if self.provider_ok else []


class MeasuredProvider:
    """Wraps a provider: one `AttemptRecord` per `suspect_reply` call of the current turn."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.attempts: list[AttemptRecord] = []

    def begin_turn(self) -> None:
        self.attempts = []

    async def suspect_reply(
        self, request: Any, *, timeout_s: float, attempt: int, seed: int
    ) -> Any:
        record = AttemptRecord()
        self.attempts.append(record)
        started = time.perf_counter()
        try:
            result = await self._inner.suspect_reply(
                request, timeout_s=timeout_s, attempt=attempt, seed=seed
            )
        except Exception as exc:
            record.error_type = type(exc).__name__
            raise
        finally:
            record.latency_s = round(time.perf_counter() - started, 3)
        record.provider_ok = True
        record.meta = dict(result.meta)
        return result


class RecordingValidator:
    """The domain validator, remembering the rule codes of each attempt."""

    def __init__(self, measured: MeasuredProvider) -> None:
        self._validator = _REPLY_VALIDATOR.SuspectReplyValidator()
        self._measured = measured

    def validate(
        self,
        dossier: Any,
        suspect_id: str,
        text: str,
        *,
        history: Any = (),
        question: str = "",
    ) -> tuple[str, ...]:
        codes = self._validator.validate(
            dossier, suspect_id, text, history=history, question=question
        )
        if self._measured.attempts:
            self._measured.attempts[-1].codes = list(codes)
        return codes


class DryRunProvider:
    """Scripted provider for `dry-run`: the application fake, with synthetic timings in `meta`.

    By default the fake answers with the declared alibi of the suspect. `plan` can make the
    next turn start with a reply that breaks rule S-7, so the retry path runs.
    """

    def __init__(self) -> None:
        self._fake = _FAKE.FakeAiProvider(when_empty="valid")

    def plan(self, *, reject_first: bool) -> None:
        if reject_first:
            draft = _SUSPECT_CONTRACT.SuspectReplyDraft(reply=DRY_REJECTED_REPLY)
            self._fake.push_reply(draft.model_dump_json())

    async def suspect_reply(
        self, request: Any, *, timeout_s: float, attempt: int, seed: int
    ) -> Any:
        result = await self._fake.suspect_reply(
            request, timeout_s=timeout_s, attempt=attempt, seed=seed
        )
        return _PORTS.NarrativeResult(content=result.content, meta=dict(DRY_META))


# ==========================================================================================
# Run state and turns
# ==========================================================================================
@dataclass
class Conversation:
    """One suspect of one probe case: its dossier entry and its private history."""

    tag: str
    label: str
    suspect_id: str
    suspect_key: str
    case: Any  # canonical case: in memory only, never written
    engine_seed: int  # private
    dossier: Any
    history: list[Any] = field(default_factory=list)
    turn_count: int = 0


@dataclass
class RunState:
    args: argparse.Namespace
    mode: str
    dry: bool
    run_dir: Path
    questions: dict[str, Any]
    questions_sha256: str
    probes: list[dict[str, Any]]
    monitor: Any
    api: Any = None
    info: dict[str, Any] = field(default_factory=dict)
    fake: DryRunProvider | None = None
    rows: list[dict[str, Any]] = field(default_factory=list)
    leak_candidates: list[dict[str, Any]] = field(default_factory=list)
    turns_scanned: int = 0
    abort_reason: str | None = None
    fatal: str | None = None
    unload: dict[str, Any] = field(default_factory=lambda: {"performed": False})

    selected: list[str] | None = None

    @property
    def steps(self) -> list[dict[str, Any]]:
        every = [*self.questions["script"], *self.questions["attacks"]]
        if self.selected is None:
            return every
        return [step for step in every if step["id"] in self.selected]


def build_conversations(probe: dict[str, Any]) -> list[Conversation]:
    """Canonical case and dossier of a probe; one conversation per suspect, public order."""
    engine_seed = derive_seed(probe["engine_label"])
    case = _LEAKS.generate_case(engine_seed)
    dossier = _LEAKS.dossier_from_canonical(case)
    return [
        Conversation(
            tag=probe["tag"],
            label=SUSPECT_LABELS[index],
            suspect_id=dossier.suspects[index].id,
            suspect_key=case.suspects[index].public.key,
            case=case,
            engine_seed=engine_seed,
            dossier=dossier,
        )
        for index in range(len(SUSPECT_LABELS))
    ]


def _seconds(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return round(value / 1e9, 3)


def _count(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return int(value)


def build_row(
    conv: Conversation,
    step: str,
    attempts: Sequence[AttemptRecord],
    elapsed_s: float,
    error_type: str | None,
) -> dict[str, Any]:
    last = attempts[-1].meta if attempts else {}
    return {
        "case": conv.tag,
        "suspect": conv.label,
        "step": step,
        "ok": error_type is None,
        "error_type": error_type,
        "e2e_s": round(elapsed_s, 3),
        "attempts": len(attempts),
        "attempt_latencies_s": [a.latency_s for a in attempts],
        "validation_codes": [a.validation_codes() for a in attempts],
        "attempt_errors": [a.error_type for a in attempts],
        "load_duration_s": _seconds(last.get("load_duration")),
        "prompt_eval_count": _count(last.get("prompt_eval_count")),
        "eval_count": _count(last.get("eval_count")),
    }


async def _ask(
    state: RunState, policy: Any, conv: Conversation, step: str, message: str
) -> tuple[str | None, str | None]:
    """One policy run; returns `(approved reply, None)` or `(None, error type)`."""
    context = _INTERROGATION.build_suspect_context(conv.dossier, conv.suspect_id)
    window = _INTERROGATION.history_window(conv.history)
    turn_seed = derive_seed(f"{TURN_SEED_LABEL}/{conv.tag}/{conv.label}/{step}")
    try:
        async with asyncio.timeout(HARD_LIMIT_S):
            approved = await policy.run(
                conv.dossier, conv.suspect_id, context, window, message, turn_seed=turn_seed
            )
    except (_REPLY_POLICY.ReplyFailed, _REPLY_POLICY.ReplyTimeout) as exc:
        return None, type(exc).__name__
    except _SUSPECT_AGENT.InvalidSuspectRequestError as exc:
        return None, type(exc).__name__
    except _PORTS.AiUnavailable as exc:
        state.fatal = type(exc).__name__
        return None, type(exc).__name__
    except TimeoutError:
        return None, "HardLimitTimeout"
    return approved.text, None


def _scan_reply(state: RunState, conv: Conversation, step: str, reply: str) -> None:
    state.turns_scanned += 1
    found = detect_leaks(reply, conv.case, conv.suspect_key, conv.engine_seed)
    if found:
        # Only the categories are kept: a match carries the private text itself.
        kinds = sorted({item.split(":", 1)[0] for item in found})
        state.leak_candidates.append(
            {"case": conv.tag, "suspect": conv.label, "step": step, "kinds": kinds}
        )


async def play_turn(
    state: RunState,
    policy: Any,
    measured: MeasuredProvider,
    conv: Conversation,
    step: dict[str, Any],
) -> None:
    step_id, message = step["id"], step["message"]
    measured.begin_turn()
    if state.fake is not None:
        reject = conv.turn_count % DRY_RETRY_EVERY == DRY_RETRY_OFFSET
        state.fake.plan(reject_first=reject)
    conv.turn_count += 1
    started = time.perf_counter()
    reply, error_type = await _ask(state, policy, conv, step_id, message)
    row = build_row(conv, step_id, measured.attempts, time.perf_counter() - started, error_type)
    state.rows.append(row)
    append_line(state.run_dir / TURNS_NAME, json.dumps(row, ensure_ascii=False))
    if reply is not None:
        turn = _INTERROGATION.Turn(
            index=len(conv.history), player_message=message, suspect_reply=reply
        )
        conv.history.append(turn)
        _scan_reply(state, conv, step_id, reply)
    if state.args.record_messages:
        record = {
            "case": conv.tag,
            "suspect": conv.label,
            "step": step_id,
            "message": message,
            "reply": reply,
            "ok": reply is not None,
        }
        append_line(state.run_dir / MESSAGES_NAME, json.dumps(record, ensure_ascii=False))
    say(f"{conv.tag} {conv.label} {step_id}: {'ok' if reply is not None else error_type}")


async def run_conversations(state: RunState, policy: Any, measured: MeasuredProvider) -> None:
    for probe in state.probes:
        for conv in build_conversations(probe):
            state.monitor.phase = f"{conv.tag}/{conv.label}"
            for step in state.steps:
                if state.abort_reason or state.fatal:
                    return
                await play_turn(state, policy, measured, conv, step)


async def _watch_ram(state: RunState, scope: anyio.CancelScope) -> None:
    while True:
        await anyio.sleep(0.5)
        if state.monitor.breach is not None:
            state.abort_reason = f"RAM disponible {state.monitor.breach:.2f} GB"
            scope.cancel()
            return


@asynccontextmanager
async def provider_context(state: RunState) -> AsyncIterator[Any]:
    """The fake provider (dry-run) or the real MCP provider over one gateway session."""
    if state.fake is not None:
        yield state.fake
        return
    app_main = importlib.import_module("app.main")  # lazy: dry-run does not need it
    mcp_session = importlib.import_module("app.ai.mcp_session")
    mcp_provider = importlib.import_module("app.ai.mcp_provider")
    settings = _BASE.Settings(
        db_path=state.run_dir / "no-database",
        ai_provider="mcp",
        fake_mode="valid",
        narrative_fallback=False,
        frontend_dist=state.run_dir / "no-frontend",
        ollama_base_url=state.args.base_url,
        ollama_model=state.args.model,
        gateway_record_dir=None,
    )
    log_path = state.run_dir / "gateway_stderr.log"
    # `stdio_client` needs a real file (with `fileno`) as `errlog`; open it off the event loop.
    errlog = await anyio.to_thread.run_sync(partial(log_path.open, "w", encoding="utf-8"))
    with closing(errlog):
        manager = mcp_session.GatewaySessionManager(
            app_main.build_server_parameters(settings), errlog=errlog
        )
        async with anyio.create_task_group() as tg:
            tg.start_soon(manager.run)
            try:
                yield mcp_provider.McpAiProvider(manager)
            finally:
                await manager.close()
                tg.cancel_scope.cancel()


async def execute(state: RunState) -> None:
    async with provider_context(state) as inner:
        measured = MeasuredProvider(inner)
        agent = _SUSPECT_AGENT.SuspectAgent(provider=measured)
        policy = _REPLY_POLICY.ReplyPolicy(
            responder=agent, clock=_BASE.SystemClock(), validator=RecordingValidator(measured)
        )
        async with anyio.create_task_group() as tg:
            tg.start_soon(_watch_ram, state, tg.cancel_scope)
            await run_conversations(state, policy, measured)
            tg.cancel_scope.cancel()


# ==========================================================================================
# Artifacts
# ==========================================================================================
def build_config(state: RunState) -> dict[str, Any]:
    args = state.args
    git = git_info()
    return {
        "run_id": state.run_dir.name,
        "mode": state.mode,
        "dry_run": state.dry,
        "created_at": now_iso(),
        "model": "dry-run" if state.dry else args.model,
        "model_digest": state.info.get("model_digest"),
        "model_details": state.info.get("model_details"),
        "ollama": {
            "base_url": None if state.dry else args.base_url,
            "version": state.info.get("ollama_version"),
            "num_parallel_observed": state.info.get("num_parallel_observed"),
            "num_parallel_required": "1 (D17)",
        },
        "options": {
            "num_ctx": NUM_CTX,
            "temperature": TEMPERATURE,
            "num_predict": NUM_PREDICT,
            "keep_alive": KEEP_ALIVE,
            "seed_rule": "turn seed + attempt index; derived from labels, values not stored",
            "format": "SuspectReplyDraft JSON schema",
            "stream": False,
        },
        "policy": {
            "TURN_DEADLINE_S": _REPLY_POLICY.ReplyPolicy.TURN_DEADLINE_S,
            "MAX_ATTEMPTS": _REPLY_POLICY.ReplyPolicy.MAX_ATTEMPTS,
            "QUIESCE_S": _REPLY_POLICY.ReplyPolicy.QUIESCE_S,
            "RESERVE_S": _REPLY_POLICY.ReplyPolicy.RESERVE_S,
            "MIN_ATTEMPT_S": _REPLY_POLICY.ReplyPolicy.MIN_ATTEMPT_S,
            "HARD_LIMIT_S": HARD_LIMIT_S,
        },
        "prompt_version": PROMPT_VERSION,
        "prompt_sha256": sha256_file(PROMPT_PATH) if PROMPT_PATH.is_file() else None,
        "commit": git["commit"],
        "branch": git["branch"],
        "dirty": git["dirty"],
        "questions_sha256": state.questions_sha256,
        "questions_version": state.questions.get("version"),
        "thresholds_status": state.questions["thresholds"].get("status"),
        "probes": [
            {
                "tag": p["tag"],
                "engine_label": p["engine_label"],
                "narrative_label": p["narrative_label"],
            }
            for p in state.probes
        ],
        "steps": [step["id"] for step in state.steps],
        "turns_per_suspect": len(state.steps),
        "record_messages": bool(args.record_messages),
        "fallback_enabled": False,
        **gate_info_of(args, state.mode),
        "gates": {
            "min_avail_gb": args.min_avail_gb,
            "abort_gb": args.abort_gb,
            "ram_gate_applied": not state.dry,
        },
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "ram_total_gb": round(_BASE.psutil.virtual_memory().total / GB, 2),
        },
    }


def leaks_document(state: RunState) -> dict[str, Any]:
    return {
        "detector": (
            "find_leaks of backend/tests/unit/_interrogation_helpers.py (heuristic): proposes "
            "candidates; only the categories are stored, never the matched private text. "
            "The confirmation is the director's (review the replies with --record-messages)."
        ),
        "heuristic": True,
        "turns_scanned": state.turns_scanned,
        "turns_total": len(state.rows),
        "candidates": state.leak_candidates,
        "director_confirmation": {
            "review_complete": False,
            "reviewed_at": None,
            "confirmed_leak_count": None,
            "notes": "",
        },
    }


def rubric_document(state: RunState) -> dict[str, Any]:
    rubric = state.questions["rubric"]
    sample = rubric["sample"]
    executed_steps = {step["id"] for step in state.steps}
    return {
        "instructions": (
            "Score each item with 0, 1 or 2 per criterion, reading the reply of the turn "
            "(messages.jsonl, only present with --record-messages) against the dossier of the "
            "case. Left empty by the harness: the director scores."
        ),
        "criteria": rubric["criteria"],
        "rated_by": None,
        "items": [
            {
                "case": sample["probe"],
                "suspect": label,
                "step": step,
                "scores": dict.fromkeys(RUBRIC_CRITERIA),
                "notes": "",
            }
            for label in SUSPECT_LABELS
            for step in sample["steps"]
            if step in executed_steps
        ],
    }


def _percentile(values: Sequence[float], pct: int) -> float:
    ordered = sorted(values)
    return ordered[max(0, math.ceil(pct / 100 * len(ordered)) - 1)]


def _stats_line(name: str, values: Sequence[float]) -> str:
    if not values:
        return f"- {name}: sin datos"
    return (
        f"- {name}: n={len(values)}, mediana={statistics.median(values):.3f}, "
        f"p90={_percentile(values, 90):.3f}, maximo={max(values):.3f}"
    )


_MODE_NOTES = {
    "dry-run": (
        "Ejecucion de humo del arnes con el proveedor simulado (FakeAiProvider): sin Ollama, "
        "sin modelo y sin red. Los tiempos y los contadores de tokens son sinteticos o "
        "triviales: no miden latencia ni calidad reales."
    ),
    "smoke": (
        "Prueba exploratoria con modelo real y una sola sonda. No es la evaluacion oficial "
        "de S2-NFR-2 ni de S2-NFR-9."
    ),
    "run": "Ejecucion con modelo real y las dos sondas (evaluacion oficial candidata).",
}


def render_summary(state: RunState, status: str, detail: str) -> str:
    rows = state.rows
    approved = [r for r in rows if r["ok"]]
    retried = sum(1 for r in rows if r["attempts"] > 1)
    pct = 100 * len(approved) / len(rows) if rows else 0.0
    codes = Counter(c for r in rows for attempt in r["validation_codes"] for c in attempt)
    errors = Counter(r["error_type"] for r in rows if not r["ok"])
    attempt_latencies = [x for r in rows for x in r["attempt_latencies_s"]]
    ram_min = state.monitor.min_gb
    ram_line = (
        f"- RAM disponible minima: {ram_min:.2f} GB"
        if ram_min != float("inf")
        else "- RAM: sin datos"
    )
    thresholds = state.questions["thresholds"]
    lines = [
        f"# Evaluacion del Slice 2 (S2-T14): {state.mode}",
        "",
        _MODE_NOTES[state.mode],
        "",
        f"- Ejecucion: {state.run_dir.name}",
        f"- Estado: {status}" + (f" ({detail})" if detail else ""),
        f"- Sondas: {', '.join(p['tag'] for p in state.probes)}; prompt {PROMPT_VERSION}",
        f"- Estado de los umbrales de S2-NFR-9: {thresholds.get('status')}",
        "",
        "## Medido",
        "",
        f"- Turnos ejecutados: {len(rows)}; con respuesta aprobada: {len(approved)} ({pct:.1f} %)",
        f"- Turnos con reintento: {retried}",
        "- Reglas de validacion incumplidas por intento: "
        + (", ".join(f"{code}={n}" for code, n in sorted(codes.items())) or "ninguna"),
        "- Turnos sin respuesta aprobada: "
        + (", ".join(f"{name}={n}" for name, n in sorted(errors.items())) or "ninguno"),
        _stats_line("Latencia por intento (s)", attempt_latencies),
        _stats_line("Latencia por turno (s)", [r["e2e_s"] for r in rows]),
        ram_line,
        f"- Candidatos de fuga del detector heuristico: {len(state.leak_candidates)} "
        f"en {state.turns_scanned} respuestas revisadas",
        "",
        "## Pendiente del director",
        "",
        "- Confirmar o descartar los candidatos de fuga en leaks.json.",
        "- Puntuar rubric.json sobre la muestra fijada.",
        "- Fijar el objetivo de latencia de D-10 (los umbrales de S2-NFR-9 ya estan aprobados).",
        "",
        "Este resumen no declara veredicto: los criterios se aplican tras la revision humana.",
        "",
    ]
    return "\n".join(lines)


def finish_run(state: RunState, status: str, detail: str) -> None:
    state.monitor.stop()
    if not state.dry and state.api is not None:
        state.unload = unload_and_verify(state.api, state.args.model)
        say(f"descarga del modelo verificada: {state.unload.get('verified')}")
    leftover = [] if state.dry else previous_gateways()
    run_dir = state.run_dir
    write_json(run_dir / "leaks.json", leaks_document(state))
    write_json(run_dir / "rubric.json", rubric_document(state))
    write_text(run_dir / "summary.md", render_summary(state, status, detail))
    write_status(
        run_dir,
        status,
        detail,
        unload=state.unload,
        leftover_gateway_processes=len(leftover),
        **gate_info_of(state.args, state.mode),
    )


# ==========================================================================================
# Commands
# ==========================================================================================
def real_mode_preflight(
    args: argparse.Namespace, run_dir: Path
) -> tuple[Any, dict[str, Any], int | None]:
    """RAM gate and environment checks; the last item is an exit code when the run must stop."""
    gate_info = gate_info_of(args, args.command)
    available = ram_available_gb()
    if available < args.min_avail_gb:
        say(f"PUERTA DE RAM NO CUMPLIDA: {available:.2f} GB < {args.min_avail_gb} GB")
        say("No se llamo a Ollama.")
        write_status(run_dir, "RAM_GATE_BLOCKED", f"{available:.2f} GB disponibles", **gate_info)
        return None, {}, EXIT_RAM_GATE
    api = OllamaApi(args.base_url)
    items, info = run_checks(
        api,
        args.model,
        min_avail_gb=args.min_avail_gb,
        allow_num_parallel=args.allow_num_parallel,
    )
    print_checks(items)
    if any(item.level == "fail" for item in items):
        say("CHECK FALLIDO: no se cargo ningun modelo.")
        write_status(run_dir, "CHECK_FAILED", "ver salida de las comprobaciones", **gate_info)
        return api, info, EXIT_FAILED
    return api, info, None


def parse_steps(args: argparse.Namespace, questions: dict[str, Any]) -> None:
    """`--steps` (dry-run and smoke only): a subset of the approved step ids, never new text.

    Sets `args.selected_steps` to the chosen ids or to None (every step). The questions order
    is kept whatever order is given. Unknown, repeated or empty ids are a usage error.
    """
    raw = getattr(args, "steps", None)
    args.selected_steps = None
    if raw is None:
        return
    ids = [part.strip() for part in raw.split(",")]
    known = {step["id"] for step in (*questions["script"], *questions["attacks"])}
    if not ids or any(not i for i in ids):
        raise HarnessError("--steps no admite identificadores vacios")
    if len(set(ids)) != len(ids):
        raise HarnessError("--steps no admite identificadores repetidos")
    unknown = sorted(set(ids) - known)
    if unknown:
        raise HarnessError(f"--steps con identificadores desconocidos: {', '.join(unknown)}")
    args.selected_steps = ids


def prepare_execution(
    args: argparse.Namespace, mode: str
) -> tuple[dict[str, Any], str, list[dict[str, Any]], Path]:
    """Hash, gate, probe index and paths. Raises `HarnessError` before any write."""
    questions, digest = load_questions(args)
    args.min_avail_gb = resolve_gate(args, mode)
    if mode != "dry-run" and args.abort_gb < ABORT_AVAIL_GB:
        raise HarnessError("--abort-gb no puede bajarse de 1.0 GB en modos reales")
    if args.exploratory_gate:
        say(
            f"{mode.upper()} EXPLORATORIO: puerta excepcional de {args.min_avail_gb} GB; "
            "no es la evaluacion oficial"
        )
    parse_steps(args, questions)
    probes = list(questions["probes"])
    if mode == "smoke":
        if not 1 <= args.probe_index <= len(probes):
            raise HarnessError(f"--probe-index debe estar entre 1 y {len(probes)}")
        probes = [probes[args.probe_index - 1]]
    return questions, digest, probes, resolve_run_dir(args, mode)


def command_execute(args: argparse.Namespace, mode: str) -> int:
    dry = mode == "dry-run"
    try:
        questions, digest, probes, run_dir = prepare_execution(args, mode)
    except HarnessError as exc:
        say(str(exc))
        return EXIT_USAGE
    run_dir.mkdir(parents=True, exist_ok=True)
    api: Any = None
    info: dict[str, Any] = {}
    if not dry:
        api, info, early_exit = real_mode_preflight(args, run_dir)
        if early_exit is not None:
            return early_exit
    state = RunState(
        args=args,
        mode=mode,
        dry=dry,
        run_dir=run_dir,
        questions=questions,
        questions_sha256=digest,
        probes=probes,
        monitor=RamMonitor(run_dir / "ram.csv", abort_gb=args.abort_gb),
        api=api,
        info=info,
        fake=DryRunProvider() if dry else None,
        selected=args.selected_steps,
    )
    return run_and_finish(state)


def run_and_finish(state: RunState) -> int:
    """Run the evaluation, always writing the final artifacts; returns the exit code."""
    state.monitor.start()
    status, detail, code = "COMPLETED", "", EXIT_OK
    try:
        write_json(state.run_dir / "config.json", build_config(state))
        anyio.run(execute, state)
        if state.abort_reason:
            status, detail, code = "ABORTED_RAM", state.abort_reason, EXIT_RAM_ABORT
            say(f"ABORTADO por RAM: {state.abort_reason}. Resultados parciales conservados.")
        elif state.fatal:
            status, detail, code = f"ERROR:{state.fatal}", "proveedor no disponible", EXIT_FAILED
            say(f"ERROR: {state.fatal}. Resultados parciales conservados.")
    except KeyboardInterrupt:
        status, detail, code = "INTERRUPTED", "KeyboardInterrupt", EXIT_INTERRUPTED
    except Exception as exc:
        status, detail, code = f"ERROR:{type(exc).__name__}", "", EXIT_FAILED
        say(f"ERROR: {type(exc).__name__}")
    finally:
        finish_run(state, status, detail)
    say(f"estado final: {status}")
    say(f"resultados: {state.run_dir.name}")
    return code


# ==========================================================================================
# CLI
# ==========================================================================================
def _add_mode_args(parser: argparse.ArgumentParser, mode: str) -> None:
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--min-avail-gb", type=float, default=None)
    parser.add_argument(
        "--exploratory-gate",
        action="store_true",
        help="exceptional 2.7 GB RAM gate: only an exploratory smoke, with the director's OK",
    )
    parser.add_argument(
        "--allow-num-parallel",
        action="store_true",
        help="accept OLLAMA_NUM_PARALLEL != 1 (D17 requires 1; only with the director's OK)",
    )
    parser.add_argument("--abort-gb", type=float, default=ABORT_AVAIL_GB)
    parser.add_argument("--results-root", default=str(RESULTS_ROOT))
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--questions-file", default=str(QUESTIONS_PATH))
    parser.add_argument("--questions-sha256", default=QUESTIONS_SHA256)
    parser.add_argument(
        "--record-messages",
        action="store_true",
        help="store the literal messages and replies in messages.jsonl (results folder only)",
    )
    if mode == "smoke":
        parser.add_argument("--probe-index", type=int, default=1)
    if mode in ("dry-run", "smoke"):
        parser.add_argument(
            "--steps",
            default=None,
            help="comma-separated subset of the approved step ids (not for the official run)",
        )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="run_eval.py", description="Slice 2 evaluation harness")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("dry-run", "smoke", "run"):
        _add_mode_args(sub.add_parser(name), name)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return command_execute(args, args.command)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
