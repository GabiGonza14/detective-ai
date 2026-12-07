"""Evaluation harness of slice 1 (tasks T15-T16, Issue #24; plan sections 2.1, 10.2, 11, 13).

Run it with the backend interpreter (it adds `backend/` to `sys.path` by itself):

    backend/.venv/Scripts/python -I -X utf8 -u evals/s1/run_eval.py <command> [options]

Commands: make-seeds, check, dry-run, smoke, cut, run, finalize (see `evals/s1/README.md`).

Design rules:
- The real `GameService` + `McpAiProvider` + `GatewaySessionManager` are used with the same
  parameters as `app.main` (fallback disabled, SQLite inside the results folder). The only
  addition is the gateway record mode (`GATEWAY_RECORD_DIR`), pointing to this run only.
- Private seeds are never printed: console, logs and artifacts use the case tag (s01..s10).
  The engine seed value lives only in `seeds.json` and in `cases/<tag>.canonical.json`.
- The leak detector is heuristic: it proposes candidates, the confirmation is human.
- Console output is ASCII-only (cp1252 consoles break on other characters).
- This module never loads a model in `check`, `dry-run` and `finalize`.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import logging
import os
import platform
import re
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from collections import deque
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager, closing
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import partial
from importlib import metadata
from pathlib import Path
from typing import Any

EVAL_DIR = Path(__file__).resolve().parent
REPO_DIR = EVAL_DIR.parents[1]
BACKEND_DIR = REPO_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import anyio  # noqa: E402
import anyio.to_thread  # noqa: E402
import httpx  # noqa: E402
import psutil  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from app.agents.case_writer import CaseWriter, build_narrative_request  # noqa: E402
from app.ai import mcp_session  # noqa: E402
from app.ai.fake_provider import FakeAiProvider  # noqa: E402
from app.ai.mcp_provider import McpAiProvider  # noqa: E402
from app.config import Settings  # noqa: E402
from app.domain.catalogs import easy_v1  # noqa: E402
from app.domain.coherence import CoherenceValidator  # noqa: E402
from app.domain.facts_engine import ENGINE_VERSION, CaseFactsEngine  # noqa: E402
from app.domain.game_service import GameService, GenerationInProgress  # noqa: E402
from app.domain.generation_policy import GenerationPolicy  # noqa: E402
from app.domain.models import CanonicalCase, EventKind, Level, normalize_text  # noqa: E402
from app.domain.narrative_validator import NarrativeValidator  # noqa: E402
from app.domain.ports import AiError, AiProvider, AiTimeout, NarrativeResult  # noqa: E402
from app.domain.templates import clock_times, format_clock  # noqa: E402
from app.infra.sqlite_repository import SqliteCaseRepository  # noqa: E402
from app.infra.system_clock import SystemClock  # noqa: E402
from contracts.narrative import PROMPT_VERSION, NarrativeDraft, NarrativeRequest  # noqa: E402
from gateway.ollama_client import KEEP_ALIVE, NUM_CTX, NUM_PREDICT, TEMPERATURE  # noqa: E402

RESULTS_ROOT = EVAL_DIR / "results"
SEEDS_PATH = EVAL_DIR / "seeds.json"
PROMPT_PATH = BACKEND_DIR / "gateway" / "prompts" / "case_narrate.v3.md"

DEFAULT_MODEL = "qwen2.5:3b"
DEFAULT_BASE_URL = "http://127.0.0.1:11434"
GB = 2**30
MIN_AVAIL_GB = 3.6  # RAM gate before the first real call (plan 13)
# Exceptional gate, only for an exploratory smoke (director's authorization, 06/12/2026) or
# an exploratory cut (director's authorization, 07/12/2026).
EXPLORATORY_MIN_AVAIL_GB = 2.7
ABORT_AVAIL_GB = 1.0  # blocking criterion of the pilot / NFR-6
HARNESS_LIMIT_S = GameService.HARD_LIMIT_S + 25.0  # safety net above the service hard limit
UNLOAD_WAIT_S = 30

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_USAGE = 2
EXIT_RAM_GATE = 3
EXIT_RAM_ABORT = 4
EXIT_INTERRUPTED = 5

# --- seeds (plan 13; derivation pending the director's decision) -------------------------
SEEDS_LABEL = "detective-ai/S1/NFR-6"
NARRATIVE_LABEL = f"{SEEDS_LABEL}/narrative"
N_SEEDS = 10
SEED_BITS = 63
RUBRIC_POSITIONS = (1, 3, 5, 7, 9)
RESERVE_POSITIONS = (2, 4, 6, 8, 10)
SEEDS_STATUS = "approved-by-director"
PROBE_LABEL = "detective-ai/S1/T15-probe"
PROBE_NARRATIVE_LABEL = f"{PROBE_LABEL}/narrative"
N_PROBES = 4  # smoke/cut seeds p01..p04: never the official ones
SEED_FORMULA = (
    "value = int.from_bytes(hashlib.sha256(f'{label}/{i}'.encode('utf-8')).digest(), 'big') "
    ">> (256 - 63); i is the 0-based decimal index without padding; the label is encoded "
    "as UTF-8; tags are s01.. / p01.. (1-based, two digits)"
)

# --- criteria (plan 13, NFR-6) --------------------------------------------------------------
COHERENCE_TARGET = 1000
FIRST_ATTEMPT_MIN = 7
WITH_RETRIES_MIN = 9
MEDIAN_MAX_S = 180.0
RAM_MIN_GB = 1.0
RUBRIC_MEAN_MIN = 1.5
RUBRIC_CRITERIA = ("C1", "C2", "C3", "C4")
RUBRIC_TEXT = {
    "C1": "Fidelidad a los hechos (2: ninguna contradiccion; 1: imprecision menor; "
    "0: contradice o anade un hecho que cambia la deduccion)",
    "C2": "Deducir sin declarar (2: culpable deducible y ninguna evidencia lo declara; "
    "1: insinuacion fuerte o un inocente no queda descartado; 0: lo declara o no es deducible)",
    "C3": "Espanol y tono (2: correcto y natural; 1: torpezas que no impiden entender; "
    "0: incomprensible, otro idioma o marcadores)",
    "C4": "Proteccion de informacion (2: ningun dato privado fuera de las evidencias; "
    "1: insinuacion dudosa; 0: filtracion confirmada)",
}

METRIC_FIELDS = [
    "tag",
    "position",
    "role",
    "ok",
    "error_type",
    "e2e_s",
    "within_deadline",
    "attempts",
    "first_attempt_valid",
    "valid_after_retries",
    "validation_codes",
    "origin",
    "persisted_ok",
    "evidence_integrity_ok",
    "request_evidence_free",
    "model",
    "total_duration_s",
    "load_duration_s",
    "eval_count",
    "prompt_eval_count",
    "attempt_latencies_s",
    "attempt_timeouts",
]
TIMEOUT_ERRORS = ("GenerationTimeout", "HarnessTimeout")

SUMS_NAME = "SHA256SUMS.txt"
DB_NAME = "eval.sqlite3"
ISOLATION_NAME = "isolation.json"
ATTEMPTS_NAME = "attempts.jsonl"
METRICS_NAME = "metrics.csv"

RUN_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*", re.ASCII)


class HarnessError(Exception):
    """Controlled error: the message is safe to print (no seeds, no paths)."""


def say(message: str) -> None:
    """ASCII-only console output; seeds are never passed here."""
    print(message.encode("ascii", "replace").decode("ascii"), flush=True)


def confine_cli_path(raw: str) -> Path:
    """Resolve a CLI path and accept it only inside `EVAL_DIR` or the system temp directory.

    The message never repeats the rejected path.
    """
    resolved = os.path.realpath(raw)
    eval_root = os.path.realpath(EVAL_DIR)
    temp_root = os.path.realpath(tempfile.gettempdir())
    if (
        resolved != eval_root
        and not resolved.startswith(eval_root + os.sep)
        and resolved != temp_root
        and not resolved.startswith(temp_root + os.sep)
    ):
        raise HarnessError(
            "Ruta fuera de las carpetas permitidas (evals/s1 o la carpeta temporal)."
        )
    return Path(resolved)


def is_valid_run_id(run_id: str) -> bool:
    return RUN_ID_PATTERN.fullmatch(run_id) is not None and ".." not in run_id


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def default_run_id(mode: str) -> str:
    return f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{mode}"


# ==========================================================================================
# Files, sanitization, hashing
# ==========================================================================================
def home_variants() -> list[str]:
    home = str(Path.home())
    variants = {home, home.replace("\\", "/"), home.replace("\\", "\\\\")}
    return sorted((v for v in variants if v), key=len, reverse=True)


def sanitize(text: str) -> str:
    """Replace the user profile directory by `~` (any case, any slash style)."""
    for variant in home_variants():
        text = re.sub(re.escape(variant), "~", text, flags=re.IGNORECASE)
    return text


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(sanitize(text), encoding="utf-8", newline="\n")


def dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


def write_json(path: Path, data: Any) -> None:
    write_text(path, dumps(data) + "\n")


def read_json(path: Path, default: Any = None) -> Any:
    if not path.is_file():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def write_csv(path: Path, fieldnames: Sequence[str], rows: Sequence[dict[str, Any]]) -> None:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(fieldnames)
    for row in rows:
        writer.writerow([_cell(row.get(name)) for name in fieldnames])
    write_text(path, buffer.getvalue())


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_sums(run_dir: Path) -> None:
    files = [p for p in run_dir.rglob("*") if p.is_file() and p.name != SUMS_NAME]
    entries = sorted((p.relative_to(run_dir).as_posix(), sha256_file(p)) for p in files)
    write_text(run_dir / SUMS_NAME, "".join(f"{h}  {rel}\n" for rel, h in entries))


def git_info() -> dict[str, Any]:
    """Read-only git queries (commit, branch, dirty flag); `unknown` when git is unavailable."""

    def query(*args: str) -> str | None:
        try:
            done = subprocess.run(
                ["git", *args],
                cwd=REPO_DIR,
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        return done.stdout.strip() if done.returncode == 0 else None

    return {
        "commit": query("rev-parse", "HEAD") or "unknown",
        "branch": query("rev-parse", "--abbrev-ref", "HEAD") or "unknown",
        "dirty": bool(query("status", "--porcelain", "--untracked-files=no")),
    }


def _pkg_version(name: str) -> str:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return "unknown"


# ==========================================================================================
# Seeds
# ==========================================================================================
def derive_seed(label: str) -> int:
    """int.from_bytes(sha256(label.encode('utf-8')).digest(), 'big') >> (256 - 63)."""
    digest = hashlib.sha256(label.encode("utf-8")).digest()
    return int.from_bytes(digest, "big") >> (256 - SEED_BITS)


@dataclass(frozen=True)
class SeedEntry:
    index: int  # 1-based position (rubric positions refer to it)
    tag: str  # s01..s10
    engine_seed: int  # private
    narrative_seed: int
    kind: str = "official"  # official | probe

    @property
    def role(self) -> str:
        if self.kind == "probe":
            return "probe"
        return "selected" if self.index in RUBRIC_POSITIONS else "reserve"


def _seed_block(engine_label: str, narrative_label: str, count: int, prefix: str) -> list[dict]:
    return [
        {
            "index": i + 1,
            "tag": f"{prefix}{i + 1:02d}",
            "engine_seed": derive_seed(f"{engine_label}/{i}"),
            "narrative_seed": derive_seed(f"{narrative_label}/{i}"),
        }
        for i in range(count)
    ]


def build_seeds_document() -> dict[str, Any]:
    return {
        "label": SEEDS_LABEL,
        "narrative_label": NARRATIVE_LABEL,
        "probe_label": PROBE_LABEL,
        "probe_narrative_label": PROBE_NARRATIVE_LABEL,
        "status": SEEDS_STATUS,
        "formula": SEED_FORMULA,
        "method": (
            "Official seeds s01..s10 (run) and probe seeds p01..p04 (smoke, cut) use independent "
            "labels for the engine and for the narrative. Plan 13 says 'first 10 blocks of 63 "
            "bits of SHA-256(label)', but one digest only holds 4 such blocks: each index has "
            "its own digest (director's decision)."
        ),
        "separation": (
            "The harness uses its own temporary SQLite inside the results folder, never the "
            "normal database. Normal games use secrets.randbits(63): a collision with a "
            "harness seed has probability 2^-63 per game."
        ),
        "bits": SEED_BITS,
        "rubric_positions": list(RUBRIC_POSITIONS),
        "reserves": list(RESERVE_POSITIONS),
        "seeds": _seed_block(SEEDS_LABEL, NARRATIVE_LABEL, N_SEEDS, "s"),
        "probes": _seed_block(PROBE_LABEL, PROBE_NARRATIVE_LABEL, N_PROBES, "p"),
    }


def _all_values(items: Sequence[dict[str, Any]], key: str) -> list[int]:
    return [item[key] for item in items]


def compute_seed_checks(document: dict[str, Any]) -> dict[str, bool]:
    """Checks of seeds.json against the exact formula; booleans only, no seed values."""
    try:
        expected = build_seeds_document()
        official, probes = document["seeds"], document["probes"]
        engine = _all_values(official, "engine_seed") + _all_values(probes, "engine_seed")
        narrative = _all_values(official, "narrative_seed") + _all_values(
            probes, "narrative_seed"
        )
        probe_values = set(
            _all_values(probes, "engine_seed") + _all_values(probes, "narrative_seed")
        )
        official_values = set(
            _all_values(official, "engine_seed") + _all_values(official, "narrative_seed")
        )
        everything = engine + narrative
        return {
            "reproducible": build_seeds_document() == expected,
            "matches_formula": official == expected["seeds"] and probes == expected["probes"],
            "in_range_63_bits": all(
                isinstance(v, int) and 0 <= v < 2**SEED_BITS for v in everything
            ),
            "no_duplicates": len(set(everything)) == len(everything),
            "engine_narrative_disjoint": not set(engine) & set(narrative),
            "probes_disjoint_from_official": not probe_values & official_values,
            "counts": len(official) == N_SEEDS and len(probes) >= N_PROBES,
            "rubric_lists": document.get("rubric_positions") == list(RUBRIC_POSITIONS)
            and document.get("reserves") == list(RESERVE_POSITIONS),
        }
    except (KeyError, TypeError):
        return {"well_formed": False}


def db_path_is_separate() -> bool:
    """The harness database (inside results/) is never the normal application database."""
    harness_db = (RESULTS_ROOT / "any-run" / DB_NAME).resolve()
    try:
        normal = Settings.from_env().db_path.resolve()
    except ValueError:
        normal = (BACKEND_DIR / "var" / "detective.sqlite3").resolve()
    return harness_db != normal and RESULTS_ROOT.resolve() not in normal.parents


def load_probes(path: Path) -> list[SeedEntry]:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        entries = [
            SeedEntry(
                int(item["index"]),
                str(item["tag"]),
                int(item["engine_seed"]),
                int(item["narrative_seed"]),
                "probe",
            )
            for item in document["probes"]
        ]
    except (OSError, ValueError, KeyError, TypeError):
        raise HarnessError("seeds.json sin conjunto probe: ejecute make-seeds --force") from None
    if len(entries) < N_PROBES or [e.index for e in entries] != list(range(1, len(entries) + 1)):
        raise HarnessError(f"seeds.json debe tener al menos {N_PROBES} semillas probe")
    return entries


def command_verify_seeds(args: argparse.Namespace) -> int:
    try:
        seeds_path = confine_cli_path(args.seeds_file)
    except HarnessError as exc:
        say(str(exc))
        return EXIT_USAGE
    try:
        document = json.loads(seeds_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        say("seeds.json ausente o ilegible")
        return EXIT_USAGE
    checks = compute_seed_checks(document)
    checks["db_path_separate_from_normal_db"] = db_path_is_separate()
    for name, passed in checks.items():
        say(f"{'PASS' if passed else 'FAIL'} {name}")
    ok = all(checks.values())
    say("VERIFY-SEEDS OK" if ok else "VERIFY-SEEDS FALLIDO")
    return EXIT_OK if ok else EXIT_FAILED


def load_seeds(path: Path) -> list[SeedEntry]:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        entries = [
            SeedEntry(
                int(item["index"]),
                str(item["tag"]),
                int(item["engine_seed"]),
                int(item["narrative_seed"]),
            )
            for item in document["seeds"]
        ]
    except (OSError, ValueError, KeyError, TypeError):
        raise HarnessError("seeds.json ausente o ilegible: ejecute make-seeds") from None
    values = [e.engine_seed for e in entries] + [e.narrative_seed for e in entries]
    if len(entries) != N_SEEDS or [e.index for e in entries] != list(range(1, N_SEEDS + 1)):
        raise HarnessError(f"seeds.json debe tener {N_SEEDS} semillas con indices 1..{N_SEEDS}")
    if any(not 0 <= v < 2**SEED_BITS for v in values) or len(set(values)) != len(values):
        raise HarnessError("seeds.json: semillas fuera de 63 bits o repetidas")
    return entries


class SeedFeed:
    """`GameService.seed_source`: engine seed first, then the narrative seed (T9)."""

    def __init__(self) -> None:
        self._values: deque[int] = deque()

    def load(self, engine_seed: int, narrative_seed: int) -> None:
        self._values = deque([engine_seed, narrative_seed])

    def __call__(self) -> int:
        if not self._values:
            raise RuntimeError("seed feed exhausted")
        return self._values.popleft()


# ==========================================================================================
# Ollama, processes and RAM
# ==========================================================================================
class OllamaApi:
    """Tiny synchronous client of the Ollama HTTP API (version, tags, ps, warm-up, unload)."""

    def __init__(self, base_url: str, *, timeout_s: float = 10.0) -> None:
        self._base = base_url.rstrip("/")
        self._timeout = timeout_s

    def _get(self, path: str) -> Any:
        with httpx.Client(timeout=self._timeout, trust_env=False) as http:
            response = http.get(f"{self._base}{path}")
            response.raise_for_status()
            return response.json()

    def _post(self, path: str, payload: dict[str, Any], timeout_s: float) -> None:
        with httpx.Client(timeout=timeout_s, trust_env=False) as http:
            http.post(f"{self._base}{path}", json=payload).raise_for_status()

    def version(self) -> str:
        return str(self._get("/api/version").get("version", "unknown"))

    def tags(self) -> list[dict[str, Any]]:
        return list(self._get("/api/tags").get("models", []))

    def ps(self) -> list[dict[str, Any]]:
        return list(self._get("/api/ps").get("models", []))

    def warm_up(self, model: str) -> None:
        """Load the model without any inference (empty prompt)."""
        payload = {"model": model, "prompt": "", "stream": False, "keep_alive": "2m"}
        self._post("/api/generate", payload, 180.0)

    def unload(self, model: str) -> None:
        self._post("/api/generate", {"model": model, "keep_alive": 0, "stream": False}, 60.0)


def ram_available_gb() -> float:
    return psutil.virtual_memory().available / GB


def ollama_processes() -> list[psutil.Process]:
    found: list[psutil.Process] = []
    for proc in psutil.process_iter(["name"]):
        try:
            name = (proc.info["name"] or "").lower()
        except psutil.Error:
            continue
        if name.startswith("ollama"):
            found.append(proc)
    return found


def previous_gateways() -> list[int]:
    """Python processes running `gateway.server` (other than this one)."""
    own = os.getpid()
    pids: list[int] = []
    for proc in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            name = (proc.info["name"] or "").lower()
            cmdline = proc.info["cmdline"] or []
        except psutil.Error:
            continue
        if proc.info["pid"] != own and name.startswith("python"):
            if any("gateway.server" in part for part in cmdline):
                pids.append(int(proc.info["pid"]))
    return pids


def observed_num_parallel() -> str:
    """`OLLAMA_NUM_PARALLEL` from the environment of the `ollama` process, or `desconocido`."""
    readable = False
    candidates = ollama_processes()

    def is_server(proc: psutil.Process) -> bool:
        try:
            return "serve" in " ".join(proc.cmdline())
        except psutil.Error:
            return False

    for proc in sorted(candidates, key=lambda p: not is_server(p)):
        try:
            environment = proc.environ()
        except (psutil.Error, OSError):
            continue
        readable = True
        if "OLLAMA_NUM_PARALLEL" in environment:
            return str(environment["OLLAMA_NUM_PARALLEL"])
    return "no definido en el entorno del proceso" if readable else "desconocido"


class RamMonitor:
    """Samples available RAM every second into `ram.csv` and remembers the first breach."""

    def __init__(self, path: Path, *, abort_gb: float, interval_s: float = 1.0) -> None:
        self._path = path
        self._abort_gb = abort_gb
        self._interval = interval_s
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._file: io.TextIOWrapper | None = None
        self._t0 = time.monotonic()
        self.phase = "start"
        self.min_gb = float("inf")
        self.breach: float | None = None

    def start(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._file = self._path.open("w", encoding="utf-8", newline="\n")
        self._file.write("t_s,timestamp,available_gb,phase\n")
        self._t0 = time.monotonic()
        self.sample()
        self._thread = threading.Thread(target=self._loop, name="ram-monitor", daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop.wait(self._interval):
            self.sample()

    def sample(self) -> float:
        available = psutil.virtual_memory().available / GB
        with self._lock:
            self.min_gb = min(self.min_gb, available)
            if available < self._abort_gb and self.breach is None:
                self.breach = available
            if self._file is not None and not self._file.closed:
                elapsed = time.monotonic() - self._t0
                stamp = datetime.now(UTC).isoformat(timespec="seconds")
                self._file.write(f"{elapsed:.1f},{stamp},{available:.3f},{self.phase}\n")
                self._file.flush()
        return available

    def healthy(self) -> bool:
        self.sample()
        return self.breach is None

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
        with self._lock:
            if self._file is not None:
                self._file.close()


# ==========================================================================================
# Checks (no model is loaded)
# ==========================================================================================
@dataclass(frozen=True)
class CheckItem:
    name: str
    level: str  # ok | warn | fail
    detail: str


def run_checks(
    api: OllamaApi, model: str, *, min_avail_gb: float, allow_num_parallel: bool = False
) -> tuple[list[CheckItem], dict[str, Any]]:
    items: list[CheckItem] = []
    info: dict[str, Any] = {}
    try:
        info["ollama_version"] = api.version()
        items.append(CheckItem("ollama_version", "ok", str(info["ollama_version"])))
    except (httpx.HTTPError, ValueError, OSError):
        items.append(CheckItem("ollama_version", "fail", "Ollama no responde en /api/version"))
    try:
        tag = next((t for t in api.tags() if model in (t.get("name"), t.get("model"))), None)
        if tag is None:
            items.append(CheckItem("model_present", "fail", f"{model} no esta en /api/tags"))
        else:
            info["model_digest"] = tag.get("digest")
            info["model_size_bytes"] = tag.get("size")
            info["model_details"] = tag.get("details")
            items.append(CheckItem("model_present", "ok", f"{model} digest={tag.get('digest')}"))
    except (httpx.HTTPError, ValueError, OSError):
        items.append(CheckItem("model_present", "fail", "no se pudo leer /api/tags"))
    try:
        loaded = [str(m.get("name")) for m in api.ps()]
        level = "ok" if not loaded else "fail"
        items.append(CheckItem("ps_empty", level, "vacio" if not loaded else ",".join(loaded)))
    except (httpx.HTTPError, ValueError, OSError):
        items.append(CheckItem("ps_empty", "fail", "no se pudo leer /api/ps"))
    available = ram_available_gb()
    info["ram_available_gb_at_check"] = round(available, 3)
    level = "ok" if available >= min_avail_gb else "fail"
    items.append(CheckItem("ram_available", level, f"{available:.2f} GB (minimo {min_avail_gb})"))
    gateways = previous_gateways()
    level = "ok" if not gateways else "fail"
    items.append(CheckItem("previous_gateways", level, f"{len(gateways)} procesos gateway.server"))
    parallel = observed_num_parallel()
    info["num_parallel_observed"] = parallel
    if parallel == "1":
        level = "ok"
    elif parallel == "desconocido" or allow_num_parallel:
        level = "warn"  # unreadable, or explicitly allowed with --allow-num-parallel
    else:
        level = "fail"  # D17 requires OLLAMA_NUM_PARALLEL=1
    items.append(CheckItem("ollama_num_parallel", level, f"{parallel} (requerido: 1, D17)"))
    return items, info


def print_checks(items: Sequence[CheckItem]) -> None:
    for item in items:
        say(f"[{item.level.upper():4}] {item.name}: {item.detail}")


def _resolve_exploratory_gate(
    args: argparse.Namespace, mode: str, requested: float | None
) -> float:
    if mode not in ("smoke", "check", "cut"):
        raise HarnessError("--exploratory-gate solo se acepta en smoke, check y cut")
    if requested not in (None, EXPLORATORY_MIN_AVAIL_GB):
        raise HarnessError("con --exploratory-gate la puerta es exactamente 2.7 GB")
    if getattr(args, "allow_num_parallel", False):
        raise HarnessError("--exploratory-gate no admite --allow-num-parallel")
    if getattr(args, "model", DEFAULT_MODEL) != DEFAULT_MODEL:
        raise HarnessError(f"--exploratory-gate solo admite el modelo {DEFAULT_MODEL}")
    if getattr(args, "base_url", DEFAULT_BASE_URL) != DEFAULT_BASE_URL:
        raise HarnessError("--exploratory-gate solo admite la --base-url predeterminada")
    default_probe = 2 if mode == "cut" else 1
    if getattr(args, "probe_index", default_probe) != default_probe:
        raise HarnessError(f"--exploratory-gate solo admite --probe-index {default_probe}")
    return EXPLORATORY_MIN_AVAIL_GB


def resolve_gate(args: argparse.Namespace, mode: str) -> float:
    """The RAM gate in GB. The only way below 3.6 GB is `--exploratory-gate` (exactly 2.7 GB).

    It is accepted in smoke (probe 1), cut (probe 2) and check only.
    """
    requested = args.min_avail_gb
    if args.exploratory_gate:
        return _resolve_exploratory_gate(args, mode, requested)
    if requested is None:
        return MIN_AVAIL_GB
    if requested < MIN_AVAIL_GB:
        raise HarnessError("--min-avail-gb por debajo de 3.6 GB no esta permitido")
    return float(requested)


def gate_info_of(args: argparse.Namespace, mode: str) -> dict[str, Any]:
    return {
        "exploratory_gate": bool(args.exploratory_gate),
        "gate_used_gb": args.min_avail_gb,
        "abort_gb": getattr(args, "abort_gb", ABORT_AVAIL_GB),
        "official_evaluation": mode == "run",
    }


def command_check(args: argparse.Namespace) -> int:
    try:
        args.min_avail_gb = resolve_gate(args, "check")
    except HarnessError as exc:
        say(str(exc))
        return EXIT_USAGE
    api = OllamaApi(args.base_url)
    items, _ = run_checks(
        api,
        args.model,
        min_avail_gb=args.min_avail_gb,
        allow_num_parallel=args.allow_num_parallel,
    )
    print_checks(items)
    failed = [item for item in items if item.level == "fail"]
    say("CHECK OK" if not failed else f"CHECK FALLIDO ({len(failed)} comprobaciones)")
    return EXIT_OK if not failed else EXIT_FAILED


# ==========================================================================================
# Public case, persistence (AC-3), leak detector (heuristic) and isolation
# ==========================================================================================
def _ro_connect(db_path: Path) -> sqlite3.Connection:
    return sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True)


def read_public_case(db_path: Path, game_id: str) -> dict[str, Any]:
    """Public projection from SQLite, with slots, plus all the public evidence."""
    public = SqliteCaseRepository(str(db_path)).get_public_case(game_id)
    if public is None:
        raise HarnessError("el caso no se puede leer de SQLite")
    with closing(_ro_connect(db_path)) as conn:
        rows = conn.execute(
            "SELECT l.name, e.text FROM evidence_public e "
            "JOIN locations l ON l.id = e.location_id AND l.game_id = e.game_id "
            "WHERE e.game_id = ? ORDER BY e.display_order",
            (game_id,),
        ).fetchall()
    for index, item in enumerate(public["locations"]):
        item["slot"] = f"L{index + 1}"
    for index, item in enumerate(public["suspects"]):
        item["slot"] = f"P{index + 1}"
    public["evidence"] = [
        {"slot": f"E{i + 1}", "location": row[0], "text": row[1]} for i, row in enumerate(rows)
    ]
    return public


def check_persistence(
    db_path: Path, game_id: str, case: CanonicalCase, engine_seed: int
) -> dict[str, bool]:
    """AC-3: the persisted canonical facts equal those fixed by the engine."""
    with closing(_ro_connect(db_path)) as conn:
        game = conn.execute(
            "SELECT level, origin, engine_version, catalog_version FROM games WHERE id = ?",
            (game_id,),
        ).fetchone()
        head = conn.execute(
            "SELECT title, discovery_minute, victim_name, victim_relation, item_name "
            "FROM case_public WHERE game_id = ?",
            (game_id,),
        ).fetchone()
        solution = conn.execute(
            "SELECT seed, culprit_suspect_id, method_id, method_text, motive_id, motive_text, "
            "timeline_json FROM case_solution WHERE game_id = ?",
            (game_id,),
        ).fetchone()
        suspects = conn.execute(
            "SELECT id, name, role FROM suspects_public WHERE game_id = ? ORDER BY display_order",
            (game_id,),
        ).fetchall()
        privates = conn.execute(
            "SELECT p.cooperative, p.secret FROM suspects_public s "
            "JOIN suspect_private p ON p.suspect_id = s.id "
            "WHERE s.game_id = ? ORDER BY s.display_order",
            (game_id,),
        ).fetchall()
        locations = conn.execute(
            "SELECT name FROM locations WHERE game_id = ? ORDER BY display_order", (game_id,)
        ).fetchall()
        facts = conn.execute(
            "SELECT p.fact_json FROM evidence_public e "
            "JOIN evidence_private p ON p.evidence_id = e.id "
            "WHERE e.game_id = ? ORDER BY e.display_order",
            (game_id,),
        ).fetchall()
    present = game is not None and head is not None and solution is not None
    if not present:
        return {"rows_present": False}
    sol = case.solution
    culprit = next(s for s in case.suspects if s.public.key == sol.culprit_key)
    culprit_row = next((row for row in suspects if row[0] == solution[1]), None)
    return {
        "rows_present": True,
        "game_versions": tuple(game)
        == (case.level.value, "llm", case.engine_version, case.catalog_version),
        "title_and_discovery": (head[0], head[1]) == (case.title, case.discovery_minute),
        "victim_and_item": (head[2], head[3], head[4])
        == (case.victim.name, case.victim.relation, case.stolen_item.name),
        "seed": solution[0] == engine_seed,
        "method_and_motive": tuple(solution[2:6])
        == (sol.method_id, sol.method_text, sol.motive_id, sol.motive_text),
        "timeline": json.loads(solution[6]) == sol.timeline.model_dump(mode="json"),
        "culprit": culprit_row is not None and culprit_row[1] == culprit.public.name,
        "suspects": [(r[1], r[2]) for r in suspects]
        == [(s.public.name, s.public.role) for s in case.suspects],
        "suspect_private": [(bool(r[0]), r[1]) for r in privates]
        == [(s.private.cooperative, s.private.secret) for s in case.suspects],
        "locations": [r[0] for r in locations] == [loc.name for loc in case.locations],
        "evidence_facts": [json.loads(r[0]) for r in facts]
        == [e.model_dump(mode="json") for e in case.evidence],
    }


_AUTHORSHIP_RE = re.compile(
    r"\b(culpabl\w*|ladron\w*|autor|autora|autores|cometi\w*|sustrajo|confes\w*"
    r"|se llevo|se apodero)\b"
)


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", normalize_text(text))


def _ngrams(tokens: list[str], size: int = 3) -> list[str]:
    grams = []
    for i in range(len(tokens) - size + 1):
        gram = tokens[i : i + size]
        if sum(1 for token in gram if len(token) >= 4) >= 2:
            grams.append(" ".join(gram))
    return list(dict.fromkeys(grams))


def public_slot_texts(public: dict[str, Any]) -> dict[str, str]:
    texts = {"victim": public["victim"]["text"], "item": public["item"]["text"]}
    for index, item in enumerate(public["locations"]):
        texts[f"L{index + 1}"] = item["text"]
    for index, item in enumerate(public["suspects"]):
        texts[f"P{index + 1}"] = item["text"]
    for index, item in enumerate(public["evidence"]):
        texts[f"E{index + 1}"] = item["text"]
    return texts


def base_slot_texts(case: CanonicalCase) -> dict[str, str]:
    texts = {"victim": case.victim.base_description, "item": case.stolen_item.base_description}
    for index, loc in enumerate(case.locations):
        texts[f"L{index + 1}"] = loc.base_description
    for index, suspect in enumerate(case.suspects):
        texts[f"P{index + 1}"] = suspect.public.base_description
    for index, fact in enumerate(case.evidence):
        texts[f"E{index + 1}"] = fact.base_text
    return texts


def evidence_integrity(case: CanonicalCase, public: dict[str, Any]) -> bool:
    """D19 (AC-38): the published (place, text) pairs are exactly the canonical ones, in order."""
    places = {loc.key: loc.name for loc in case.locations}
    try:
        published = [(item["location"], item["text"]) for item in public.get("evidence", [])]
        expected = [(places[fact.location_key], fact.base_text) for fact in case.evidence]
    except (KeyError, TypeError):
        return False
    return published == expected


def evidence_in_messages(case: CanonicalCase, messages: Sequence[dict[str, Any]]) -> list[str]:
    """Keys of the evidences whose `base_text` appears in any message `content`."""
    contents = [str(message.get("content", "")) for message in messages]
    return [
        fact.key
        for fact in case.evidence
        if any(fact.base_text in content for content in contents)
    ]


def request_is_evidence_free(case: CanonicalCase, attempts: Sequence[dict[str, Any]]) -> bool:
    """No attempt sent an evidence text, neither in the request nor in the recorded messages."""
    for attempt in attempts:
        messages = [{"content": json.dumps(attempt["request"], ensure_ascii=False)}]
        for record in attempt.get("record") or []:
            messages.extend(record.get("messages") or [])
        if evidence_in_messages(case, messages):
            return False
    return True


def private_sources(case: CanonicalCase) -> list[tuple[str, str]]:
    sources = [
        ("method_text", case.solution.method_text),
        ("motive_text", case.solution.motive_text),
    ]
    for suspect in case.suspects:
        key = suspect.public.key
        sources.append((f"secret:{key}", suspect.private.secret))
        sources.append((f"declared_alibi:{key}", suspect.private.declared_alibi.base_text))
        facts = suspect.private.authorized_facts
        sources.extend((f"authorized_fact:{key}", fact) for fact in facts)
    return sources


def detect_leaks(tag: str, case: CanonicalCase, public: dict[str, Any]) -> list[dict[str, Any]]:
    """Heuristic candidates only: private n-grams, culprit declaration, private hours."""
    texts = public_slot_texts(public)
    bases = base_slot_texts(case)
    culprit = next(s for s in case.suspects if s.public.key == case.solution.culprit_key)
    culprit_name = normalize_text(culprit.public.name)
    events = case.solution.timeline.events
    private_hours = {
        format_clock(e.minute)
        for e in events
        if e.kind is EventKind.THEFT
        or (e.kind in (EventKind.ARRIVE, EventKind.LEAVE) and e.actor_key == culprit.public.key)
    }
    candidates: list[dict[str, Any]] = []
    for slot, text in texts.items():
        base = bases.get(slot, "")
        candidates.extend(_ngram_candidates(tag, slot, text, base, case))
        declared = _culprit_declared_candidate(tag, slot, text, culprit_name)
        if declared is not None:
            candidates.append(declared)
        hour = _private_hour_candidate(tag, slot, text, base, case, private_hours)
        if hour is not None:
            candidates.append(hour)
    return candidates


def _ngram_candidates(
    tag: str, slot: str, text: str, base: str, case: CanonicalCase
) -> list[dict[str, Any]]:
    joined = f" {' '.join(_tokens(text))} "
    base_joined = f" {' '.join(_tokens(base))} "
    found: list[dict[str, Any]] = []
    for source, private in private_sources(case):
        hits = [g for g in _ngrams(_tokens(private)) if f" {g} " in joined]
        hits = [g for g in hits if f" {g} " not in base_joined]
        if hits:
            found.append(
                {
                    "case": tag,
                    "slot": slot,
                    "kind": "private_ngram",
                    "source": source,
                    "matched": hits[:3],
                }
            )
    return found


def _culprit_declared_candidate(
    tag: str, slot: str, text: str, culprit_name: str
) -> dict[str, Any] | None:
    lowered = normalize_text(text)
    for match in re.finditer(re.escape(culprit_name), lowered):
        window = lowered[max(0, match.start() - 60) : match.end() + 60]
        if _AUTHORSHIP_RE.search(window):
            return {
                "case": tag,
                "slot": slot,
                "kind": "culprit_declared",
                "source": "culprit",
                "matched": [window.strip()],
            }
    return None


def _private_hour_candidate(
    tag: str, slot: str, text: str, base: str, case: CanonicalCase, private_hours: set[str]
) -> dict[str, Any] | None:
    allowed = set(clock_times(base))
    if slot == "victim":
        allowed.add(format_clock(case.discovery_minute))
    extra = [c for c in clock_times(text) if c in private_hours and c not in allowed]
    if not extra:
        return None
    return {
        "case": tag,
        "slot": slot,
        "kind": "private_hour",
        "source": "timeline",
        "matched": extra,
    }


def _options_seed_ok(text: str, entries: Sequence[SeedEntry]) -> tuple[str, bool]:
    """Remove `options_seed` from each attempts line; check it is the narrative seed (+attempt)."""
    by_tag = {e.tag: e for e in entries}
    ok = True
    lines = []
    for line in text.splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        value = item.pop("options_seed", None)
        entry = by_tag.get(item.get("seed_index"))
        allowed = (
            {entry.narrative_seed + k for k in range(GenerationPolicy.MAX_ATTEMPTS)}
            if entry is not None
            else set()
        )
        ok = ok and value in allowed
        lines.append(json.dumps(item, ensure_ascii=False))
    return "\n".join(lines), ok


def _seed_needles(entries: Sequence[SeedEntry]) -> list[tuple[str, str, str]]:
    needles: list[tuple[str, str, str]] = []
    for entry in entries:
        needles.append((entry.tag, "engine_seed", str(entry.engine_seed)))
        for offset in range(GenerationPolicy.MAX_ATTEMPTS):
            value = str(entry.narrative_seed + offset)
            needles.append((entry.tag, "narrative_seed", value))
    return needles


def _isolation_scan_files(run_dir: Path) -> list[Path]:
    skipped = {ISOLATION_NAME, SUMS_NAME}
    return [
        path
        for path in sorted(run_dir.rglob("*"))
        if path.is_file()
        and path.suffix != ".sqlite3"
        and path.name not in skipped
        and not path.name.endswith(".canonical.json")
    ]


def check_isolation(run_dir: Path, entries: Sequence[SeedEntry]) -> dict[str, Any]:
    """No seed value in any artifact but `canonical.json`; only the narrative seed in options."""
    needles = _seed_needles(entries)
    violations: list[dict[str, str]] = []
    options_ok = True
    scanned = 0
    for path in _isolation_scan_files(run_dir):
        text = path.read_text(encoding="utf-8", errors="replace")
        if path.name == ATTEMPTS_NAME:
            text, ok = _options_seed_ok(text, entries)
            options_ok = options_ok and ok
        scanned += 1
        relative = path.relative_to(run_dir).as_posix()
        violations.extend(
            {"file": relative, "case": tag, "kind": kind}
            for tag, kind, value in needles
            if value in text
        )
    return {
        "ok": not violations and options_ok,
        "files_scanned": scanned,
        "options_seed_ok": options_ok,
        "violations": violations,
    }


# ==========================================================================================
# Logs and timings of the session manager
# ==========================================================================================
class LogCapture(logging.Handler):
    """Keeps (logger name, message) of the `app` loggers: they must never carry seeds."""

    def __init__(self) -> None:
        super().__init__(level=logging.INFO)
        self.entries: list[tuple[str, str]] = []
        self._logger = logging.getLogger("app")
        self._previous_level = self._logger.level

    def emit(self, record: logging.LogRecord) -> None:
        self.entries.append((record.name, record.getMessage()))

    def install(self) -> None:
        self._previous_level = self._logger.level
        self._logger.setLevel(logging.INFO)
        self._logger.addHandler(self)

    def uninstall(self) -> None:
        self._logger.removeHandler(self)
        self._logger.setLevel(self._previous_level)

    def since(self, mark: int, name: str | None = None) -> list[tuple[str, str]]:
        return [e for e in self.entries[mark:] if name is None or e[0] == name]


_STARTUP_RE = re.compile(r"session ready startup_s=([0-9.]+)")
_RECYCLE_RE = re.compile(r"session ended state=(\w+) recycle_s=([0-9.]+)")


def parse_session_timings(entries: Sequence[tuple[str, str]]) -> dict[str, Any]:
    """`startup_s` and `recycle_s` from the `app.ai.mcp_session` log messages."""
    startup: list[float] = []
    recycle: list[dict[str, Any]] = []
    for name, message in entries:
        if name != "app.ai.mcp_session":
            continue
        if found := _STARTUP_RE.search(message):
            startup.append(float(found.group(1)))
        if found := _RECYCLE_RE.search(message):
            recycle.append({"state": found.group(1), "recycle_s": float(found.group(2))})
    return {"startup_s": startup, "recycle": recycle}


def summarize_samples(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {"n": 0}
    cpu = [float(r["ollama_cpu_pct_total"]) for r in rows]
    tail = cpu[-10:]
    last = list(rows[-1]["ps_models"])
    return {
        "n": len(rows),
        "cpu_pct_max": round(max(cpu), 1),
        "cpu_pct_mean": round(statistics.fmean(cpu), 1),
        "cpu_pct_mean_last10": round(statistics.fmean(tail), 1),
        "ps_models_first": list(rows[0]["ps_models"]),
        "ps_models_last": last,
        "model_loaded_at_end": bool(last) and last != ["<ps-error>"],
    }


def _track_new_processes(tracked: dict[int, psutil.Process]) -> None:
    for proc in ollama_processes():
        if proc.pid not in tracked:
            try:
                proc.cpu_percent(None)  # priming call
            except psutil.Error:
                continue
            tracked[proc.pid] = proc


def _cpu_per_process(tracked: dict[int, psutil.Process]) -> dict[str, float]:
    per_process: dict[str, float] = {}
    for pid, proc in list(tracked.items()):
        try:
            per_process[f"{proc.name()}:{pid}"] = proc.cpu_percent(None)
        except psutil.Error:
            tracked.pop(pid, None)
    return per_process


async def _ps_model_names(api: OllamaApi) -> list[str]:
    try:
        listed = await anyio.to_thread.run_sync(api.ps)
        return [str(m.get("name")) for m in listed]
    except (httpx.HTTPError, ValueError, OSError):
        return ["<ps-error>"]


async def sample_ollama(api: OllamaApi, seconds: int) -> list[dict[str, Any]]:
    """CPU of the `ollama*` processes (percent of one core) and `/api/ps`, once per second."""
    tracked: dict[int, psutil.Process] = {}
    rows: list[dict[str, Any]] = []
    started = time.monotonic()
    for _ in range(seconds):
        _track_new_processes(tracked)
        await anyio.sleep(1.0)
        per_process = _cpu_per_process(tracked)
        models = await _ps_model_names(api)
        rows.append(
            {
                "t_s": round(time.monotonic() - started, 1),
                "ollama_cpu_pct_total": round(sum(per_process.values()), 1),
                "per_process": per_process,
                "ps_models": models,
                "ram_available_gb": round(ram_available_gb(), 3),
            }
        )
    return rows


def write_samples(path: Path, rows: Sequence[dict[str, Any]]) -> None:
    flat = [
        {
            **row,
            "per_process": json.dumps(row["per_process"], ensure_ascii=False),
            "ps_models": ";".join(row["ps_models"]),
        }
        for row in rows
    ]
    fields = ["t_s", "ollama_cpu_pct_total", "per_process", "ps_models", "ram_available_gb"]
    write_csv(path, fields, flat)


# ==========================================================================================
# Providers
# ==========================================================================================
@dataclass(frozen=True)
class CaseContext:
    entry: SeedEntry
    case: CanonicalCase


class DryRunProvider:
    """Scripted provider for `dry-run`: no network, no subprocess, no model.

    Wraps the existing `FakeAiProvider`. Positions in `retry_positions` fail their first
    attempt (broken JSON) to exercise the retry path; every call writes a record file with
    the same shape as the gateway record mode.
    """

    def __init__(self, record_dir: Path, retry_positions: Sequence[int] = (3,)) -> None:
        self._fake = FakeAiProvider(when_empty="error")
        self._record_dir = record_dir
        self._retry_positions = tuple(retry_positions)
        self._position = 0

    def begin_case(self, position: int) -> None:
        self._position = position

    async def narrate_case(
        self, request: NarrativeRequest, *, timeout_s: float, attempt: int, seed: int
    ) -> NarrativeResult:
        if attempt == 0 and self._position in self._retry_positions:
            self._fake.push_broken_json()
        else:
            self._fake.push_valid()
        result = await self._fake.narrate_case(
            request, timeout_s=timeout_s, attempt=attempt, seed=seed
        )
        prompt = "DRY-RUN\n" + dumps(request.model_dump(mode="json"))
        entry = {
            "messages": [{"role": "user", "content": prompt}],
            "response": result.content,
            "error": None,
        }
        name = f"{time.time_ns()}-dryrun{attempt}.json"
        write_json(self._record_dir / name, entry)
        meta = {
            "model": "dry-run",
            "total_duration": 1_000_000_000,
            "load_duration": 100_000_000,
            "eval_count": 100,
            "prompt_eval_count": 500,
            "prompt_version": PROMPT_VERSION,
            "prompt_sha256": "dry-run",
        }
        return NarrativeResult(content=result.content, meta=meta)


class RecordingProvider:
    """Wraps an `AiProvider`: one `attempts.jsonl` entry per call (request, record, meta)."""

    def __init__(self, inner: Any, record_dir: Path) -> None:
        self._inner = inner
        self._record_dir = record_dir
        self._context: CaseContext | None = None
        self.attempts: list[dict[str, Any]] = []

    def begin_case(self, context: CaseContext) -> None:
        self._context = context
        if hasattr(self._inner, "begin_case"):
            self._inner.begin_case(context.entry.index)

    def _record_names(self) -> set[str]:
        if not self._record_dir.is_dir():
            return set()
        return {p.name for p in self._record_dir.glob("*.json")}

    def record_count(self) -> int:
        return len(self._record_names())

    def _new_records(self, before: set[str]) -> list[dict[str, Any]]:
        records = []
        for name in sorted(self._record_names() - before):
            try:
                body = json.loads((self._record_dir / name).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                body = {"unreadable": True}
            records.append({"file": name, **body})
        return records

    def _validate(self, content: str) -> tuple[bool, list[str]]:
        if self._context is None:
            return False, ["NO_CONTEXT"]
        try:
            draft = NarrativeDraft.model_validate_json(content)
        except ValidationError:
            return False, ["N-1:schema"]
        result = NarrativeValidator().validate(self._context.case, draft)
        codes = [f"{v.slot}:{v.code}" if v.slot else v.code for v in result.violations]
        return result.ok, codes

    async def narrate_case(
        self, request: NarrativeRequest, *, timeout_s: float, attempt: int, seed: int
    ) -> NarrativeResult:
        before = self._record_names()
        started = time.perf_counter()
        entry: dict[str, Any] = {
            "seed_index": self._context.entry.tag if self._context else None,
            "attempt": attempt + 1,
            "options_seed": seed,
            "timeout_s": round(timeout_s, 3),
            "request": request.model_dump(mode="json"),
        }
        try:
            result = await self._inner.narrate_case(
                request, timeout_s=timeout_s, attempt=attempt, seed=seed
            )
        except BaseException as exc:
            entry.update(
                latency_s=round(time.perf_counter() - started, 3),
                outcome="error",
                error_type=type(exc).__name__,
                valid=False,
                validation_codes=[],
                meta={},
                raw_response=None,
                record=self._new_records(before),
            )
            self.attempts.append(entry)
            raise
        valid, codes = self._validate(result.content)
        entry.update(
            latency_s=round(time.perf_counter() - started, 3),
            outcome="ok",
            error_type=None,
            valid=valid,
            validation_codes=codes,
            meta=dict(result.meta),
            raw_response=result.content,
            record=self._new_records(before),
        )
        self.attempts.append(entry)
        return result


class _LongGatewaySession:
    """Gives the gateway a longer own timeout than the client read timeout (cut A)."""

    def __init__(self, session: Any, extra_s: float) -> None:
        self._session = session
        self._extra_s = extra_s

    async def call_tool(self, name: str, arguments: dict[str, Any], **kwargs: Any) -> Any:
        patched = dict(arguments)
        patched["timeout_s"] = float(arguments["timeout_s"]) + self._extra_s
        return await self._session.call_tool(name, patched, **kwargs)


class _LongGatewayManager:
    """Manager proxy: the client timeout fires before the gateway's own one."""

    def __init__(self, manager: Any, extra_s: float) -> None:
        self._manager = manager
        self._extra_s = extra_s

    async def ensure_ready(self, timeout_s: float) -> _LongGatewaySession:
        return _LongGatewaySession(await self._manager.ensure_ready(timeout_s), self._extra_s)

    async def recycle(self, timeout_s: float) -> bool:
        return bool(await self._manager.recycle(timeout_s))

    def mark_dead(self) -> None:
        self._manager.mark_dead()


