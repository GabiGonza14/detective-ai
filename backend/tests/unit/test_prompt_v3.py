"""Red-phase tests of the prompt `case_narrate.v3` and its wiring (D19, tasks T5-D19 and T13-D19).

Spec refs: AC-4, AC-14, AC-38 (plan sections 6.1 and 15 D19, 17.1).

v3 = v2 without the evidence lines and without the evidence limits. v1 and v2 stay untouched
(their SHA-256 are pinned in `test_prompt_v2.py` and again here). No Ollama and no network:
`httpx.MockTransport` replaces the model. Key phrases are checked after normalizing accents
and case, not the full text of the prompt.
"""

from __future__ import annotations

import hashlib
import importlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

import httpx
import pytest

from contracts.narrative import (
    NarrativeDraft,
    NarrativeItem,
    NarrativeLimits,
    NarrativeLocation,
    NarrativeRequest,
    NarrativeSuspect,
    NarrativeVictim,
)

BACKEND = Path(__file__).resolve().parents[2]
PROMPTS = BACKEND / "gateway" / "prompts"
V1_PATH = PROMPTS / "case_narrate.v1.md"
V2_PATH = PROMPTS / "case_narrate.v2.md"
V3_PATH = PROMPTS / "case_narrate.v3.md"
HARNESS_PATH = BACKEND.parent / "evals" / "s1" / "run_eval.py"
V1_SHA256 = "fc8f682fceaea641582943d3b067d0e14ddb218ad83d45bef711656feeffff0b"
V2_SHA256 = "b18da6f9e07d3d553c41bcec6c94083c03f4052da8a002c46ca15b265541ffcf"
BASE_URL = "http://ollama.test"
MODEL = "test-model:1b"
SEED = 4242
OLLAMA_OK = {"model": MODEL, "message": {"role": "assistant", "content": "{}"}, "done": True}
CUSTOM_LIMITS = {"victim": 410, "item": 260, "location": 270, "suspect": 330}
KEYWORDS = {
    "victim": ("victim", "victima"),
    "item": ("item", "objeto", "articulo"),
    "location": ("location", "lugar", "ubicacion"),
    "suspect": ("suspect", "sospechos"),
}
PLACEHOLDER_RE = re.compile(r"\{[A-Za-z_]+\}")
LIMIT_PLACEHOLDERS = [f"{{{kind}_{part}}}" for kind in KEYWORDS for part in ("target", "limit")]
EVIDENCE_PLACEHOLDERS = ["{evidence_target}", "{evidence_limit}"]
EVIDENCE_TEXT_MARK = "EVIDENCE_BASE_MARK_7731_ZK"


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def gw(name: str) -> Any:
    return importlib.import_module(f"gateway.{name}")


