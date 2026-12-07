"""Self-tests of the process assertion helpers of `_mcp_helpers` (test code, not production).

They use short-lived `python -c` subprocesses; a console host (`conhost.exe`) is simulated by
tracking a normal process under that name. Every subprocess is killed in a `finally`.
"""

from __future__ import annotations

import ast
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import psutil
import pytest
from _mcp_helpers import (
    TrackedProcess,
    assert_tree_gone,
    capture_tree,
    residual_processes,
)


@contextmanager
def sleeper(seconds: float) -> Iterator[subprocess.Popen[bytes]]:
    proc = subprocess.Popen([sys.executable, "-c", f"import time; time.sleep({seconds})"])
    try:
        yield proc
    finally:
        proc.kill()
        proc.wait(timeout=10)


def test_helper_capture_tree_records_names_while_alive():
    with sleeper(30) as proc:
        tracked = capture_tree([psutil.Process(proc.pid)])
        expected = psutil.Process(proc.pid).name()
    assert tracked[0].name == expected
    assert tracked[0].name != "<unknown>"


def test_helper_passes_when_everything_has_ended():
    with sleeper(0) as proc:
        tracked = capture_tree([psutil.Process(proc.pid)])
        proc.wait(timeout=10)
    assert_tree_gone(tracked, "all gone")


def test_helper_alive_python_process_fails_immediately_with_diagnostics():
    with sleeper(30) as proc:
        tracked = capture_tree([psutil.Process(proc.pid)])
        started = time.perf_counter()
        with pytest.raises(AssertionError) as info:
            assert_tree_gone(tracked, "gateway alive", console_wait_s=5.0)
        assert time.perf_counter() - started < 1.0, "python processes must not be waited for"
    text = str(info.value)
    assert "gateway alive" in text
    assert f"pid={proc.pid}" in text
    assert tracked[0].name in text
    assert "status=" in text


def test_helper_alive_unknown_process_is_strict_and_immediate():
    with sleeper(30) as proc:
        tracked = [TrackedProcess(psutil.Process(proc.pid), "notepad.exe")]
        started = time.perf_counter()
        with pytest.raises(AssertionError) as info:
            assert_tree_gone(tracked, "unknown alive", console_wait_s=5.0)
        assert time.perf_counter() - started < 1.0
    assert "notepad.exe" in str(info.value)
    assert f"pid={proc.pid}" in str(info.value)


def test_helper_console_host_that_ends_within_the_bound_is_accepted():
    with sleeper(0.6) as proc:
        tracked = [TrackedProcess(psutil.Process(proc.pid), "conhost.exe")]
        assert residual_processes(tracked, console_wait_s=0.0) != []  # alive right now
        started = time.perf_counter()
        assert_tree_gone(tracked, "console host", console_wait_s=5.0)
        assert time.perf_counter() - started < 4.0


def test_helper_console_host_beyond_the_bound_fails_with_diagnostics():
    with sleeper(30) as proc:
        tracked = [TrackedProcess(psutil.Process(proc.pid), "conhost.exe")]
        started = time.perf_counter()
        with pytest.raises(AssertionError) as info:
            assert_tree_gone(tracked, "console host alive", console_wait_s=0.5)
        assert time.perf_counter() - started >= 0.4
    assert "conhost.exe" in str(info.value)
    assert f"pid={proc.pid}" in str(info.value)


def test_helper_strict_process_alive_is_reported_together_with_console_host():
    with sleeper(30) as py_proc, sleeper(30) as host_proc:
        tracked = [
            TrackedProcess(psutil.Process(py_proc.pid), "python.exe"),
            TrackedProcess(psutil.Process(host_proc.pid), "conhost.exe"),
        ]
        started = time.perf_counter()
        residual = residual_processes(tracked, console_wait_s=5.0)
        assert time.perf_counter() - started < 1.0
    assert len(residual) == 2


# `all_terminated(pids)` is a bare PID check with no console-host rule: on Windows a
# `conhost.exe` of the gateway tree can outlive its python parent by a few ms (issue #24).
# Gateway trees (`tree_of`) must use `capture_tree` + `assert_tree_gone`. The only test file
# allowed to call it tracks PIDs of the PID channel (launcher and interpreter, no conhost).
INTEGRATION_DIR = Path(__file__).resolve().parent
ALL_TERMINATED_ALLOWED = frozenset({"test_mcp_unconfirmed_shutdown.py"})


def _all_terminated_uses(path: Path) -> list[int]:
    """Lines where the file imports or calls `all_terminated` (AST, so strings are ignored)."""
    uses: list[int] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and any(
            alias.name == "all_terminated" for alias in node.names
        ):
            uses.append(node.lineno)
        elif isinstance(node, ast.Call):
            func = node.func
            if (isinstance(func, ast.Name) and func.id == "all_terminated") or (
                isinstance(func, ast.Attribute) and func.attr == "all_terminated"
            ):
                uses.append(node.lineno)
    return uses


def test_static_all_terminated_is_only_used_in_allowed_integration_tests():
    files = sorted(INTEGRATION_DIR.glob("test_*.py"))
    assert files, "no integration test files found"
    offenders = [
        f"{path.name}:{line}"
        for path in files
        if path.name not in ALL_TERMINATED_ALLOWED
        for line in _all_terminated_uses(path)
    ]
    assert offenders == [], (
        "all_terminated() must not check a gateway tree (conhost.exe race, issue #24); "
        f"use capture_tree + assert_tree_gone instead: {offenders}"
    )
