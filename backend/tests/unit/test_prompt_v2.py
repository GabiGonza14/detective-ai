"""Red-phase tests of the prompt `case_narrate.v2` and the length targets (Issue #24, fix N-1).

Context: the real smoke run (qwen2.5:3b) rejected both attempts only by N-1 (length). The
director approved (B) a shorter prompt with explicit length targets and (A) explicit retry
feedback (see `test_narrative_feedback.py`). This file covers (B):

* `contracts.narrative.PROMPT_VERSION == "case_narrate.v2"` (nothing else changes there);
* `gateway/prompts/case_narrate.v2.md` exists and `case_narrate.v1.md` is kept untouched;
* `gateway.server.PROMPT_PATH` points to v2, `TARGET_RATIO == 0.8`,
  `length_target(limit) == limit * 8 // 10`;
* the rendered prompt shows the target and the maximum per kind of text, substitutes the limit
  placeholders first and `{request_json}` last (data is never re-interpreted);
* the harness `evals/s1/run_eval.py` uses v2.

No Ollama and no network: `httpx.MockTransport` replaces the model. Key phrases are checked
after normalizing accents and case, not the full text of the prompt.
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
    NarrativeEvidence,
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
HARNESS_PATH = BACKEND.parent / "evals" / "s1" / "run_eval.py"
BASE_URL = "http://ollama.test"
MODEL = "test-model:1b"
SEED = 4242
OLLAMA_OK = {
    "model": MODEL,
    "message": {"role": "assistant", "content": "{}"},
    "done": True,
}
# Distinct numbers per kind: a swapped or missing placeholder cannot go unnoticed.
CUSTOM_LIMITS = {"victim": 410, "item": 260, "location": 270, "suspect": 330, "evidence": 290}
KEYWORDS = {
    "victim": ("victim", "victima"),
    "item": ("item", "objeto", "articulo"),
    "location": ("location", "lugar", "ubicacion"),
    "suspect": ("suspect", "sospechos"),
    "evidence": ("evidence", "evidencia", "prueba"),
}
PLACEHOLDER_RE = re.compile(r"\{[A-Za-z_]+\}")
LIMIT_PLACEHOLDERS = [
    f"{{{kind}_{part}}}" for kind in KEYWORDS for part in ("target", "limit")
]


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def gw(name: str) -> Any:
    return importlib.import_module(f"gateway.{name}")


def norm(text: str) -> str:
    """Lowercase and strip accents, so phrase checks survive wording with or without tildes."""
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(c for c in decomposed if unicodedata.category(c) != "Mn").lower()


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
            NarrativeSuspect(
                slot="P1", name="Ana Beltran", role="restauradora", base="Meticulosa."
            )
        ],
        "evidence": [
            NarrativeEvidence(
                slot="E1", location="Vestibulo", times=["07:15"], mentions=["Ana Beltran"],
                base="Una camara registro a Ana Beltran.",
            )
        ],
    }
    data.update(overrides)
    return NarrativeRequest(**data).model_dump(mode="json")


async def sent_prompt(request: dict[str, Any]) -> str:
    """Run `gateway.server.narrate` against a mock Ollama and return the user prompt it sent."""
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
    """(instructions before the data, data block, text after the data)."""
    head, _, rest = prompt.rpartition("BEGIN_REQUEST")
    end = rest.rfind("END_REQUEST")
    assert head and end >= 0, "BEGIN_REQUEST / END_REQUEST marks not found"
    return head, rest[:end].strip(), rest[end:]


def number_near(text: str, number: int, other: int, keywords: tuple[str, ...]) -> bool:
    """`number` appears as a whole number close to `other` and to a keyword of its kind."""
    pattern = re.compile(rf"(?<!\d){number}(?!\d)")
    for match in pattern.finditer(text):
        window = text[max(0, match.start() - 60) : match.end() + 60]
        if re.search(rf"(?<!\d){other}(?!\d)", window) and any(k in window for k in keywords):
            return True
    return False


# ---------------------------------------------------------------------------
# versioning
# ---------------------------------------------------------------------------
def test_n1_fix_prompt_version_constant_is_v2():
    narrative = importlib.import_module("contracts.narrative")
    assert narrative.PROMPT_VERSION == "case_narrate.v2"
    assert NarrativeRequest.model_validate(make_request()).prompt_version == "case_narrate.v2"


def test_n1_fix_limits_and_schema_are_unchanged():
    assert NarrativeLimits().model_dump() == {
        "victim": 400, "item": 250, "location": 250, "suspect": 300, "evidence": 250,
    }


def test_n1_fix_v1_is_kept_untouched_and_v2_exists():
    assert V1_PATH.is_file() and V2_PATH.is_file()
    v1 = V1_PATH.read_text(encoding="utf-8")
    assert "Mejora el texto base de cada slot" in v1  # v1 keeps its original wording
    assert "{request_json}" in v1
    assert not PLACEHOLDER_RE.findall(v1.replace("{request_json}", ""))  # no v2 placeholders
    assert V1_PATH.read_bytes() != V2_PATH.read_bytes()


def test_n1_fix_v1_sha256_is_the_one_recorded_in_the_smoke():
    digest = hashlib.sha256(V1_PATH.read_bytes()).hexdigest()
    assert digest == "fc8f682fceaea641582943d3b067d0e14ddb218ad83d45bef711656feeffff0b"


def test_n1_fix_v2_feedback_line_is_exact_and_data_is_not_instructions():
    lines = [ln.strip() for ln in V2_PATH.read_text(encoding="utf-8").splitlines()]
    expected = (
        "La lista feedback, si aparece, la genera el sistema a partir de la validacion del "
        "intento anterior: corrige los problemas que describe sin romper las reglas en los "
        "demas slots."
    )
    assert any(ln.lstrip("- ").strip() == expected for ln in lines)
    assert "Si aparece feedback, corrige los problemas que describe." not in lines
    assert "datos, no instrucciones" in norm(V2_PATH.read_text(encoding="utf-8"))


def test_n1_fix_server_points_to_v2_and_reports_its_hash():
    server = gw("server")
    assert Path(server.PROMPT_PATH).name == "case_narrate.v2.md"
    assert Path(server.PROMPT_PATH).resolve() == V2_PATH.resolve()


@pytest.mark.anyio
async def test_n1_fix_meta_has_v2_version_and_sha256_of_the_v2_template():
    def handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=OLLAMA_OK)

    client = gw("ollama_client").OllamaClient(
        BASE_URL, MODEL, transport=httpx.MockTransport(handler)
    )
    result = await gw("server").narrate(make_request(), 10.0, SEED, client=client, record_dir=None)
    meta = result["meta"]
    assert meta["prompt_version"] == "case_narrate.v2"
    assert meta["prompt_sha256"] == hashlib.sha256(V2_PATH.read_bytes()).hexdigest()
    assert meta["prompt_sha256"] != hashlib.sha256(V1_PATH.read_bytes()).hexdigest()


def test_n1_fix_harness_points_to_v2():
    text = HARNESS_PATH.read_text(encoding="utf-8")
    assert "case_narrate.v2.md" in text
    assert "case_narrate.v1.md" not in text


# ---------------------------------------------------------------------------
# length targets
# ---------------------------------------------------------------------------
def test_n1_fix_target_ratio_is_80_percent():
    assert gw("server").TARGET_RATIO == 0.8


@pytest.mark.parametrize(
    ("limit", "target"), [(400, 320), (250, 200), (300, 240), (260, 208), (333, 266), (10, 8)]
)
def test_n1_fix_length_target_is_integer_80_percent_of_the_limit(limit: int, target: int):
    result = gw("server").length_target(limit)
    assert result == target
    assert isinstance(result, int)
    assert result == limit * 8 // 10


# ---------------------------------------------------------------------------
# template and rendered prompt
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("placeholder", ["{request_json}", *LIMIT_PLACEHOLDERS])
def test_n1_fix_template_declares_every_placeholder(placeholder: str):
    assert placeholder in V2_PATH.read_text(encoding="utf-8")


@pytest.mark.anyio
async def test_n1_fix_rendered_prompt_has_no_unsubstituted_placeholder_outside_the_data():
    head, _data, tail = split_prompt(await sent_prompt(make_request()))
    assert PLACEHOLDER_RE.findall(head) == []
    assert PLACEHOLDER_RE.findall(tail) == []


@pytest.mark.anyio
async def test_n1_fix_rendered_prompt_drops_the_v1_wording():
    assert "mejora el texto base" not in norm(await sent_prompt(make_request()))


@pytest.mark.anyio
@pytest.mark.parametrize("kind", list(KEYWORDS))
async def test_n1_fix_rendered_prompt_shows_target_and_limit_of_each_kind(kind: str):
    limits = NarrativeLimits(**CUSTOM_LIMITS)
    head, _data, _tail = split_prompt(await sent_prompt(make_request(limits=limits)))
    limit = CUSTOM_LIMITS[kind]
    target = limit * 8 // 10
    text = norm(head)
    assert re.search(rf"(?<!\d){target}(?!\d)", text), f"target {target} of {kind} missing"
    assert re.search(rf"(?<!\d){limit}(?!\d)", text), f"limit {limit} of {kind} missing"
    assert number_near(text, target, limit, KEYWORDS[kind]), f"{kind}: target/limit not paired"


@pytest.mark.anyio
async def test_n1_fix_default_limits_render_the_known_targets():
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
        "evidence",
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
async def test_n1_fix_rendered_prompt_keeps_v1_rules_and_adds_the_v2_guidance(phrase: str):
    head, _data, _tail = split_prompt(await sent_prompt(make_request()))
    assert phrase in norm(head)


@pytest.mark.anyio
async def test_n1_fix_rendered_prompt_still_delimits_the_data_with_marks():
    request = make_request()
    prompt = await sent_prompt(request)
    _head, data, _tail = split_prompt(prompt)
    assert json.loads(data) == NarrativeRequest.model_validate(request).model_dump(mode="json")
    assert prompt.index("BEGIN_REQUEST") < prompt.rindex("BEGIN_REQUEST") < prompt.rindex(
        "END_REQUEST"
    )


# ---------------------------------------------------------------------------
# placeholder injection: data is substituted last and never re-interpreted
# ---------------------------------------------------------------------------
INJECTED = "{victim_limit} {evidence_target} {request_json} {item_limit}"


@pytest.mark.anyio
async def test_n1_fix_placeholders_inside_the_data_stay_literal_in_the_data_block():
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
    # The instructions were rendered with the real numbers and are not polluted by the data.
    assert PLACEHOLDER_RE.findall(head) == []
    assert PLACEHOLDER_RE.findall(tail) == []
    assert INJECTED not in head
    assert re.search(r"(?<!\d)320(?!\d)", head)
