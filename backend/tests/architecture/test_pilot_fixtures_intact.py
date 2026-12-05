"""Integrity of the pilot evidence and provenance of the adapted fixtures.

Spec refs: NFR-8 (plan section 12, "Fixtures"), task T3.

- Every file listed in `experiments/ollama-pilot/SHA256SUMS.txt` must still hash
  to the recorded SHA-256 (the pilot folder is read-only evidence).
- Every fixture in `backend/tests/fixtures/adapted_from_pilot/*.json` carries a
  `provenance` block whose `sha256` equals the SHA256SUMS.txt entry of its
  source file.

These tests only read data: they do not depend on production code, so they are
expected to pass as soon as the fixtures exist (they cannot be "red" by design).
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
PILOT_DIR = REPO_ROOT / "experiments" / "ollama-pilot"
SUMS_FILE = PILOT_DIR / "SHA256SUMS.txt"
FIXTURE_DIR = REPO_ROOT / "backend" / "tests" / "fixtures" / "adapted_from_pilot"
PILOT_PREFIX = "experiments/ollama-pilot/"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
PROVENANCE_KEYS = ("source_path", "sha256", "defect", "transformation")


def _read_sums() -> dict[str, str]:
    """Parse `<sha256>  <relative path>` lines (text or binary marker)."""
    entries: dict[str, str] = {}
    if not SUMS_FILE.is_file():
        return entries
    for raw in SUMS_FILE.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        digest, _, rel = line.partition(" ")
        rel = rel.strip().lstrip("*").strip()
        entries[rel] = digest.lower()
    return entries


SUMS = _read_sums()


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _fixture_paths() -> list[Path]:
    return sorted(FIXTURE_DIR.glob("*.json"))


def test_nfr8_sha256sums_file_exists_and_is_well_formed():
    assert SUMS_FILE.is_file(), f"missing {SUMS_FILE}"
    assert SUMS, "SHA256SUMS.txt has no entries"
    for rel, digest in SUMS.items():
        assert SHA256_RE.match(digest), f"bad digest for {rel}: {digest!r}"


@pytest.mark.parametrize("rel", sorted(SUMS))
def test_nfr8_pilot_file_matches_recorded_sha256(rel):
    path = PILOT_DIR / rel
    assert path.is_file(), f"pilot file listed in SHA256SUMS.txt is missing: {rel}"
    assert _sha256(path) == SUMS[rel], f"pilot file modified: {rel}"


def test_nfr8_at_least_four_adapted_fixtures_exist():
    names = {p.stem for p in _fixture_paths()}
    expected = {
        "duplicate_theft",
        "duplicate_evidence",
        "filler_motive",
        "internal_id_in_text",
    }
    assert expected <= names, f"missing fixtures: {sorted(expected - names)}"


@pytest.mark.parametrize("path", _fixture_paths(), ids=lambda p: p.stem)
def test_nfr8_fixture_provenance_is_complete_and_matches_sha256sums(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    provenance = data.get("provenance")
    assert isinstance(provenance, dict), "fixture has no provenance block"
    for key in PROVENANCE_KEYS:
        value = provenance.get(key)
        assert isinstance(value, str), f"provenance.{key} missing or empty"
        assert value.strip(), f"provenance.{key} missing or empty"

    source = provenance["source_path"]
    assert source.startswith(PILOT_PREFIX), f"source outside the pilot folder: {source}"
    rel = source[len(PILOT_PREFIX):]
    assert rel in SUMS, f"source not listed in SHA256SUMS.txt: {rel}"
    assert (REPO_ROOT / source).is_file(), f"source file not found: {source}"

    assert SHA256_RE.match(provenance["sha256"])
    assert provenance["sha256"] == SUMS[rel], "provenance.sha256 differs from SHA256SUMS.txt"
    assert provenance["sha256"] == _sha256(REPO_ROOT / source), "source file hash differs"