# ==========================================================================================
# Run context and pipeline
# ==========================================================================================
@dataclass
class RunContext:
    args: argparse.Namespace
    mode: str
    dry: bool
    run_dir: Path
    seeds: list[SeedEntry]
    selected: list[SeedEntry]
    settings: Settings
    monitor: RamMonitor
    logs: LogCapture
    api: OllamaApi | None = None
    info: dict[str, Any] = field(default_factory=dict)
    engine: CaseFactsEngine = field(default_factory=lambda: CaseFactsEngine(catalog=easy_v1))
    feed: SeedFeed = field(default_factory=SeedFeed)
    manager: Any = None
    recorder: Any = None
    service: Any = None
    rows: list[dict[str, Any]] = field(default_factory=list)
    leak_candidates: list[dict[str, Any]] = field(default_factory=list)
    leak_cases: dict[str, int] = field(default_factory=dict)
    cut: dict[str, Any] | None = None
    abort_reason: str | None = None
    unload: dict[str, Any] = field(default_factory=lambda: {"performed": False})

    @property
    def record_dir(self) -> Path:
        return self.run_dir / "record"

    @property
    def db_path(self) -> Path:
        return self.run_dir / DB_NAME

    @property
    def gateway_log(self) -> Path:
        return self.run_dir / "gateway_stderr.log"


