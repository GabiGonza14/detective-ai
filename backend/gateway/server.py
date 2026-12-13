"""MCP gateway `detective-ai-gateway` (plan sections 2.1 and 6): tool `case_narrate` over stdio.

It does not import `app.*`. Logs carry only error codes and durations: never the request,
the prompt, the response or the text of an exception.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import sys
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, ValidationError

from contracts.accusation import (
    FEEDBACK_PROMPT_VERSION,
    AccusationFeedbackDraft,
    AccusationFeedbackRequest,
)
from contracts.accusation import serialize_request_data as serialize_feedback_data
from contracts.narrative import PROMPT_VERSION, NarrativeDraft, NarrativeRequest
from contracts.suspect import (
    EVASIVE_PROMPT_VERSION,
    SUSPECT_NUM_PREDICT,
    SUSPECT_PROMPT_VERSION,
    SuspectReplyDraft,
    SuspectReplyRequest,
    serialize_request_data,
)
from gateway.ollama_client import (
    NUM_PREDICT,
    GatewayProviderError,
    GatewayTimeout,
    GatewayUnavailable,
    OllamaClient,
)

MAX_REQUEST_BYTES = 16 * 1024
DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"
DEFAULT_OLLAMA_MODEL = "qwen2.5:3b"
PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "case_narrate.v3.md"
SUSPECT_PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "suspect_reply.v4.md"
EVASIVE_PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "suspect_reply.evasive.v2.md"
ACCUSATION_PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "accusation_feedback.v1.md"
FEEDBACK_NUM_PREDICT = 500
DATA_OPEN = "<<<DATOS_JSON"
DATA_CLOSE = "DATOS_JSON>>>"
_PLACEHOLDER = "{request_json}"
TARGET_RATIO = 0.8
_LIMIT_KINDS = ("victim", "item", "location", "suspect")


def length_target(limit: int) -> int:
    """Indicative length of a text: 80% of its maximum (integer arithmetic)."""
    return limit * 8 // 10


def _render(template: str, validated: NarrativeRequest, request_json: str) -> str:
    """Limits and targets first; the data last, so it is never re-interpreted."""
    prompt = template
    limits = validated.limits.model_dump()
    for kind in _LIMIT_KINDS:
        limit = limits[kind]
        prompt = prompt.replace(f"{{{kind}_target}}", str(length_target(limit)))
        prompt = prompt.replace(f"{{{kind}_limit}}", str(limit))
    return prompt.replace(_PLACEHOLDER, request_json, 1)

logger = logging.getLogger("gateway.server")


@cache
def _prompt_template() -> tuple[str, str]:
    raw = PROMPT_PATH.read_bytes()
    return raw.decode("utf-8"), hashlib.sha256(raw).hexdigest()


@cache
def _suspect_prompt() -> tuple[str, str]:
    raw = SUSPECT_PROMPT_PATH.read_bytes()
    return raw.decode("utf-8"), hashlib.sha256(raw).hexdigest()


@cache
def _evasive_prompt() -> tuple[str, str]:
    raw = EVASIVE_PROMPT_PATH.read_bytes()
    return raw.decode("utf-8"), hashlib.sha256(raw).hexdigest()


@cache
def _accusation_prompt() -> tuple[str, str]:
    raw = ACCUSATION_PROMPT_PATH.read_bytes()
    return raw.decode("utf-8"), hashlib.sha256(raw).hexdigest()


def _is_number(value: Any) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _record(
    record_dir: Path | None, messages: Any, response: str | None, error: str | None
) -> None:
    if record_dir is None:
        return
    entry = {"messages": messages, "response": response, "error": error}
    try:
        record_dir.mkdir(parents=True, exist_ok=True)
        path = record_dir / f"{time.time_ns()}-{uuid.uuid4().hex[:8]}.json"
        path.write_text(json.dumps(entry, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        logger.warning("record write failed")


@dataclass(frozen=True)
class _Call:
    """What a tool asks of the model: the messages, the output schema and the prompt identity."""

    messages: list[dict[str, str]]
    schema: dict[str, Any]
    num_predict: int
    prompt_version: str
    prompt_sha256: str


async def _execute(
    tool: str,
    prepare: Callable[[], _Call | None],
    timeout_s: float,
    seed: int,
    *,
    client: OllamaClient,
    record_dir: Path | None,
) -> dict[str, Any]:
    """Common body of the tools; `prepare` returns None for an invalid request."""
    started = time.perf_counter()
    messages: list[dict[str, str]] | None = None
    code: str | None = None
    content: str | None = None
    meta: dict[str, Any] = {}
    try:
        call = prepare()
        if call is None:
            code = "INVALID_REQUEST"
        else:
            messages = call.messages
            reply = await client.chat(
                messages,
                schema=call.schema,
                seed=seed,
                timeout_s=timeout_s,
                num_predict=call.num_predict,
            )
            content = reply.content
            meta = {
                **reply.meta,
                "prompt_version": call.prompt_version,
                "prompt_sha256": call.prompt_sha256,
            }
    except GatewayUnavailable:
        code = "UNAVAILABLE"
    except GatewayTimeout:
        code = "TIMEOUT"
    except GatewayProviderError:
        code = "PROVIDER_ERROR"
    except Exception as exc:
        logger.warning("unexpected error type=%s", type(exc).__name__)
        code = "PROVIDER_ERROR"
    elapsed_ms = int((time.perf_counter() - started) * 1000)
    _record(record_dir, messages, content, code)
    if code is not None or content is None:
        code = code or "PROVIDER_ERROR"
        logger.warning("%s failed code=%s elapsed_ms=%d", tool, code, elapsed_ms)
        return {"error": code}
    logger.info("%s ok elapsed_ms=%d", tool, elapsed_ms)
    return {"content": content, "meta": meta}


async def narrate(
    request: dict[str, Any],
    timeout_s: float,
    seed: int,
    *,
    client: OllamaClient,
    record_dir: Path | None,
) -> dict[str, Any]:
    """Body of the `case_narrate` tool; returns `{content, meta}` or `{error: CODE}`."""

    def prepare() -> _Call | None:
        validated = _validate(NarrativeRequest, request, timeout_s, seed)
        if validated is None:
            return None
        template, digest = _prompt_template()
        request_json = json.dumps(validated.model_dump(mode="json"), ensure_ascii=False, indent=2)
        prompt = _render(template, validated, request_json)
        return _Call(
            [{"role": "user", "content": prompt}],
            NarrativeDraft.model_json_schema(),
            NUM_PREDICT,
            PROMPT_VERSION,
            digest,
        )

    return await _execute(
        "case_narrate", prepare, timeout_s, seed, client=client, record_dir=record_dir
    )


async def suspect_reply_body(
    request: dict[str, Any],
    timeout_s: float,
    seed: int,
    *,
    client: OllamaClient,
    record_dir: Path | None,
) -> dict[str, Any]:
    """Body of the `suspect_reply` tool; returns `{content, meta}` or `{error: CODE}`."""

    def prepare() -> _Call | None:
        validated = _validate(SuspectReplyRequest, request, timeout_s, seed)
        if validated is None:
            return None
        version = SUSPECT_PROMPT_VERSION if validated.me.cooperative else EVASIVE_PROMPT_VERSION
        if validated.prompt_version != version:
            return None
        system, digest = _suspect_prompt() if validated.me.cooperative else _evasive_prompt()
        # Same serialization the agent measures (`<` and `>` escaped, see the contract).
        data = serialize_request_data(validated)
        return _Call(
            [
                {"role": "system", "content": system},
                {"role": "user", "content": f"{DATA_OPEN}\n{data}\n{DATA_CLOSE}"},
            ],
            SuspectReplyDraft.model_json_schema(),
            SUSPECT_NUM_PREDICT,
            version,
            digest,
        )

    return await _execute(
        "suspect_reply", prepare, timeout_s, seed, client=client, record_dir=record_dir
    )


async def accusation_feedback_body(
    request: dict[str, Any],
    timeout_s: float,
    seed: int,
    *,
    client: OllamaClient,
    record_dir: Path | None,
) -> dict[str, Any]:
    """Body of the `accusation_feedback` tool; returns `{content, meta}` or `{error: CODE}`."""

    def prepare() -> _Call | None:
        validated = _validate(AccusationFeedbackRequest, request, timeout_s, seed)
        if validated is None:
            return None
        system, digest = _accusation_prompt()
        data = serialize_feedback_data(validated)
        return _Call(
            [
                {"role": "system", "content": system},
                {"role": "user", "content": f"{DATA_OPEN}\n{data}\n{DATA_CLOSE}"},
            ],
            AccusationFeedbackDraft.model_json_schema(),
            FEEDBACK_NUM_PREDICT,
            FEEDBACK_PROMPT_VERSION,
            digest,
        )

    return await _execute(
        "accusation_feedback", prepare, timeout_s, seed, client=client, record_dir=record_dir
    )


def _validate[M: BaseModel](
    model: type[M], request: Any, timeout_s: Any, seed: Any
) -> M | None:
    if not _is_number(timeout_s) or not math.isfinite(timeout_s) or timeout_s <= 0:
        return None
    if not isinstance(seed, int) or isinstance(seed, bool):
        return None
    try:
        size = len(json.dumps(request, ensure_ascii=False).encode("utf-8"))
        if size > MAX_REQUEST_BYTES:
            return None
        return model.model_validate(request)
    except (ValidationError, TypeError, ValueError):
        return None


# Process identity only: lets the backend confirm that the whole process tree has ended.
_IDENTITY = json.dumps({"pid": os.getpid(), "ppid": os.getppid()}, separators=(",", ":"))

mcp = FastMCP("detective-ai-gateway", instructions=_IDENTITY, log_level="WARNING")


@mcp.tool()
async def case_narrate(request: dict[str, Any], timeout_s: float, seed: int) -> dict[str, Any]:
    """Generate the narrative draft of a case from its public request."""
    client = OllamaClient(
        os.environ.get("OLLAMA_BASE_URL", DEFAULT_OLLAMA_URL),
        os.environ.get("OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL),
    )
    record = os.environ.get("GATEWAY_RECORD_DIR")
    return await narrate(
        request, timeout_s, seed, client=client, record_dir=Path(record) if record else None
    )


@mcp.tool()
async def suspect_reply(request: dict[str, Any], timeout_s: float, seed: int) -> dict[str, Any]:
    """Generate the reply of one suspect from its authorized context."""
    client = OllamaClient(
        os.environ.get("OLLAMA_BASE_URL", DEFAULT_OLLAMA_URL),
        os.environ.get("OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL),
    )
    record = os.environ.get("GATEWAY_RECORD_DIR")
    return await suspect_reply_body(
        request, timeout_s, seed, client=client, record_dir=Path(record) if record else None
    )


@mcp.tool()
async def accusation_feedback(
    request: dict[str, Any], timeout_s: float, seed: int
) -> dict[str, Any]:
    """Generate the feedback of the final accusation from its authorized request."""
    client = OllamaClient(
        os.environ.get("OLLAMA_BASE_URL", DEFAULT_OLLAMA_URL),
        os.environ.get("OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL),
    )
    record = os.environ.get("GATEWAY_RECORD_DIR")
    return await accusation_feedback_body(
        request, timeout_s, seed, client=client, record_dir=Path(record) if record else None
    )


def main() -> None:
    logging.basicConfig(level=logging.WARNING, stream=sys.stderr)
    mcp.run("stdio")


if __name__ == "__main__":
    main()
