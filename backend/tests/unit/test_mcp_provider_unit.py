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
from mcp.shared.exceptions import McpError
from mcp.types import CONNECTION_CLOSED, ErrorData

from contracts.narrative import (
    NarrativeItem,
    NarrativeLocation,
    NarrativeRequest,
    NarrativeSuspect,
    NarrativeVictim,
)
from contracts.suspect import (
    AlibiInfo,
    CaseInfo,
    ItemInfo,
    LocationInfo,
    OtherInfo,
    SelfInfo,
    StayInfo,
    SuspectReplyRequest,
    VictimInfo,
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
    )  # D19: the request carries no evidence


class FakeSession:
    def __init__(
        self,
        *,
        error: BaseException | None = None,
        payload: Any = OK_PAYLOAD,
        text: str = "{}",
        is_error: bool = False,
    ) -> None:
        self.error = error
        self.payload = payload
        self.text = text
        self.is_error = is_error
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
            content=[types.TextContent(type="text", text=self.text)],
            structuredContent=self.payload,
            isError=self.is_error,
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


# ---------------------------------------------------------------------------
# slice 2, task S2-T13: `suspect_reply` and the common `_call_tool` (plan 2.5)
# The cases parametrized with "narrate_case" are regression tests of S1: they must pass
# before and after the refactor. The "suspect_reply" ones are Red until it exists.
# ---------------------------------------------------------------------------
METHODS = ("narrate_case", "suspect_reply")
TOOL_OF = {"narrate_case": "case_narrate", "suspect_reply": "suspect_reply"}
SUSPECT_OK_PAYLOAD = {
    "content": '{"reply": "Estuve en el hall."}',
    "meta": {"model": "m", "prompt_version": "suspect_reply.v1"},
}


def make_suspect_request(
    *, culprit: bool = False, feedback: list[str] | None = None
) -> SuspectReplyRequest:
    """Request of one suspect; the culprit has `whereabouts=None` (D-2)."""
    stays = None if culprit else [StayInfo(place="Hall", start="20:00", end="21:00")]
    return SuspectReplyRequest(
        case=CaseInfo(
            title="Robo",
            discovery_time="22:40",
            victim=VictimInfo(name="Marta", relation="duena"),
            item=ItemInfo(name="relicario"),
            locations=[LocationInfo(name="Hall", description="Un hall.")],
        ),
        me=SelfInfo(
            name="Ana",
            role="restauradora",
            description="Meticulosa.",
            cooperative=True,
            declared_alibi=AlibiInfo(
                place="Hall", start="20:00", end="21:00", statement="Estuve en el hall."
            ),
            secret="Guarda una carta.",
            authorized_facts=["Conoce a Luis."],
            whereabouts=stays,
        ),
        others=[OtherInfo(name="Luis", role="guardia")],
        history=[],
        player_message="¿Donde estabas?",
        feedback=feedback,
    )


def contains_none(node: Any) -> bool:
    """True when any value, at any depth, of a JSON-like structure is None."""
    if node is None:
        return True
    if isinstance(node, dict):
        return any(contains_none(value) for value in node.values())
    if isinstance(node, list):
        return any(contains_none(value) for value in node)
    return False


async def invoke(provider: Any, method: str, *, timeout_s: float = 5.0) -> Any:
    if method == "narrate_case":
        return await provider.narrate_case(
            make_request(), timeout_s=timeout_s, attempt=0, seed=SEED
        )
    return await provider.suspect_reply(
        make_suspect_request(), timeout_s=timeout_s, attempt=0, seed=SEED
    )


# --- AC-3: the tool, the arguments and the result -----------------------------------------
@pytest.mark.anyio
async def test_s2_ac3_suspect_reply_calls_the_suspect_reply_tool_once_with_its_arguments():
    session = FakeSession(payload=SUSPECT_OK_PAYLOAD)
    provider = make_provider(FakeManager(session))
    request = make_suspect_request()
    result = await provider.suspect_reply(request, timeout_s=5.0, attempt=1, seed=SEED)

    assert len(session.calls) == 1
    call = session.calls[0]
    assert call["name"] == "suspect_reply"
    assert set(call["arguments"]) == {"request", "timeout_s", "seed"}
    assert call["arguments"]["seed"] == SEED
    assert 0 < call["arguments"]["timeout_s"] <= 5.0
    assert 0 < call["read_timeout"].total_seconds() <= 5.0
    ports = importlib.import_module("app.domain.ports")
    assert isinstance(result, ports.NarrativeResult)
    assert result.content == SUSPECT_OK_PAYLOAD["content"]
    assert result.meta == SUSPECT_OK_PAYLOAD["meta"]


