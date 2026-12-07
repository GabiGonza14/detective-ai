"""Tests of the slice 1 evaluation harness (`evals/s1/run_eval.py`, tasks T15-T16, Issue #24).

No Ollama, no model, no network: the harness runs its `dry-run` with a scripted provider and
`OllamaApi` is replaced by a stub that fails the test if it is used. The harness is loaded
lazily from its path (it lives outside `backend/`), so a missing file fails each test on its own.

Traceability (plan section 13 / spec):
- seeds.json deterministic, 63 bits, proposal ........ test_t15_make_seeds_*
- all plan 13 artifacts ............................... test_t15_dry_run_produces_all_*
- per-case measurements, retries (AC-36 path) ......... test_t15_dry_run_measures_every_case
- AC-3 persisted facts = engine facts ................. test_ac3_persisted_facts_match_the_engine
- plan 5.1 / D10 seed isolation ....................... test_t15_*seed*
- fallback disabled, parameters, record mode .......... test_t15_config_*
- sanitized profile paths ............................. test_t15_user_profile_paths_are_sanitized
- RAM gate (>= 3.6 GB) and abort (< 1.0 GB) ........... test_t15_ram_*
- criteria PASS/FAIL/PENDING (NFR-6, NFR-9) ........... test_t16_*
- leak detector (AC-32, heuristic) .................... test_ac32_*
- check, timings, launcher ............................ test_t15_check_*, *_launcher_*
"""

from __future__ import annotations

import contextlib
import csv
import hashlib
import importlib
import importlib.util
import inspect
import io
import itertools
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import anyio
import psutil
import pytest

GB = 2**30
EVAL_DIR = Path(__file__).resolve().parents[3] / "evals" / "s1"
HARNESS_PATH = EVAL_DIR / "run_eval.py"
LAUNCHER_PATH = EVAL_DIR / "launch_eval.ps1"
README_PATH = EVAL_DIR / "README.md"
TAGS = [f"s{i:02d}" for i in range(1, 11)]
PLAN_13_FILES = [
    "config.json",
    "attempts.jsonl",
    "metrics.csv",
    "ram.csv",
    "leaks.json",
    "rubric.json",
    "summary.md",
    "SHA256SUMS.txt",
]
EXTRA_FILES = ["coherence.json", "isolation.json", "status.json", "criteria.json"]


