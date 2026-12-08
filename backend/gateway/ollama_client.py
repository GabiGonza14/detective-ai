"""Minimal Ollama chat client of the gateway (plan sections 2.1 and 6).

Errors carry fixed messages: provider text never reaches an exception, a log or a caller.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import anyio
import httpx

NUM_CTX = 4096
TEMPERATURE = 0.7
NUM_PREDICT = 1500
KEEP_ALIVE = "2m"
CLIENT_MARGIN_S = 2.0
_DURATION_KEYS = ("total_duration", "load_duration", "eval_count", "prompt_eval_count")


class GatewayError(Exception):
    """Base class of the gateway errors (fixed messages)."""


class GatewayUnavailable(GatewayError):
    """Ollama cannot be reached."""

    def __init__(self) -> None:
        super().__init__("ollama unavailable")


class GatewayTimeout(GatewayError):
    """Ollama did not answer within the deadline."""

    def __init__(self) -> None:
        super().__init__("ollama timeout")


class GatewayProviderError(GatewayError):
    """Ollama answered with an error or an unusable body."""

    def __init__(self) -> None:
        super().__init__("ollama provider error")


@dataclass(frozen=True)
class OllamaReply:
    content: str
    meta: dict[str, Any]


class OllamaClient:
    def __init__(
        self,
        base_url: str,
        model: str,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._transport = transport

    async def chat(
        self,
        messages: list[dict[str, Any]],
        *,
        schema: dict[str, Any],
        seed: int,
        timeout_s: float,
        num_predict: int = NUM_PREDICT,
    ) -> OllamaReply:
        deadline = timeout_s - CLIENT_MARGIN_S
        if not deadline > 0:
            raise GatewayTimeout
        payload = {
            "model": self._model,
            "messages": messages,
            "stream": False,
            "format": schema,
            "options": {
                "num_ctx": NUM_CTX,
                "temperature": TEMPERATURE,
                "seed": seed,
                "num_predict": num_predict,
            },
            "keep_alive": KEEP_ALIVE,
        }
        try:
            with anyio.fail_after(deadline):
                async with httpx.AsyncClient(transport=self._transport, timeout=deadline) as http:
                    response = await http.post(f"{self._base_url}/api/chat", json=payload)
        except (TimeoutError, httpx.TimeoutException):
            raise GatewayTimeout from None
        except httpx.TransportError:
            raise GatewayUnavailable from None
        return self._parse(response)

    def _parse(self, response: httpx.Response) -> OllamaReply:
        if response.status_code != 200:
            raise GatewayProviderError
        try:
            body = response.json()
        except ValueError:
            raise GatewayProviderError from None
        message = body.get("message") if isinstance(body, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str):
            raise GatewayProviderError
        meta: dict[str, Any] = {"model": self._model}
        meta.update({key: body[key] for key in _DURATION_KEYS if key in body})
        return OllamaReply(content=content, meta=meta)