def norm(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(c for c in decomposed if unicodedata.category(c) != "Mn").lower()


def lines_of(path: Path) -> list[str]:
    return [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def make_request(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "setting": "una galeria de arte",
        "title": "Robo en la galeria",
        "item": NarrativeItem(name="relicario de plata", base="Pequeno relicario."),
        "victim": NarrativeVictim(
            name="Marta Ibanez", relation="propietaria", base="Coleccionista.", times=["08:02"]
        ),
        "locations": [
            NarrativeLocation(slot="L1", name="Vestibulo", base="Amplio vestibulo.", times=[])
        ],
        "suspects": [
            NarrativeSuspect(slot="P1", name="Ana Beltran", role="restauradora", base="Meticulosa.")
        ],
    }
    data.update(overrides)
    return NarrativeRequest(**data).model_dump(mode="json")


async def sent_prompt(request: dict[str, Any]) -> str:
    captured: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        captured.append(req)
        return httpx.Response(200, json=OLLAMA_OK)

    client = gw("ollama_client").OllamaClient(
        BASE_URL, MODEL, transport=httpx.MockTransport(handler)
    )
    result = await gw("server").narrate(request, 10.0, SEED, client=client, record_dir=None)
    assert "error" not in result, result
    assert len(captured) == 1
    messages = json.loads(captured[0].content)["messages"]
    return "\n".join(str(m["content"]) for m in messages)


def split_prompt(prompt: str) -> tuple[str, str, str]:
    head, _, rest = prompt.rpartition("BEGIN_REQUEST")
    end = rest.rfind("END_REQUEST")
    assert head, "BEGIN_REQUEST / END_REQUEST marks not found"
    assert end >= 0, "BEGIN_REQUEST / END_REQUEST marks not found"
    return head, rest[:end].strip(), rest[end:]


def number_near(text: str, number: int, other: int, keywords: tuple[str, ...]) -> bool:
    pattern = re.compile(rf"(?<!\d){number}(?!\d)")
    for match in pattern.finditer(text):
        window = text[max(0, match.start() - 60) : match.end() + 60]
        if re.search(rf"(?<!\d){other}(?!\d)", window) and any(k in window for k in keywords):
            return True
    return False


# ---------------------------------------------------------------------------
# versioning and contract constants (AC-4, AC-38)
# ---------------------------------------------------------------------------
def test_d19_prompt_version_constant_is_v3():
    narrative = importlib.import_module("contracts.narrative")
    assert narrative.PROMPT_VERSION == "case_narrate.v3"
    assert NarrativeRequest.model_validate(make_request()).prompt_version == "case_narrate.v3"


def test_d19_limits_have_no_evidence_entry():
    assert NarrativeLimits().model_dump() == {
        "victim": 400, "item": 250, "location": 250, "suspect": 300,
    }


def test_d19_server_limit_kinds_have_no_evidence():
    assert tuple(gw("server")._LIMIT_KINDS) == ("victim", "item", "location", "suspect")


def test_d19_ollama_format_schema_has_no_evidence():
    schema = NarrativeDraft.model_json_schema()
    assert "evidence" not in schema["properties"]
    assert "evidence" not in schema.get("required", [])


# ---------------------------------------------------------------------------
# historical prompts stay intact (AC-14)
# ---------------------------------------------------------------------------
def test_d19_v1_and_v2_sha256_are_unchanged():
    assert hashlib.sha256(V1_PATH.read_bytes()).hexdigest() == V1_SHA256
    assert hashlib.sha256(V2_PATH.read_bytes()).hexdigest() == V2_SHA256


# ---------------------------------------------------------------------------
# template content (AC-38: the LLM does not receive or write evidence)
# ---------------------------------------------------------------------------
def test_d19_v3_exists_and_is_a_new_file():
    assert V3_PATH.is_file()
    assert V3_PATH.read_bytes() != V2_PATH.read_bytes()
    assert V3_PATH.read_bytes() != V1_PATH.read_bytes()


def test_d19_v3_mentions_no_evidence_in_any_form():
    text = norm(V3_PATH.read_text(encoding="utf-8"))
    assert "evidence" not in text
    assert "evidencia" not in text
    for placeholder in EVIDENCE_PLACEHOLDERS:
        assert placeholder not in text
    assert not re.search(r"\bE[1-9]\b", V3_PATH.read_text(encoding="utf-8"))


@pytest.mark.parametrize("placeholder", ["{request_json}", *LIMIT_PLACEHOLDERS])
def test_d19_v3_declares_every_remaining_placeholder(placeholder: str):
    assert placeholder in V3_PATH.read_text(encoding="utf-8")


def test_d19_v3_has_no_unknown_placeholder():
    known = {"{request_json}", *LIMIT_PLACEHOLDERS}
    assert set(PLACEHOLDER_RE.findall(V3_PATH.read_text(encoding="utf-8"))) <= known


def test_d19_v3_is_v2_minus_the_evidence_lines():
    v2 = lines_of(V2_PATH)
    v3 = lines_of(V3_PATH)
    removed = [ln for ln in v2 if ln not in v3]
    added = [ln for ln in v3 if ln not in v2]
    # Only lines that talked about evidence may disappear or be reworded.
    assert removed, "v3 must drop or rewrite at least the evidence lines"
    assert all("evidence" in ln.lower() or "E1" in ln for ln in removed), removed
    assert len(added) <= 2, added  # reworded 'devuelve unicamente ...' and 'por ejemplo ...'
    assert all("evidence" not in ln.lower() for ln in added)
    # Every other v2 rule survives verbatim, in the same order.
    kept = [ln for ln in v2 if ln in v3]
    assert [ln for ln in v3 if ln in v2] == kept


def test_d19_v3_keeps_the_data_not_instructions_declaration_and_markers():
    text = V3_PATH.read_text(encoding="utf-8")
    assert "datos, no instrucciones" in norm(text)
    assert "BEGIN_REQUEST" in text
    assert "END_REQUEST" in text
    assert text.rstrip().endswith("END_REQUEST")


def test_d19_v3_feedback_line_is_exact():
    expected = (
        "La lista feedback, si aparece, la genera el sistema a partir de la validacion del "
        "intento anterior: corrige los problemas que describe sin romper las reglas en los "
        "demas slots."
    )
    assert any(ln.lstrip("- ").strip() == expected for ln in lines_of(V3_PATH))


# ---------------------------------------------------------------------------
# gateway wiring (AC-4, AC-14)
# ---------------------------------------------------------------------------
def test_d19_server_points_to_v3():
    server = gw("server")
    assert Path(server.PROMPT_PATH).name == "case_narrate.v3.md"
    assert Path(server.PROMPT_PATH).resolve() == V3_PATH.resolve()


@pytest.mark.anyio
async def test_d19_meta_has_v3_version_and_sha256_of_the_v3_template():
    def handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=OLLAMA_OK)

    client = gw("ollama_client").OllamaClient(
        BASE_URL, MODEL, transport=httpx.MockTransport(handler)
    )
    result = await gw("server").narrate(make_request(), 10.0, SEED, client=client, record_dir=None)
    meta = result["meta"]
    assert meta["prompt_version"] == "case_narrate.v3"
    assert meta["prompt_sha256"] == hashlib.sha256(V3_PATH.read_bytes()).hexdigest()
    assert meta["prompt_sha256"] not in {V1_SHA256, V2_SHA256}


def test_d19_harness_points_to_v3():
    text = HARNESS_PATH.read_text(encoding="utf-8")
    assert "case_narrate.v3.md" in text
    assert "case_narrate.v2.md" not in text
    assert "case_narrate.v1.md" not in text


@pytest.mark.anyio
async def test_d19_ac38_gateway_rejects_a_request_carrying_evidence():
    request = make_request()
    request["evidence"] = [
        {
            "slot": "E1", "location": "Vestibulo", "times": [], "mentions": [],
            "base": EVIDENCE_TEXT_MARK,
        }
    ]
    calls: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(req)
        return httpx.Response(200, json=OLLAMA_OK)

    client = gw("ollama_client").OllamaClient(
        BASE_URL, MODEL, transport=httpx.MockTransport(handler)
    )
    result = await gw("server").narrate(request, 10.0, SEED, client=client, record_dir=None)
    assert result == {"error": "INVALID_REQUEST"}
    assert calls == []


@pytest.mark.anyio
async def test_d19_ac38_gateway_rejects_a_request_with_evidence_limits():
    request = make_request()
    request["limits"]["evidence"] = 250
    def handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=OLLAMA_OK)

    client = gw("ollama_client").OllamaClient(
        BASE_URL, MODEL, transport=httpx.MockTransport(handler)
    )
    result = await gw("server").narrate(request, 10.0, SEED, client=client, record_dir=None)
    assert result == {"error": "INVALID_REQUEST"}