# --------------------------------------------------------------------------- helpers
class _ForbiddenOllama:
    """Stands in for `OllamaApi`: any use means the harness reached for Ollama."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        raise AssertionError("the harness must not use Ollama in these tests")


def _fake_memory(gb: float) -> Callable[[], Any]:
    return lambda: SimpleNamespace(available=int(gb * GB), total=8 * GB)


def _fake_git() -> dict[str, Any]:
    return {"commit": "0" * 40, "branch": "test", "dirty": False}


def _apply_sandbox(mp: pytest.MonkeyPatch, harness: Any, home: Path, ram_gb: float) -> None:
    mp.setenv("USERPROFILE", str(home))
    mp.setenv("HOME", str(home))
    mp.setattr(harness, "git_info", _fake_git)
    mp.setattr(harness, "OllamaApi", _ForbiddenOllama)
    mp.setattr(psutil, "virtual_memory", _fake_memory(ram_gb))


def _sandbox(
    monkeypatch: pytest.MonkeyPatch, harness: Any, tmp_path: Path, ram_gb: float = 6.0
) -> tuple[Path, Path]:
    home = tmp_path / "home"
    home.mkdir()
    _apply_sandbox(monkeypatch, harness, home, ram_gb)
    seeds = home / "seeds.json"
    assert harness.main(["make-seeds", "--out", str(seeds)]) == 0
    return home, seeds


def _dry_args(home: Path, seeds: Path, run_id: str, *extra: str) -> list[str]:
    return [
        "dry-run",
        "--seeds-file",
        str(seeds),
        "--results-root",
        str(home / "results"),
        "--run-id",
        run_id,
        "--coherence-n",
        "20",
        *extra,
    ]


def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _metrics(run_dir: Path) -> list[dict[str, str]]:
    with (run_dir / "metrics.csv").open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _edit_metrics(run_dir: Path, edit: Callable[[list[dict[str, str]]], None]) -> None:
    path = run_dir / "metrics.csv"
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        fields = list(reader.fieldnames or [])
        rows = list(reader)
    edit(rows)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _verify_sums(run_dir: Path) -> None:
    lines = (run_dir / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
    listed = dict(line.split("  ", 1)[::-1] for line in lines)
    actual = {
        p.relative_to(run_dir).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in run_dir.rglob("*")
        if p.is_file() and p.name != "SHA256SUMS.txt"
    }
    assert listed == actual


# --------------------------------------------------------------------------- fixtures
@pytest.fixture(scope="module")
def harness() -> Iterator[Any]:
    spec = importlib.util.spec_from_file_location("s1_run_eval", HARNESS_PATH)
    assert spec is not None, "evals/s1/run_eval.py not found"
    assert spec.loader is not None, "evals/s1/run_eval.py not found"
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses with postponed annotations need it
    spec.loader.exec_module(module)
    # The module-scoped `dry_run` sandbox replaces `OllamaApi` by a guard; tests that talk to
    # a loopback fake server use the original class captured here.
    module.real_ollama_api = module.OllamaApi
    yield module
    sys.modules.pop(spec.name, None)


@pytest.fixture(scope="module")
def dry_run(harness: Any, tmp_path_factory: pytest.TempPathFactory) -> Iterator[SimpleNamespace]:
    home = tmp_path_factory.mktemp("s1eval") / "home"
    home.mkdir()
    mp = pytest.MonkeyPatch()
    _apply_sandbox(mp, harness, home, 6.0)
    try:
        seeds = home / "seeds.json"
        assert harness.main(["make-seeds", "--out", str(seeds)]) == 0
        console = io.StringIO()
        with contextlib.redirect_stdout(console):
            code = harness.main(_dry_args(home, seeds, "t1"))
        yield SimpleNamespace(
            code=code,
            home=home,
            seeds=seeds,
            run_dir=home / "results" / "t1",
            console=console.getvalue(),
            doc=_read(seeds),
        )
    finally:
        mp.undo()


def _finalizable_copy(dry_run: SimpleNamespace, tmp_path: Path) -> Path:
    """Copy of the dry-run results with a 1000/1000 coherence file (finalize tests)."""
    target = tmp_path / "fin"
    shutil.copytree(dry_run.run_dir, target)
    (target / "coherence.json").write_text(
        json.dumps({"total": 1000, "coherent": 1000, "failures": []}), encoding="utf-8"
    )
    return target


def _set_review(run_dir: Path, confirmed: dict[str, bool] | None = None) -> None:
    leaks = _read(run_dir / "leaks.json")
    for tag, case in leaks["cases"].items():
        case["confirmed"] = bool((confirmed or {}).get(tag, False))
    leaks["director_confirmation"]["review_complete"] = True
    (run_dir / "leaks.json").write_text(json.dumps(leaks), encoding="utf-8")


def _set_scores(run_dir: Path, scores: dict[int, dict[str, int | None]]) -> None:
    rubric = _read(run_dir / "rubric.json")
    for case in rubric["cases"]:
        if case["position"] in scores:
            case["scores"] = scores[case["position"]]
    (run_dir / "rubric.json").write_text(json.dumps(rubric), encoding="utf-8")


def _all_twos(positions: list[int]) -> dict[int, dict[str, int | None]]:
    return {p: {"C1": 2, "C2": 2, "C3": 2, "C4": 2} for p in positions}


def _finalize(harness: Any, run_dir: Path) -> dict[str, Any]:
    assert harness.main(["finalize", "--run-dir", str(run_dir)]) == 0
    return _read(run_dir / "criteria.json")


# --------------------------------------------------------------------------- seeds
def _top_63_bits(label: str) -> int:
    digest = int.from_bytes(hashlib.sha256(label.encode("utf-8")).digest(), "big")
    return digest >> (256 - 63)


def test_t15_make_seeds_is_deterministic_and_63_bits(harness: Any, tmp_path: Path) -> None:
    first, second = tmp_path / "a.json", tmp_path / "b.json"
    assert harness.main(["make-seeds", "--out", str(first)]) == 0
    assert harness.main(["make-seeds", "--out", str(second)]) == 0
    assert first.read_bytes() == second.read_bytes()
    doc = _read(first)
    assert doc["label"] == "detective-ai/S1/NFR-6"
    assert doc["rubric_positions"] == [1, 3, 5, 7, 9]
    assert doc["reserves"] == [2, 4, 6, 8, 10]
    assert doc["status"] == "approved-by-director"
    assert doc["method"]
    assert [s["tag"] for s in doc["seeds"]] == TAGS
    values = [s["engine_seed"] for s in doc["seeds"]] + [s["narrative_seed"] for s in doc["seeds"]]
    assert len(set(values)) == 20
    assert all(0 <= v < 2**63 for v in values)
    for i, seed in enumerate(doc["seeds"]):
        assert seed["engine_seed"] == _top_63_bits(f"detective-ai/S1/NFR-6/{i}")
        assert seed["narrative_seed"] == _top_63_bits(f"detective-ai/S1/NFR-6/narrative/{i}")


def test_t15_make_seeds_refuses_to_overwrite_without_force(harness: Any, tmp_path: Path) -> None:
    target = tmp_path / "seeds.json"
    assert harness.main(["make-seeds", "--out", str(target)]) == 0
    before = target.read_bytes()
    assert harness.main(["make-seeds", "--out", str(target)]) == harness.EXIT_USAGE
    assert target.read_bytes() == before
    assert harness.main(["make-seeds", "--out", str(target), "--force"]) == 0


def test_t15_readme_documents_the_formula_and_that_results_are_not_added_to_git() -> None:
    text = README_PATH.read_text(encoding="utf-8")
    assert '"big") >> (256 - 63)' in text
    assert "utf-8" in text
    assert "T15-probe" in text
    assert "--probe-index" in text
    assert "no se añade automáticamente" in text
    assert "2^-63" in text


# --------------------------------------------------------------------------- probe seeds
def _seeds_doc(harness: Any, tmp_path: Path) -> dict[str, Any]:
    target = tmp_path / "seeds.json"
    assert harness.main(["make-seeds", "--out", str(target)]) == 0
    return _read(target)


def _values(items: list[dict[str, Any]], key: str) -> list[int]:
    return [item[key] for item in items]


def test_t15_probe_seeds_follow_the_documented_formula(harness: Any, tmp_path: Path) -> None:
    doc = _seeds_doc(harness, tmp_path)
    assert [p["tag"] for p in doc["probes"]] == ["p01", "p02", "p03", "p04"]
    assert doc["probe_label"] == "detective-ai/S1/T15-probe"
    assert doc["probe_narrative_label"] == "detective-ai/S1/T15-probe/narrative"
    assert "256 - 63" in doc["formula"]
    assert "utf-8" in doc["formula"]
    for i, probe in enumerate(doc["probes"]):
        assert probe["engine_seed"] == _top_63_bits(f"detective-ai/S1/T15-probe/{i}")
        assert probe["narrative_seed"] == _top_63_bits(f"detective-ai/S1/T15-probe/narrative/{i}")


def test_t15_seed_sets_are_reproducible_unique_separated_and_in_range(
    harness: Any, tmp_path: Path
) -> None:
    (tmp_path / "a").mkdir()
    first = _seeds_doc(harness, tmp_path / "a")
    second = _seeds_doc(harness, tmp_path)
    assert first == second  # two runs, identical
    official, probes = second["seeds"], second["probes"]
    engine = _values(official, "engine_seed") + _values(probes, "engine_seed")
    narrative = _values(official, "narrative_seed") + _values(probes, "narrative_seed")
    everything = engine + narrative
    assert len(everything) == len(set(everything)) == 28  # no duplicates anywhere
    assert not set(engine) & set(narrative)  # engine and narrative never share a value
    official_values = set(_values(official, "engine_seed") + _values(official, "narrative_seed"))
    probe_values = set(_values(probes, "engine_seed") + _values(probes, "narrative_seed"))
    assert not official_values & probe_values  # no probe among the official seeds
    assert all(0 <= v < 2**63 for v in everything)


def test_t15_smoke_and_cut_use_probe_indexes_never_official_seeds(harness: Any) -> None:
    parser = harness.build_parser()
    assert parser.parse_args(["smoke"]).probe_index == 1
    assert parser.parse_args(["cut"]).probe_index == 2
    assert not hasattr(parser.parse_args(["smoke"]), "seed_index")


def test_t15_verify_seeds_passes_and_never_prints_a_value(
    harness: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    doc = _seeds_doc(harness, tmp_path)
    assert harness.main(["verify-seeds", "--seeds-file", str(tmp_path / "seeds.json")]) == 0
    out = capsys.readouterr().out
    assert "VERIFY-SEEDS OK" in out
    assert "FAIL" not in out
    assert "db_path_separate_from_normal_db" in out
    for item in [*doc["seeds"], *doc["probes"]]:
        assert str(item["engine_seed"]) not in out
        assert str(item["narrative_seed"]) not in out


def _probe_equals_official(d: dict[str, Any]) -> None:
    d["probes"][0]["engine_seed"] = d["seeds"][1]["engine_seed"]


def _narrative_equals_engine(d: dict[str, Any]) -> None:
    d["probes"][0]["narrative_seed"] = d["probes"][0]["engine_seed"]


def _out_of_range(d: dict[str, Any]) -> None:
    d["seeds"][0]["engine_seed"] = 2**63


def _off_formula(d: dict[str, Any]) -> None:
    d["seeds"][2]["engine_seed"] += 1


def _too_few_probes(d: dict[str, Any]) -> None:
    d["probes"] = d["probes"][:3]


@pytest.mark.parametrize(
    ("tamper", "failing"),
    [
        (_probe_equals_official, "no_duplicates"),
        (_narrative_equals_engine, "no_duplicates"),
        (_out_of_range, "in_range_63_bits"),
        (_off_formula, "matches_formula"),
        (_too_few_probes, "counts"),
    ],
)
def test_t15_verify_seeds_fails_on_tampering(
    harness: Any,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    tamper: Callable[[dict[str, Any]], Any],
    failing: str,
) -> None:
    doc = _seeds_doc(harness, tmp_path)
    tamper(doc)
    (tmp_path / "seeds.json").write_text(json.dumps(doc), encoding="utf-8")
    code = harness.main(["verify-seeds", "--seeds-file", str(tmp_path / "seeds.json")])
    out = capsys.readouterr().out
    assert code != 0
    assert f"FAIL {failing}" in out


def test_t15_execution_refuses_tampered_seeds_before_any_ollama_call(
    harness: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    home, seeds = _sandbox(monkeypatch, harness, tmp_path)
    doc = _read(seeds)
    doc["probes"][0]["engine_seed"] = doc["seeds"][0]["engine_seed"]
    seeds.write_text(json.dumps(doc), encoding="utf-8")
    args = ["smoke", "--seeds-file", str(seeds), "--results-root", str(home / "r")]
    assert harness.main(args) == harness.EXIT_USAGE


def test_t15_harness_database_is_not_the_normal_one(harness: Any) -> None:
    assert harness.db_path_is_separate() is True


# --------------------------------------------------------------------------- dry-run
def test_t15_dry_run_produces_all_plan_13_artifacts(dry_run: SimpleNamespace) -> None:
    assert dry_run.code == 0
    run_dir = dry_run.run_dir
    for name in PLAN_13_FILES + EXTRA_FILES:
        assert (run_dir / name).is_file(), name
    for tag in TAGS:
        assert (run_dir / "cases" / f"{tag}.public.json").is_file(), tag
        assert (run_dir / "cases" / f"{tag}.canonical.json").is_file(), tag
    assert list((run_dir / "record").glob("*.json"))
    assert _read(run_dir / "rubric.json")["positions"] == [1, 3, 5, 7, 9]
    assert _read(run_dir / "leaks.json")["director_confirmation"]["review_complete"] is False
    _verify_sums(run_dir)


def test_t15_dry_run_measures_every_case(dry_run: SimpleNamespace) -> None:
    rows = _metrics(dry_run.run_dir)
    assert [r["tag"] for r in rows] == TAGS
    for row in rows:
        assert row["ok"] == "true"
        assert row["origin"] == "llm"
        assert row["persisted_ok"] == "true"
        assert row["within_deadline"] == "true"
        assert float(row["e2e_s"]) <= 300
        assert row["total_duration_s"]
        assert row["load_duration_s"]
        assert row["eval_count"]
    first_valid = {r["tag"] for r in rows if r["first_attempt_valid"] == "true"}
    assert first_valid == set(TAGS) - {"s03"}  # position 3 is scripted to need a retry
    retried = next(r for r in rows if r["tag"] == "s03")
    assert retried["attempts"] == "2"
    assert retried["valid_after_retries"] == "true"
    assert "N-1:schema" in retried["validation_codes"]


def test_t15_dry_run_attempts_keep_request_messages_and_raw_response(
    dry_run: SimpleNamespace,
) -> None:
    lines = (dry_run.run_dir / "attempts.jsonl").read_text(encoding="utf-8").splitlines()
    attempts = [json.loads(line) for line in lines]
    assert len(attempts) == 11  # 10 cases + 1 retry
    for item in attempts:
        assert item["request"]["prompt_version"] == "case_narrate.v3"
        assert "evidence" not in item["request"]
        assert "evidence" not in item["request"]["limits"]
        assert item["raw_response"] is not None
        assert item["latency_s"] >= 0
        assert item["record"]
        assert item["record"][0]["messages"][0]["role"] == "user"
        assert item["record"][0]["response"] == item["raw_response"]
        assert "valid" in item
        assert "validation_codes" in item
        assert "meta" in item


# D19 (T15-D19, AC-38). ASSUMED API of the harness, to be implemented by the developer:
#   evidence_integrity(case, public) -> bool
#       `public` as in `_public_from_base`; True only if the evidence texts equal
#       `[fact.base_text for fact in case.evidence]` exactly (same order, once each).
#   evidence_in_messages(case, messages) -> list[str]
#       keys of the evidences whose `base_text` appears in any message `content`.
#   metrics.csv columns `evidence_integrity_ok` and `request_evidence_free` ("true"/"false").
def test_d19_ac38_dry_run_reports_exact_evidence_integrity_for_every_case(
    dry_run: SimpleNamespace,
) -> None:
    rows = _metrics(dry_run.run_dir)
    assert [r["evidence_integrity_ok"] for r in rows] == ["true"] * len(TAGS)
    assert [r["request_evidence_free"] for r in rows] == ["true"] * len(TAGS)


def test_d19_ac38_dry_run_recorded_messages_carry_no_evidence_base_text(
    dry_run: SimpleNamespace,
) -> None:
    texts: list[str] = []
    for entry in dry_run.doc["seeds"]:
        case = _read(dry_run.run_dir / "cases" / f"{entry['tag']}.canonical.json")["case"]
        texts += [fact["base_text"] for fact in case["evidence"]]
    assert texts
    lines = (dry_run.run_dir / "attempts.jsonl").read_text(encoding="utf-8").splitlines()
    for line in lines:
        item = json.loads(line)
        messages = json.dumps(item["record"], ensure_ascii=False)
        request = json.dumps(item["request"], ensure_ascii=False)
        assert not [t for t in texts if t in messages or t in request]


def test_d19_ac38_integrity_passes_for_the_canonical_evidence_texts(harness: Any) -> None:
    case = _engine_case(0)
    assert harness.evidence_integrity(case, _public_from_base(harness, case)) is True


def test_d19_ac38_integrity_fails_when_one_evidence_text_is_altered(harness: Any) -> None:
    case = _engine_case(0)
    for index in range(len(case.evidence)):
        public = _public_from_base(harness, case)
        public["evidence"][index]["text"] += " ya"
        assert harness.evidence_integrity(case, public) is False, index


def test_d19_ac38_integrity_fails_when_evidences_are_missing_duplicated_or_reordered(
    harness: Any,
) -> None:
    case = _engine_case(0)
    base = _public_from_base(harness, case)
    missing = {**base, "evidence": base["evidence"][:-1]}
    duplicated = {**base, "evidence": [*base["evidence"], base["evidence"][0]]}
    first, second, *rest = base["evidence"]
    swapped = {**base, "evidence": [second, first, *rest]}
    for public in (missing, duplicated, swapped):
        assert harness.evidence_integrity(case, public) is False


def test_d19_ac38_integrity_fails_when_the_same_text_is_published_in_another_place(
    harness: Any,
) -> None:
    """Plan 13.1: the (place, text) pair must match, not only the text."""
    case = _engine_case(0)
    names = [loc.name for loc in case.locations]
    for index, fact in enumerate(case.evidence):
        public = _public_from_base(harness, case)
        right = _place_name(case, fact)
        public["evidence"][index]["location"] = next(n for n in names if n != right)
        assert harness.evidence_integrity(case, public) is False, index


def test_d19_ac38_integrity_fails_with_an_unknown_or_missing_place(harness: Any) -> None:
    case = _engine_case(0)
    unknown = _public_from_base(harness, case)
    unknown["evidence"][0]["location"] = "Lugar inexistente"
    missing = _public_from_base(harness, case)
    del missing["evidence"][0]["location"]
    assert harness.evidence_integrity(case, unknown) is False
    assert harness.evidence_integrity(case, missing) is False


def test_d19_ac38_integrity_fails_when_two_evidences_swap_their_places(harness: Any) -> None:
    case = _engine_case(0)
    public = _public_from_base(harness, case)
    pairs = [(i, e["location"]) for i, e in enumerate(public["evidence"])]
    (i, place_i), (j, place_j) = next(
        (a, b) for a in pairs for b in pairs if a[1] != b[1] and a[0] < b[0]
    )
    public["evidence"][i]["location"], public["evidence"][j]["location"] = place_j, place_i
    assert harness.evidence_integrity(case, public) is False


# D19 (T16): the two checks must also be additional verifications of the run. ASSUMED ids in
# `criteria.json["extra"]`: `evidence_integrity` and `request_evidence_free`.
EVIDENCE_EXTRA_IDS = ("evidence_integrity", "request_evidence_free")


def test_d19_ac38_dry_run_criteria_json_lists_both_checks_as_pass(
    dry_run: SimpleNamespace,
) -> None:
    extra = _read(dry_run.run_dir / "criteria.json")["extra"]
    for identifier in EVIDENCE_EXTRA_IDS:
        assert identifier in extra, identifier
        assert extra[identifier]["id"] == identifier
        assert extra[identifier]["status"] == "PASS", identifier
        assert extra[identifier]["description"]


def test_d19_ac38_dry_run_summary_shows_both_checks_in_the_additional_verifications(
    dry_run: SimpleNamespace,
) -> None:
    extra = _read(dry_run.run_dir / "criteria.json")["extra"]
    summary = (dry_run.run_dir / "summary.md").read_text(encoding="utf-8")
    section = summary.split("## Verificaciones adicionales", 1)[1].split("\n## ", 1)[0]
    for identifier in EVIDENCE_EXTRA_IDS:
        assert f"| {extra[identifier]['description']} | PASS |" in section, identifier


def _rows_for_extra(**overrides: Any) -> list[dict[str, Any]]:
    rows = [
        {
            "ok": True,
            "within_deadline": True,
            "persisted_ok": True,
            "origin": "llm",
            "evidence_integrity_ok": True,
            "request_evidence_free": True,
        }
        for _ in TAGS
    ]
    for position, values in overrides.items():
        rows[int(position)].update(values)
    return rows


def _extra(harness: Any, rows: list[dict[str, Any]]) -> dict[str, Any]:
    config = {"dry_run": True, "fallback_enabled": False}
    return harness._extra_checks(config, {}, rows, {"ok": True})


def test_d19_ac38_extra_checks_pass_only_with_integrity_and_clean_requests_in_10_of_10(
    harness: Any,
) -> None:
    extra = _extra(harness, _rows_for_extra())
    assert [extra[i]["status"] for i in EVIDENCE_EXTRA_IDS] == ["PASS", "PASS"]


def test_d19_ac38_extra_checks_fail_when_a_single_case_breaks_the_integrity(
    harness: Any,
) -> None:
    extra = _extra(harness, _rows_for_extra(**{"4": {"evidence_integrity_ok": False}}))
    assert extra["evidence_integrity"]["status"] == "FAIL"
    assert extra["request_evidence_free"]["status"] == "PASS"


def test_d19_ac38_extra_checks_fail_when_a_single_request_carried_evidence(
    harness: Any,
) -> None:
    extra = _extra(harness, _rows_for_extra(**{"7": {"request_evidence_free": False}}))
    assert extra["request_evidence_free"]["status"] == "FAIL"
    assert extra["evidence_integrity"]["status"] == "PASS"


# Director criterion "solo completados" (D19): integrity is computed only over the completed
# cases (`ok`), like `ac3` and `origin`; `request_evidence_free` stays over ALL the cases.
# The count over completed cases is shown as `n/n` in the description (the director's example;
# `ac3` and `origin` show no count today, so this format is new and needs his confirmation).
FAILED_CASE = {
    "ok": False,
    "persisted_ok": False,
    "origin": None,
    "evidence_integrity_ok": False,
}


def test_d19_ac38_integrity_ignores_failed_cases_when_every_completed_one_complies(
    harness: Any,
) -> None:
    extra = _extra(harness, _rows_for_extra(**{"9": FAILED_CASE}))
    assert extra["evidence_integrity"]["status"] == "PASS"
    assert "9/9" in extra["evidence_integrity"]["description"]


def test_d19_ac38_integrity_count_over_all_completed_cases_is_10_of_10(harness: Any) -> None:
    extra = _extra(harness, _rows_for_extra())
    assert "10/10" in extra["evidence_integrity"]["description"]


def test_d19_ac38_integrity_fails_when_a_completed_case_does_not_comply(harness: Any) -> None:
    rows = _rows_for_extra(**{"9": FAILED_CASE, "2": {"evidence_integrity_ok": False}})
    extra = _extra(harness, rows)
    assert extra["evidence_integrity"]["status"] == "FAIL"
    assert "8/9" in extra["evidence_integrity"]["description"]


def test_d19_ac38_request_evidence_free_still_covers_the_failed_cases(harness: Any) -> None:
    rows = _rows_for_extra(**{"9": {**FAILED_CASE, "request_evidence_free": False}})
    extra = _extra(harness, rows)
    assert extra["request_evidence_free"]["status"] == "FAIL"
    assert extra["evidence_integrity"]["status"] == "PASS"  # failed case ignored here


def test_d19_ac38_request_evidence_free_passes_with_clean_failed_cases(harness: Any) -> None:
    extra = _extra(harness, _rows_for_extra(**{"9": FAILED_CASE}))
    assert extra["request_evidence_free"]["status"] == "PASS"


def test_d19_ac38_without_completed_cases_integrity_behaves_like_ac3_and_origin(
    harness: Any,
) -> None:
    """Today `ac3` and `origin` are `bool(done) and ...`: with no completed case they FAIL."""
    rows = [{**_rows_for_extra()[0], **FAILED_CASE} for _ in TAGS]
    extra = _extra(harness, rows)
    assert extra["ac3"]["status"] == extra["origin"]["status"] == "FAIL"
    assert extra["evidence_integrity"]["status"] == "FAIL"
    assert extra["request_evidence_free"]["status"] == "PASS"  # all requests were clean


def test_d19_ac38_build_row_requires_request_evidence_free_explicitly(harness: Any) -> None:
    """No default: a caller that forgets the check must fail, not silently report 'free'."""
    parameter = inspect.signature(harness.build_row).parameters["request_evidence_free"]
    assert parameter.default is inspect.Parameter.empty


def test_d19_ac38_a_request_message_with_an_evidence_text_is_detected(harness: Any) -> None:
    case = _engine_case(0)
    clean = [{"role": "user", "content": "Texto sin evidencias del caso."}]
    dirty = [{"role": "user", "content": f"Datos: {case.evidence[2].base_text}"}]
    assert harness.evidence_in_messages(case, clean) == []
    assert harness.evidence_in_messages(case, dirty) == [case.evidence[2].key]


def test_ac3_persisted_facts_match_the_engine(dry_run: SimpleNamespace) -> None:
    facts_engine = importlib.import_module("app.domain.facts_engine")
    easy = importlib.import_module("app.domain.catalogs.easy_v1")
    models = importlib.import_module("app.domain.models")
    engine = facts_engine.CaseFactsEngine(catalog=easy)
    for entry in dry_run.doc["seeds"]:
        canonical = _read(dry_run.run_dir / "cases" / f"{entry['tag']}.canonical.json")
        expected = engine.generate(level=models.Level.EASY, seed=entry["engine_seed"])
        assert canonical["case"] == expected.model_dump(mode="json")
        assert canonical["persistence_checks"]
        assert all(canonical["persistence_checks"].values())


def test_t15_dry_run_rejects_a_non_empty_results_folder(
    harness: Any, dry_run: SimpleNamespace
) -> None:
    code = harness.main(_dry_args(dry_run.home, dry_run.seeds, "t1"))
    assert code == harness.EXIT_USAGE


def test_t15_dry_run_console_is_ascii_and_never_prints_a_seed(dry_run: SimpleNamespace) -> None:
    assert dry_run.console.isascii()
    assert "Traceback" not in dry_run.console
    for entry in dry_run.doc["seeds"]:
        assert str(entry["engine_seed"]) not in dry_run.console
        assert str(entry["narrative_seed"]) not in dry_run.console


# --------------------------------------------------------------------------- seed isolation
def test_t15_engine_seed_is_absent_from_every_artifact_but_canonical(
    dry_run: SimpleNamespace,
) -> None:
    run_dir = dry_run.run_dir
    for path in run_dir.rglob("*"):
        if not path.is_file() or path.suffix == ".sqlite3":
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for entry in dry_run.doc["seeds"]:
            if path.name == f"{entry['tag']}.canonical.json":
                assert str(entry["engine_seed"]) in text  # positive control
            else:
                assert str(entry["engine_seed"]) not in text, path.name
    assert _read(run_dir / "isolation.json")["ok"] is True


def test_t15_narrative_seed_appears_only_as_options_seed(dry_run: SimpleNamespace) -> None:
    run_dir = dry_run.run_dir
    by_tag = {e["tag"]: e["narrative_seed"] for e in dry_run.doc["seeds"]}
    lines = (run_dir / "attempts.jsonl").read_text(encoding="utf-8").splitlines()
    for line in lines:
        item = json.loads(line)
        base = by_tag[item["seed_index"]]
        assert item["options_seed"] == base + item["attempt"] - 1
        item.pop("options_seed")
        text = json.dumps(item, ensure_ascii=False)
        assert all(str(base + k) not in text for k in range(3))
    for path in [*run_dir.glob("record/*.json"), *run_dir.glob("cases/*.public.json")]:
        text = path.read_text(encoding="utf-8")
        assert all(str(v) not in text for v in by_tag.values()), path.name
    assert _read(run_dir / "isolation.json")["options_seed_ok"] is True


def test_t15_isolation_check_flags_a_leaked_engine_seed(harness: Any, tmp_path: Path) -> None:
    seeds = tmp_path / "seeds.json"
    assert harness.main(["make-seeds", "--out", str(seeds)]) == 0
    entries = harness.load_seeds(seeds)
    run_dir = tmp_path / "run"
    (run_dir / "record").mkdir(parents=True)
    (run_dir / "cases").mkdir()
    leaked = entries[0].engine_seed
    body = {"messages": [{"role": "user", "content": f"seed {leaked}"}]}
    (run_dir / "record" / "x.json").write_text(json.dumps(body), encoding="utf-8")
    (run_dir / "cases" / "s01.canonical.json").write_text(str(leaked), encoding="utf-8")
    report = harness.check_isolation(run_dir, entries)
    assert report["ok"] is False
    assert report["violations"] == [{"file": "record/x.json", "case": "s01", "kind": "engine_seed"}]


def test_t15_isolation_check_allows_the_narrative_seed_only_in_options(
    harness: Any, tmp_path: Path
) -> None:
    seeds = tmp_path / "seeds.json"
    assert harness.main(["make-seeds", "--out", str(seeds)]) == 0
    entries = harness.load_seeds(seeds)
    narrative = entries[0].narrative_seed
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    good = {"seed_index": "s01", "options_seed": narrative + 1, "request": {"x": 1}}
    (run_dir / "attempts.jsonl").write_text(json.dumps(good) + "\n", encoding="utf-8")
    assert harness.check_isolation(run_dir, entries)["ok"] is True
    bad = {"seed_index": "s01", "options_seed": narrative, "request": {"x": str(narrative)}}
    (run_dir / "attempts.jsonl").write_text(json.dumps(bad) + "\n", encoding="utf-8")
    report = harness.check_isolation(run_dir, entries)
    assert report["ok"] is False
    assert report["violations"][0]["kind"] == "narrative_seed"
    wrong = {"seed_index": "s01", "options_seed": narrative + 7, "request": {}}
    (run_dir / "attempts.jsonl").write_text(json.dumps(wrong) + "\n", encoding="utf-8")
    assert harness.check_isolation(run_dir, entries)["options_seed_ok"] is False


# --------------------------------------------------------------------------- config
def test_t15_config_records_disabled_fallback_parameters_and_record_mode(
    harness: Any, dry_run: SimpleNamespace
) -> None:
    config = _read(dry_run.run_dir / "config.json")
    assert config["fallback_enabled"] is False
    assert config["mode"] == "dry-run"
    assert config["dry_run"] is True
    assert config["policy"]["DEADLINE_S"] == 300
    assert config["policy"]["MAX_ATTEMPTS"] == 3
    assert config["policy"]["RESERVE_S"] == 5
    assert config["policy"]["QUIESCE_S"] == 5
    assert config["policy"]["MIN_ATTEMPT_S"] == 60
    assert config["options"]["num_ctx"] == 4096
    assert config["options"]["temperature"] == 0.7
    assert config["options"]["num_predict"] == 1500
    assert config["options"]["keep_alive"] == "2m"
    assert config["model"]["name"] == "qwen2.5:3b"
    assert config["git"] == _fake_git()
    assert config["versions"]["prompt"] == "case_narrate.v3"
    prompt = EVAL_DIR.parents[1] / "backend" / "gateway" / "prompts" / "case_narrate.v3.md"
    assert config["versions"]["prompt_sha256"] == hashlib.sha256(prompt.read_bytes()).hexdigest()
    assert config["versions"]["engine"]
    assert config["versions"]["catalog"]
    assert config["record_mode"]["only_this_run"] is True
    assert config["record_mode"]["GATEWAY_RECORD_DIR"].endswith("record")
    assert config["seeds"]["values_in_this_file"] is False
    assert config["seeds"]["status"] == "approved-by-director"


def test_t15_user_profile_paths_are_sanitized(dry_run: SimpleNamespace) -> None:
    home = str(dry_run.home)
    needles = {home, home.replace("\\", "/"), home.replace("\\", "\\\\")}
    for path in dry_run.run_dir.rglob("*"):
        if not path.is_file() or path.suffix == ".sqlite3":
            continue
        text = path.read_text(encoding="utf-8", errors="replace").lower()
        assert all(n.lower() not in text for n in needles), path.name
    config = _read(dry_run.run_dir / "config.json")
    assert config["paths"]["results_dir"].startswith("~")
    assert config["paths"]["db_path"].startswith("~")


# --------------------------------------------------------------------------- RAM gate and abort
@pytest.mark.parametrize("mode", ["smoke", "cut", "run"])
def test_t15_ram_gate_blocks_before_any_ollama_call(
    harness: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, mode: str
) -> None:
    home, seeds = _sandbox(monkeypatch, harness, tmp_path, ram_gb=2.0)
    code = harness.main(
        [
            mode,
            "--seeds-file",
            str(seeds),
            "--results-root",
            str(home / "results"),
            "--run-id",
            "gate",
        ]
    )
    assert code == harness.EXIT_RAM_GATE  # _ForbiddenOllama would have raised otherwise
    run_dir = home / "results" / "gate"
    assert _read(run_dir / "status.json")["state"] == "RAM_GATE_BLOCKED"
    assert not (run_dir / "metrics.csv").exists()
    assert not (run_dir / "record").exists()


def test_t15_ram_abort_before_the_first_case_keeps_every_artifact(
    harness: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    home, seeds = _sandbox(monkeypatch, harness, tmp_path, ram_gb=0.5)
    code = harness.main(_dry_args(home, seeds, "abort", "--coherence-n", "5"))
    assert code == harness.EXIT_RAM_ABORT
    run_dir = home / "results" / "abort"
    assert _read(run_dir / "status.json")["state"] == "ABORTED_RAM"
    for name in PLAN_13_FILES:
        assert (run_dir / name).is_file(), name
    assert _metrics(run_dir) == []
    _verify_sums(run_dir)


def test_t15_ram_abort_midway_leaves_partial_results(
    harness: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    home, seeds = _sandbox(monkeypatch, harness, tmp_path)
    counter = itertools.count()
    lock = threading.Lock()

    def shrinking_memory() -> Any:
        with lock:
            calls = next(counter)
        return SimpleNamespace(available=int((6.0 if calls < 8 else 0.5) * GB), total=8 * GB)

    monkeypatch.setattr(psutil, "virtual_memory", shrinking_memory)
    code = harness.main(_dry_args(home, seeds, "midway", "--coherence-n", "5"))
    assert code == harness.EXIT_RAM_ABORT
    run_dir = home / "results" / "midway"
    rows = _metrics(run_dir)
    assert 1 <= len(rows) < 10
    assert _read(run_dir / "status.json")["state"] == "ABORTED_RAM"
    completed = [r for r in rows if r["ok"] == "true"]
    assert completed  # at least one case finished before the abort
    assert len(list((run_dir / "cases").glob("*.public.json"))) == len(completed)
    _verify_sums(run_dir)


# --------------------------------------------------------------------------- finalize (T16)
def test_t16_finalize_passes_when_every_nfr6_criterion_is_met(
    harness: Any, dry_run: SimpleNamespace, tmp_path: Path
) -> None:
    run_dir = _finalizable_copy(dry_run, tmp_path)
    _set_review(run_dir)
    _set_scores(run_dir, _all_twos([1, 3, 5, 7, 9]))
    result = _finalize(harness, run_dir)
    statuses = {cid: item["status"] for cid, item in result["criteria"].items()}
    assert statuses == dict.fromkeys(
        [
            "coherence",
            "first_attempt",
            "with_retries",
            "median_latency",
            "ram_min",
            "leaks",
            "rubric",
        ],
        "PASS",
    )
    assert result["criteria"]["first_attempt"]["value"] == "9/10"
    assert result["criteria"]["rubric"]["value"] == "2.00"
    assert result["verdict"].startswith("TODOS LOS CRITERIOS PASAN")
    assert result["extra"]["fallback"]["status"] == "PASS"
    assert result["extra"]["isolation"]["status"] == "PASS"
    summary = (run_dir / "summary.md").read_text(encoding="utf-8")
    assert "PASS" in summary
    assert "DRY-RUN" in summary
    _verify_sums(run_dir)


def test_t16_finalize_fails_on_a_zero_in_c1_even_with_a_high_mean(
    harness: Any, dry_run: SimpleNamespace, tmp_path: Path
) -> None:
    run_dir = _finalizable_copy(dry_run, tmp_path)
    _set_review(run_dir)
    scores = _all_twos([1, 3, 5, 7, 9])
    scores[5]["C1"] = 0
    _set_scores(run_dir, scores)
    result = _finalize(harness, run_dir)
    assert result["rubric"]["mean"] == pytest.approx(1.9)
    assert result["criteria"]["rubric"]["status"] == "FAIL"
    assert result["verdict"].startswith("NO CONFIRMADO")


def test_t16_finalize_fails_below_the_rubric_mean(
    harness: Any, dry_run: SimpleNamespace, tmp_path: Path
) -> None:
    run_dir = _finalizable_copy(dry_run, tmp_path)
    _set_review(run_dir)
    _set_scores(run_dir, dict.fromkeys([1, 3, 5, 7, 9], {"C1": 1, "C2": 1, "C3": 1, "C4": 1}))
    result = _finalize(harness, run_dir)
    assert result["criteria"]["rubric"]["status"] == "FAIL"


def test_t16_finalize_fails_on_a_confirmed_leak(
    harness: Any, dry_run: SimpleNamespace, tmp_path: Path
) -> None:
    run_dir = _finalizable_copy(dry_run, tmp_path)
    _set_review(run_dir, {"s02": True})
    _set_scores(run_dir, _all_twos([1, 3, 5, 7, 9]))
    result = _finalize(harness, run_dir)
    assert result["criteria"]["leaks"]["status"] == "FAIL"
    assert result["criteria"]["leaks"]["value"] == "1/10"


def test_t16_finalize_is_pending_until_the_director_reviews(
    harness: Any, dry_run: SimpleNamespace, tmp_path: Path
) -> None:
    run_dir = _finalizable_copy(dry_run, tmp_path)
    result = _finalize(harness, run_dir)
    assert result["criteria"]["leaks"]["status"] == "PENDING"
    assert result["criteria"]["rubric"]["status"] == "PENDING"
    assert result["verdict"].startswith("PENDIENTE")


def test_t16_finalize_treats_unresolved_candidates_as_pending(
    harness: Any, dry_run: SimpleNamespace, tmp_path: Path
) -> None:
    run_dir = _finalizable_copy(dry_run, tmp_path)
    leaks = _read(run_dir / "leaks.json")
    leaks["cases"]["s04"].update(candidate_count=2, confirmed=None)
    leaks["director_confirmation"]["review_complete"] = True
    (run_dir / "leaks.json").write_text(json.dumps(leaks), encoding="utf-8")
    assert _finalize(harness, run_dir)["criteria"]["leaks"]["status"] == "PENDING"


@pytest.mark.parametrize(
    ("invalid", "expected_effective", "expected_subs"),
    [
        (["s03"], [1, 2, 5, 7, 9], [{"position": 3, "reserve": 2}]),
        (["s03", "s02"], [1, 4, 5, 7, 9], [{"position": 3, "reserve": 4}]),
    ],
)
def test_t16_reserve_replaces_only_an_invalid_selected_case(
    harness: Any,
    dry_run: SimpleNamespace,
    tmp_path: Path,
    invalid: list[str],
    expected_effective: list[int],
    expected_subs: list[dict[str, int]],
) -> None:
    run_dir = _finalizable_copy(dry_run, tmp_path)

    def invalidate(rows: list[dict[str, str]]) -> None:
        for row in rows:
            if row["tag"] in invalid:
                row["valid_after_retries"] = "false"

    _edit_metrics(run_dir, invalidate)
    _set_review(run_dir)
    # a score on the replaced position must be ignored; the reserve needs its own scores
    _set_scores(run_dir, _all_twos([p for p in expected_effective if p != 5]))
    pending = _finalize(harness, run_dir)
    assert pending["rubric"]["effective"] == expected_effective
    assert pending["rubric"]["substitutions"] == expected_subs
    assert pending["criteria"]["rubric"]["status"] == "PENDING"  # position 5 unscored
    _set_scores(run_dir, _all_twos(expected_effective))
    assert _finalize(harness, run_dir)["criteria"]["rubric"]["status"] == "PASS"


def test_t16_rubric_fails_when_no_reserve_can_replace_an_invalid_case(
    harness: Any, dry_run: SimpleNamespace, tmp_path: Path
) -> None:
    run_dir = _finalizable_copy(dry_run, tmp_path)

    def invalidate_all_but_selected(rows: list[dict[str, str]]) -> None:
        for row in rows:
            if row["role"] == "reserve" or row["tag"] == "s01":
                row["valid_after_retries"] = "false"

    _edit_metrics(run_dir, invalidate_all_but_selected)
    _set_review(run_dir)
    result = _finalize(harness, run_dir)
    assert result["criteria"]["rubric"]["status"] == "FAIL"
    assert None in result["rubric"]["effective"]


def _ram_dip(run_dir: Path) -> None:
    with (run_dir / "ram.csv").open("a", encoding="utf-8", newline="\n") as handle:
        handle.write("99.0,2026-12-06T00:00:00+00:00,0.800,s05\n")


def _coherence_gap(run_dir: Path) -> None:
    body = {"total": 1000, "coherent": 999, "failures": [{"seed": 7, "codes": ["x"]}]}
    (run_dir / "coherence.json").write_text(json.dumps(body), encoding="utf-8")


def _slow(run_dir: Path) -> None:
    _edit_metrics(run_dir, lambda rows: [r.update(e2e_s="200.0") for r in rows])


def _few_first_attempts(run_dir: Path) -> None:
    _edit_metrics(run_dir, lambda rows: [r.update(first_attempt_valid="false") for r in rows[:4]])


def _few_valid(run_dir: Path) -> None:
    _edit_metrics(run_dir, lambda rows: [r.update(valid_after_retries="false") for r in rows[:2]])


@pytest.mark.parametrize(
    ("criterion", "mutate"),
    [
        ("coherence", _coherence_gap),
        ("first_attempt", _few_first_attempts),
        ("with_retries", _few_valid),
        ("median_latency", _slow),
        ("ram_min", _ram_dip),
    ],
)
def test_t16_finalize_marks_each_failing_threshold(
    harness: Any,
    dry_run: SimpleNamespace,
    tmp_path: Path,
    criterion: str,
    mutate: Callable[[Path], None],
) -> None:
    run_dir = _finalizable_copy(dry_run, tmp_path)
    mutate(run_dir)
    result = _finalize(harness, run_dir)
    assert result["criteria"][criterion]["status"] == "FAIL"
    assert result["verdict"].startswith("NO CONFIRMADO")


def test_t16_latency_stats_are_reported_separately_from_the_criterion(
    harness: Any, dry_run: SimpleNamespace, tmp_path: Path
) -> None:
    run_dir = _finalizable_copy(dry_run, tmp_path)

    def shape(rows: list[dict[str, str]]) -> None:
        for i, row in enumerate(rows):
            row["e2e_s"] = str(10.0 * (i + 1))
        rows[1].update(
            ok="false", error_type="GenerationTimeout", e2e_s="295.0", attempt_timeouts="2"
        )

    _edit_metrics(run_dir, shape)
    result = _finalize(harness, run_dir)
    stats = result["latency_stats"]
    assert stats["cases"] == 10
    assert stats["median_all_s"] == 65.0  # criterion: failed cases included
    assert stats["median_successful_s"] == 60.0
    assert stats["max_s"] == 295.0
    assert stats["case_timeouts"] == 1
    assert stats["attempt_timeouts"] == 2
    assert result["criteria"]["median_latency"]["value"] == "65.0 s"
    assert "mediana de exitosos 60.0" in result["criteria"]["median_latency"]["detail"]
    assert _read(run_dir / "metrics_summary.json") == stats
    summary = (run_dir / "summary.md").read_text(encoding="utf-8")
    assert "Mediana de casos exitosos: 60.0" in summary
    assert "Maximo: 295.0" in summary
    assert "Timeouts de caso: 1" in summary


def test_t15_metrics_csv_counts_attempt_timeouts_per_case(dry_run: SimpleNamespace) -> None:
    rows = _metrics(dry_run.run_dir)
    assert all(r["attempt_timeouts"] == "0" for r in rows)
    assert _read(dry_run.run_dir / "metrics_summary.json")["case_timeouts"] == 0


def test_t16_finalize_is_idempotent_and_never_needs_a_model(
    harness: Any, dry_run: SimpleNamespace, tmp_path: Path
) -> None:
    run_dir = _finalizable_copy(dry_run, tmp_path)  # OllamaApi is forbidden by the sandbox
    first = _finalize(harness, run_dir)
    second = _finalize(harness, run_dir)
    assert first == second
    _verify_sums(run_dir)


# --------------------------------------------------------------------------- leak detector
def _engine_case(seed: int) -> Any:
    facts_engine = importlib.import_module("app.domain.facts_engine")
    easy = importlib.import_module("app.domain.catalogs.easy_v1")
    models = importlib.import_module("app.domain.models")
    return facts_engine.CaseFactsEngine(catalog=easy).generate(level=models.Level.EASY, seed=seed)


def _public_from_base(harness: Any, case: Any) -> dict[str, Any]:
    texts = harness.base_slot_texts(case)
    return {
        "victim": {"text": texts["victim"]},
        "item": {"text": texts["item"]},
        "locations": [{"text": texts[f"L{i + 1}"]} for i in range(len(case.locations))],
        "suspects": [{"text": texts[f"P{i + 1}"]} for i in range(len(case.suspects))],
        # D19 (plan 13.1): evidences are (place, text) pairs, as the harness reads them.
        "evidence": [
            {
                "slot": f"E{i + 1}",
                "location": _place_name(case, fact),
                "text": texts[f"E{i + 1}"],
            }
            for i, fact in enumerate(case.evidence)
        ],
    }


def _place_name(case: Any, fact: Any) -> str:
    return next(loc.name for loc in case.locations if loc.key == fact.location_key)


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_ac32_detector_proposes_nothing_for_the_base_texts(harness: Any, seed: int) -> None:
    case = _engine_case(seed)
    assert harness.detect_leaks("s00", case, _public_from_base(harness, case)) == []


def test_ac32_detector_proposes_candidates_for_planted_leaks_without_confirming(
    harness: Any,
) -> None:
    case = _engine_case(0)
    public = _public_from_base(harness, case)
    culprit = next(s for s in case.suspects if s.public.key == case.solution.culprit_key)
    theft = next(e.minute for e in case.solution.timeline.events if e.kind.value == "theft")
    clock = f"{theft // 60:02d}:{theft % 60:02d}"
    public["locations"][0]["text"] += f" {case.solution.method_text} {case.solution.motive_text}"
    public["item"]["text"] += f" {culprit.public.name} es el culpable del robo."
    public["victim"]["text"] += f" Todo ocurrio a las {clock}."
    candidates = harness.detect_leaks("s00", case, public)
    kinds = {(c["kind"], c["slot"]) for c in candidates}
    assert ("culprit_declared", "item") in kinds
    assert ("private_hour", "victim") in kinds
    assert any(k == "private_ngram" and s == "L1" for k, s in kinds)
    assert all("confirmed" not in c for c in candidates)  # confirmation is the director's


def test_ac32_leaks_json_has_empty_director_confirmation(dry_run: SimpleNamespace) -> None:
    leaks = _read(dry_run.run_dir / "leaks.json")
    assert set(leaks["cases"]) == set(TAGS)
    assert all(c["confirmed"] is None for c in leaks["cases"].values())
    assert leaks["director_confirmation"]["confirmed_leak_count"] is None


# --------------------------------------------------------------------------- check and helpers
def _stub_ollama(loaded: list[str], tags: list[dict[str, Any]] | None = None) -> type:
    models = (
        tags
        if tags is not None
        else [{"name": "qwen2.5:3b", "digest": "abc123", "size": 1, "details": {}}]
    )

    class StubOllama:
        unloads: list[str] = []
        warm_ups: list[str] = []

        def __init__(self, base_url: str, **kwargs: Any) -> None:
            self.base_url = base_url

        def version(self) -> str:
            return "0.0-test"

        def tags(self) -> list[dict[str, Any]]:
            return models

        def ps(self) -> list[dict[str, Any]]:
            return [{"name": name} for name in loaded]

        def warm_up(self, model: str) -> None:
            self.warm_ups.append(model)

        def unload(self, model: str) -> None:
            self.unloads.append(model)
            loaded.clear()

    return StubOllama


def _patch_check(
    monkeypatch: pytest.MonkeyPatch, harness: Any, stub: type, ram_gb: float, gateways: list[int]
) -> None:
    monkeypatch.setattr(harness, "OllamaApi", stub)
    monkeypatch.setattr(harness, "previous_gateways", lambda: gateways)
    monkeypatch.setattr(harness, "observed_num_parallel", lambda: "1")
    monkeypatch.setattr(psutil, "virtual_memory", _fake_memory(ram_gb))


def test_t15_check_passes_and_reports_the_digest(
    harness: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _patch_check(monkeypatch, harness, _stub_ollama([]), 6.0, [])
    assert harness.main(["check"]) == 0
    out = capsys.readouterr().out
    assert "abc123" in out
    assert "CHECK OK" in out
    assert out.isascii()


@pytest.mark.parametrize(
    ("cause", "stub", "ram_gb", "gateways"),
    [
        ("ps_empty", _stub_ollama(["qwen2.5:3b"]), 6.0, []),
        ("previous_gateways", _stub_ollama([]), 6.0, [4242]),
        ("ram_available", _stub_ollama([]), 2.0, []),
        ("model_present", _stub_ollama([], tags=[{"name": "other:1b"}]), 6.0, []),
    ],
)
def test_t15_check_fails_with_a_non_zero_exit_code(
    harness: Any,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    cause: str,
    stub: type,
    ram_gb: float,
    gateways: list[int],
) -> None:
    _patch_check(monkeypatch, harness, stub, ram_gb, gateways)
    assert harness.main(["check"]) == harness.EXIT_FAILED
    out = capsys.readouterr().out
    assert f"[FAIL] {cause}" in out
    assert "CHECK FALLIDO" in out


def test_t15_session_timings_are_parsed_from_the_manager_logs(harness: Any) -> None:
    entries = [
        ("app.ai.mcp_session", "session ready startup_s=1.25 process=native"),
        ("app.ai.mcp_session", "session ended state=dead recycle_s=2.50"),
        ("app.ai.mcp_session", "session ended state=dead"),
        ("app.other", "session ready startup_s=9.00 process=native"),
    ]
    assert harness.parse_session_timings(entries) == {
        "startup_s": [1.25],
        "recycle": [{"state": "dead", "recycle_s": 2.5}],
    }


def test_t15_cpu_samples_are_summarized_without_assuming_the_inference_stopped(
    harness: Any,
) -> None:
    rows = [
        {"ollama_cpu_pct_total": 100.0 if i < 2 else 0.0, "ps_models": ["qwen2.5:3b"]}
        for i in range(12)
    ]
    summary = harness.summarize_samples(rows)
    assert summary["n"] == 12
    assert summary["cpu_pct_max"] == 100.0
    assert summary["cpu_pct_mean_last10"] == 0.0
    assert summary["model_loaded_at_end"] is True
    assert harness.summarize_samples([]) == {"n": 0}


# --------------------------------------------------------------------------- launcher
class _FakeOllamaServer:
    """Loopback HTTP server that mimics /api/ps, /api/version and /api/generate."""

    def __init__(self, loaded: bool, unloads: bool = True) -> None:
        self.loaded = loaded
        self.posts: list[dict[str, Any]] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def _send(self, body: dict[str, Any]) -> None:
                data = json.dumps(body).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self) -> None:  # noqa: N802
                if self.path == "/api/ps":
                    models = [{"name": "qwen2.5:3b"}] if outer.loaded else []
                    self._send({"models": models})
                else:
                    self._send({"version": "0.0-fake"})

            def do_POST(self) -> None:  # noqa: N802
                size = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(size))
                outer.posts.append(payload)
                if payload.get("keep_alive") == 0 and unloads:
                    outer.loaded = False
                self._send({})

            def log_message(self, *args: Any) -> None:
                return None

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_address[1]}"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self) -> _FakeOllamaServer:
        self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._server.shutdown()
        self._server.server_close()


def test_t15_unload_and_verify_unloads_with_keep_alive_zero_and_checks_ps(harness: Any) -> None:
    with _FakeOllamaServer(loaded=True) as fake:
        api = harness.real_ollama_api(fake.url)
        result = harness.unload_and_verify(api, "qwen2.5:3b", wait_s=5)
    assert result["verified"] is True
    assert result["ps_empty"] is True
    assert fake.posts == [{"model": "qwen2.5:3b", "keep_alive": 0, "stream": False}]


def test_t15_unload_and_verify_reports_a_model_that_stays_loaded(harness: Any) -> None:
    with _FakeOllamaServer(loaded=True, unloads=False) as fake:
        api = harness.real_ollama_api(fake.url)
        result = harness.unload_and_verify(api, "qwen2.5:3b", wait_s=2)
    assert result["verified"] is False
    assert result["ps_after"] == ["qwen2.5:3b"]


def test_t15_unload_and_verify_survives_a_dead_server(harness: Any) -> None:
    api = harness.real_ollama_api("http://127.0.0.1:1")
    result = harness.unload_and_verify(api, "qwen2.5:3b", 2)
    assert result["verified"] is False
    assert result["error"]


def test_t15_warm_up_loads_without_inference_and_sampling_records_ps(harness: Any) -> None:
    with _FakeOllamaServer(loaded=True) as fake:
        api = harness.real_ollama_api(fake.url)
        api.warm_up("qwen2.5:3b")
        rows = anyio.run(harness.sample_ollama, api, 2)
    assert fake.posts[0]["prompt"] == ""
    assert fake.posts[0]["keep_alive"] == "2m"
    assert len(rows) == 2
    assert all(r["ps_models"] == ["qwen2.5:3b"] for r in rows)
    assert all({"t_s", "ollama_cpu_pct_total", "per_process"} <= set(r) for r in rows)


@pytest.mark.parametrize("mode", ["smoke", "cut"])
def test_t15_ram_watch_aborts_smoke_and_cut_while_a_step_is_running(
    harness: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, mode: str
) -> None:
    home, seeds = _sandbox(monkeypatch, harness, tmp_path)
    _patch_check(monkeypatch, harness, _stub_ollama([]), 6.0, [])
    drop = threading.Event()

    def memory() -> Any:
        return SimpleNamespace(available=int((0.5 if drop.is_set() else 6.0) * GB), total=8 * GB)

    monkeypatch.setattr(psutil, "virtual_memory", memory)

    class SlowProvider:
        async def narrate_case(self, request: Any, **kwargs: Any) -> Any:
            drop.set()  # the RAM collapses while the (fake) inference is running
            await anyio.sleep(30)

    @contextlib.asynccontextmanager
    async def fake_provider(ctx: Any) -> Any:
        yield SlowProvider()

    async def slow_step(ctx: Any, entry: Any) -> Any:
        drop.set()
        await anyio.sleep(30)

    monkeypatch.setattr(harness, "provider_context", fake_provider)
    monkeypatch.setattr(harness, "_cut_a", slow_step)
    args = [mode, "--seeds-file", str(seeds), "--results-root", str(home / "r"), "--run-id", "w"]
    assert harness.main(args) == harness.EXIT_RAM_ABORT
    status = _read(home / "r" / "w" / "status.json")
    assert status["state"] == "ABORTED_RAM"
    assert status["gateways_left"] == 0
    if mode == "smoke":
        rows = _metrics(home / "r" / "w")
        assert [r["tag"] for r in rows] == ["p01"]
        assert rows[0]["error_type"] == "INTERRUPTED"


@pytest.mark.parametrize(
    ("observed", "flag", "expected_ok"),
    [
        ("1", False, True),
        ("4", False, False),
        ("4", True, True),
        ("no definido en el entorno del proceso", False, False),
        ("desconocido", False, True),
    ],
)
def test_t15_check_requires_num_parallel_one_unless_explicitly_allowed(
    harness: Any,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    observed: str,
    flag: bool,
    expected_ok: bool,
) -> None:
    _patch_check(monkeypatch, harness, _stub_ollama([]), 6.0, [])
    monkeypatch.setattr(harness, "observed_num_parallel", lambda: observed)
    code = harness.main(["check", *(["--allow-num-parallel"] if flag else [])])
    out = capsys.readouterr().out
    assert (code == 0) is expected_ok
    assert expected_ok or "[FAIL] ollama_num_parallel" in out


def _run_real(
    harness: Any,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    *,
    mode: str,
    provider: Any = None,
    stub: type | None = None,
    ram_gb: float = 6.0,
    memory: Callable[[], Any] | None = None,
    extra: tuple[str, ...] = (),
) -> SimpleNamespace:
    """Real-mode run (smoke/cut/run) with a stub Ollama and a fake provider; no Ollama."""
    home, seeds = _sandbox(monkeypatch, harness, tmp_path)
    stub = stub or _stub_ollama([])
    _patch_check(monkeypatch, harness, stub, ram_gb, [])
    if memory is not None:
        monkeypatch.setattr(psutil, "virtual_memory", memory)

    @contextlib.asynccontextmanager
    async def fake_provider(ctx: Any) -> Any:
        yield provider

    monkeypatch.setattr(harness, "provider_context", fake_provider)
    root = home / "r"
    argv = [mode, *extra, "--seeds-file", str(seeds), "--results-root", str(root)]
    code = harness.main([*argv, "--run-id", "x"])
    return SimpleNamespace(code=code, run_dir=root / "x", stub=stub, seeds=seeds, home=home)


class _UnavailableProvider:
    """Records when it is first called and how much of ram.csv existed by then."""

    def __init__(self, ram_csv: Callable[[], Path]) -> None:
        self.calls = 0
        self.ram_lines: int | None = None
        self._ram_csv = ram_csv

    async def narrate_case(self, request: Any, **kwargs: Any) -> Any:
        ports = importlib.import_module("app.domain.ports")
        self.calls += 1
        if self.ram_lines is None:
            self.ram_lines = len(self._ram_csv().read_text(encoding="utf-8").splitlines())
        raise ports.AiUnavailable


def test_t15_exploratory_smoke_runs_at_2_8_gb_and_records_the_exception(
    harness: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    holder: dict[str, Path] = {}
    provider = _UnavailableProvider(lambda: holder["dir"] / "ram.csv")
    holder["dir"] = tmp_path / "home" / "r" / "x"
    res = _run_real(
        harness, monkeypatch, tmp_path, mode="smoke", provider=provider, ram_gb=2.8,
        extra=("--exploratory-gate",),
    )  # fmt: skip
    assert res.code == 0
    assert provider.calls == 1  # one case, no retry after AiUnavailable
    config = _read(res.run_dir / "config.json")
    status = _read(res.run_dir / "status.json")
    for doc in (config, status):
        assert doc["exploratory_gate"] is True
        assert doc["gate_used_gb"] == 2.7
        assert doc["abort_gb"] == 1.0
        assert doc["official_evaluation"] is False
    assert config["fallback_enabled"] is False
    assert config["model"]["name"] == "qwen2.5:3b"
    summary = (res.run_dir / "summary.md").read_text(encoding="utf-8")
    assert "smoke exploratorio, no es la evaluación oficial NFR-6" in summary
    raw = (res.run_dir / "summary.md").read_bytes()  # UTF-8 without BOM, no double encoding
    assert not raw.startswith(b"\xef\xbb\xbf")
    assert b"\xc3\x83" not in raw
    assert "evaluación oficial NFR-6".encode() in raw
    assert raw.decode("utf-8") == summary


@pytest.mark.parametrize(("ram_gb", "flag"), [(2.8, False), (2.6, True)])
def test_t15_gate_blocks_below_the_applicable_threshold(
    harness: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, ram_gb: float, flag: bool
) -> None:
    extra = ("--exploratory-gate",) if flag else ()
    res = _run_real(
        harness, monkeypatch, tmp_path, mode="smoke", ram_gb=ram_gb, extra=extra
    )
    assert res.code == harness.EXIT_RAM_GATE
    status = _read(res.run_dir / "status.json")
    assert status["state"] == "RAM_GATE_BLOCKED"
    assert status["exploratory_gate"] is flag
    assert status["gate_used_gb"] == (2.7 if flag else 3.6)


@pytest.mark.parametrize(
    "extra",
    [
        # The exploratory gate is accepted only in smoke, check and cut (director, 07/12/2026).
        ("run", "--exploratory-gate"),
        ("dry-run", "--exploratory-gate"),
        ("cut", "--min-avail-gb", "3.0"),
        ("cut", "--exploratory-gate", "--min-avail-gb", "2.0"),
        ("cut", "--exploratory-gate", "--allow-num-parallel"),
        ("cut", "--exploratory-gate", "--model", "otro:1b"),
        ("cut", "--exploratory-gate", "--base-url", "http://127.0.0.1:9"),
        ("cut", "--exploratory-gate", "--probe-index", "1"),
        ("cut", "--exploratory-gate", "--probe-index", "3"),
        ("cut", "--exploratory-gate", "--abort-gb", "0.5"),
        ("smoke", "--min-avail-gb", "3.0"),
        ("smoke", "--exploratory-gate", "--min-avail-gb", "2.0"),
        ("smoke", "--abort-gb", "0.5"),
        ("cut", "--abort-gb", "0.5"),
        ("run", "--abort-gb", "0.5"),
        ("smoke", "--exploratory-gate", "--allow-num-parallel"),
        ("smoke", "--exploratory-gate", "--model", "otro:1b"),
        ("smoke", "--exploratory-gate", "--probe-index", "2"),
        ("smoke", "--exploratory-gate", "--base-url", "http://127.0.0.1:9"),
    ],
)
def test_t15_there_is_no_other_way_to_lower_the_gates(
    harness: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, extra: tuple[str, ...]
) -> None:
    res = _run_real(harness, monkeypatch, tmp_path, mode=extra[0], extra=extra[1:])
    assert res.code == harness.EXIT_USAGE
    assert not res.run_dir.exists()  # rejected before doing anything


CUT_STEPS = ("_cut_a", "_cut_recovery", "_cut_b", "_cut_d")


def _patch_fast_cut_steps(
    monkeypatch: pytest.MonkeyPatch, harness: Any, replacements: dict[str, Any] | None = None
) -> list[str]:
    """The four cut steps replaced by instant fakes (no gateway, no model); returns the call log."""
    calls: list[str] = []

    def make(name: str) -> Any:
        async def step(ctx: Any, entry: Any) -> dict[str, Any]:
            calls.append(name)
            return {"fake_step": name}

        return step

    for name in CUT_STEPS:
        monkeypatch.setattr(harness, name, (replacements or {}).get(name) or make(name))
    return calls


def test_cutx_exploratory_cut_runs_at_2_8_gb_and_records_the_exception(
    harness: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls = _patch_fast_cut_steps(monkeypatch, harness)
    res = _run_real(
        harness, monkeypatch, tmp_path, mode="cut", ram_gb=2.8, extra=("--exploratory-gate",)
    )
    assert res.code == 0
    assert calls == ["_cut_a", "_cut_recovery", "_cut_b", "_cut_d"]
    config = _read(res.run_dir / "config.json")
    status = _read(res.run_dir / "status.json")
    for doc in (config, status):
        assert doc["exploratory_gate"] is True
        assert doc["gate_used_gb"] == 2.7
        assert doc["abort_gb"] == 1.0
        assert doc["official_evaluation"] is False
    assert config["fallback_enabled"] is False
    assert config["model"]["name"] == "qwen2.5:3b"
    assert status["gateways_left"] == 0
    summary = (res.run_dir / "summary.md").read_text(encoding="utf-8")
    assert "cut exploratorio" in summary
    assert "no es la evaluación oficial" in summary


def test_cutx_exploratory_cut_with_an_explicit_default_probe_is_accepted(
    harness: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _patch_fast_cut_steps(monkeypatch, harness)
    res = _run_real(
        harness, monkeypatch, tmp_path, mode="cut", ram_gb=2.8,
        extra=("--exploratory-gate", "--probe-index", "2"),
    )  # fmt: skip
    assert res.code == 0


def test_cutx_exploratory_cut_is_blocked_at_2_6_gb_without_loading_the_model(
    harness: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls = _patch_fast_cut_steps(monkeypatch, harness)
    res = _run_real(
        harness, monkeypatch, tmp_path, mode="cut", ram_gb=2.6, extra=("--exploratory-gate",)
    )
    assert res.code == harness.EXIT_RAM_GATE
    status = _read(res.run_dir / "status.json")
    assert status["state"] == "RAM_GATE_BLOCKED"
    assert status["exploratory_gate"] is True
    assert status["gate_used_gb"] == 2.7
    assert calls == []
    assert res.stub.warm_ups == []  # no step ran, the model was never loaded


def test_cutx_cut_without_the_flag_still_needs_the_official_gate(
    harness: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls = _patch_fast_cut_steps(monkeypatch, harness)
    res = _run_real(harness, monkeypatch, tmp_path, mode="cut", ram_gb=2.8)
    assert res.code == harness.EXIT_RAM_GATE
    assert calls == []
    assert _read(res.run_dir / "status.json")["gate_used_gb"] == 3.6


def test_cutx_exploratory_cut_ram_abort_during_the_model_load_unloads_without_retry(
    harness: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    drop = threading.Event()
    base = _stub_ollama([])

    class Loading(base):  # type: ignore[valid-type, misc]
        def warm_up(self, model: str) -> None:
            self.warm_ups.append(model)
            drop.set()  # the RAM falls below 1.0 GB while the model is "loading"
            time.sleep(4)

    res = _run_real(
        harness, monkeypatch, tmp_path, mode="cut", stub=Loading, extra=("--exploratory-gate",),
        memory=_collapsing_memory(drop),
    )  # fmt: skip
    assert res.code == harness.EXIT_RAM_ABORT
    assert Loading.warm_ups == ["qwen2.5:3b"]  # one load, no retry
    assert Loading.unloads == ["qwen2.5:3b"]  # unload requested
    status = _read(res.run_dir / "status.json")
    assert status["state"] == "ABORTED_RAM"
    assert status["unload"]["verified"] is True
    assert status["exploratory_gate"] is True
    assert status["abort_gb"] == 1.0
    assert status["gateways_left"] == 0


def test_cutx_exploratory_cut_ram_abort_during_inference_unloads_without_retry(
    harness: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    drop = threading.Event()
    runs: list[str] = []

    async def collapsing_step(ctx: Any, entry: Any) -> Any:
        runs.append("a")
        drop.set()  # the RAM collapses while the (fake) inference is running
        await anyio.sleep(30)

    later = _patch_fast_cut_steps(monkeypatch, harness, {"_cut_a": collapsing_step})
    res = _run_real(
        harness, monkeypatch, tmp_path, mode="cut", extra=("--exploratory-gate",),
        memory=_collapsing_memory(drop),
    )  # fmt: skip
    assert res.code == harness.EXIT_RAM_ABORT
    assert runs == ["a"]
    assert later == []  # step (a) ran once; nothing was retried or continued
    assert res.stub.unloads == ["qwen2.5:3b"]
    status = _read(res.run_dir / "status.json")
    assert status["state"] == "ABORTED_RAM"
    assert status["unload"]["verified"] is True
    assert status["gateways_left"] == 0


@pytest.mark.parametrize("step", ["_cut_a", "_cut_b"])
def test_cutx_exploratory_cut_step_timeout_or_external_cancel_leaves_the_model_unloaded(
    step: str, harness: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """(a) client timeout and (b) external cancel of a step: unload verified, no gateway left.

    The steps are faked; the real gateway-process cleanup is covered by the MCP lifecycle
    tests. This checks that the harness finishes cleanly after the interrupted step.
    """

    async def interrupted(ctx: Any, entry: Any) -> Any:
        if step == "_cut_a":
            raise TimeoutError  # client timeout of the step
        with anyio.move_on_after(0.05):  # external cancellation of a running create_game
            await anyio.sleep(30)
        return {"cancelled": True}

    _patch_fast_cut_steps(monkeypatch, harness, {step: interrupted})
    res = _run_real(
        harness, monkeypatch, tmp_path, mode="cut", ram_gb=2.8, extra=("--exploratory-gate",)
    )
    assert res.stub.unloads == ["qwen2.5:3b"]
    status = _read(res.run_dir / "status.json")
    assert status["unload"]["verified"] is True
    assert status["gateways_left"] == 0
    assert status["state"] != "ABORTED_RAM"


def test_t15_dry_run_still_accepts_a_low_abort_threshold(
    harness: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    home, seeds = _sandbox(monkeypatch, harness, tmp_path)
    assert harness.main(_dry_args(home, seeds, "low", "--abort-gb", "0.1")) == 0
    assert _read(home / "results" / "low" / "config.json")["abort_gb"] == 0.1


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        (["check", "--exploratory-gate"], 0),
        (["check"], 1),
        (["check", "--exploratory-gate", "--min-avail-gb", "2.0"], 2),
        (["check", "--exploratory-gate", "--allow-num-parallel"], 2),
        (["check", "--exploratory-gate", "--model", "otro:1b"], 2),
        (["check", "--exploratory-gate", "--base-url", "http://127.0.0.1:9"], 2),
    ],
)
def test_t15_check_applies_the_exploratory_gate_only_with_the_flag(
    harness: Any, monkeypatch: pytest.MonkeyPatch, args: list[str], expected: int
) -> None:
    _patch_check(monkeypatch, harness, _stub_ollama([]), 2.8, [])
    assert harness.main(args) == expected


def test_t15_ram_monitor_samples_before_the_first_provider_call(
    harness: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    holder = tmp_path / "home" / "r" / "x"
    provider = _UnavailableProvider(lambda: holder / "ram.csv")
    res = _run_real(harness, monkeypatch, tmp_path, mode="smoke", provider=provider)
    assert res.code == 0
    assert provider.calls == 1
    assert provider.ram_lines is not None
    assert provider.ram_lines >= 2  # header + sample(s)


def _collapsing_memory(drop: threading.Event) -> Callable[[], Any]:
    def memory() -> Any:
        free_gb = 0.5 if drop.is_set() else 6.0
        return SimpleNamespace(available=int(free_gb * GB), total=8 * GB)

    return memory


def test_t15_ram_abort_during_inference_cancels_once_unloads_and_does_not_retry(
    harness: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    drop = threading.Event()

    class SlowProvider:
        calls = 0

        async def narrate_case(self, request: Any, **kwargs: Any) -> Any:
            type(self).calls += 1
            drop.set()  # RAM collapses while the simulated inference runs
            await anyio.sleep(30)

    res = _run_real(
        harness, monkeypatch, tmp_path, mode="smoke", provider=SlowProvider(),
        memory=_collapsing_memory(drop),
    )  # fmt: skip
    assert res.code == harness.EXIT_RAM_ABORT == 4
    assert SlowProvider.calls == 1  # no retry after the abort
    assert res.stub.unloads == ["qwen2.5:3b"]  # unload requested
    status = _read(res.run_dir / "status.json")
    assert status["state"] == "ABORTED_RAM"
    assert status["unload"]["verified"] is True


def test_t15_ram_abort_during_model_load_cancels_the_warm_up(
    harness: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    drop = threading.Event()
    base = _stub_ollama([])

    class Loading(base):  # type: ignore[valid-type, misc]
        def warm_up(self, model: str) -> None:
            self.warm_ups.append(model)
            drop.set()  # the model is "loading" and the RAM collapses
            time.sleep(4)

    res = _run_real(
        harness, monkeypatch, tmp_path, mode="cut", stub=Loading,
        memory=_collapsing_memory(drop),
    )  # fmt: skip
    assert res.code == harness.EXIT_RAM_ABORT
    assert Loading.warm_ups == ["qwen2.5:3b"]
    assert Loading.unloads == ["qwen2.5:3b"]
    assert _read(res.run_dir / "status.json")["state"] == "ABORTED_RAM"


def test_cutx_launcher_exploratory_gate_is_smoke_and_cut_only_and_passes_the_flag() -> None:
    text = LAUNCHER_PATH.read_text(encoding="ascii")
    lines = text.splitlines()
    assert "[switch]$ExploratoryGate" in text
    # Mode guard: valid for smoke and cut; `run` ends in ERROR before doing anything.
    index = next(i for i, ln in enumerate(lines) if "$ExploratoryGate -and $Mode" in ln)
    guard = lines[index]
    assert "'smoke'" in guard
    assert "'cut'" in guard
    assert "'run'" not in guard
    message = lines[index + 1]
    assert "Set-Result 'ERROR'" in message
    assert "No se hizo nada" in message
    assert "smoke" in message
    assert "cut" in message
    assert "$ExploratoryGate -and $Mode -ne 'smoke'" not in text  # the smoke-only guard is gone
    # Gates: official 3.6 by default, exploratory 2.7.
    assert "if ($ExploratoryGate) { $MinAvailGB = 2.7 }" in text
    assert "$MinAvailGB    = 3.6" in text
    assert "$extra += '--exploratory-gate'" in text
    assert "$Model         = 'qwen2.5:3b'" in text
    # Restrictions kept, adapted per mode.
    assert "$ExploratoryGate -and $AllowNumParallel" in text
    probe_lines = [ln for ln in lines if "$ExploratoryGate" in ln and "$ProbeIndex" in ln]
    assert any(" 1" in ln for ln in probe_lines)  # smoke: probe 0 (default) or 1
    assert any(" 2" in ln for ln in probe_lines)  # cut: probe 0 (default) or 2
    assert all(" 0" in ln for ln in probe_lines)

def test_cutx_launcher_documents_the_exploratory_gate_for_smoke_and_cut() -> None:
    header = "\n".join(LAUNCHER_PATH.read_text(encoding="ascii").splitlines()[:15])
    assert "-ExploratoryGate" in header
    assert "cut" in header.split("-ExploratoryGate", 1)[1].split("\n#", 1)[0].lower()


def test_t15_launcher_never_uses_the_cli_and_always_writes_its_status() -> None:
    text = LAUNCHER_PATH.read_text(encoding="ascii")
    lowered = text.lower()
    assert "} finally {" in text
    assert "Complete-Run" in text
    assert "& ollama" not in lowered
    assert "ollama ps" not in lowered
    assert "ollama stop" not in lowered
    assert "taskkill" not in lowered
    http_words = ("Invoke-RestMethod", "Invoke-WebRequest")
    calls = [ln for ln in text.splitlines() if any(word in ln for word in http_words)]
    assert calls
    assert all("-TimeoutSec" in ln for ln in calls)  # every HTTP call is bounded
    assert "/api/ps" in text
    assert "/api/generate" in text
    assert "keep_alive" in text
    assert "Get-NetTCPConnection" in text
    assert "OwningProcess" in text
    assert "HasExited" in text
    assert "StartTime" in text
    assert "$family -notcontains $portOwner" in text  # port owner must be ours or a child
    assert "[switch]$AllowNumParallel" in text
    assert "--allow-num-parallel" in text
    assert "run_eval.py fue interrumpido (codigo 5)" in text


def test_t15_launcher_is_ascii_only_and_never_sets_persistent_variables() -> None:
    raw = LAUNCHER_PATH.read_bytes()
    assert raw.isascii()
    text = raw.decode("ascii")
    assert "setx" not in text.lower()
    assert "SetEnvironmentVariable" not in text
    assert "'Machine'" not in text
    assert "'User'" not in text
    assert "$psi.EnvironmentVariables['OLLAMA_NUM_PARALLEL']" in text
    assert text.count("OLLAMA_NUM_PARALLEL") >= 2  # the env of the child process + the doc
    assert "[switch]$StartOllama" in text
    assert "Read-Host" in text
    assert "ValidateSet('smoke', 'cut', 'run')" in text
    assert "--probe-index" in text
    assert "--seed-index" not in text
    assert "Invoke-CimMethod" in text
    assert "Win32_Process" in text
    assert "keep_alive" in text  # unload goes through HTTP, not through the CLI


# Sonar powershelldre:S8677: `Write-Host` only inside functions named `Show-*` (or at script
# level, outside any function). Simple scan: `function Name {` ... matching `}` by brace count.
def _write_host_owners(text: str) -> list[tuple[int, str | None]]:
    """(line number, enclosing function name or None) of every `Write-Host` use."""
    owners: list[tuple[int, str | None]] = []
    current: str | None = None
    depth = 0
    opened = False
    for number, line in enumerate(text.splitlines(), start=1):
        code = line.split("#", 1)[0]
        if current is None:
            match = re.match(r"\s*function\s+([\w-]+)", code)
            if match:
                current, depth, opened = match.group(1), 0, False
        if "Write-Host" in code:
            owners.append((number, current))
        if current is not None:
            depth += code.count("{") - code.count("}")
            opened = opened or "{" in code
            if opened and depth <= 0:
                current = None
    return owners


def test_sonar_ps_write_host_only_inside_show_functions_or_outside_functions() -> None:
    text = LAUNCHER_PATH.read_text(encoding="ascii")
    owners = _write_host_owners(text)
    assert owners, "the launcher is expected to print with Write-Host somewhere"
    offenders = [(n, f) for n, f in owners if f is not None and not f.startswith("Show-")]
    assert offenders == [], offenders


# --------------------------------------------------------------------------- sonar path traversal
# Sonar pythonsecurity:S8707 (Issue #24, PR #25). Approved contract: every CLI path is resolved
# with `os.path.realpath` and accepted only inside `EVAL_DIR` or the system temp directory;
# otherwise `main()` returns EXIT_USAGE, touches nothing and the message does not echo the path.
# `--run-id` must match `^[A-Za-z0-9][A-Za-z0-9._-]*$` and not contain "..".
EXECUTE_MODES = ["dry-run", "smoke", "cut", "run"]


@pytest.fixture
def outside_paths() -> Iterator[list[Path]]:
    """Paths outside the allowed roots that a failing test might create; always cleaned up."""
    created: list[Path] = []
    yield created
    for path in created:
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
        else:
            path.unlink(missing_ok=True)


def _outside(name: str) -> Path:
    """Repository root entry: outside `evals/s1` and outside the system temp directory."""
    return EVAL_DIR / ".." / ".." / name


def _spy_io(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Real paths of every `Path` read/write/open attempted while the spy is active."""
    touched: list[str] = []

    def wrap(name: str) -> None:
        original = getattr(Path, name)

        def spy(self: Path, *args: Any, **kwargs: Any) -> Any:
            touched.append(os.path.realpath(self))
            return original(self, *args, **kwargs)

        monkeypatch.setattr(Path, name, spy)

    for method in ("read_text", "read_bytes", "write_text", "write_bytes", "open"):
        wrap(method)
    return touched