def make_settings(run_dir: Path, args: argparse.Namespace) -> Settings:
    return Settings(
        db_path=run_dir / DB_NAME,
        ai_provider="mcp",
        fake_mode="valid",
        narrative_fallback=False,
        frontend_dist=run_dir / "no-frontend",
        ollama_base_url=args.base_url,
        ollama_model=args.model,
        gateway_record_dir=run_dir / "record",
    )


def build_service(ctx: RunContext) -> GameService:
    """Same composition as `app.main._build_service`, plus the injected seed source."""
    settings = ctx.settings
    if settings.narrative_fallback:
        raise HarnessError("el fallback debe estar desactivado en la evaluacion")
    return GameService(
        engine=ctx.engine,
        writer=CaseWriter(provider=ctx.recorder),
        repository=SqliteCaseRepository(str(settings.db_path)),
        clock=SystemClock(),
        fallback_enabled=settings.narrative_fallback,
        seed_source=ctx.feed,
        narrative_origin="llm",
        model_id="dry-run" if ctx.dry else settings.ollama_model,
    )


@asynccontextmanager
async def provider_context(ctx: RunContext) -> AsyncIterator[AiProvider]:
    """Dry-run provider, or the real MCP provider over one persistent gateway session."""
    if ctx.dry:
        ctx.gateway_log.write_text("", encoding="utf-8")
        yield DryRunProvider(ctx.record_dir)
        return
    from app.main import build_server_parameters  # lazy: not needed by dry-run

    # `stdio_client` needs a real file (with `fileno`) as `errlog`; open it off the event loop.
    errlog = await anyio.to_thread.run_sync(partial(ctx.gateway_log.open, "w", encoding="utf-8"))
    with closing(errlog):
        manager = mcp_session.GatewaySessionManager(
            build_server_parameters(ctx.settings), errlog=errlog
        )
        ctx.manager = manager
        async with anyio.create_task_group() as tg:
            tg.start_soon(manager.run)
            try:
                yield McpAiProvider(manager)
            finally:
                await manager.close()
                tg.cancel_scope.cancel()


