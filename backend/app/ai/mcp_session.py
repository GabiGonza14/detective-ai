"""Persistent MCP session with the gateway subprocess (plan sections 2.1 and 10.1, D7).

A single owner task (`run`) opens and closes `stdio_client` and `ClientSession` in the same
task, so the cancel scopes of anyio are never exited from another task. Other tasks only
signal it (recycle, dead, close) and wait for state changes. At most one subprocess exists.
Logs carry exception types, states and durations only.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
import time
from collections.abc import Callable
from functools import cache
from typing import Any, Literal, TextIO

import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.domain.ports import AiUnavailable

STARTUP_S = 15.0
QUIESCE_S = 5.0
PROCESS_TERMINATION_S = 2.0  # the SDK waits this long for the subprocess before killing it
_SYNCHRONIZE = 0x00100000
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_WAIT_TIMEOUT = 0x102

# `dead`: the previous gateway ended (confirmed) or never launched; it may be recreated.
# `unconfirmed`: the end of the previous gateway could not be confirmed (pids still alive after
# the quiesce bound, or the process was launched but no valid identity was received, including
# initialize failure or timeout). No other gateway is launched from that state.
State = Literal["idle", "starting", "ready", "recycling", "dead", "unconfirmed", "closed"]

logger = logging.getLogger("app.ai.mcp_session")


def _process_kind() -> str:
    """`fallback` when the SDK cannot use native subprocesses (Windows without Proactor)."""
    if sys.platform == "win32" and not isinstance(
        asyncio.get_running_loop(), asyncio.ProactorEventLoop
    ):
        return "fallback"
    return "native"


def _must_propagate(exc: BaseException) -> bool:
    return isinstance(exc, KeyboardInterrupt | SystemExit) or _is_cancellation(exc)


def _is_cancellation(exc: BaseException) -> bool:
    cancelled = anyio.get_cancelled_exc_class()
    if isinstance(exc, BaseExceptionGroup):
        return all(_is_cancellation(inner) for inner in exc.exceptions)
    return isinstance(exc, cancelled)


def _parse_pids(instructions: str | None) -> set[int]:
    """Pids announced by the gateway in `instructions`; tolerant: invalid input gives no pids."""
    try:
        data = json.loads(instructions or "")
    except ValueError:
        return set()
    if not isinstance(data, dict):
        return set()
    found = {
        value
        for key in ("pid", "ppid")
        if isinstance(value := data.get(key), int) and not isinstance(value, bool) and value > 0
    }
    found.discard(os.getpid())
    return found


@cache
def _kernel32() -> Any:
    """Own `WinDLL` instance: the shared `ctypes.windll.kernel32` is never modified."""
    import ctypes
    from ctypes import wintypes

    lib = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
    lib.OpenProcess.restype = wintypes.HANDLE
    lib.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    lib.WaitForSingleObject.restype = wintypes.DWORD
    lib.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    lib.CloseHandle.restype = wintypes.BOOL
    lib.CloseHandle.argtypes = [wintypes.HANDLE]
    return lib


def _process_alive(pid: int) -> bool:
    if sys.platform == "win32":
        kernel32 = _kernel32()
        handle = kernel32.OpenProcess(_SYNCHRONIZE | _PROCESS_QUERY_LIMITED_INFORMATION, 0, pid)
        if not handle:
            return False
        try:
            return bool(kernel32.WaitForSingleObject(handle, 0) == _WAIT_TIMEOUT)
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


class GatewaySessionManager:
    def __init__(
        self,
        server: StdioServerParameters,
        *,
        errlog: TextIO = sys.stderr,
        startup_s: float = STARTUP_S,
        quiesce_s: float = QUIESCE_S,
    ) -> None:
        self.server = server
        self.state: State = "idle"
        self._errlog = errlog
        self._startup_s = startup_s
        self._quiesce_s = quiesce_s
        self._session: ClientSession | None = None
        self._changed = anyio.Event()
        self._start_requested = False
        self._release = False
        self._release_at: float | None = None
        self._closing = False
        self._terminated = 0  # subprocesses already closed
        self._pending: frozenset[int] = frozenset()  # pids still alive (state unconfirmed)
        self._identity_unknown = False  # pids absent or invalid (state unconfirmed)

    # -- signalling -------------------------------------------------------------
    def _notify(self) -> None:
        previous = self._changed
        self._changed = anyio.Event()
        previous.set()

    async def _wait_for(self, predicate: Callable[[], bool]) -> None:
        while not predicate():
            await self._changed.wait()

    def _request_release(self) -> None:
        self._release = True
        if self._release_at is None:
            self._release_at = time.perf_counter()
        if self.state == "ready":
            self.state = "recycling"
        self._notify()

    # -- owner task -------------------------------------------------------------
    async def run(self) -> None:
        """Owner task. Never propagates exceptions, except its own cancellation."""
        logger.info("session owner started loop=%s", type(asyncio.get_running_loop()).__name__)
        self._start_requested = True
        try:
            while True:
                await self._wait_for(lambda: self._start_requested or self._closing)
                if self._closing:
                    break
                self._start_requested = False
                if self.state == "unconfirmed":
                    continue  # never launch before the previous gateway is confirmed gone
                await self._run_session()
        except BaseException as exc:
            if _must_propagate(exc):
                raise
            logger.warning("session owner failed type=%s", type(exc).__name__)
        finally:
            self.state = "closed"
            self._notify()

    async def _run_session(self) -> None:
        self.state = "starting"
        self._release = False
        self._release_at = None
        started = time.perf_counter()
        pids: set[int] = set()
        identity_missing = False
        launched = False  # the subprocess exists (stdio_client yielded its streams)
        self._pending = frozenset()
        self._identity_unknown = False
        self._notify()
        try:
            async with stdio_client(self.server, self._errlog) as (read, write):
                launched = True
                async with ClientSession(read, write) as session:
                    with anyio.fail_after(self._startup_s):
                        init_result = await session.initialize()
                    pids = _parse_pids(init_result.instructions)
                    if not pids:
                        identity_missing = True
                        logger.warning("gateway identity missing")
                        return  # leave the SDK contexts (normal close); never becomes ready
                    self._session = session
                    self.state = "ready"
                    logger.info(
                        "session ready startup_s=%.2f process=%s",
                        time.perf_counter() - started,
                        _process_kind(),
                    )
                    self._notify()
                    await self._wait_for(lambda: self._release or self._closing)
        except BaseException as exc:
            if _must_propagate(exc):
                raise
            logger.warning("session failed type=%s", type(exc).__name__)
            if launched and not pids:
                # Launched but no valid identity (initialize failed or timed out): its end
                # cannot be confirmed, so it is never replaced by another gateway.
                identity_missing = True
                logger.warning("gateway identity missing")
        finally:
            self._session = None
            alive = await self._wait_processes_gone(pids)
            self._terminated += 1
            self._release = False
            if self._closing:
                self.state = "closed"
            elif identity_missing or alive:
                self._identity_unknown = identity_missing
                self._pending = frozenset(alive)
                self.state = "unconfirmed"
            else:
                self.state = "dead"
            if self._release_at is None:
                logger.info("session ended state=%s", self.state)
            else:
                logger.info(
                    "session ended state=%s recycle_s=%.2f",
                    self.state,
                    time.perf_counter() - self._release_at,
                )
                self._release_at = None
            self._notify()

    async def _wait_processes_gone(self, pids: set[int]) -> set[int]:
        """Wait (bounded by quiesce) until the pids are gone; return those still alive."""
        alive = set(pids)
        if not alive:
            return alive
        with anyio.CancelScope(shield=True), anyio.move_on_after(self._quiesce_s):
            while True:
                alive = {pid for pid in alive if _process_alive(pid)}
                if not alive:
                    break
                await anyio.sleep(0.01)
        if alive:
            logger.warning("gateway process still alive after recycle")
        return alive

    # -- API used by the provider ----------------------------------------------
    async def ensure_ready(self, timeout_s: float) -> ClientSession:
        """Wait for a ready session (up to min(timeout_s, startup_s)) or raise AiUnavailable."""
        budget = min(timeout_s, self._startup_s)
        requested = False
        with anyio.move_on_after(budget):
            while True:
                if self.state == "ready" and self._session is not None:
                    return self._session
                if self.state == "closed":
                    break
                if self.state == "unconfirmed":
                    if self._identity_unknown or not self._pending:
                        break  # the previous gateway can never be confirmed gone
                    self._pending = frozenset(p for p in self._pending if _process_alive(p))
                    if self._pending:
                        await anyio.sleep(0.01)
                        continue
                    self.state = "dead"  # confirmed gone: the remaining budget starts a gateway
                    continue
                if self.state == "dead" and not self._start_requested:
                    if requested:
                        break  # the start requested by this call failed
                    requested = True
                    self._start_requested = True
                    self._notify()
                await self._changed.wait()
        raise AiUnavailable

    async def recycle(self, timeout_s: float) -> bool:
        """Close the current subprocess and wait for it to end (shielded, bounded by quiesce)."""
        with anyio.CancelScope(shield=True):
            if self.state == "unconfirmed":
                return False
            if self.state in ("idle", "dead", "closed"):
                return True
            target = self._terminated
            self._request_release()
            with anyio.move_on_after(max(0.0, min(timeout_s, self._quiesce_s))):
                await self._wait_for(lambda: self._terminated > target)
                return self.state != "unconfirmed"
            logger.warning("recycle not confirmed within bound")
            return False

    def mark_dead(self) -> None:
        """Transport error: the owner closes the context and the state becomes dead."""
        self._request_release()

    async def close(self) -> None:
        """Shutdown: signal the owner and wait for it to finish (bounded)."""
        self._closing = True
        self._request_release()
        bound = self._startup_s + self._quiesce_s + PROCESS_TERMINATION_S + self._quiesce_s
        with anyio.CancelScope(shield=True), anyio.move_on_after(bound):
            await self._wait_for(lambda: self.state == "closed")