@pytest.mark.anyio
async def test_s2_ac3_narrate_case_still_sends_the_full_dump_to_case_narrate():
    session = FakeSession()
    provider = make_provider(FakeManager(session))
    request = make_request()
    result = await provider.narrate_case(request, timeout_s=5.0, attempt=0, seed=SEED)

    assert len(session.calls) == 1
    call = session.calls[0]
    assert call["name"] == "case_narrate"
    assert set(call["arguments"]) == {"request", "timeout_s", "seed"}
    assert call["arguments"]["request"] == request.model_dump(mode="json")  # S1: not exclude_none
    assert call["arguments"]["seed"] == SEED
    assert result.content == OK_PAYLOAD["content"]
    assert result.meta == OK_PAYLOAD["meta"]


# --- null fields of the request (director priority) ---------------------------------------
@pytest.mark.anyio
async def test_s2_ac13_the_culprit_request_carries_no_whereabouts_key_not_even_null():
    session = FakeSession(payload=SUSPECT_OK_PAYLOAD)
    provider = make_provider(FakeManager(session))
    await provider.suspect_reply(
        make_suspect_request(culprit=True), timeout_s=5.0, attempt=0, seed=SEED
    )
    sent = session.calls[0]["arguments"]["request"]
    assert "whereabouts" not in sent["me"]
    assert "feedback" not in sent  # also None: the optional keys are dropped as a whole
    assert not contains_none(sent)
    assert sent == make_suspect_request(culprit=True).model_dump(mode="json", exclude_none=True)


@pytest.mark.anyio
async def test_s2_ac13_an_innocent_request_keeps_its_whereabouts_and_the_given_feedback():
    session = FakeSession(payload=SUSPECT_OK_PAYLOAD)
    provider = make_provider(FakeManager(session))
    request = make_suspect_request(culprit=False, feedback=["Mantén tu coartada."])
    await provider.suspect_reply(request, timeout_s=5.0, attempt=1, seed=SEED)
    sent = session.calls[0]["arguments"]["request"]
    assert sent["me"]["whereabouts"] == [{"place": "Hall", "start": "20:00", "end": "21:00"}]
    assert sent["feedback"] == ["Mantén tu coartada."]
    assert not contains_none(sent)
    assert sent == request.model_dump(mode="json", exclude_none=True)


# --- budget after ensure_ready (as AC-20 of S1) --------------------------------------------
@pytest.mark.anyio
async def test_s2_ac33_suspect_reply_budget_excludes_the_time_spent_in_ensure_ready():
    timeout_s, cost_s = 4.0, 1.0
    session = FakeSession(payload=SUSPECT_OK_PAYLOAD)
    provider = make_provider(FakeManager(session, ready_cost_s=cost_s))
    await provider.suspect_reply(make_suspect_request(), timeout_s=timeout_s, attempt=0, seed=SEED)

    call = session.calls[0]
    for value in (call["arguments"]["timeout_s"], call["read_timeout"].total_seconds()):
        assert 0 < value <= timeout_s - cost_s + 0.05
        assert value >= (timeout_s - cost_s) - 1.0


@pytest.mark.anyio
async def test_s2_ac33_suspect_reply_without_budget_left_is_timeout_and_calls_no_tool():
    ports = importlib.import_module("app.domain.ports")
    session = FakeSession(payload=SUSPECT_OK_PAYLOAD)
    provider = make_provider(FakeManager(session, ready_cost_s=1.3))
    with pytest.raises(ports.AiTimeout):
        await provider.suspect_reply(make_suspect_request(), timeout_s=1.0, attempt=0, seed=SEED)
    assert session.calls == []