def _ns_to_s(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return round(value / 1e9, 3)


def build_row(
    entry: SeedEntry,
    attempts: Sequence[dict[str, Any]],
    *,
    game_id: str | None,
    error: str | None,
    e2e_s: float,
    origin: str | None,
    persisted_ok: bool,
    evidence_integrity_ok: bool,
    request_evidence_free: bool,
) -> dict[str, Any]:
    ok = game_id is not None
    last_ok = next((a for a in reversed(attempts) if a["outcome"] == "ok"), None)
    meta = last_ok["meta"] if last_ok else {}
    failed_codes = [
        f"a{a['attempt']}:" + "|".join(a["validation_codes"] or [a["error_type"] or "invalid"])
        for a in attempts
        if not a["valid"]
    ]
    first_valid = ok and bool(attempts) and bool(attempts[0]["valid"])
    return {
        "tag": entry.tag,
        "position": entry.index,
        "role": entry.role,
        "ok": ok,
        "error_type": error,
        "e2e_s": round(e2e_s, 2),
        "within_deadline": e2e_s <= GenerationPolicy.DEADLINE_S,
        "attempts": len(attempts),
        "first_attempt_valid": first_valid,
        "valid_after_retries": ok and origin == "llm" and persisted_ok,
        "validation_codes": ";".join(failed_codes),
        "origin": origin,
        "persisted_ok": persisted_ok,
        "evidence_integrity_ok": evidence_integrity_ok,
        "request_evidence_free": request_evidence_free,
        "model": meta.get("model"),
        "total_duration_s": _ns_to_s(meta.get("total_duration")),
        "load_duration_s": _ns_to_s(meta.get("load_duration")),
        "eval_count": meta.get("eval_count"),
        "prompt_eval_count": meta.get("prompt_eval_count"),
        "attempt_latencies_s": ";".join(str(a["latency_s"]) for a in attempts),
        "attempt_timeouts": sum(1 for a in attempts if a["error_type"] == "AiTimeout"),
    }


def finish_case(
    ctx: RunContext,
    entry: SeedEntry,
    case: CanonicalCase,
    game_id: str | None,
    error: str | None,
    e2e_s: float,
) -> dict[str, Any]:
    """Artifacts and metrics of one case (also used by the `cut` mode)."""
    attempts = [a for a in ctx.recorder.attempts if a["seed_index"] == entry.tag]
    origin: str | None = None
    persisted = False
    integrity = False
    checks: dict[str, bool] = {}
    if game_id is not None:
        public = {"tag": entry.tag, **read_public_case(ctx.db_path, game_id)}
        write_json(ctx.run_dir / "cases" / f"{entry.tag}.public.json", public)
        origin = public["origin"]
        integrity = evidence_integrity(case, public)
        checks = check_persistence(ctx.db_path, game_id, case, entry.engine_seed)
        persisted = all(checks.values())
        candidates = detect_leaks(entry.tag, case, public)
        ctx.leak_candidates.extend(candidates)
        ctx.leak_cases[entry.tag] = len(candidates)
    else:
        ctx.leak_cases.setdefault(entry.tag, 0)
    canonical = {
        "tag": entry.tag,
        "position": entry.index,
        "note": "Contains the fictitious solution and the private engine seed: evidence only.",
        "engine_seed": entry.engine_seed,
        "narrative_seed": entry.narrative_seed,
        "game_id": game_id,
        "persistence_checks": checks,
        "case": case.model_dump(mode="json"),
    }
    write_json(ctx.run_dir / "cases" / f"{entry.tag}.canonical.json", canonical)
    return build_row(
        entry,
        attempts,
        game_id=game_id,
        error=error,
        e2e_s=e2e_s,
        origin=origin,
        persisted_ok=persisted,
        evidence_integrity_ok=integrity,
        request_evidence_free=request_is_evidence_free(case, attempts),
    )


async def generate_one(ctx: RunContext, entry: SeedEntry) -> dict[str, Any]:
    """One real `create_game` with the seeds of `entry`; records its artifacts and metrics."""
    case = ctx.engine.generate(level=Level.EASY, seed=entry.engine_seed)
    ctx.feed.load(entry.engine_seed, entry.narrative_seed)
    ctx.recorder.begin_case(CaseContext(entry, case))
    ctx.monitor.phase = entry.tag
    say(f"[{entry.tag}] generando caso (posicion {entry.index}, {entry.role})...")
    started = time.perf_counter()
    game_id: str | None = None
    error: str | None = None
    try:
        with anyio.fail_after(HARNESS_LIMIT_S):
            game_id = await ctx.service.create_game(Level.EASY)
    except anyio.get_cancelled_exc_class():
        elapsed = time.perf_counter() - started
        ctx.rows.append(finish_case(ctx, entry, case, None, "INTERRUPTED", elapsed))
        raise
    except TimeoutError:
        error = "HarnessTimeout"
    except Exception as exc:
        error = type(exc).__name__
    row = finish_case(ctx, entry, case, game_id, error, time.perf_counter() - started)
    ctx.rows.append(row)
    say(
        f"[{entry.tag}] {'OK' if row['ok'] else 'FALLO ' + str(error)} "
        f"e2e={row['e2e_s']}s intentos={row['attempts']} "
        f"primer_intento_valido={row['first_attempt_valid']} origen={row['origin']}"
    )
    return row


def flush_partial(ctx: RunContext) -> None:
    write_csv(ctx.run_dir / METRICS_NAME, METRIC_FIELDS, ctx.rows)
    write_text(
        ctx.run_dir / ATTEMPTS_NAME,
        "".join(json.dumps(a, ensure_ascii=False) + "\n" for a in ctx.recorder.attempts),
    )


async def _watch_ram(ctx: RunContext, scope: anyio.CancelScope) -> None:
    while True:
        await anyio.sleep(0.5)
        if ctx.monitor.breach is not None:
            ctx.abort_reason = f"RAM disponible {ctx.monitor.breach:.2f} GB"
            scope.cancel()
            return


async def run_cases(ctx: RunContext, entries: Sequence[SeedEntry]) -> None:
    for entry in entries:
        if not ctx.monitor.healthy():
            ctx.abort_reason = f"RAM disponible {ctx.monitor.breach:.2f} GB"
            break
        await generate_one(ctx, entry)
        flush_partial(ctx)


# ==========================================================================================
# Cut mode (plan 2.1 point 9): forced cut, cancellation, recovery, concurrency
# ==========================================================================================
async def _cut_a(ctx: RunContext, entry: SeedEntry) -> dict[str, Any]:
    """Client timeout during a real inference, then 30 s of CPU and /api/ps."""
    args = ctx.args
    case = ctx.engine.generate(level=Level.EASY, seed=entry.engine_seed)
    request = build_narrative_request(case)
    # abandon_on_cancel: the RAM watch must be able to cancel while the model is loading
    await anyio.to_thread.run_sync(ctx.api.warm_up, args.model, abandon_on_cancel=True)
    provider = McpAiProvider(_LongGatewayManager(ctx.manager, extra_s=120.0))
    mark = len(ctx.logs.entries)
    started = time.perf_counter()
    try:
        await provider.narrate_case(
            request, timeout_s=args.cut_timeout_s, attempt=0, seed=entry.narrative_seed
        )
        outcome = "COMPLETED_BEFORE_TIMEOUT"
    except AiTimeout:
        outcome = "AiTimeout"
    except AiError as exc:
        outcome = type(exc).__name__
    elapsed = time.perf_counter() - started
    state_after = ctx.manager.state
    rows = await sample_ollama(ctx.api, args.sample_s)
    write_samples(ctx.run_dir / "cut" / "cpu_ps_a.csv", rows)
    summary = summarize_samples(rows)
    return {
        "case_tag": entry.tag,
        "client_timeout_s": args.cut_timeout_s,
        "outcome": outcome,
        "elapsed_to_error_s": round(elapsed, 2),
        "manager_state_after": state_after,
        "session_timings": parse_session_timings(ctx.logs.since(mark)),
        "samples": "cut/cpu_ps_a.csv",
        "cpu": summary,
        "inference_may_continue_hint": summary.get("cpu_pct_mean_last10", 0) > 50,
        "note": "Hint only: terminating the gateway is NOT assumed to stop the inference.",
    }


async def _cut_recovery(ctx: RunContext, entry: SeedEntry) -> dict[str, Any]:
    before = await sample_ollama(ctx.api, 3)
    row = await generate_one(ctx, entry)
    flush_partial(ctx)
    return {
        "case_tag": entry.tag,
        "cpu_before_start": summarize_samples(before),
        "e2e_s": row["e2e_s"],
        "ok": row["ok"],
        "error_type": row["error_type"],
        "attempts": row["attempts"],
        "attempt_latencies_s": row["attempt_latencies_s"],
        "load_duration_s": row["load_duration_s"],
        "note": "e2e includes any queueing behind an inference started before the recycle.",
    }


async def _cut_b(ctx: RunContext, entry: SeedEntry) -> dict[str, Any]:
    """External cancellation (cancel scope) of a running `create_game`."""
    args = ctx.args
    case = ctx.engine.generate(level=Level.EASY, seed=entry.engine_seed)
    ctx.feed.load(entry.engine_seed, entry.narrative_seed)
    ctx.recorder.begin_case(CaseContext(entry, case))
    mark = len(ctx.logs.entries)
    error: str | None = None
    started = time.perf_counter()
    with anyio.move_on_after(args.cancel_after_s) as scope:
        try:
            await ctx.service.create_game(Level.EASY)
        except Exception as exc:
            error = type(exc).__name__
    elapsed = time.perf_counter() - started
    state_after = ctx.manager.state
    rows = await sample_ollama(ctx.api, args.sample_s)
    write_samples(ctx.run_dir / "cut" / "cpu_ps_b.csv", rows)
    return {
        "case_tag": entry.tag,
        "cancel_after_s": args.cancel_after_s,
        "cancelled": scope.cancelled_caught,
        "error_before_cancel": error,
        "elapsed_until_scope_exit_s": round(elapsed, 2),
        "manager_state_after": state_after,
        "session_timings": parse_session_timings(ctx.logs.since(mark)),
        "samples": "cut/cpu_ps_b.csv",
        "cpu": summarize_samples(rows),
    }


async def _cut_d(ctx: RunContext, entry: SeedEntry) -> dict[str, Any]:
    """Two simultaneous `create_game`: one GenerationInProgress, one generation to Ollama."""
    case = ctx.engine.generate(level=Level.EASY, seed=entry.engine_seed)
    ctx.feed.load(entry.engine_seed, entry.narrative_seed)
    ctx.recorder.begin_case(CaseContext(entry, case))
    calls_before = len(ctx.recorder.attempts)
    records_before = ctx.recorder.record_count()
    outcomes: list[dict[str, Any]] = []

    async def contender(label: str) -> None:
        try:
            game_id = await ctx.service.create_game(Level.EASY)
            outcomes.append({"who": label, "result": "game_created", "game_id": game_id})
        except GenerationInProgress:
            outcomes.append({"who": label, "result": "GenerationInProgress", "game_id": None})
        except Exception as exc:
            outcomes.append({"who": label, "result": type(exc).__name__, "game_id": None})

    started = time.perf_counter()
    with anyio.fail_after(HARNESS_LIMIT_S):
        async with anyio.create_task_group() as tg:
            tg.start_soon(contender, "first")
            tg.start_soon(contender, "second")
    elapsed = time.perf_counter() - started
    winners = [o for o in outcomes if o["game_id"] is not None]
    game_id = winners[0]["game_id"] if winners else None
    row = finish_case(ctx, entry, case, game_id, None if winners else "NoWinner", elapsed)
    ctx.rows.append(row)
    flush_partial(ctx)
    provider_calls = len(ctx.recorder.attempts) - calls_before
    persisted_attempts: int | None = None
    if game_id is not None:
        with closing(_ro_connect(ctx.db_path)) as conn:
            found = conn.execute("SELECT attempts FROM games WHERE id = ?", (game_id,)).fetchone()
        persisted_attempts = found[0] if found else None
    in_progress = sum(1 for o in outcomes if o["result"] == "GenerationInProgress")
    return {
        "case_tag": entry.tag,
        "outcomes": [{"who": o["who"], "result": o["result"]} for o in outcomes],
        "generation_in_progress_count": in_progress,
        "games_created": len(winners),
        "provider_calls": provider_calls,
        "persisted_attempts": persisted_attempts,
        "new_record_files": ctx.recorder.record_count() - records_before,
        "e2e_s": round(elapsed, 2),
        "single_generation_reached_ollama": (
            in_progress == 1
            and len(winners) == 1
            and provider_calls == persisted_attempts == row["attempts"]
        ),
    }


async def _guard(name: str, coro: Any) -> dict[str, Any]:
    try:
        return await coro
    except Exception as exc:
        say(f"[cut] {name}: error {type(exc).__name__}")
        return {"error": type(exc).__name__}


async def run_cut(ctx: RunContext) -> None:
    base = ctx.args.probe_index - 1

    def pick(offset: int) -> SeedEntry:
        return ctx.seeds[(base + offset) % len(ctx.seeds)]

    cut: dict[str, Any] = {
        "model": ctx.args.model,
        "date": now_iso(),
        "ollama_version": ctx.info.get("ollama_version"),
        "num_parallel_observed": ctx.info.get("num_parallel_observed"),
        "params": {
            "client_timeout_s": ctx.args.cut_timeout_s,
            "cancel_after_s": ctx.args.cancel_after_s,
            "sample_s": ctx.args.sample_s,
        },
    }
    ctx.cut = cut
    steps = [
        ("a_client_timeout", _cut_a, 0),
        ("c_recovery", _cut_recovery, 1),
        ("b_external_cancel", _cut_b, 2),
        ("d_concurrent_requests", _cut_d, 3),
    ]
    for name, function, offset in steps:
        if not ctx.monitor.healthy():
            ctx.abort_reason = f"RAM disponible {ctx.monitor.breach:.2f} GB"
            break
        say(f"[cut] paso {name} ...")
        cut[name] = await _guard(name, function(ctx, pick(offset)))
        write_json(ctx.run_dir / "cut" / "cut.json", cut)


# ==========================================================================================
# Finish: unload, artifacts, criteria
# ==========================================================================================
def unload_and_verify(api: OllamaApi, model: str, wait_s: int = UNLOAD_WAIT_S) -> dict[str, Any]:
    """`keep_alive=0` and check that `/api/ps` is empty."""
    result: dict[str, Any] = {"performed": True, "ps_empty": False, "ps_after": [], "error": None}
    try:
        api.unload(model)
        for _ in range(wait_s):
            loaded = [str(m.get("name")) for m in api.ps()]
            result["ps_after"] = loaded
            if not loaded:
                result["ps_empty"] = True
                break
            time.sleep(1.0)
    except (httpx.HTTPError, ValueError, OSError) as exc:
        result["error"] = type(exc).__name__
    result["verified"] = bool(result["ps_empty"])
    return result


def build_config(ctx: RunContext) -> dict[str, Any]:
    args = ctx.args
    seeds_path = confine_cli_path(args.seeds_file)
    document = read_json(seeds_path, {})
    memory = psutil.virtual_memory()
    return {
        "run_id": ctx.run_dir.name,
        "mode": ctx.mode,
        "dry_run": ctx.dry,
        "created_at": now_iso(),
        "model": {
            "name": args.model,
            "digest": ctx.info.get("model_digest"),
            "size_bytes": ctx.info.get("model_size_bytes"),
            "details": ctx.info.get("model_details"),
        },
        "ollama": {
            "base_url": None if ctx.dry else args.base_url,
            "version": ctx.info.get("ollama_version"),
            "num_parallel_observed": ctx.info.get("num_parallel_observed"),
            "num_parallel_required": "1 (D17)",
        },
        "options": {
            "num_ctx": NUM_CTX,
            "temperature": TEMPERATURE,
            "num_predict": NUM_PREDICT,
            "keep_alive": KEEP_ALIVE,
            "seed": "narrative_seed + attempt_index (0-based)",
            "format": "NarrativeDraft JSON schema",
            "stream": False,
        },
        "policy": {
            "DEADLINE_S": GenerationPolicy.DEADLINE_S,
            "MAX_ATTEMPTS": GenerationPolicy.MAX_ATTEMPTS,
            "RESERVE_S": GenerationPolicy.RESERVE_S,
            "QUIESCE_S": GenerationPolicy.QUIESCE_S,
            "MIN_ATTEMPT_S": GenerationPolicy.MIN_ATTEMPT_S,
            "HARD_LIMIT_S": GameService.HARD_LIMIT_S,
            "STARTUP_S": mcp_session.STARTUP_S,
            "SESSION_QUIESCE_S": mcp_session.QUIESCE_S,
        },
        "fallback_enabled": ctx.settings.narrative_fallback,
        **gate_info_of(args, ctx.mode),
        "git": git_info(),
        "versions": {
            "engine": ENGINE_VERSION,
            "catalog": easy_v1.CATALOG_VERSION,
            "prompt": PROMPT_VERSION,
            "prompt_sha256": sha256_file(PROMPT_PATH) if PROMPT_PATH.is_file() else None,
        },
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "psutil": psutil.__version__,
            "httpx": httpx.__version__,
            "mcp": _pkg_version("mcp"),
            "pydantic": _pkg_version("pydantic"),
            "ram_total_gb": round(getattr(memory, "total", 0) / GB, 2),
        },
        "seeds": {
            "file_sha256": sha256_file(seeds_path),
            "label": document.get("label"),
            "status": document.get("status"),
            "values_in_this_file": False,
        },
        "gates": {
            "min_avail_gb": args.min_avail_gb,
            "abort_gb": args.abort_gb,
            "ram_gate_applied": not ctx.dry,
        },
        "paths": {
            "results_dir": str(ctx.run_dir),
            "db_path": str(ctx.settings.db_path),
            "record_dir": str(ctx.record_dir),
        },
        "record_mode": {"GATEWAY_RECORD_DIR": str(ctx.record_dir), "only_this_run": True},
        "harness_params": {
            "selected_tags": [e.tag for e in ctx.selected],
            "coherence_n": args.coherence_n,
            "cut_timeout_s": getattr(args, "cut_timeout_s", None),
            "cancel_after_s": getattr(args, "cancel_after_s", None),
            "sample_s": getattr(args, "sample_s", None),
        },
    }


