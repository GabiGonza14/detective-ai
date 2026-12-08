"""Helpers of the T14 tests: fake Ollama, process inspection with psutil, manager runner.

No production module is imported at module level (a missing module must fail each test on
its own, never the collection). Only the stdlib, httpx-free helpers, psutil, anyio and mcp.
"""

from __future__ import annotations

import importlib
import json
import sys
import threading
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, TextIO

import anyio
import psutil
from mcp import StdioServerParameters

BACKEND = Path(__file__).resolve().parents[2]
NARRATIVE_SEED = 123456
MODEL = "test-model:1b"

# Unique markers: they must never appear in logs, stderr or error messages.
TITLE_MARK = "TITLE_MARK_5518_ZQ"
RESPONSE_MARK = "RESPONSE_MARK_9031_XK"
EXC_MARK = "EXC_MARK_7742_WV"

RESPONSE_CONTENT = json.dumps({"victim": RESPONSE_MARK, "item": "x"})
PRIVATE_KEYS = (
    "culprit", "method", "motive", "timeline", "alibi", "secret", "stance", "subject_key"
)


# ---------------------------------------------------------------------------
# fake Ollama (stdlib http.server, 127.0.0.1, ephemeral port, own thread)
# ---------------------------------------------------------------------------
class FakeOllama:
    """Records every body received at `/api/chat`; `delay_s` makes it slow (interruptible)."""

    def __init__(self) -> None:
        self.bodies: list[str] = []
        self.delay_s = 0.0
        self.status = 200
        self.content = RESPONSE_CONTENT
        self.responder: Callable[[str], str] | None = None  # body -> content, when set
        self._lock = threading.Lock()
        self._release = threading.Event()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802 (stdlib name)
                length = int(self.headers.get("Content-Length", "0"))
                body = self.rfile.read(length).decode("utf-8", errors="replace")
                with owner._lock:
                    owner.bodies.append(body)
                if owner.delay_s > 0:
                    owner._release.wait(owner.delay_s)
                content = owner.responder(body) if owner.responder else owner.content
                payload = json.dumps(
                    {
                        "model": MODEL,
                        "message": {"role": "assistant", "content": content},
                        "done": True,
                        "total_duration": 1_000_000,
                        "load_duration": 500_000,
                        "eval_count": 7,
                        "prompt_eval_count": 9,
                    }
                ).encode("utf-8")
                try:
                    self.send_response(owner.status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                except OSError:
                    pass  # the gateway closed the connection (timeout or recycle)

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def port(self) -> int:
        return int(self._server.server_address[1])

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    @property
    def count(self) -> int:
        with self._lock:
            return len(self.bodies)

    def start(self) -> FakeOllama:
        self._thread.start()
        return self

    def stop(self) -> None:
        self._release.set()
        self._server.shutdown()
        self._server.server_close()


def valid_draft_responder(body: str) -> str:
    """Content of a valid draft (the base texts) built from the request found in `body`."""
    fake_mod = importlib.import_module("app.ai.fake_provider")
    narrative = importlib.import_module("contracts.narrative")
    payload = json.loads(body)
    text = "\n".join(str(m.get("content", "")) for m in payload["messages"])
    decoder = json.JSONDecoder()
    for index, char in enumerate(text):
        if char != "{":
            continue
        try:
            value, _ = decoder.raw_decode(text, index)
        except ValueError:
            continue
        if isinstance(value, dict) and "victim" in value and "suspects" in value:
            request = narrative.NarrativeRequest.model_validate(value)
            return str(fake_mod._base_draft_json(request))
    raise AssertionError("narrative request not found in the messages")


SUSPECT_FALLBACK_REPLY = "No tengo nada mas que anadir."


def message_text(body: str) -> str:
    """The content of every chat message of an Ollama request body, decoded and joined."""
    payload = json.loads(body)
    return "\n".join(str(m.get("content", "")) for m in payload["messages"])


def embedded_dict(text: str, required: tuple[str, ...]) -> dict[str, Any] | None:
    """First JSON object embedded in `text` that has every key of `required`."""
    decoder = json.JSONDecoder()
    for index, char in enumerate(text):
        if char != "{":
            continue
        try:
            value, _ = decoder.raw_decode(text, index)
        except ValueError:
            continue
        if isinstance(value, dict) and all(key in value for key in required):
            return value
    return None


def combined_responder(body: str) -> str:
    """Fake Ollama content for `case_narrate` (a valid draft) and for `suspect_reply`.

    The suspect reply is the declared alibi statement found in the request embedded in the
    prompt (the text the validator always accepts); if it cannot be found, a neutral sentence.
    """
    text = message_text(body)
    if embedded_dict(text, ("victim", "suspects")) is not None:
        return valid_draft_responder(body)
    request = embedded_dict(text, ("me", "player_message"))
    reply = SUSPECT_FALLBACK_REPLY
    if request is not None:
        reply = str(request["me"]["declared_alibi"]["statement"])
    return json.dumps({"reply": reply}, ensure_ascii=False)


def closed_port_url() -> str:
    """URL of a loopback port with nothing listening."""
    import socket

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    return f"http://127.0.0.1:{port}"


def server_params(base_url: str, **extra_env: str) -> StdioServerParameters:
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "gateway.server"],
        cwd=str(BACKEND),
        env={"OLLAMA_BASE_URL": base_url, "OLLAMA_MODEL": MODEL, **extra_env},
    )


