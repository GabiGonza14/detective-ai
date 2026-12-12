"""S4-T0'' (B4, Issue #50): characterization pin of the Medium facts for 1.000 seeds.

Spec refs: S4-BR-12; S4-AC-16, S4-AC-18; plan 6.1 (rule 1) and tasks S4-T0''.

This is a PIN, not a Red test: it passes from the start on `main` dd6a021. The hash was measured by
the orchestrator with Python 3.13.3 and the same procedure as the Easy one in
`test_facts_engine_medium.py` (seeds 0..999, SHA-256 of the cases serialized with
`model_dump_json` and joined by a newline). It must stay equal after every B4 task: it fails if
the Hard work changes a serialized field, a default or the order of the `rng` draws of Medium.
If the failure is intended, the hash is NOT updated by the developer: it is a decision of the
director.
"""

from __future__ import annotations

import hashlib

import pytest

from app.domain.catalogs import easy_v1
from app.domain.facts_engine import CaseFactsEngine
from app.domain.models import Level

SEEDS = range(1000)
# Sustituido el 12/12/2026, Issue #52, versión anterior (facts-engine-3, franja centrada).
MEDIUM_FACTS_SUPERSEDED_SHA256 = (
    "1efbbdd9f08672cc03ff6606355f74b43ebf0d4cdbcc91f1407bc92d3e7afe55"
)
# Fijado el 12/12/2026 (Issue #52) tras la auditoria con semillas reservadas 60000..60999.
MEDIUM_FACTS_SHA256 = "e7caa0539faac96d3c47636b7d959ee02154edc8b1e8e260768e51485adb2a7f"


@pytest.fixture(scope="module")
def medium_cases() -> list:
    engine = CaseFactsEngine(catalog=easy_v1)
    return [engine.generate(level=Level.MEDIUM, seed=seed) for seed in SEEDS]


def test_s4_ac18_the_facts_of_medium_for_1000_seeds_are_unchanged(medium_cases: list) -> None:
    payload = "\n".join(case.model_dump_json() for case in medium_cases)
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    assert digest == MEDIUM_FACTS_SHA256


def test_s4_ac18_medium_keeps_four_suspects_eight_evidence_items_and_its_versions(
    medium_cases: list,
) -> None:
    assert {case.level for case in medium_cases} == {Level.MEDIUM}
    assert {len(case.suspects) for case in medium_cases} == {4}
    assert {len(case.evidence) for case in medium_cases} == {8}
    assert {case.engine_version for case in medium_cases} == {"facts-engine-6"}
    assert {case.catalog_version for case in medium_cases} == {"medium-v1"}
    assert {e.directness for case in medium_cases for e in case.evidence} == {"direct"}