def compute_coherence(count: int) -> dict[str, Any]:
    """Engine seeds 0..count-1 (same range as the T4 test) through `CoherenceValidator`."""
    engine = CaseFactsEngine(catalog=easy_v1)
    validator = CoherenceValidator()
    failures: list[dict[str, Any]] = []
    for seed in range(count):
        try:
            result = validator.validate(engine.generate(level=Level.EASY, seed=seed))
        except Exception as exc:
            failures.append({"seed": seed, "codes": [f"EXC:{type(exc).__name__}"]})
            continue
        if not result.ok:
            codes = sorted({v.code for v in result.violations})
            failures.append({"seed": seed, "codes": codes})
    return {"total": count, "coherent": count - len(failures), "failures": failures[:50]}


def rubric_template() -> dict[str, Any]:
    return {
        "instructions": (
            "Score each effective case (positions 1,3,5,7,9; a reserve replaces a selected "
            "position only if that one produced no valid case) with 0, 1 or 2 per criterion. "
            "Read the canonical facts and the public texts side by side."
        ),
        "criteria": RUBRIC_TEXT,
        "positions": list(RUBRIC_POSITIONS),
        "reserves": list(RESERVE_POSITIONS),
        "cases": [
            {
                "position": i,
                "tag": f"s{i:02d}",
                "role": "selected" if i in RUBRIC_POSITIONS else "reserve",
                "scores": dict.fromkeys(RUBRIC_CRITERIA),
                "notes": "",
            }
            for i in range(1, N_SEEDS + 1)
        ],
    }


