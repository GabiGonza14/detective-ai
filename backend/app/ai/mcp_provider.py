"""`AiProvider` over the persistent MCP session of the gateway (plan sections 2.1 and 10.1).

Domain errors never carry provider text or `str(exc)`.
"""

from __future__ import annotations

import json
import logging
import math
import time
from datetime import timedelta
from typing import Any

import anyio
from mcp.shared.exceptions import McpError
from mcp.types import CONNECTION_CLOSED, CallToolResult, TextContent

from app.ai.mcp_session import GatewaySessionManager
from app.domain.ports import (
    AiProvider,
    AiProviderError,
    AiTimeout,
    AiUnavailable,
    NarrativeResult,
)
from contracts.accusation import AccusationFeedbackRequest
from contracts.narrative import NarrativeRequest
from contracts.suspect import SuspectReplyRequest

TOOL_NAME = "case_narrate"
SUSPECT_TOOL_NAME = "suspect_reply"
FEEDBACK_TOOL_NAME = "accusation_feedback"
HARD_TIMEOUT_GRACE_S = 1.0
REQUEST_TIMEOUT_CODE = 408

logger = logging.getLogger("app.ai.mcp_provider")


def _payload(result: CallToolResult) -> dict[str, Any] | None:
    """The dict returned by the tool, from `structuredContent` or the first text block."""
    data: Any = result.structuredContent
    if data is None:
        for block in result.content:
            if isinstance(block, TextContent):
                try:
                    data = json.loads(block.text)
                except ValueError:
                    return None
                break
    if isinstance(data, dict) and set(data) == {"result"} and isinstance(data["result"], dict):
        data = data["result"]
    return data if isinstance(data, dict) else None


class McpAiProvider(AiProvider):
    def __init__(self, manager: GatewaySessionManager) -> None:
        self._manager = manager

    async def narrate_case(
        self, request: NarrativeRequest, *, timeout_s: float, attempt: int, seed: int
    ) -> NarrativeResult:
        return await self._call_tool(
            TOOL_NAME, request.model_dump(mode="json"), timeout_s=timeout_s, seed=seed
        )

    async def suspect_reply(
        self, request: SuspectReplyRequest, *, timeout_s: float, attempt: int, seed: int
    ) -> NarrativeResult:
        # Optional keys left as None (the culprit has no `whereabouts`) are not sent at all.
        return await self._call_tool(
            SUSPECT_TOOL_NAME,
            request.model_dump(mode="json", exclude_none=True),
            timeout_s=timeout_s,
            seed=seed,
        )

    async def accusation_feedback(
        self, request: AccusationFeedbackRequest, *, timeout_s: float, attempt: int, seed: int
    ) -> NarrativeResult:
        # The optional `feedback` key left as None is not sent at all.
        return await self._call_tool(
            FEEDBACK_TOOL_NAME,
            request.model_dump(mode="json", exclude_none=True),
            timeout_s=timeout_s,
            seed=seed,
        )

    async def _call_tool(
        self, name: str, request: dict[str, Any], *, timeout_s: float, seed: int
    ) -> NarrativeResult:
        started = time.perf_counter()
        session = await self._manager.ensure_ready(timeout_s)
        remaining = timeout_s - (time.perf_counter() - started)
        if remaining <= 0:
            raise AiTimeout
        arguments = {"request": request, "timeout_s": remaining, "seed": seed}
        try:
            with anyio.fail_after(remaining + HARD_TIMEOUT_GRACE_S):
                result = await session.call_tool(
                    name, arguments, read_timeout_seconds=timedelta(seconds=remaining)
                )
        except anyio.get_cancelled_exc_class():
            await self._manager.recycle(math.inf)
            raise
        except TimeoutError:
            await self._client_timeout()
            raise AiTimeout from None
        except McpError as exc:
            if exc.error.code == REQUEST_TIMEOUT_CODE:
                await self._client_timeout()
                raise AiTimeout from None
            if exc.error.code == CONNECTION_CLOSED:
                self._manager.mark_dead()
                raise AiUnavailable from None
            raise AiProviderError from None
        except (anyio.ClosedResourceError, anyio.BrokenResourceError):
            self._manager.mark_dead()
            raise AiUnavailable from None
        except Exception as exc:
            logger.warning("unexpected tool error type=%s", type(exc).__name__)
            raise AiProviderError from None
        return self._interpret(result)

    async def _client_timeout(self) -> None:
        logger.warning("client timeout: recycling the gateway session")
        await self._manager.recycle(math.inf)

    @staticmethod
    def _interpret(result: CallToolResult) -> NarrativeResult:
        if result.isError:
            raise AiProviderError
        data = _payload(result)
        if data is None:
            raise AiProviderError
        error = data.get("error")
        if error is not None:
            if error == "UNAVAILABLE":
                raise AiUnavailable
            if error == "TIMEOUT":
                raise AiTimeout
            raise AiProviderError
        content = data.get("content")
        meta = data.get("meta", {})
        if not isinstance(content, str) or not isinstance(meta, dict):
            raise AiProviderError
        return NarrativeResult(content=content, meta=meta)
