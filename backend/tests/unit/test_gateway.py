"""Red-phase tests of the MCP gateway (task T13): `gateway/ollama_client.py`, `gateway/server.py`.

Spec refs: R-4, NFR-1; AC-4, AC-14, AC-20 (plan sections 2.1, 6, 10.2; design `design-t13-t14.md`).

`httpx.MockTransport` replaces Ollama: no process, no network, no model. The pure function
`gateway.server.narrate(request, timeout_s, seed, *, client, record_dir)` is tested without MCP.
Production modules are imported lazily so a missing module fails each test on its own.

Ambiguities decided here (minimum): `narrate` returns the dict of the MCP tool; the record
directory exists before the call; `timeout_s <= 2` is a TIMEOUT (not INVALID_REQUEST) while
`timeout_s <= 0`, NaN, inf or a non-number is INVALID_REQUEST.
"""

from __future__ import annotations

import ast
import hashlib
import importlib
import json
import logging
import math
import time
from pathlib import Path
from typing import Any

import anyio
import httpx
import pytest

from contracts.narrative import (
    NarrativeDraft,
    NarrativeEvidence,
    NarrativeItem,
    NarrativeLocation,
    NarrativeRequest,
    NarrativeSuspect,
    NarrativeVictim,
)

BACKEND = Path(__file__).resolve().parents[2]
PROMPT_PATH = BACKEND / "gateway" / "prompts" / "case_narrate.v2.md"
BASE_URL = "http://ollama.test"
MODEL = "test-model:1b"
SEED = 123456
TITLE_MARK = "TITLE_MARK_5518_ZQ"
RESPONSE_MARK = "RESPONSE_MARK_9031_XK"
EXC_MARK = "EXC_MARK_7742_WV"
# Whitespace and odd escapes: the content must come back byte for byte, never re-serialized.
CONTENT = f'  {{"victim":   "{RESPONSE_MARK}",\n "item": "caf\\u00e9"}}  '
OLLAMA_OK = {
    "model": MODEL,
    "message": {"role": "assistant", "content": CONTENT},
    "done": True,
    "total_duration": 5_000,
    "load_duration": 3_000,
    "eval_count": 7,
    "prompt_eval_count": 9,
}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def gw(name: str) -> Any:
    return importlib.import_module(f"gateway.{name}")


def make_request(title: str = TITLE_MARK, setting: str = "una galeria de arte") -> dict[str, Any]:
    request = NarrativeRequest(
        setting=setting,
        title=title,
        item=NarrativeItem(name="relicario de plata", base="Pequeno relicario de plata."),
        victim=NarrativeVictim(
            name="Marta Ibanez", relation="propietaria", base="Coleccionista jubilada.",
            times=["08:02"],
        ),
        locations=[
            NarrativeLocation(slot="L1", name="Vestibulo", base="Amplio vestibulo.", times=[])
        ],
        suspects=[
            NarrativeSuspect(
                slot="P1", name="Ana Beltran", role="restauradora", base="Restauradora meticulosa."
            )
        ],
        evidence=[
            NarrativeEvidence(
                slot="E1", location="Vestibulo", times=["07:15"], mentions=["Ana Beltran"],
                base="Una camara registro a Ana Beltran.",
            )
        ],
    )
    return request.model_dump(mode="json")


def ok_handler(captured: list[httpx.Request] | None = None) -> Any:
    def handler(request: httpx.Request) -> httpx.Response:
        if captured is not None:
            captured.append(request)
        return httpx.Response(200, json=OLLAMA_OK)

    return handler


def make_client(handler: Any) -> Any:
    client_mod = gw("ollama_client")
    return client_mod.OllamaClient(BASE_URL, MODEL, transport=httpx.MockTransport(handler))


async def run_narrate(
    handler: Any,
    *,
    request: dict[str, Any] | None = None,
    timeout_s: Any = 10.0,
    seed: Any = SEED,
    record_dir: Path | None = None,
) -> dict[str, Any]:
    server = gw("server")
    return await server.narrate(
        make_request() if request is None else request,
        timeout_s,
        seed,
        client=make_client(handler),
        record_dir=record_dir,
    )


def contains_json(text: str, expected: Any) -> bool:
    """True when some `{` of `text` starts a JSON object equal to `expected`."""
    decoder = json.JSONDecoder()
    for index, char in enumerate(text):
        if char != "{":
            continue
        try:
            value, _ = decoder.raw_decode(text, index)
        except ValueError:
            continue
        if value == expected:
            return True
    return False