def broken_params() -> StdioServerParameters:
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "gateway_missing_module_zz"],
        cwd=str(BACKEND),
        env={},
    )


# ---------------------------------------------------------------------------
# processes
# ---------------------------------------------------------------------------
def gateway_roots() -> list[psutil.Process]:
    """Direct children of the pytest process whose command line has `gateway.server`."""
    found: list[psutil.Process] = []
    for child in psutil.Process().children(recursive=False):
        try:
            if any("gateway.server" in part for part in child.cmdline()):
                found.append(child)
        except psutil.Error:
            continue
    return found


def gateway_pids() -> set[int]:
    return {p.pid for p in gateway_roots()}


def tree_of(roots: list[psutil.Process]) -> list[psutil.Process]:
    """The roots and all their descendants (a venv launcher may have a child)."""
    procs: dict[int, psutil.Process] = {}
    for root in roots:
        try:
            procs[root.pid] = root
            for child in root.children(recursive=True):
                procs[child.pid] = child
        except psutil.Error:
            continue
    return list(procs.values())


def is_terminated(pid: int) -> bool:
    if not psutil.pid_exists(pid):
        return True
    try:
        return psutil.Process(pid).status() == psutil.STATUS_ZOMBIE
    except psutil.NoSuchProcess:
        return True


def all_terminated(pids: set[int]) -> bool:
    return all(is_terminated(pid) for pid in pids)


CONSOLE_HOSTS = frozenset({"conhost.exe"})
CONSOLE_WAIT_S = 2.0


@dataclass(frozen=True)
class TrackedProcess:
    """A process of a gateway tree with the name captured while it was still alive."""

    proc: psutil.Process
    name: str


def capture_tree(procs: list[psutil.Process]) -> list[TrackedProcess]:
    """Records process objects and names. Call it while the processes are alive: after they
    end, `psutil` can no longer report the name (diagnostics and the console-host rule need it).
    """
    tracked: list[TrackedProcess] = []
    for proc in procs:
        try:
            name = proc.name()
        except psutil.Error:
            name = "<unknown>"
        tracked.append(TrackedProcess(proc, name))
    return tracked


def _is_alive(proc: psutil.Process) -> bool:
    try:
        return proc.is_running() and proc.status() != psutil.STATUS_ZOMBIE
    except psutil.NoSuchProcess:
        return False
    except psutil.Error:
        return True  # cannot tell: treated as alive (strict)


def _describe(tracked: TrackedProcess) -> str:
    try:
        status = tracked.proc.status()
    except psutil.Error:
        status = "unknown"
    return f"{tracked.name} pid={tracked.proc.pid} status={status}"