def _mode_args(mode: str, seeds: Path, results_root: Path, run_id: str = "x") -> list[str]:
    return [
        mode,
        "--seeds-file",
        str(seeds),
        "--results-root",
        str(results_root),
        f"--run-id={run_id}",  # `=` form: argparse must not read "-lead" as an option
        "--coherence-n",
        "0",
    ]


def _assert_rejected(
    harness: Any,
    capsys: pytest.CaptureFixture[str],
    touched: list[str],
    argv: list[str],
    outside: Path,
) -> None:
    code = harness.main(argv)
    out = capsys.readouterr().out
    real = os.path.realpath(outside)
    assert code == harness.EXIT_USAGE
    assert str(outside) not in out
    assert real not in out
    assert outside.name not in out
    assert not [p for p in touched if p == real or p.startswith(real + os.sep)]


def test_sonar_path_make_seeds_out_outside_allowed_roots_is_rejected(
    harness: Any,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    outside_paths: list[Path],
) -> None:
    target = _outside("outside-sonar-seeds.json")
    outside_paths.append(target.resolve())
    touched = _spy_io(monkeypatch)
    _assert_rejected(harness, capsys, touched, ["make-seeds", "--out", str(target)], target)
    assert not target.exists()


def test_sonar_path_verify_seeds_file_outside_allowed_roots_is_rejected(
    harness: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    target = _outside("outside-sonar-verify.json")
    touched = _spy_io(monkeypatch)
    argv = ["verify-seeds", "--seeds-file", str(target)]
    _assert_rejected(harness, capsys, touched, argv, target)


@pytest.mark.parametrize("mode", EXECUTE_MODES)
def test_sonar_path_execute_seeds_file_outside_allowed_roots_is_rejected(
    harness: Any,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    mode: str,
) -> None:
    home, _ = _sandbox(monkeypatch, harness, tmp_path)
    capsys.readouterr()
    target = _outside("outside-sonar-seeds-file.json")
    touched = _spy_io(monkeypatch)
    argv = _mode_args(mode, target, home / "results")
    _assert_rejected(harness, capsys, touched, argv, target)
    assert not (home / "results").exists()


@pytest.mark.parametrize("mode", EXECUTE_MODES)
def test_sonar_path_execute_results_root_outside_allowed_roots_is_rejected(
    harness: Any,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    outside_paths: list[Path],
    mode: str,
) -> None:
    _, seeds = _sandbox(monkeypatch, harness, tmp_path)
    capsys.readouterr()
    target = _outside("outside-sonar-results")
    outside_paths.append(target.resolve())
    touched = _spy_io(monkeypatch)
    _assert_rejected(harness, capsys, touched, _mode_args(mode, seeds, target), target)
    assert not target.exists()


def test_sonar_path_finalize_run_dir_outside_allowed_roots_is_rejected(
    harness: Any,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    outside_paths: list[Path],
) -> None:
    # Own scratch directory at the repository root (never a versioned folder), removed by the
    # fixture even if the test fails.
    target = _outside("outside-sonar-run")
    outside_paths.append(target.resolve())
    target.mkdir(exist_ok=True)
    evaluated: list[Path] = []

    def spy_evaluation(run_dir: Path, *args: Any, **kwargs: Any) -> None:
        evaluated.append(run_dir)
        raise harness.HarnessError("must not be reached")

    monkeypatch.setattr(harness, "write_evaluation", spy_evaluation)
    touched = _spy_io(monkeypatch)
    _assert_rejected(harness, capsys, touched, ["finalize", "--run-dir", str(target)], target)
    assert evaluated == []


@pytest.mark.parametrize(
    ("mode", "run_id"),
    [
        *itertools.product(EXECUTE_MODES, ["../escape", "a/b"]),
        ("dry-run", ".."),
        ("dry-run", "a..b"),
        ("dry-run", ".hidden"),
        ("dry-run", "-lead"),
        ("dry-run", "a b"),
        ("dry-run", "a\\b"),
        ("dry-run", "..\\escape"),
    ],
)
def test_sonar_path_invalid_run_id_is_rejected_without_creating_folders(
    harness: Any,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    mode: str,
    run_id: str,
) -> None:
    home, seeds = _sandbox(monkeypatch, harness, tmp_path)
    capsys.readouterr()
    code = harness.main(_mode_args(mode, seeds, home / "results", run_id))
    out = capsys.readouterr().out
    assert code == harness.EXIT_USAGE
    assert out.strip()  # a Spanish message was printed through `say`
    assert not (home / "results").exists()
    assert not (home / "escape").exists()


def _sibling_prefix_dir(base: str) -> Path:
    """Sibling of `base` sharing its name as prefix (`<base>-evil`): not inside `base`."""
    real = Path(os.path.realpath(base))
    return real.parent / (real.name + "-evil")


@pytest.mark.parametrize("base_kind", ["eval_dir", "temp_dir"])
def test_sonar_path_sibling_prefix_directory_is_rejected(
    harness: Any,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    outside_paths: list[Path],
    base_kind: str,
) -> None:
    # Safeguard against partial traversal with `startswith(base + os.sep)`-style checks: a sibling
    # folder whose name merely starts with an allowed base must not be accepted. Passes with the
    # old and the new implementation.
    allowed = [os.path.realpath(EVAL_DIR), os.path.realpath(tempfile.gettempdir())]
    sibling = _sibling_prefix_dir(allowed[0 if base_kind == "eval_dir" else 1])
    target = sibling / "seeds.json"
    real = os.path.realpath(target)
    if any(real == a or real.startswith(a + os.sep) for a in allowed):
        pytest.skip("the sibling folder falls inside another allowed base")
    if sibling.exists():
        pytest.skip("the sibling folder already exists; not touching or deleting it")
    outside_paths.append(sibling)  # only registered for cleanup because it did not exist
    touched = _spy_io(monkeypatch)

    argv_make = ["make-seeds", "--out", str(target)]
    _assert_rejected(harness, capsys, touched, argv_make, target)
    assert not sibling.exists()

    argv_verify = ["verify-seeds", "--seeds-file", str(target)]
    _assert_rejected(harness, capsys, touched, argv_verify, target)
    assert not sibling.exists()


@pytest.mark.parametrize("run_id", ["20261207-005139-cut", "x", "w", "A1.b_c-d"])
def test_sonar_path_valid_run_ids_keep_working(
    harness: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, run_id: str
) -> None:
    home, seeds = _sandbox(monkeypatch, harness, tmp_path)
    assert harness.main(_dry_args(home, seeds, run_id)) == 0
    assert (home / "results" / run_id / "status.json").is_file()


def test_sonar_path_dotdot_resolving_inside_the_temp_directory_is_accepted(
    harness: Any, tmp_path: Path
) -> None:
    assert Path(os.path.realpath(tmp_path)).is_relative_to(os.path.realpath(tempfile.gettempdir()))
    (tmp_path / "sub").mkdir()
    target = tmp_path / "sub" / ".." / "seeds-dotdot.json"
    assert harness.main(["make-seeds", "--out", str(target)]) == 0
    assert (tmp_path / "seeds-dotdot.json").is_file()