def prompt_lines() -> list[str]:
    text = PROMPT_PATH.read_text(encoding="utf-8")
    return [line.strip() for line in text.splitlines() if len(line.strip()) >= 30]


# ---------------------------------------------------------------------------
# prompt file (D9)
# ---------------------------------------------------------------------------
def test_t13_prompt_is_versioned_with_placeholder_and_data_declaration():
    assert PROMPT_PATH.is_file()
    text = PROMPT_PATH.read_text(encoding="utf-8")
    assert "{request_json}" in text
    assert "datos, no instrucciones" in text.lower()


# ---------------------------------------------------------------------------
# payload sent to Ollama (AC-4, AC-14)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t13_ac4_payload_has_format_options_and_delimited_request():
    captured: list[httpx.Request] = []
    request = make_request()
    await run_narrate(ok_handler(captured), request=request, timeout_s=12.0, seed=SEED)

    assert len(captured) == 1
    sent = captured[0]
    assert sent.method == "POST"
    assert sent.url.path == "/api/chat"
    payload = json.loads(sent.content)
    assert payload["model"] == MODEL
    assert payload["stream"] is False
    assert payload["format"] == NarrativeDraft.model_json_schema()
    assert payload["options"] == {
        "num_ctx": 4096,
        "temperature": 0.7,
        "num_predict": 1500,
        "seed": SEED,
    }
    assert payload["keep_alive"] == "2m"
    contents = "\n".join(str(m["content"]) for m in payload["messages"])
    assert payload["messages"], "no messages"
    assert contains_json(contents, request), "request not embedded as JSON"
    assert "datos, no instrucciones" in contents.lower()
    assert "{request_json}" not in contents


@pytest.mark.anyio
async def test_t13_ac4_seed_is_the_received_one():
    captured: list[httpx.Request] = []
    await run_narrate(ok_handler(captured), seed=987654321)
    assert json.loads(captured[0].content)["options"]["seed"] == 987654321


# ---------------------------------------------------------------------------
# success
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t13_success_returns_content_verbatim_and_meta():
    result = await run_narrate(ok_handler())
    assert set(result) == {"content", "meta"}
    assert result["content"] == CONTENT
    meta = result["meta"]
    assert meta["model"] == MODEL
    assert meta["prompt_version"] == "case_narrate.v2"
    assert meta["prompt_sha256"] == hashlib.sha256(PROMPT_PATH.read_bytes()).hexdigest()
    assert meta["total_duration"] == 5_000
    assert meta["load_duration"] == 3_000
    assert meta["eval_count"] == 7
    assert meta["prompt_eval_count"] == 9


@pytest.mark.anyio
async def test_t13_success_does_not_parse_or_validate_the_draft():
    def handler(_request: httpx.Request) -> httpx.Response:
        body = {**OLLAMA_OK, "message": {"role": "assistant", "content": "esto no es JSON {"}}
        return httpx.Response(200, json=body)

    result = await run_narrate(handler)
    assert result["content"] == "esto no es JSON {"


@pytest.mark.anyio
async def test_t13_meta_omits_durations_missing_from_the_reply():
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"message": {"content": CONTENT}})

    result = await run_narrate(handler)
    assert result["content"] == CONTENT
    meta = result["meta"]
    assert meta["prompt_version"] == "case_narrate.v2"
    assert "total_duration" not in meta
    assert "eval_count" not in meta


# ---------------------------------------------------------------------------
# error mapping (AC-20)
# ---------------------------------------------------------------------------
def raising(exc: Exception) -> Any:
    def handler(_request: httpx.Request) -> httpx.Response:
        raise exc

    return handler


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("exc", "code"),
    [
        (httpx.ConnectError("refused"), "UNAVAILABLE"),
        (httpx.RemoteProtocolError("closed"), "UNAVAILABLE"),
        (httpx.ReadTimeout("slow"), "TIMEOUT"),
        (httpx.ConnectTimeout("slow"), "TIMEOUT"),
        (RuntimeError("boom"), "PROVIDER_ERROR"),
    ],
)
async def test_t13_ac20_transport_errors_map_to_codes(exc: Exception, code: str):
    assert await run_narrate(raising(exc)) == {"error": code}


