"""Red tests of the evasive suspect prompt and its gateway selection (S4-T17, Issue #50).

Spec refs: S4-R-36, S4-AC-41, S4-R-17; plan 6.5 (prompt, gateway) and 6.6 (budget).

Interface imposed on the production code (developer, Green phase)

    contracts/suspect.py
        EVASIVE_PROMPT_VERSION = "suspect_reply.evasive.v1"      (new constant, no new field)
    gateway/prompts/suspect_reply.evasive.v1.md                 (text approved by the director)
    gateway.server.suspect_reply_body
        picks the system prompt by `me.cooperative`: True -> suspect_reply.v3.md, False ->
        suspect_reply.evasive.v1.md. `meta.prompt_version` / `meta.prompt_sha256` are those of the
        prompt used. A request whose `prompt_version` does not match its `me.cooperative`
        (cooperative with the evasive version, evasive with v3, or any other version) is
        `INVALID_REQUEST` without an HTTP call.

PIN: `V3_PROMPT_SHA256` is the SHA-256 of `suspect_reply.v3.md` in `main`, given by the
orchestrator (12/12/2026); it must pass before and after the Green.

RED EXPECTED: `suspect_reply.evasive.v1.md` and `EVASIVE_PROMPT_VERSION` do not exist yet.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any

import _window_helpers as win
import pytest
import test_gateway_suspect_reply as gwt

from contracts.suspect import SUSPECT_PROMPT_VERSION

PROMPTS = gwt.PROMPTS
V3_PROMPT = PROMPTS / "suspect_reply.v3.md"
# Issue #63 (phase 1): the active evasive prompt is v2 and the active cooperative one is v4.
# The v1 evasive file and v3 stay as evidence; the tests of their wording read them through
# `EVASIVE_PROMPT_V1` / `V3_PROMPT`.
EVASIVE_PROMPT_V1 = PROMPTS / "suspect_reply.evasive.v1.md"
EVASIVE_PROMPT = PROMPTS / "suspect_reply.evasive.v2.md"
V4_PROMPT = PROMPTS / "suspect_reply.v4.md"
V3_PROMPT_SHA256 = "30df0f702d3dd56174d1ae47561c046478bf499a8563c1c5cda18378f774f96f"  # main
COOPERATIVE_LINE = "Responde de buena fe, con actitud cooperativa."
# Shortened on 12/12/2026 (plan 6.5): the first wording did not fit EVASIVE_MAX_CHARS.
RESERVED_LINE = "Eres reservado y breve."
GIVE_ALIBI_LINE = "Da tu coartada si te la preguntan."
REPLY_FORMAT = '{"reply":"texto"}'
DELIMITERS_CHARS = len(f"{gwt.OPEN}\n") + len(f"\n{gwt.CLOSE}")
EVASIVE_MAX_CHARS = 1200 - 28


def evasive_version() -> str:
    return str(win.contract("EVASIVE_PROMPT_VERSION"))


def evasive_text() -> str:
    """Text of the evasive.v1 file (evidence); the v2 text is read where the gateway is tested."""
    assert EVASIVE_PROMPT_V1.is_file(), "suspect_reply.evasive.v1.md does not exist"
    return EVASIVE_PROMPT_V1.read_text(encoding="utf-8")


def evasive_request() -> dict[str, Any]:
    request = gwt.make_request()
    request["me"]["cooperative"] = False
    request["prompt_version"] = evasive_version()
    return request


# ---------------------------------------------------------------------------
# v3 intact (S4-AC-41: byte for byte the content previous to B4)
# ---------------------------------------------------------------------------
def test_s4_ac41_v3_prompt_is_untouched_byte_for_byte() -> None:
    raw = V3_PROMPT.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == V3_PROMPT_SHA256


def test_s4_ac41_cooperative_version_constant_and_default_are_v4_after_issue_63() -> None:
    contract = win.contract("SuspectReplyRequest")
    assert SUSPECT_PROMPT_VERSION == "suspect_reply.v4"
    assert contract.model_fields["prompt_version"].default == "suspect_reply.v4"
    assert evasive_version() == "suspect_reply.evasive.v2"


# ---------------------------------------------------------------------------
# text of the evasive prompt (plan 6.5)
# ---------------------------------------------------------------------------
def test_s4_r36_evasive_prompt_is_a_new_lf_file_different_from_v3() -> None:
    raw = EVASIVE_PROMPT_V1.read_bytes() if EVASIVE_PROMPT_V1.is_file() else b""
    assert raw.strip(), "suspect_reply.evasive.v1.md does not exist"
    assert b"\r" not in raw
    assert not raw.startswith(b"\xef\xbb\xbf")
    assert raw != V3_PROMPT.read_bytes()


def test_s4_r36_evasive_prompt_keeps_every_rule_of_v3_except_the_cooperative_line() -> None:
    lines = evasive_text().splitlines()
    v3_lines = V3_PROMPT.read_text(encoding="utf-8").splitlines()
    kept = [line for line in v3_lines if line != COOPERATIVE_LINE]
    assert len(kept) == len(v3_lines) - 1
    missing = [line for line in kept if line not in lines]
    assert missing == [], f"rules of v3 missing in the evasive prompt: {missing}"


def test_s4_r36_evasive_prompt_drops_the_good_faith_cooperative_line() -> None:
    text = evasive_text()
    assert COOPERATIVE_LINE not in text
    plain = gwt.norm(text)
    assert not re.search(r"buena fe|cooperativ|colabor", plain)


def test_s4_r36_evasive_prompt_is_reserved_and_gives_the_alibi_when_asked() -> None:
    text = evasive_text()
    assert RESERVED_LINE in text
    assert GIVE_ALIBI_LINE in text
    assert text.splitlines()[1] == RESERVED_LINE, "the reserved line replaces line 2 of v3"


def test_s4_r36_evasive_prompt_has_no_placeholders_and_one_reply_format() -> None:
    text = evasive_text()
    assert text.count(REPLY_FORMAT) == 1
    rest = text.replace(REPLY_FORMAT, "")
    assert "{" not in rest
    assert "}" not in rest


def test_s4_r36_evasive_prompt_names_both_delimiters_and_keeps_data_not_instructions() -> None:
    text = evasive_text()
    assert gwt.OPEN in text
    assert gwt.CLOSE in text
    assert re.search(r"datos[, ]+(?:y )?no (?:son )?instrucciones", gwt.norm(text))
    assert "player_message" in text


def test_s4_r36_evasive_prompt_fits_the_system_reserve_with_the_delimiters() -> None:
    text = evasive_text()
    reserve = win.contract("SYSTEM_PROMPT_RESERVE_CHARS")
    assert reserve == 1200
    assert DELIMITERS_CHARS == 28
    assert len(text) <= EVASIVE_MAX_CHARS, f"{len(text)} chars, plan 6.6 limit {EVASIVE_MAX_CHARS}"
    assert len(text) + DELIMITERS_CHARS <= reserve


# ---------------------------------------------------------------------------
# gateway selection (plan 6.5; S4-AC-41)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_s4_ac41_gateway_sends_the_evasive_prompt_for_a_non_cooperative_suspect() -> None:
    payload = await gwt.sent_payload(evasive_request())
    system = payload["messages"][0]
    assert system["role"] == "system"
    assert system["content"] == EVASIVE_PROMPT.read_text(encoding="utf-8")
    assert system["content"] != EVASIVE_PROMPT_V1.read_text(encoding="utf-8")
    assert system["content"] != V3_PROMPT.read_text(encoding="utf-8")


@pytest.mark.anyio
async def test_s4_ac41_gateway_meta_carries_version_and_sha_of_the_evasive_prompt() -> None:
    result = await gwt.run_reply(gwt.ok_handler(), request=evasive_request())
    assert "error" not in result, result
    meta = result["meta"]
    assert meta["prompt_version"] == "suspect_reply.evasive.v2"
    assert meta["prompt_sha256"] == hashlib.sha256(EVASIVE_PROMPT.read_bytes()).hexdigest()
    assert meta["prompt_sha256"] != hashlib.sha256(V3_PROMPT.read_bytes()).hexdigest()


@pytest.mark.anyio
async def test_s4_ac41_gateway_sends_v4_for_a_cooperative_suspect_byte_for_byte() -> None:
    request = gwt.make_request()
    assert request["me"]["cooperative"] is True
    assert request["prompt_version"] == "suspect_reply.v4"
    payload = await gwt.sent_payload(request)
    assert payload["messages"][0]["content"] == V4_PROMPT.read_text(encoding="utf-8")
    assert payload["messages"][0]["content"] != V3_PROMPT.read_text(encoding="utf-8")
    result = await gwt.run_reply(gwt.ok_handler(), request=request)
    assert result["meta"]["prompt_version"] == "suspect_reply.v4"
    assert result["meta"]["prompt_sha256"] == hashlib.sha256(V4_PROMPT.read_bytes()).hexdigest()


@pytest.mark.anyio
async def test_s4_ac41_gateway_data_block_of_the_evasive_request_keeps_the_alibi() -> None:
    payload = await gwt.sent_payload(evasive_request())
    user = payload["messages"][1]["content"]
    assert user.startswith(gwt.OPEN)
    assert user.endswith(gwt.CLOSE)
    assert '"prompt_version":"suspect_reply.evasive.v2"' in user
    assert "Estuve en el vestibulo de 07:30 a 08:15." in user


EVASIVE_VERSION = "suspect_reply.evasive.v2"  # literal of the spec, independent of the constant


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("cooperative", "version"),
    [
        pytest.param(True, EVASIVE_VERSION, id="cooperative-with-evasive-version"),
        pytest.param(False, "suspect_reply.v4", id="evasive-with-v4-version"),
        pytest.param(False, "suspect_reply.v3", id="evasive-with-v3-version"),
        pytest.param(True, "suspect_reply.v3", id="cooperative-with-the-old-v3-version"),
        pytest.param(True, "suspect_reply.v2", id="cooperative-with-another-version"),
        pytest.param(True, "suspect_reply.evasive.v1", id="cooperative-with-old-evasive-version"),
        pytest.param(False, "suspect_reply.evasive.v1", id="evasive-with-the-old-evasive-version"),
        pytest.param(False, "", id="evasive-with-empty-version"),
    ],
)
async def test_s4_ac41_gateway_rejects_a_prompt_version_that_does_not_match_cooperative(
    cooperative: bool, version: str
) -> None:
    captured: list[Any] = []
    request = gwt.make_request()
    request["me"]["cooperative"] = cooperative
    request["prompt_version"] = version
    result = await gwt.run_reply(gwt.ok_handler(captured), request=request)
    assert result == {"error": "INVALID_REQUEST"}
    assert captured == []


@pytest.mark.anyio
async def test_s4_ac41_gateway_evasive_system_is_identical_for_every_suspect() -> None:
    first = evasive_request()
    second = evasive_request()
    second["me"]["name"] = "Luis Prado"
    second["me"]["secret"] = "Otro secreto"
    one = await gwt.sent_payload(first)
    two = await gwt.sent_payload(second)
    assert one["messages"][0] == two["messages"][0]
    assert one["messages"][1] != two["messages"][1]