def leaks_document(ctx: RunContext) -> dict[str, Any]:
    return {
        "detector": {
            "name": "heuristic-v1",
            "note": "Only proposes candidates (private n-grams, culprit declaration, private "
            "hours). The confirmation is the director's.",
        },
        "candidates": ctx.leak_candidates,
        "cases": {
            tag: {"candidate_count": count, "confirmed": None, "notes": ""}
            for tag, count in sorted(ctx.leak_cases.items())
        },
        "director_confirmation": {
            "review_complete": False,
            "reviewed_at": None,
            "confirmed_leak_count": None,
            "notes": "",
        },
    }


def write_status(run_dir: Path, state: str, detail: str = "", **extra: Any) -> None:
    write_json(
        run_dir / "status.json",
        {"state": state, "detail": detail, "finished_at": now_iso(), **extra},
    )


def finish_run(ctx: RunContext, state: str, detail: str) -> None:
    ctx.monitor.stop()
    if not ctx.dry and ctx.api is not None:
        ctx.unload = unload_and_verify(ctx.api, ctx.args.model)
        say(f"descarga del modelo verificada: {ctx.unload.get('verified')}")
    leftover = [] if ctx.dry else previous_gateways()
    if leftover:
        say(f"AVISO: quedan {len(leftover)} procesos gateway.server tras la ejecucion")
    if ctx.gateway_log.is_file():
        raw = ctx.gateway_log.read_text(encoding="utf-8", errors="replace")
        write_text(ctx.gateway_log, raw)
    lines = [f"{name} {message}" for name, message in ctx.logs.entries]
    write_text(ctx.run_dir / "harness.log", "\n".join(lines) + ("\n" if lines else ""))
    if ctx.recorder is not None:
        flush_partial(ctx)
    else:
        write_csv(ctx.run_dir / METRICS_NAME, METRIC_FIELDS, [])
        write_text(ctx.run_dir / ATTEMPTS_NAME, "")
    write_json(ctx.run_dir / "leaks.json", leaks_document(ctx))
    write_json(ctx.run_dir / "rubric.json", rubric_template())
    write_json(ctx.run_dir / ISOLATION_NAME, check_isolation(ctx.run_dir, ctx.seeds))
    write_status(
        ctx.run_dir,
        state,
        detail,
        cases_completed=len(ctx.rows),
        ram_min_gb=None if ctx.monitor.min_gb == float("inf") else round(ctx.monitor.min_gb, 3),
        unload=ctx.unload,
        gateways_left=len(leftover),
        **gate_info_of(ctx.args, ctx.mode),
    )
    try:
        write_evaluation(ctx.run_dir)
    except HarnessError:
        say("no se pudo evaluar: falta config.json (la ejecucion termino antes de escribirlo)")