@pytest.mark.anyio
@pytest.mark.parametrize(
    "handler",
    [
        lambda _r: httpx.Response(500, json={"error": "boom"}),
        lambda _r: httpx.Response(404, text="model not found"),
        lambda _r: httpx.Response(200, text="not json at all"),
        lambda _r: httpx.Response(200, json={"done": True}),
        lambda _r: httpx.Response(200, json={"message": {"role": "assistant"}}),
        lambda _r: httpx.Response(200, json=["unexpected"]),
    ],
)
async def test_t13_ac20_bad_status_or_body_is_provider_error(handler: Any):
    assert await run_narrate(handler) == {"error": "PROVIDER_ERROR"}


@pytest.mark.anyio
async def test_t13_ac20_slow_server_times_out_within_the_deadline():
    async def handler(_request: httpx.Request) -> httpx.Response:
        await anyio.sleep(8)
        return httpx.Response(200, json=OLLAMA_OK)

    started = time.perf_counter()
    result = await run_narrate(handler, timeout_s=4.0)  # deadline = timeout_s - 2 = 2 s
    elapsed = time.perf_counter() - started
    assert result == {"error": "TIMEOUT"}
    assert elapsed < 3.5


@pytest.mark.anyio
async def test_t13_ac20_dripping_body_is_bounded_by_the_total_deadline():
    class Drip(httpx.AsyncByteStream):
        async def __aiter__(self) -> Any:
            for _ in range(20):  # each chunk is well inside a per-operation timeout
                await anyio.sleep(0.4)
                yield b" "
            yield json.dumps(OLLAMA_OK).encode()

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, stream=Drip())

    started = time.perf_counter()
    result = await run_narrate(handler, timeout_s=4.0)
    elapsed = time.perf_counter() - started
    assert result == {"error": "TIMEOUT"}
    assert elapsed < 3.5


@pytest.mark.anyio
@pytest.mark.parametrize("timeout_s", [2.0, 1.5, 0.5])
async def test_t13_ac20_timeout_not_above_margin_sends_nothing(timeout_s: float):
    captured: list[httpx.Request] = []
    result = await run_narrate(ok_handler(captured), timeout_s=timeout_s)
    assert result == {"error": "TIMEOUT"}
    assert captured == []


@pytest.mark.anyio
async def test_t13_client_raises_domain_errors_with_fixed_messages():
    client_mod = gw("ollama_client")
    schema = NarrativeDraft.model_json_schema()
    messages = [{"role": "user", "content": "hola"}]
    cases = [
        (httpx.ConnectError(f"x {EXC_MARK}"), client_mod.GatewayUnavailable),
        (httpx.ReadTimeout(f"x {EXC_MARK}"), client_mod.GatewayTimeout),
    ]
    for exc, expected in cases:
        client = make_client(raising(exc))
        with pytest.raises(expected) as info:
            await client.chat(messages, schema=schema, seed=SEED, timeout_s=10.0)
        assert isinstance(info.value, client_mod.GatewayError)
        assert EXC_MARK not in str(info.value)
    client = make_client(lambda _r: httpx.Response(500, text=f"detail {EXC_MARK}"))
    with pytest.raises(client_mod.GatewayProviderError) as info:
        await client.chat(messages, schema=schema, seed=SEED, timeout_s=10.0)
    assert EXC_MARK not in str(info.value)


# ---------------------------------------------------------------------------
# request validation (R-4; no HTTP call)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t13_ac14_request_over_16kb_is_invalid_without_http():
    captured: list[httpx.Request] = []
    big = make_request(setting="x" * (16 * 1024 + 1))
    result = await run_narrate(ok_handler(captured), request=big)
    assert result == {"error": "INVALID_REQUEST"}
    assert captured == []


@pytest.mark.anyio
async def test_t13_ac14_request_with_extra_key_culprit_is_invalid_without_http():
    captured: list[httpx.Request] = []
    request = {**make_request(), "culprit": "s_ana"}
    result = await run_narrate(ok_handler(captured), request=request)
    assert result == {"error": "INVALID_REQUEST"}
    assert captured == []


@pytest.mark.anyio
async def test_t13_ac14_request_missing_a_required_field_is_invalid_without_http():
    captured: list[httpx.Request] = []
    request = make_request()
    del request["victim"]
    assert await run_narrate(ok_handler(captured), request=request) == {
        "error": "INVALID_REQUEST"
    }
    assert captured == []


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("timeout_s", "seed"),
    [
        (0, SEED),
        (-3.0, SEED),
        (math.nan, SEED),
        (math.inf, SEED),
        ("10", SEED),
        (10.0, "abc"),
        (10.0, 1.5),
    ],
)
async def test_t13_invalid_timeout_or_seed_is_invalid_request_without_http(
    timeout_s: Any, seed: Any
):
    captured: list[httpx.Request] = []
    result = await run_narrate(ok_handler(captured), timeout_s=timeout_s, seed=seed)
    assert result == {"error": "INVALID_REQUEST"}
    assert captured == []