def residual_processes(
    tracked: list[TrackedProcess], console_wait_s: float = CONSOLE_WAIT_S
) -> list[str]:
    """Descriptions (name, pid, status) of the tracked processes that are still alive.

    Strict and immediate for every process except console hosts (`conhost.exe`): if any
    python process (launcher or interpreter) or unknown process is alive, it is reported with
    no wait at all. Console hosts get a bounded wait (`psutil.wait_procs`, up to
    `console_wait_s`) because they are the PROBABLE, NOT CONFIRMED cause of the intermittent
    "old gateway still alive" failures: on Windows `conhost.exe` can outlive its python parent
    by a few milliseconds. If that hypothesis is wrong, a console host that outlives the bound
    is still reported and the test fails.
    """
    strict = [
        t for t in tracked if t.name.lower() not in CONSOLE_HOSTS and _is_alive(t.proc)
    ]
    lenient = [t for t in tracked if t.name.lower() in CONSOLE_HOSTS and _is_alive(t.proc)]
    if strict:
        return [_describe(t) for t in (*strict, *lenient)]
    if lenient:
        psutil.wait_procs([t.proc for t in lenient], timeout=console_wait_s)
    return [_describe(t) for t in lenient if _is_alive(t.proc)]


def any_non_console_alive(tracked: list[TrackedProcess]) -> bool:
    """Immediate, non-waiting check for monitors: is any launcher or interpreter of the
    captured tree still alive? Console hosts are excluded (issue #24 race); the final
    `assert_tree_gone` still checks them with its bounded wait."""
    return any(t.name.lower() not in CONSOLE_HOSTS and _is_alive(t.proc) for t in tracked)


def assert_tree_gone(
    tracked: list[TrackedProcess], message: str, console_wait_s: float = CONSOLE_WAIT_S
) -> None:
    """Fails with name, pid and status of each residual process (see `residual_processes`)."""
    residual = residual_processes(tracked, console_wait_s)
    if residual:
        raise AssertionError(f"{message}: residual processes: {'; '.join(residual)}")


def kill_tree(procs: list[psutil.Process]) -> None:
    for proc in procs:
        try:
            proc.kill()
        except psutil.Error:
            pass


def suspend_tree(procs: list[psutil.Process]) -> None:
    for proc in procs:
        try:
            proc.suspend()
        except psutil.Error:
            pass


def resume_tree(procs: list[psutil.Process]) -> None:
    for proc in procs:
        try:
            proc.resume()
        except psutil.Error:
            pass


class ChildSampler:
    """Samples the gateway roots every 20 ms in a thread; keeps the maximum seen at once."""

    def __init__(self) -> None:
        self.max_alive = 0
        self.seen: set[int] = set()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _run(self) -> None:
        while not self._stop.is_set():
            roots = [p for p in gateway_roots() if not is_terminated(p.pid)]
            self.max_alive = max(self.max_alive, len(roots))
            self.seen.update(p.pid for p in roots)
            time.sleep(0.02)

    def __enter__(self) -> ChildSampler:
        self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._stop.set()
        self._thread.join(timeout=2)


async def wait_until(predicate: Callable[[], bool], timeout_s: float, step_s: float = 0.05) -> bool:
    deadline = time.perf_counter() + timeout_s
    while time.perf_counter() < deadline:
        if predicate():
            return True
        await anyio.sleep(step_s)
    return predicate()


# ---------------------------------------------------------------------------
# manager / provider
# ---------------------------------------------------------------------------
@asynccontextmanager
async def running_manager(
    params: StdioServerParameters,
    errlog: TextIO,
    *,
    startup_s: float = 10.0,
    quiesce_s: float = 5.0,
) -> AsyncIterator[Any]:
    """Runs `GatewaySessionManager.run` in a task group and closes it on exit."""
    session_mod = importlib.import_module("app.ai.mcp_session")
    manager = session_mod.GatewaySessionManager(
        params, errlog=errlog, startup_s=startup_s, quiesce_s=quiesce_s
    )
    async with anyio.create_task_group() as tg:
        tg.start_soon(manager.run)
        try:
            yield manager
        finally:
            with anyio.CancelScope(shield=True):
                await manager.close()


def make_provider(manager: Any) -> Any:
    provider_mod = importlib.import_module("app.ai.mcp_provider")
    return provider_mod.McpAiProvider(manager)


def public_request(case: Any, title: str = TITLE_MARK) -> Any:
    """NarrativeRequest built from a real canonical case, with a marker in the title."""
    writer = importlib.import_module("app.agents.case_writer")
    return writer.build_narrative_request(case).model_copy(update={"title": title})