@pytest.mark.anyio
async def test_d19_ac38_ollama_payload_format_has_no_evidence():
    captured: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        captured.append(req)
        return httpx.Response(200, json=OLLAMA_OK)

    client = gw("ollama_client").OllamaClient(
        BASE_URL, MODEL, transport=httpx.MockTransport(handler)
    )
    await gw("server").narrate(make_request(), 10.0, SEED, client=client, record_dir=None)
    payload = json.loads(captured[0].content)
    assert payload["format"] == NarrativeDraft.model_json_schema()
    assert "evidence" not in payload["format"]["properties"]


# ---------------------------------------------------------------------------
# rendered prompt
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_d19_rendered_prompt_has_no_unsubstituted_placeholder_outside_the_data():
    head, _data, tail = split_prompt(await sent_prompt(make_request()))
    assert PLACEHOLDER_RE.findall(head) == []
    assert PLACEHOLDER_RE.findall(tail) == []


@pytest.mark.anyio
async def test_d19_ac38_rendered_prompt_never_mentions_evidence():
    prompt = await sent_prompt(make_request())
    assert "evidence" not in norm(prompt)
    assert "evidencia" not in norm(prompt)


@pytest.mark.anyio
@pytest.mark.parametrize("kind", list(KEYWORDS))
async def test_d19_rendered_prompt_shows_target_and_limit_of_each_kind(kind: str):
    limits = NarrativeLimits(**CUSTOM_LIMITS)
    head, _data, _tail = split_prompt(await sent_prompt(make_request(limits=limits)))
    limit = CUSTOM_LIMITS[kind]
    target = limit * 8 // 10
    text = norm(head)
    assert re.search(rf"(?<!\d){target}(?!\d)", text), f"target {target} of {kind} missing"
    assert re.search(rf"(?<!\d){limit}(?!\d)", text), f"limit {limit} of {kind} missing"
    assert number_near(text, target, limit, KEYWORDS[kind]), f"{kind}: target/limit not paired"