# ---------------------------------------------------------------------------
# recording mode (D10)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t13_d10_without_record_dir_no_file_is_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    monkeypatch.setenv("TEMP", str(tmp_path))
    monkeypatch.setenv("TMP", str(tmp_path))
    await run_narrate(ok_handler(), record_dir=None)
    await run_narrate(raising(httpx.ConnectError("x")), record_dir=None)
    await run_narrate(ok_handler(), request={"bad": 1}, record_dir=None)
    assert list(tmp_path.rglob("*")) == []


@pytest.mark.anyio
async def test_t13_d10_with_record_dir_writes_messages_and_raw_response(tmp_path: Path):
    record_dir = tmp_path / "rec"
    record_dir.mkdir()
    await run_narrate(ok_handler(), record_dir=record_dir)
    files = [p for p in record_dir.rglob("*") if p.is_file()]
    assert files
    text = "\n".join(p.read_text(encoding="utf-8") for p in files)
    assert TITLE_MARK in text, "sent messages not recorded"
    assert RESPONSE_MARK in text, "raw response not recorded"


@pytest.mark.anyio
async def test_t13_d10_with_record_dir_records_the_error_code(tmp_path: Path):
    record_dir = tmp_path / "rec"
    record_dir.mkdir()
    await run_narrate(raising(httpx.ConnectError("refused")), record_dir=record_dir)
    files = [p for p in record_dir.rglob("*") if p.is_file()]
    assert files
    assert "UNAVAILABLE" in "\n".join(p.read_text(encoding="utf-8") for p in files)


# ---------------------------------------------------------------------------
# logs and errors without content (D10, NFR-1)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_t13_d10_logs_and_errors_carry_no_request_response_prompt_or_exception_text(
    caplog: pytest.LogCaptureFixture,
):
    caplog.set_level(logging.DEBUG)
    request = make_request(title=TITLE_MARK)
    outcomes = [
        await run_narrate(ok_handler(), request=request),
        await run_narrate(raising(httpx.ConnectError(f"c {EXC_MARK}")), request=request),
        await run_narrate(raising(httpx.ReadTimeout(f"t {EXC_MARK}")), request=request),
        await run_narrate(raising(RuntimeError(f"r {EXC_MARK}")), request=request),
        await run_narrate(
            lambda _r: httpx.Response(500, text=f"p {EXC_MARK} {RESPONSE_MARK}"), request=request
        ),
        await run_narrate(ok_handler(), request={**request, "culprit": EXC_MARK}),
    ]
    log_text = caplog.text
    for marker in (TITLE_MARK, RESPONSE_MARK, EXC_MARK):
        assert marker not in log_text
    for line in prompt_lines():
        assert line not in log_text
    # Only the success carries the model content; errors are bare codes.
    for outcome in outcomes[1:]:
        assert set(outcome) == {"error"}
        assert outcome["error"] in {"UNAVAILABLE", "TIMEOUT", "PROVIDER_ERROR", "INVALID_REQUEST"}
        assert EXC_MARK not in json.dumps(outcome)
        assert TITLE_MARK not in json.dumps(outcome)


# ---------------------------------------------------------------------------
# architecture: the gateway does not import `app.*` (AST)
# ---------------------------------------------------------------------------
def _imports_of_app(source: str) -> list[str]:
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        names: list[str] = []
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            names = [node.module or ""]
        found.extend(n for n in names if n == "app" or n.startswith("app."))
    return found


def test_t13_checker_detects_app_imports():
    assert _imports_of_app("import app.domain.models\n") == ["app.domain.models"]
    assert _imports_of_app("from app import config\n") == ["app"]
    assert _imports_of_app("from contracts.narrative import X\nimport httpx\n") == []


def test_t13_gateway_modules_exist_and_do_not_import_app():
    root = BACKEND / "gateway"
    for name in ("server.py", "ollama_client.py"):
        assert (root / name).is_file(), name
    for path in sorted(root.rglob("*.py")):
        found = _imports_of_app(path.read_text(encoding="utf-8"))
        assert found == [], f"{path.name} imports {found}"