# --- error mapping identical for both tools (AC-32, AC-33) --------------------------------
TRANSPORT_FAILURES = [
    pytest.param(lambda: TimeoutError(), "AiTimeout", 1, 0, id="client-timeout"),
    pytest.param(
        lambda: McpError(ErrorData(code=408, message="timeout")), "AiTimeout", 1, 0, id="mcp-408"
    ),
    pytest.param(
        lambda: McpError(ErrorData(code=CONNECTION_CLOSED, message="closed")),
        "AiUnavailable",
        0,
        1,
        id="mcp-connection-closed",
    ),
    pytest.param(
        lambda: McpError(ErrorData(code=-32603, message="boom")),
        "AiProviderError",
        0,
        0,
        id="mcp-other",
    ),
    pytest.param(lambda: anyio.ClosedResourceError(), "AiUnavailable", 0, 1, id="closed"),
    pytest.param(lambda: anyio.BrokenResourceError(), "AiUnavailable", 0, 1, id="broken"),
    pytest.param(lambda: RuntimeError(MARK), "AiProviderError", 0, 0, id="unexpected"),
]


@pytest.mark.anyio
@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize(("make_error", "expected", "recycled", "dead"), TRANSPORT_FAILURES)
async def test_s2_ac32_ac33_transport_failures_map_to_the_same_domain_errors(
    method: str,
    make_error: Any,
    expected: str,
    recycled: int,
    dead: int,
    caplog: pytest.LogCaptureFixture,
):
    ports = importlib.import_module("app.domain.ports")
    caplog.set_level(logging.DEBUG)
    session = FakeSession(error=make_error())
    manager = FakeManager(session)
    provider = make_provider(manager)
    with pytest.raises(getattr(ports, expected)) as info:
        await invoke(provider, method)
    assert len(session.calls) == 1
    assert session.calls[0]["name"] == TOOL_OF[method]
    assert manager.recycled == recycled  # a client timeout recycles the session (plan section 4)
    assert manager.dead == dead
    assert MARK not in str(info.value)
    assert MARK not in repr(info.value)
    assert MARK not in caplog.text


@pytest.mark.anyio
@pytest.mark.parametrize("method", METHODS)
async def test_s2_ac33_external_cancellation_recycles_before_leaving_and_propagates(method: str):
    cancelled = anyio.get_cancelled_exc_class()
    manager = FakeManager(FakeSession(error=cancelled()))
    provider = make_provider(manager)
    with pytest.raises(cancelled):
        await invoke(provider, method)
    assert manager.recycled == 1
    assert manager.dead == 0


# --- error payloads returned by the gateway tool (no recycling: the session is healthy) ----
PAYLOAD_FAILURES = [
    pytest.param({"error": "UNAVAILABLE"}, "", False, "AiUnavailable", id="unavailable"),
    pytest.param({"error": "TIMEOUT"}, "", False, "AiTimeout", id="timeout"),
    pytest.param({"error": "PROVIDER_ERROR"}, "", False, "AiProviderError", id="provider"),
    pytest.param({"error": "INVALID_REQUEST"}, "", False, "AiProviderError", id="invalid"),
    pytest.param({"content": 5, "meta": {}}, "", False, "AiProviderError", id="content-type"),
    pytest.param(None, "not json", False, "AiProviderError", id="not-json"),
    pytest.param(OK_PAYLOAD, "", True, "AiProviderError", id="is-error"),
]


@pytest.mark.anyio
@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize(("payload", "text", "is_error", "expected"), PAYLOAD_FAILURES)
async def test_s2_ac32_ac33_tool_error_payloads_map_to_the_same_domain_errors(
    method: str, payload: Any, text: str, is_error: bool, expected: str
):
    ports = importlib.import_module("app.domain.ports")
    session = FakeSession(payload=payload, text=text or "{}", is_error=is_error)
    manager = FakeManager(session)
    provider = make_provider(manager)
    with pytest.raises(getattr(ports, expected)):
        await invoke(provider, method)
    assert len(session.calls) == 1
    assert manager.recycled == 0
    assert manager.dead == 0