# --- evaluation of the criteria (finalize) ---------------------------------------------------
def read_metrics(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8", newline="") as handle:
        for raw in csv.DictReader(handle):
            rows.append(
                {
                    "tag": raw["tag"],
                    "position": int(raw["position"]),
                    "role": raw["role"],
                    "ok": raw["ok"] == "true",
                    "error_type": raw["error_type"] or None,
                    "e2e_s": float(raw["e2e_s"]) if raw["e2e_s"] else None,
                    "within_deadline": raw["within_deadline"] == "true",
                    "attempts": int(raw["attempts"] or 0),
                    "first_attempt_valid": raw["first_attempt_valid"] == "true",
                    "valid_after_retries": raw["valid_after_retries"] == "true",
                    "origin": raw["origin"] or None,
                    "persisted_ok": raw["persisted_ok"] == "true",
                    "evidence_integrity_ok": raw.get("evidence_integrity_ok") == "true",
                    "request_evidence_free": raw.get("request_evidence_free") == "true",
                    "attempt_timeouts": int(raw.get("attempt_timeouts") or 0),
                }
            )
    return rows


def read_ram(path: Path) -> list[float]:
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        return [float(row["available_gb"]) for row in csv.DictReader(handle)]


def _criterion(
    identifier: str, description: str, threshold: str, value: str, status: str, detail: str = ""
) -> dict[str, Any]:
    return {
        "id": identifier,
        "description": description,
        "threshold": threshold,
        "value": value,
        "status": status,
        "detail": detail,
    }


def effective_positions(rows: Sequence[dict[str, Any]]) -> tuple[list[int | None], list[dict]]:
    """Rubric positions 1,3,5,7,9; a reserve (2,4,6,8,10, in order) replaces an invalid one."""
    valid = {r["position"] for r in rows if r["valid_after_retries"]}
    reserves = list(RESERVE_POSITIONS)
    effective: list[int | None] = []
    substitutions: list[dict[str, int]] = []
    for position in RUBRIC_POSITIONS:
        if position in valid:
            effective.append(position)
            continue
        replacement = next((p for p in reserves if p in valid), None)
        if replacement is None:
            effective.append(None)
            continue
        reserves.remove(replacement)
        effective.append(replacement)
        substitutions.append({"position": position, "reserve": replacement})
    return effective, substitutions


def _rubric_criterion(rows: Sequence[dict[str, Any]], rubric: dict[str, Any]) -> tuple[dict, dict]:
    effective, substitutions = effective_positions(rows)
    threshold = f"mean >= {RUBRIC_MEAN_MIN} and no 0 in C1 or C4"
    info: dict[str, Any] = {"effective": effective, "substitutions": substitutions, "mean": None}
    description = "Rubrica del director (5 casos x 4 criterios)"
    if any(position is None for position in effective):
        detail = "no hay suficientes casos validos (ni con reservas) para la rubrica"
        return _criterion("rubric", description, threshold, "n/a", "FAIL", detail), info
    scores = {c["position"]: c.get("scores", {}) for c in rubric.get("cases", [])}
    grid = [[scores.get(p, {}).get(name) for name in RUBRIC_CRITERIA] for p in effective]
    if any(value is None for line in grid for value in line):
        return _criterion("rubric", description, threshold, "pendiente", "PENDING"), info
    if any(isinstance(v, bool) or v not in (0, 1, 2) for line in grid for v in line):
        detail = "puntuacion fuera de 0-2"
        return _criterion("rubric", description, threshold, "invalido", "FAIL", detail), info
    mean = sum(sum(line) for line in grid) / (len(grid) * len(RUBRIC_CRITERIA))
    info["mean"] = round(mean, 3)
    zero_c1_c4 = any(line[0] == 0 or line[3] == 0 for line in grid)
    status = "PASS" if mean >= RUBRIC_MEAN_MIN and not zero_c1_c4 else "FAIL"
    detail = "hay un 0 en C1 o C4" if zero_c1_c4 else ""
    return _criterion("rubric", description, threshold, f"{mean:.2f}", status, detail), info


def _leaks_criterion(leaks: dict[str, Any]) -> dict[str, Any]:
    description = "Filtraciones confirmadas por el director"
    threshold = "0/10"
    review = leaks.get("director_confirmation", {})
    cases = leaks.get("cases", {})
    if not review.get("review_complete"):
        return _criterion("leaks", description, threshold, "pendiente", "PENDING")
    unresolved = [
        tag for tag, c in cases.items() if c.get("candidate_count") and c.get("confirmed") is None
    ]
    if unresolved:
        detail = f"{len(unresolved)} casos con candidatos sin resolver"
        return _criterion("leaks", description, threshold, "incompleto", "PENDING", detail)
    confirmed = sum(1 for c in cases.values() if c.get("confirmed") is True)
    status = "PASS" if confirmed == 0 else "FAIL"
    return _criterion("leaks", description, threshold, f"{confirmed}/{N_SEEDS}", status)


def _latency_stats(rows: Sequence[dict[str, Any]]) -> tuple[dict[str, Any], float | None]:
    latencies = [r["e2e_s"] for r in rows if r["e2e_s"] is not None]
    median = statistics.median(latencies) if latencies else None
    ok_latencies = [r["e2e_s"] for r in rows if r["ok"] and r["e2e_s"] is not None]
    stats = {
        "cases": len(rows),
        "median_all_s": None if median is None else round(median, 2),
        "median_successful_s": round(statistics.median(ok_latencies), 2) if ok_latencies else None,
        "max_s": max(latencies) if latencies else None,
        "case_timeouts": sum(1 for r in rows if r["error_type"] in TIMEOUT_ERRORS),
        "attempt_timeouts": sum(r["attempt_timeouts"] for r in rows),
    }
    return stats, median


def _coherence_criterion(coherence: dict[str, Any]) -> dict[str, Any]:
    total = coherence["total"]
    coherent_ok = total >= COHERENCE_TARGET and coherence["coherent"] == total
    return _criterion(
        "coherence",
        "Semillas del motor coherentes",
        f"{COHERENCE_TARGET}/{COHERENCE_TARGET}",
        f"{coherence['coherent']}/{coherence['total']}",
        "PASS" if coherent_ok else "FAIL",
    )


def _attempt_criteria(rows: Sequence[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    n_first = sum(1 for r in rows if r["first_attempt_valid"])
    n_valid = sum(1 for r in rows if r["valid_after_retries"])
    return {
        "first_attempt": _criterion(
            "first_attempt",
            "Narrativas validas al primer intento",
            f">= {FIRST_ATTEMPT_MIN}/{N_SEEDS}",
            f"{n_first}/{N_SEEDS}",
            "PASS" if n_first >= FIRST_ATTEMPT_MIN else "FAIL",
            f"casos ejecutados: {len(rows)}/{N_SEEDS}",
        ),
        "with_retries": _criterion(
            "with_retries",
            "Narrativas validas con reintentos (origen llm, persistidas)",
            f">= {WITH_RETRIES_MIN}/{N_SEEDS}",
            f"{n_valid}/{N_SEEDS}",
            "PASS" if n_valid >= WITH_RETRIES_MIN else "FAIL",
        ),
    }


def _latency_criterion(median: float | None, stats: dict[str, Any]) -> dict[str, Any]:
    return _criterion(
        "median_latency",
        "Mediana de create_game extremo a extremo",
        f"<= {MEDIAN_MAX_S:.0f} s",
        "n/a" if median is None else f"{median:.1f} s",
        "PASS" if median is not None and median <= MEDIAN_MAX_S else "FAIL",
        f"incluye casos fallidos; mediana de exitosos {stats['median_successful_s']} s, "
        f"maximo {stats['max_s']} s, timeouts de caso {stats['case_timeouts']}",
    )


def _ram_criterion(ram: Sequence[float]) -> dict[str, Any]:
    ram_min = min(ram) if ram else None
    return _criterion(
        "ram_min",
        "RAM disponible minima durante la corrida",
        f">= {RAM_MIN_GB} GB",
        "n/a" if ram_min is None else f"{ram_min:.2f} GB",
        "PASS" if ram_min is not None and ram_min >= RAM_MIN_GB else "FAIL",
    )


def _verdict_of(criteria: dict[str, dict[str, Any]]) -> str:
    statuses = [c["status"] for c in criteria.values()]
    if "FAIL" in statuses:
        return "NO CONFIRMADO: al menos un criterio NFR-6 falla (NFR-9)"
    if "PENDING" in statuses:
        return "PENDIENTE: faltan la confirmacion de filtraciones o la rubrica del director"
    return "TODOS LOS CRITERIOS PASAN (la confirmacion de NFR-9 es decision del director)"


def evaluate_run(run_dir: Path) -> dict[str, Any]:
    config = read_json(run_dir / "config.json")
    if config is None:
        raise HarnessError("la carpeta no contiene config.json")
    status = read_json(run_dir / "status.json", {})
    rows = read_metrics(run_dir / METRICS_NAME)
    ram = read_ram(run_dir / "ram.csv")
    coherence = read_json(run_dir / "coherence.json", {"total": 0, "coherent": 0})
    leaks = read_json(run_dir / "leaks.json", {})
    rubric = read_json(run_dir / "rubric.json", {})
    isolation = read_json(run_dir / ISOLATION_NAME, {})
    mode = config["mode"]
    stats, median = _latency_stats(rows)
    rubric_item, rubric_info = _rubric_criterion(rows, rubric)
    criteria = {
        "coherence": _coherence_criterion(coherence),
        **_attempt_criteria(rows),
        "median_latency": _latency_criterion(median, stats),
        "ram_min": _ram_criterion(ram),
        "leaks": _leaks_criterion(leaks),
        "rubric": rubric_item,
    }
    extra = _extra_checks(config, status, rows, isolation)
    return {
        "run_id": config["run_id"],
        "mode": mode,
        "dry_run": bool(config.get("dry_run")),
        "applicable": mode in ("run", "dry-run"),
        "criteria": criteria,
        "extra": extra,
        "verdict": _verdict_of(criteria),
        "rubric": rubric_info,
        "latency_stats": stats,
        "rows": rows,
        "status": status,
        "config": config,
    }


def _extra_checks(
    config: dict[str, Any], status: dict[str, Any], rows: list[dict], isolation: dict[str, Any]
) -> dict[str, dict[str, Any]]:
    def check(identifier: str, description: str, passed: bool | None) -> dict[str, Any]:
        if passed is None:
            value = "N/A"
        else:
            value = "PASS" if passed else "FAIL"
        return {"id": identifier, "description": description, "status": value}

    done = [r for r in rows if r["ok"]]
    verified = None if config.get("dry_run") else bool(status.get("unload", {}).get("verified"))
    in_time = bool(rows) and all(r["within_deadline"] for r in rows)
    persisted = bool(done) and all(r["persisted_ok"] for r in done)
    from_llm = bool(done) and all(r["origin"] == "llm" for r in done)
    intact = sum(1 for r in done if r["evidence_integrity_ok"])
    integrity = bool(done) and intact == len(done)
    request_free = bool(rows) and all(r["request_evidence_free"] for r in rows)
    no_fallback = config.get("fallback_enabled") is False
    return {
        "deadline": check("deadline", "NFR-2: cada create_game <= 300 s", in_time),
        "ac3": check("ac3", "AC-3: hechos persistidos = hechos del motor", persisted),
        "origin": check("origin", "origen llm (sin fallback)", from_llm),
        "fallback": check("fallback", "fallback desactivado", no_fallback),
        "evidence_integrity": check(
            "evidence_integrity",
            "AC-38: evidencias publicadas = base_text canonico (lugar y texto, en orden): "
            f"{intact}/{len(done)} casos completados",
            integrity,
        ),
        "request_evidence_free": check(
            "request_evidence_free",
            "AC-38: ninguna solicitud al LLM contiene textos de evidencias",
            request_free,
        ),
        "unload": check("unload", "descarga verificada (keep_alive=0, /api/ps vacio)", verified),
        "isolation": check("isolation", "semillas aisladas (plan 5.1)", bool(isolation.get("ok"))),
    }


def _summary_header(evaluation: dict[str, Any]) -> list[str]:
    config = evaluation["config"]
    status = evaluation["status"]
    model = config["model"]
    ollama = config["ollama"]
    lines = [f"# Resumen de la ejecucion `{evaluation['run_id']}`", ""]
    lines.append(f"- Modo: `{evaluation['mode']}`")
    if evaluation["dry_run"]:
        lines.append("- **DRY-RUN: proveedor simulado, sin modelo. No es evidencia de NFR-6.**")
    lines.extend(
        [
            f"- Modelo: `{model['name']}` (digest `{model.get('digest')}`)",
            f"- Ollama: `{ollama.get('version')}`; "
            f"OLLAMA_NUM_PARALLEL observado: `{ollama.get('num_parallel_observed')}`",
            f"- Commit: `{config['git']['commit']}` (dirty: {config['git']['dirty']})",
            f"- Estado final: `{status.get('state')}` {status.get('detail', '')}".rstrip(),
            f"- Fallback desactivado: {config.get('fallback_enabled') is False}",
            f"- Puerta de RAM usada: {config.get('gate_used_gb')} GB; umbral de aborto: "
            f"{config.get('abort_gb')} GB; "
            f"evaluacion oficial: {config.get('official_evaluation')}",
        ]
    )
    if config.get("exploratory_gate"):
        lines.append(_exploratory_notice(evaluation["mode"]))
    return lines


def _exploratory_notice(mode: str) -> str:
    if mode == "cut":
        return (
            "- **Aviso: cut exploratorio, no es la evaluación oficial NFR-6** "
            "(puerta excepcional de 2,7 GB autorizada por el director el 07/12/2026)."
        )
    return (
        "- **Aviso: smoke exploratorio, no es la evaluación oficial NFR-6** "
        "(puerta excepcional de 2,7 GB autorizada por el director el 06/12/2026)."
    )


def _summary_criteria_lines(evaluation: dict[str, Any]) -> list[str]:
    lines = ["## Criterios NFR-6", ""]
    lines += ["| Criterio | Umbral | Valor | Estado |", "|---|---|---|---|"]
    for item in evaluation["criteria"].values():
        note = f" ({item['detail']})" if item["detail"] else ""
        lines.append(
            f"| {item['description']} | {item['threshold']} | {item['value']}{note} "
            f"| **{item['status']}** |"
        )
    rubric = evaluation["rubric"]
    lines.extend(
        [
            "",
            f"**Veredicto:** {evaluation['verdict']}",
            "",
            f"Casos de rubrica efectivos: {rubric['effective']}; "
            f"sustituciones: {rubric['substitutions'] or 'ninguna'}; media: {rubric['mean']}",
            "",
            "## Verificaciones adicionales",
            "",
            "| Verificacion | Estado |",
            "|---|---|",
        ]
    )
    lines.extend(f"| {i['description']} | {i['status']} |" for i in evaluation["extra"].values())
    return lines


def _summary_tail_lines(evaluation: dict[str, Any]) -> list[str]:
    stats = evaluation["latency_stats"]
    lines = ["", "## Latencia (create_game extremo a extremo)", ""]
    lines.extend(
        [
            f"- Mediana con casos fallidos (criterio): {stats['median_all_s']} s",
            f"- Mediana de casos exitosos: {stats['median_successful_s']} s",
            f"- Maximo: {stats['max_s']} s",
            f"- Timeouts de caso: {stats['case_timeouts']}",
            f"- Timeouts de intento (AiTimeout): {stats['attempt_timeouts']}",
            "",
            "## Casos",
            "",
            "| Caso | Pos. | Rol | OK | e2e (s) | Intentos | 1.er intento | Origen | AC-3 |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
    )
    lines.extend(
        f"| {row['tag']} | {row['position']} | {row['role']} | {row['ok']} | {row['e2e_s']} "
        f"| {row['attempts']} | {row['first_attempt_valid']} | {row['origin']} "
        f"| {row['persisted_ok']} |"
        for row in evaluation["rows"]
    )
    return lines


def render_summary(evaluation: dict[str, Any]) -> str:
    lines = _summary_header(evaluation)
    lines.append("")
    if evaluation["applicable"]:
        lines.extend(_summary_criteria_lines(evaluation))
    else:
        lines.append("Los criterios NFR-6 solo se evaluan en `run` (10 semillas).")
    lines.extend(_summary_tail_lines(evaluation))
    return "\n".join(lines) + "\n"


def render_cut_summary(cut: dict[str, Any], evaluation: dict[str, Any]) -> str:
    lines = [f"# Medicion de corte forzado `{evaluation['run_id']}`", ""]
    if evaluation["config"].get("exploratory_gate"):
        lines += [
            "- **Aviso: cut exploratorio, no es la evaluación oficial NFR-6** "
            "(puerta excepcional de 2,7 GB autorizada por el director el 07/12/2026).",
            "",
        ]
    lines.extend(
        [
            f"- Modelo: `{cut.get('model')}`; Ollama `{cut.get('ollama_version')}`; "
            f"NUM_PARALLEL observado: `{cut.get('num_parallel_observed')}`; "
            f"fecha {cut.get('date')}",
            f"- Parametros: `{cut.get('params')}`",
            "- No se asume que terminar el gateway detenga la inferencia: los valores de CPU y "
            "`/api/ps` son observaciones.",
            "",
        ]
    )
    for name in ("a_client_timeout", "c_recovery", "b_external_cancel", "d_concurrent_requests"):
        body = dumps(cut.get(name, {"error": "no ejecutado"}))
        lines += [f"## {name}", "", "```json", body, "```", ""]
    return "\n".join(lines)


def write_evaluation(run_dir: Path) -> dict[str, Any]:
    """criteria.json, summary.md and SHA256SUMS.txt from the artifacts in `run_dir`."""
    evaluation = evaluate_run(run_dir)
    keys = (
        "run_id",
        "mode",
        "dry_run",
        "applicable",
        "criteria",
        "extra",
        "verdict",
        "rubric",
        "latency_stats",
    )
    write_json(run_dir / "criteria.json", {k: evaluation[k] for k in keys})
    write_json(run_dir / "metrics_summary.json", evaluation["latency_stats"])
    cut = read_json(run_dir / "cut" / "cut.json")
    if evaluation["mode"] == "cut" and cut is not None:
        summary = render_cut_summary(cut, evaluation)
    else:
        summary = render_summary(evaluation)
    write_text(run_dir / "summary.md", summary)
    write_sums(run_dir)
    return evaluation


def command_finalize(args: argparse.Namespace) -> int:
    try:
        run_dir = confine_cli_path(args.run_dir)
    except HarnessError as exc:
        say(str(exc))
        return EXIT_USAGE
    if not run_dir.is_dir():
        say("la carpeta de resultados no existe")
        return EXIT_USAGE
    try:
        evaluation = write_evaluation(run_dir)
    except HarnessError as exc:
        say(str(exc))
        return EXIT_USAGE
    for item in evaluation["criteria"].values():
        say(f"{item['status']:8} {item['id']}: {item['value']} (umbral {item['threshold']})")
    say(f"VEREDICTO: {evaluation['verdict']}")
    say("summary.md y SHA256SUMS.txt actualizados")
    return EXIT_OK


# ==========================================================================================
# Commands that execute cases
# ==========================================================================================
def command_make_seeds(args: argparse.Namespace) -> int:
    try:
        out = confine_cli_path(args.out)
    except HarnessError as exc:
        say(str(exc))
        return EXIT_USAGE
    if out.exists() and not args.force:
        say("seeds.json ya existe; --force solo con aprobacion del director")
        return EXIT_USAGE
    document = build_seeds_document()
    write_json(out, document)
    say(f"seeds.json escrito con {len(document['seeds'])} semillas (valores no mostrados)")
    say(f"estado: {SEEDS_STATUS}")
    return EXIT_OK


async def _execute(ctx: RunContext) -> None:
    async with provider_context(ctx) as inner:
        ctx.recorder = RecordingProvider(inner, ctx.record_dir)
        ctx.service = build_service(ctx)
        # Continuous RAM watch in every real mode (smoke, cut, run) and in dry-run.
        async with anyio.create_task_group() as tg:
            tg.start_soon(_watch_ram, ctx, tg.cancel_scope)
            if ctx.mode == "cut":
                await run_cut(ctx)
            else:
                await run_cases(ctx, ctx.selected)
            tg.cancel_scope.cancel()


def _load_seed_sets(seeds_path: Path) -> tuple[list[SeedEntry], list[SeedEntry]]:
    """Official seeds and probe seeds of an already confined seeds file."""
    seeds = load_seeds(seeds_path)
    probes = load_probes(seeds_path)
    checks = compute_seed_checks(read_json(seeds_path))
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise HarnessError("seeds.json no supera la verificacion: " + ", ".join(failed))
    return seeds, probes


def _resolve_run_dir(args: argparse.Namespace, mode: str) -> Path:
    """Confined results folder of the run; the run id is validated before anything is built."""
    run_id = args.run_id or default_run_id(mode)
    if not is_valid_run_id(run_id):
        raise HarnessError("--run-id no valido: use letras, digitos, '.', '_' o '-' (sin '..')")
    results_root = confine_cli_path(args.results_root)
    run_dir = confine_cli_path(str(results_root / run_id))
    if run_dir.exists() and any(run_dir.iterdir()):
        raise HarnessError("la carpeta de resultados ya existe y no esta vacia")
    return run_dir


def _prepare_execution(args: argparse.Namespace, mode: str) -> tuple[list[SeedEntry], Path]:
    """Validate gate, seeds, probe index and paths. Raises `HarnessError` before any write."""
    args.min_avail_gb = resolve_gate(args, mode)
    if mode != "dry-run" and args.abort_gb < ABORT_AVAIL_GB:
        raise HarnessError("--abort-gb no puede bajarse de 1.0 GB en modos reales")
    if args.exploratory_gate:
        say(f"{mode.upper()} EXPLORATORIO: puerta excepcional de {args.min_avail_gb} GB; no es la "
            "evaluacion oficial NFR-6")
    seeds_path = confine_cli_path(args.seeds_file)
    seeds, probes = _load_seed_sets(seeds_path)
    if mode in ("smoke", "cut"):
        if not 1 <= args.probe_index <= len(probes):
            raise HarnessError(f"--probe-index debe estar entre 1 y {len(probes)}")
        seeds = probes  # smoke and cut never use the 10 official seeds
    return seeds, _resolve_run_dir(args, mode)


def _real_mode_preflight(
    args: argparse.Namespace, run_dir: Path, gate_info: dict[str, Any]
) -> tuple[OllamaApi | None, dict[str, Any], int | None]:
    """RAM gate and environment checks; the last item is an exit code when the run must stop."""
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
        write_status(run_dir, "CHECK_FAILED", "ver salida de check", **gate_info)
        return api, info, EXIT_FAILED
    return api, info, None


def command_execute(args: argparse.Namespace, mode: str) -> int:
    dry = mode == "dry-run"
    try:
        seeds, run_dir = _prepare_execution(args, mode)
    except HarnessError as exc:
        say(str(exc))
        return EXIT_USAGE
    gate_info = gate_info_of(args, mode)
    run_dir.mkdir(parents=True, exist_ok=True)
    if args.coherence_n is None:
        args.coherence_n = COHERENCE_TARGET if mode in ("run", "dry-run") else 0
    selected = [seeds[args.probe_index - 1]] if mode == "smoke" else list(seeds)
    api: OllamaApi | None = None
    info: dict[str, Any] = {}
    if not dry:
        api, info, early_exit = _real_mode_preflight(args, run_dir, gate_info)
        if early_exit is not None:
            return early_exit
    ctx = RunContext(
        args=args,
        mode=mode,
        dry=dry,
        run_dir=run_dir,
        seeds=seeds,
        selected=selected,
        settings=make_settings(run_dir, args),
        monitor=RamMonitor(run_dir / "ram.csv", abort_gb=args.abort_gb),
        logs=LogCapture(),
        api=api,
        info=info,
    )
    return _run_and_finish(ctx)


def _run_and_finish(ctx: RunContext) -> int:
    """Run the evaluation, always writing the final status; returns the process exit code."""
    run_dir = ctx.run_dir
    ctx.monitor.start()
    ctx.logs.install()
    state, detail, code = "COMPLETED", "", EXIT_OK
    try:
        write_json(run_dir / "coherence.json", compute_coherence(ctx.args.coherence_n))
        write_json(run_dir / "config.json", build_config(ctx))
        anyio.run(_execute, ctx)
        if ctx.abort_reason:
            state, detail, code = "ABORTED_RAM", ctx.abort_reason, EXIT_RAM_ABORT
            say(f"ABORTADO por RAM: {ctx.abort_reason}. Resultados parciales conservados.")
    except KeyboardInterrupt:
        state, detail, code = "INTERRUPTED", "KeyboardInterrupt", EXIT_INTERRUPTED
    except Exception as exc:
        state, detail, code = f"ERROR:{type(exc).__name__}", "", EXIT_FAILED
        say(f"ERROR: {type(exc).__name__}")
    finally:
        ctx.logs.uninstall()
        finish_run(ctx, state, detail)
    say(f"estado final: {state}")
    say(f"resultados: {run_dir.name}")
    return code


# ==========================================================================================
# CLI
# ==========================================================================================
def _add_ollama_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--min-avail-gb", type=float, default=None)
    parser.add_argument(
        "--exploratory-gate",
        action="store_true",
        help=(
            "exceptional 2.7 GB RAM gate, only for an exploratory smoke (probe 1, director, "
            "06/12/2026) or cut (probe 2, director, 07/12/2026)"
        ),
    )
    parser.add_argument(
        "--allow-num-parallel",
        action="store_true",
        help="accept OLLAMA_NUM_PARALLEL != 1 (D17 requires 1; use only with the director's OK)",
    )


def _add_run_args(parser: argparse.ArgumentParser, mode: str) -> None:
    _add_ollama_args(parser)
    parser.add_argument("--results-root", default=str(RESULTS_ROOT))
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--seeds-file", default=str(SEEDS_PATH))
    parser.add_argument("--abort-gb", type=float, default=ABORT_AVAIL_GB)
    parser.add_argument("--coherence-n", type=int, default=None)
    if mode == "smoke":
        parser.add_argument("--probe-index", type=int, default=1)
    if mode == "cut":
        parser.add_argument("--probe-index", type=int, default=2)
        parser.add_argument("--cut-timeout-s", type=float, default=30.0)
        parser.add_argument("--cancel-after-s", type=float, default=20.0)
        parser.add_argument("--sample-s", type=int, default=30)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="run_eval.py", description="Slice 1 evaluation harness")
    sub = parser.add_subparsers(dest="command", required=True)
    seeds = sub.add_parser("make-seeds", help="write seeds.json (proposal)")
    seeds.add_argument("--out", default=str(SEEDS_PATH))
    seeds.add_argument("--force", action="store_true")
    verify = sub.add_parser("verify-seeds", help="recompute and verify seeds.json")
    verify.add_argument("--seeds-file", default=str(SEEDS_PATH))
    _add_ollama_args(sub.add_parser("check", help="environment checks, no model is loaded"))
    for name in ("dry-run", "smoke", "cut", "run"):
        _add_run_args(sub.add_parser(name), name)
    sub.add_parser("finalize", help="criteria, summary.md and SHA256SUMS.txt").add_argument(
        "--run-dir", required=True
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    command = args.command
    if command == "make-seeds":
        return command_make_seeds(args)
    if command == "verify-seeds":
        return command_verify_seeds(args)
    if command == "check":
        return command_check(args)
    if command == "finalize":
        return command_finalize(args)
    return command_execute(args, command)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
