"""Unit tests of `McpAiProvider` and of the owner task with fakes (task T14, reviewer findings).

No subprocess, no network. The fake manager and the fake session record what the provider sends.
Production modules are imported lazily so a missing module fails each test on its own.
"""

from __future__ import annotations

import importlib
import logging
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import Any

import anyio
import pytest

from contracts.narrative import (
    NarrativeEvidence,
    NarrativeItem,
    NarrativeLocation,
    NarrativeRequest,
    NarrativeSuspect,
    NarrativeVictim,
)

SEED = 123456
MARK = "SECRET-MARK"
OK_PAYLOAD = {"content": '{"victim": "x"}', "meta": {"model": "m"}}


def make_request() -> NarrativeRequest:
    return NarrativeRequest(
        setting="una galeria",
        title="Robo",
        item=NarrativeItem(name="relicario", base="Un relicario."),
        victim=NarrativeVictim(name="Marta", relation="duena", base="Coleccionista.", times=[]),
        locations=[NarrativeLocation(slot="L1", name="Hall", base="Un hall.", times=[])],
        suspects=[NarrativeSuspect(slot="P1", name="Ana", role="restauradora", base="Meticulosa.")],
        evidence=[
            NarrativeEvidence(
                slot="E1", location="Hall", times=[], mentions=[], base="Una camara."
            )
        ],
    )


class FakeSession:
    def __init__(self, *, error: BaseException | None = None) -> None:
        self.error = error
        self.calls: list[dict[str, Any]] = []

    async def call_tool(
        self, name: str, arguments: dict[str, Any], *, read_timeout_seconds: timedelta
    ) -> Any:
        self.calls.append(
            {"name": name, "arguments": arguments, "read_timeout": read_timeout_seconds}
        )
        if self.error is not None:
            raise self.error
        types = importlib.import_module("mcp.types")
        return types.CallToolResult(
            content=[types.TextContent(type="text", text="{}")], structuredContent=OK_PAYLOAD
        )


class FakeManager:
    def __init__(self, session: FakeSession, *, ready_cost_s: float = 0.0) -> None:
        self.session = session
        self.ready_cost_s = ready_cost_s
        self.recycled = 0
        self.dead = 0

    async def ensure_ready(self, timeout_s: float) -> FakeSession:
        await anyio.sleep(self.ready_cost_s)
        return self.session

    async def recycle(self, timeout_s: float) -> bool:
        self.recycled += 1
        return True

    def mark_dead(self) -> None:
        self.dead += 1


def make_provider(manager: FakeManager) -> Any:
    return importlib.import_module("app.ai.mcp_provider").McpAiProvider(manager)


# ---------------------------------------------------------------------------
# attempt budget after ensure_ready (AC-20, D16)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t14_ac20_budget_sent_to_the_gateway_excludes_the_time_spent_in_ensure_ready():
    timeout_s, cost_s = 4.0, 1.0
    session = FakeSession()
    provider = make_provider(FakeManager(session, ready_cost_s=cost_s))
    await provider.narrate_case(make_request(), timeout_s=timeout_s, attempt=0, seed=SEED)

    assert len(session.calls) == 1
    call = session.calls[0]
    assert call["name"] == "case_narrate"
    assert call["arguments"]["seed"] == SEED
    sent = call["arguments"]["timeout_s"]
    read = call["read_timeout"].total_seconds()
    for value in (sent, read):
        assert 0 < value <= timeout_s - cost_s + 0.05
        assert value >= (timeout_s - cost_s) - 1.0  # not needlessly small


@pytest.mark.anyio
async def test_t14_ac20_no_budget_left_after_ensure_ready_is_timeout_without_calling_the_tool():
    ports = importlib.import_module("app.domain.ports")
    session = FakeSession()
    provider = make_provider(FakeManager(session, ready_cost_s=1.3))
    with pytest.raises(ports.AiTimeout):
        await provider.narrate_case(make_request(), timeout_s=1.0, attempt=0, seed=SEED)
    assert session.calls == []


# ---------------------------------------------------------------------------
# generic mapping without exception text (NFR-1)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t14_nfr1_unexpected_tool_exception_is_provider_error_without_its_text(
    caplog: pytest.LogCaptureFixture,
):
    ports = importlib.import_module("app.domain.ports")
    caplog.set_level(logging.DEBUG)
    provider = make_provider(FakeManager(FakeSession(error=RuntimeError(MARK))))
    with pytest.raises(ports.AiProviderError) as info:
        await provider.narrate_case(make_request(), timeout_s=5.0, attempt=0, seed=SEED)
    assert MARK not in str(info.value)
    assert MARK not in repr(info.value)
    assert MARK not in caplog.text
    assert all(MARK not in str(r.args) for r in caplog.records)


# ---------------------------------------------------------------------------
# the owner task does not swallow KeyboardInterrupt
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t14_run_does_not_absorb_keyboard_interrupt(monkeypatch: pytest.MonkeyPatch):
    session_mod = importlib.import_module("app.ai.mcp_session")
    mcp = importlib.import_module("mcp")

    @asynccontextmanager
    async def interrupted(*_args: Any, **_kwargs: Any) -> Any:
        raise KeyboardInterrupt
        yield  # pragma: no cover (makes this an async generator)

    monkeypatch.setattr(session_mod, "stdio_client", interrupted)
    params = mcp.StdioServerParameters(command="unused", args=[])
    manager = session_mod.GatewaySessionManager(params, startup_s=2.0, quiesce_s=1.0)
    # Bounded: if run() absorbed the interrupt it would wait forever for a start request.
    with anyio.fail_after(5), pytest.raises(KeyboardInterrupt):
        await manager.run()
