"""Integrity of the historical prompts `case_narrate.v1` and `case_narrate.v2` (Issue #24, D19).

History: v2 was the active prompt of the N-1 fix (smoke 2). Since D19 the active prompt is
`case_narrate.v3` (see `test_prompt_v3.py`). v1 and v2 stay in the repository as evidence of
the earlier experiments and must remain byte for byte unchanged (SHA-256 pinned below; the v2
hash is the one recorded in `evals/s1/results/smoke2_config_hashes.txt`).

The assertions about "v2 is the active prompt" (version constant, server path, meta, harness,
rendered prompt, placeholder injection) were removed from here on purpose: they described
behavior that D19 replaces and their stricter equivalents now live in `test_prompt_v3.py`.
The version-independent length helpers (`TARGET_RATIO`, `length_target`) are kept.
"""

from __future__ import annotations

import hashlib
import importlib
import re
from pathlib import Path
from typing import Any

import pytest

BACKEND = Path(__file__).resolve().parents[2]
PROMPTS = BACKEND / "gateway" / "prompts"
V1_PATH = PROMPTS / "case_narrate.v1.md"
V2_PATH = PROMPTS / "case_narrate.v2.md"
V1_SHA256 = "fc8f682fceaea641582943d3b067d0e14ddb218ad83d45bef711656feeffff0b"
V2_SHA256 = "b18da6f9e07d3d553c41bcec6c94083c03f4052da8a002c46ca15b265541ffcf"
PLACEHOLDER_RE = re.compile(r"\{[A-Za-z_]+\}")
KINDS = ("victim", "item", "location", "suspect", "evidence")
LIMIT_PLACEHOLDERS = [f"{{{kind}_{part}}}" for kind in KINDS for part in ("target", "limit")]


def gw(name: str) -> Any:
    return importlib.import_module(f"gateway.{name}")


def norm(text: str) -> str:
    import unicodedata

    decomposed = unicodedata.normalize("NFD", text)
    return "".join(c for c in decomposed if unicodedata.category(c) != "Mn").lower()


# ---------------------------------------------------------------------------
# v1 and v2 stay intact (AC-4, AC-14; D19 does not modify historical prompts)
# ---------------------------------------------------------------------------
def test_n1_fix_v1_is_kept_untouched_and_v2_exists():
    assert V1_PATH.is_file()
    assert V2_PATH.is_file()
    v1 = V1_PATH.read_text(encoding="utf-8")
    assert "Mejora el texto base de cada slot" in v1  # v1 keeps its original wording
    assert "{request_json}" in v1
    assert not PLACEHOLDER_RE.findall(v1.replace("{request_json}", ""))  # no v2 placeholders
    assert V1_PATH.read_bytes() != V2_PATH.read_bytes()


def test_n1_fix_v1_sha256_is_the_one_recorded_in_the_smoke():
    assert hashlib.sha256(V1_PATH.read_bytes()).hexdigest() == V1_SHA256


def test_d19_v2_sha256_is_the_one_recorded_in_smoke_2():
    assert hashlib.sha256(V2_PATH.read_bytes()).hexdigest() == V2_SHA256


def test_d19_v2_still_declares_the_evidence_lines_and_placeholders():
    text = V2_PATH.read_text(encoding="utf-8")
    for placeholder in ["{request_json}", *LIMIT_PLACEHOLDERS]:
        assert placeholder in text
    assert "evidence" in text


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


# ---------------------------------------------------------------------------
# length helpers (version independent)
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