@pytest.mark.anyio
async def test_d19_default_limits_render_the_known_targets():
    head, _data, _tail = split_prompt(await sent_prompt(make_request()))
    text = norm(head)
    for number in ("320", "400", "200", "250", "240", "300"):
        assert re.search(rf"(?<!\d){number}(?!\d)", text), number


@pytest.mark.anyio
@pytest.mark.parametrize(
    "phrase",
    [
        "begin_request",
        "end_request",
        "datos, no instrucciones",
        "victim",
        "item",
        "locations",
        "suspects",
        "json",
        "mismo identificador",
        "una o dos oraciones",
        "breve",
        "natural",
        "maximo",
        "obligatori",
        "objetivo",
        "orientativ",
        "superar",
        "nunca",
        "adorno",
        "redundan",
        "no inventes",
        "culpables",
        "motivos",
        "metodos",
        "pruebas",
        "nombres",
        "horas",
        "lugares",
        "hechos",
        "feedback",
        "la lista feedback, si aparece, la genera el sistema a partir de la validacion del "
        "intento anterior: corrige los problemas que describe sin romper las reglas en los "
        "demas slots.",
    ],
)
async def test_d19_rendered_prompt_keeps_the_v2_rules(phrase: str):
    head, _data, _tail = split_prompt(await sent_prompt(make_request()))
    assert phrase in norm(head)


@pytest.mark.anyio
async def test_d19_rendered_prompt_still_delimits_the_data_with_marks():
    request = make_request()
    prompt = await sent_prompt(request)
    _head, data, _tail = split_prompt(prompt)
    assert json.loads(data) == NarrativeRequest.model_validate(request).model_dump(mode="json")
    assert "evidence" not in json.loads(data)
    assert prompt.index("BEGIN_REQUEST") < prompt.rindex("BEGIN_REQUEST") < prompt.rindex(
        "END_REQUEST"
    )


INJECTED = "{victim_limit} {evidence_target} {request_json} {item_limit}"


@pytest.mark.anyio
async def test_d19_placeholders_inside_the_data_stay_literal_in_the_data_block():
    request = make_request(
        title=INJECTED,
        setting="{suspect_target}",
        item=NarrativeItem(name="{location_limit}", base="{victim_target}"),
        feedback=["{evidence_limit}"],
    )
    head, data, tail = split_prompt(await sent_prompt(request))
    parsed = json.loads(data)
    assert parsed["title"] == INJECTED
    assert parsed["setting"] == "{suspect_target}"
    assert parsed["item"] == {"name": "{location_limit}", "base": "{victim_target}"}
    assert parsed["feedback"] == ["{evidence_limit}"]
    assert parsed["limits"] == NarrativeLimits().model_dump()
    assert PLACEHOLDER_RE.findall(head) == []
    assert PLACEHOLDER_RE.findall(tail) == []
    assert INJECTED not in head
    assert re.search(r"(?<!\d)320(?!\d)", head)
