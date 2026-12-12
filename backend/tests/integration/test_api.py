"""Red-phase API tests (task T10): routes, DTOs, errors, concurrency and SPA serving.

Spec refs: R-1, R-8..R-14, R-16, R-21, R-22; AC-1, AC-12..AC-17, AC-23, AC-24, AC-26..AC-30,
AC-33..AC-36 (plan section 9; design `design-t9-t12.md`).

The app is built with `create_app(settings, service=GameService(...))` over a real SQLite
repository in `tmp_path`, a `FakeAiProvider` and `httpx.AsyncClient(ASGITransport)`; the
harness is the `api_factory` fixture of `tests/integration/conftest.py`. No network, no model.

Red-phase note: the production modules do not exist yet; they are imported lazily inside
fixtures, so each test fails on its own with ModuleNotFoundError.
"""

from __future__ import annotations

import asyncio
import importlib
import json
import logging
import sqlite3
import time
import uuid
from collections.abc import Callable
from contextlib import closing
from pathlib import Path
from typing import Any

import _s4_api_helpers as s4h
import pytest

ENGINE_BASE = 8_113_572_906_448_120_577
NARRATIVE_BASE = 1_459_803_267_719_064_322
ENGINE_SEED = ENGINE_BASE
SLOW_S = 3.0
SLOW_SAVE_S = 2.0
MARKER = "ZZ_MARK_73104"
INDEX_MARKER = "SPA_MARKER_4417"
ASSET_MARKER = "SPA_ASSET_6612"
INDEX_HTML = (
    f"<!doctype html><html><head><title>Detective AI {INDEX_MARKER}</title></head>"
    "<body><div id='root'></div></body></html>"
)
EVIDENCE_COUNT = 5
LOCATION_COUNT = 4
SUSPECT_COUNT = 3

LEVELS = [
    {"id": "easy", "label": "Fácil", "available": True},
    {"id": "medium", "label": "Medio", "available": True},
    {"id": "hard", "label": "Difícil", "available": True},
]
MSG_INVALID_LEVEL = ("INVALID_LEVEL", "Nivel no válido.")
MSG_NOT_AVAILABLE = ("LEVEL_NOT_AVAILABLE", "Este nivel estará disponible próximamente.")
MSG_INVALID_REQUEST = ("INVALID_REQUEST", "Solicitud no válida.")
MSG_IN_PROGRESS = (
    "GENERATION_IN_PROGRESS",
    "Ya hay una generación en curso. Espera a que termine.",
)
MSG_UNAVAILABLE = ("AI_UNAVAILABLE", "El generador no está disponible. Inténtalo de nuevo.")
MSG_TIMEOUT = ("GENERATION_TIMEOUT", "La generación tardó demasiado.")
MSG_FAILED = ("GENERATION_FAILED", "No se pudo generar el caso. Inténtalo de nuevo.")
MSG_NO_GAME = ("GAME_NOT_FOUND", "No se encontró la investigación.")
MSG_NO_LOCATION = ("LOCATION_NOT_FOUND", "No se encontró el lugar.")
MSG_NOT_FOUND = ("NOT_FOUND", "Recurso no encontrado.")

GAME_KEYS = {
    "game_id",
    "title",
    "discovery_time",
    "origin",
    "victim",
    "stolen_item",
    "suspects",
    "locations",
    "closed",
    "level",
}
EVIDENCE_KEYS = {"id", "location_id", "description"}


# ---------------------------------------------------------------------------
# test doubles and helpers
# ---------------------------------------------------------------------------
class StubEngine:
    """Engine double that always returns the same (possibly invalid) case."""

    def __init__(self, case: Any) -> None:
        self.case = case
        self.calls = 0

    def generate(self, *, level: Any, seed: int) -> Any:
        self.calls += 1
        return self.case


class SlowSaveRepository:
    """Repository whose save blocks the calling thread (a synchronous sleep)."""

    def __init__(self, inner: Any, delay_s: float) -> None:
        self._inner = inner
        self._delay_s = delay_s

    def save_new_case(
        self, approved: Any, *, seed: int, model_id: str | None, attempts: int
    ) -> str:
        time.sleep(self._delay_s)
        return self._inner.save_new_case(
            approved, seed=seed, model_id=model_id, attempts=attempts
        )

    def get_public_case(self, game_id: str) -> Any:
        return self._inner.get_public_case(game_id)

    def inspect_location(self, game_id: str, location_id: str) -> Any:
        return self._inner.inspect_location(game_id, location_id)

    def list_discovered_evidence(self, game_id: str) -> Any:
        return self._inner.list_discovered_evidence(game_id)


def seed_pairs(count: int) -> list[int]:
    """`count` (engine seed, narrative seed) pairs, long and unusual, below 2**63."""
    seeds: list[int] = []
    for index in range(count):
        seeds.append(ENGINE_BASE + index * 104_729_000_003)
        seeds.append(NARRATIVE_BASE + index * 130_363_000_019)
    return seeds


def error_body(message: tuple[str, str]) -> dict[str, Any]:
    code, text = message
    return {"error": {"code": code, "message": text}}


def hhmm(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def count_rows(db_path: Path, table: str) -> int:
    with closing(sqlite3.connect(str(db_path))) as conn:
        return int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])


def query_one(db_path: Path, sql: str) -> Any:
    with closing(sqlite3.connect(str(db_path))) as conn:
        row = conn.execute(sql).fetchone()
    return None if row is None else row[0]


async def wait_until(predicate: Callable[[], bool], timeout_s: float = 2.0) -> None:
    deadline = time.perf_counter() + timeout_s
    while not predicate():
        if time.perf_counter() > deadline:
            raise AssertionError("condition not reached in time")
        await asyncio.sleep(0.01)


async def create_game(env: Any, level: str = "easy") -> Any:
    return await env.client.post("/api/games", json={"level": level})


async def make_game(env: Any) -> str:
    response = await create_game(env)
    assert response.status_code == 201
    return str(response.json()["game_id"])


def evidence_texts(case: Any, location_index: int) -> list[str]:
    key = case.locations[location_index].key
    return [fact.base_text for fact in case.evidence if fact.location_key == key]


# ---------------------------------------------------------------------------
# fixtures
# ---------------------------------------------------------------------------
@pytest.fixture
def level() -> Any:
    return importlib.import_module("app.domain.models").Level.EASY


@pytest.fixture
def ports() -> Any:
    return importlib.import_module("app.domain.ports")


@pytest.fixture
def reference_case(level: Any) -> Callable[[int], Any]:
    facts_engine = importlib.import_module("app.domain.facts_engine")
    easy = importlib.import_module("app.domain.catalogs.easy_v1")
    engine = facts_engine.CaseFactsEngine(catalog=easy)

    def _make(seed: int) -> Any:
        return engine.generate(level=level, seed=seed)

    return _make


@pytest.fixture
def fake_dist(tmp_path: Path) -> Path:
    dist = tmp_path / "spa-dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text(INDEX_HTML, encoding="utf-8")
    (dist / "assets" / "app.js").write_text(f"console.log('{ASSET_MARKER}');", encoding="utf-8")
    return dist


# ---------------------------------------------------------------------------
# levels and creation (AC-1)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_rf12_ac1_levels_endpoint_lists_the_three_levels_exactly(api_factory: Any):
    async with api_factory() as env:
        response = await env.client.get("/api/levels")
    assert response.status_code == 200
    assert response.json() == LEVELS


@pytest.mark.anyio
async def test_rf01_ac1_creating_an_easy_game_returns_201_with_only_the_game_id(
    api_factory: Any,
):
    async with api_factory(seeds=seed_pairs(1)) as env:
        response = await create_game(env)
    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"game_id"}
    assert str(uuid.UUID(body["game_id"])) == body["game_id"]
    assert "application/json" in response.headers["content-type"]


@pytest.mark.anyio
@pytest.mark.parametrize("level_id", ["hard"])
async def test_rf12_ac1_unavailable_levels_are_rejected_before_generating(
    api_factory: Any, monkeypatch: pytest.MonkeyPatch, level_id: str
):
    # S4-T18: Hard is implemented now; a valid level that is not implemented is simulated.
    s4h.simulate_unimplemented_hard(monkeypatch)
    async with api_factory(seeds=seed_pairs(1)) as env:
        response = await create_game(env, level_id)
        assert response.status_code == 422
        assert response.json() == error_body(MSG_NOT_AVAILABLE)
        assert env.fake.calls == []
        assert count_rows(env.db_path, "games") == 0


@pytest.mark.anyio
@pytest.mark.parametrize("level_id", ["x", "", "impossible"])
async def test_rf12_ac1_unknown_levels_are_invalid_level(api_factory: Any, level_id: str):
    async with api_factory(seeds=seed_pairs(1)) as env:
        response = await create_game(env, level_id)
        assert response.status_code == 422
        assert response.json() == error_body(MSG_INVALID_LEVEL)
        assert env.fake.calls == []
        assert count_rows(env.db_path, "games") == 0


@pytest.mark.anyio
@pytest.mark.parametrize(
    "raw",
    [
        f"{{not json {MARKER}".encode(),
        b"{}",
        b"[]",
    ],
    ids=["not-json", "missing-level", "not-an-object"],
)
async def test_rf01_ac14_malformed_bodies_are_invalid_request_without_echo(
    api_factory: Any, raw: bytes
):
    async with api_factory(seeds=seed_pairs(1)) as env:
        response = await env.client.post(
            "/api/games", content=raw, headers={"content-type": "application/json"}
        )
        assert response.status_code == 422
        assert response.json() == error_body(MSG_INVALID_REQUEST)
        assert MARKER not in response.text
        assert env.fake.calls == []
        assert count_rows(env.db_path, "games") == 0


@pytest.mark.anyio
async def test_rf03_ac14_invalid_uuids_are_invalid_request_without_echo(api_factory: Any):
    bad = f"{MARKER}-not-a-uuid"
    async with api_factory(seeds=seed_pairs(1)) as env:
        game_id = await make_game(env)
        paths = [
            ("GET", f"/api/games/{bad}"),
            ("GET", f"/api/games/{bad}/evidence"),
            ("POST", f"/api/games/{bad}/locations/{uuid.uuid4()}/inspection"),
            ("POST", f"/api/games/{game_id}/locations/{bad}/inspection"),
        ]
        for method, path in paths:
            response = await env.client.request(method, path)
            assert response.status_code == 422, path
            assert response.json() == error_body(MSG_INVALID_REQUEST), path
            assert MARKER not in response.text, path


# ---------------------------------------------------------------------------
# case file (AC-12, AC-24, AC-33, AC-34, AC-16)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_rf03_ac12_ac24_case_file_has_exactly_the_public_fields_of_the_facts(
    api_factory: Any, reference_case: Callable[[int], Any]
):
    case = reference_case(ENGINE_SEED)
    async with api_factory(seeds=seed_pairs(1)) as env:
        game_id = await make_game(env)
        response = await env.client.get(f"/api/games/{game_id}")
    assert response.status_code == 200
    body = response.json()
    assert set(body) == GAME_KEYS
    assert body["game_id"] == game_id
    assert body["origin"] == "llm"
    assert set(body["victim"]) == {"name", "relation", "description"}
    assert body["victim"] == {
        "name": case.victim.name,
        "relation": case.victim.relation,
        "description": case.victim.base_description,
    }
    assert body["stolen_item"] == {
        "name": case.stolen_item.name,
        "description": case.stolen_item.base_description,
    }
    assert len(body["suspects"]) == SUSPECT_COUNT
    for item, suspect in zip(body["suspects"], case.suspects, strict=True):
        assert set(item) == {"id", "name", "role", "description"}
        assert item["name"] == suspect.public.name
        assert item["role"] == suspect.public.role
        assert item["description"] == suspect.public.base_description


@pytest.mark.anyio
async def test_rf03_ac33_title_and_discovery_time_come_from_the_canonical_facts(
    api_factory: Any, reference_case: Callable[[int], Any]
):
    case = reference_case(ENGINE_SEED)
    theft = next(e.minute for e in case.solution.timeline.events if e.kind.value == "theft")
    async with api_factory(seeds=seed_pairs(1)) as env:
        game_id = await make_game(env)
        body = (await env.client.get(f"/api/games/{game_id}")).json()
    assert body["title"] == case.title
    assert body["discovery_time"] == hhmm(case.discovery_minute)
    assert body["discovery_time"] != hhmm(theft)
    assert hhmm(theft) not in str(body)


@pytest.mark.anyio
async def test_rf03_ac34_ac16_locations_show_name_and_description_but_no_evidence(
    api_factory: Any, reference_case: Callable[[int], Any]
):
    case = reference_case(ENGINE_SEED)
    async with api_factory(seeds=seed_pairs(1)) as env:
        game_id = await make_game(env)
        response = await env.client.get(f"/api/games/{game_id}")
        evidence = await env.client.get(f"/api/games/{game_id}/evidence")
    locations = response.json()["locations"]
    assert len(locations) == LOCATION_COUNT
    for item, location in zip(locations, case.locations, strict=True):
        assert set(item) == {"id", "name", "description", "inspected"}
        assert item["name"] == location.name
        assert item["description"] == location.base_description
        assert item["inspected"] is False
    for fact in case.evidence:
        assert fact.base_text not in response.text
    assert evidence.status_code == 200
    assert evidence.json() == {"evidence": []}


# ---------------------------------------------------------------------------
# inspection and evidence (AC-13, AC-16, AC-17, AC-26, AC-27, AC-29)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_rf06_ac17_inspection_returns_only_that_locations_public_evidence(
    api_factory: Any, reference_case: Callable[[int], Any]
):
    case = reference_case(ENGINE_SEED)
    async with api_factory(seeds=seed_pairs(1)) as env:
        game_id = await make_game(env)
        locations = (await env.client.get(f"/api/games/{game_id}")).json()["locations"]
        for index, location in enumerate(locations):
            path = f"/api/games/{game_id}/locations/{location['id']}/inspection"
            response = await env.client.post(path)
            assert response.status_code == 200
            body = response.json()
            assert set(body) == {"location_id", "evidence"}
            assert body["location_id"] == location["id"]
            assert [item["description"] for item in body["evidence"]] == evidence_texts(
                case, index
            )
            for item in body["evidence"]:
                assert set(item) == EVIDENCE_KEYS
                assert item["location_id"] == location["id"]


@pytest.mark.anyio
async def test_rf06_ac27_ac26_reinspection_is_stable_and_never_duplicates(
    api_factory: Any, reference_case: Callable[[int], Any]
):
    case = reference_case(ENGINE_SEED)
    async with api_factory(seeds=seed_pairs(1)) as env:
        game_id = await make_game(env)
        before = (await env.client.get(f"/api/games/{game_id}")).json()
        first_id = before["locations"][0]["id"]
        path = f"/api/games/{game_id}/locations/{first_id}/inspection"
        first = await env.client.post(path)
        again = await env.client.post(path)
        assert first.status_code == again.status_code == 200
        assert again.json() == first.json()
        listed = (await env.client.get(f"/api/games/{game_id}/evidence")).json()["evidence"]
        assert [item["id"] for item in listed] == [item["id"] for item in first.json()["evidence"]]
        assert len({item["id"] for item in listed}) == len(listed)
        after = (await env.client.get(f"/api/games/{game_id}")).json()
        # facts untouched, progress updated
        assert {key: after[key] for key in after if key != "locations"} == {
            key: before[key] for key in before if key != "locations"
        }
        assert [loc["inspected"] for loc in after["locations"]] == [True, False, False, False]
        assert count_rows(env.db_path, "location_inspections") == 1
    assert len(listed) == len(evidence_texts(case, 0))


REWRITE_SUFFIX = " Todo y cada detalle se ve limpio y en orden."


def rewritten_draft_json(case: Any) -> str:
    """Draft whose L and P texts differ from the base ones; it has no evidence (D19)."""
    renderer = importlib.import_module("app.domain.templates").TemplateRenderer()
    data = renderer.render(case).model_dump()
    for group in ("locations", "suspects"):
        for entry in data[group]:
            entry["text"] += REWRITE_SUFFIX
    return json.dumps(data, ensure_ascii=False)


@pytest.mark.anyio
async def test_d19_ac38_ac16_llm_narrative_still_serves_the_canonical_evidence_texts(
    api_factory: Any, reference_case: Callable[[int], Any]
):
    """Texts L/P rewritten by the LLM; E1..E5 stay the exact base_text, once, in order."""
    case = reference_case(ENGINE_SEED)
    async with api_factory(seeds=seed_pairs(1)) as env:
        env.fake.push_content(rewritten_draft_json(case))
        game_id = await make_game(env)
        before = await env.client.get(f"/api/games/{game_id}/evidence")
        assert before.json() == {"evidence": []}  # nothing exposed before inspecting
        public = (await env.client.get(f"/api/games/{game_id}")).json()
        assert REWRITE_SUFFIX in json.dumps(public, ensure_ascii=False)  # the draft was used
        served: list[str] = []
        for index, location in enumerate(public["locations"]):
            path = f"/api/games/{game_id}/locations/{location['id']}/inspection"
            body = (await env.client.post(path)).json()
            texts = [item["description"] for item in body["evidence"]]
            assert texts == evidence_texts(case, index)
            served += texts
        listed = (await env.client.get(f"/api/games/{game_id}/evidence")).json()["evidence"]
    assert sorted(served) == sorted(f.base_text for f in case.evidence)
    assert len(served) == len(set(served)) == EVIDENCE_COUNT
    assert sorted(item["description"] for item in listed) == sorted(served)


@pytest.mark.anyio
async def test_rf06_ac13_ac16_evidence_list_has_only_discovered_locations(
    api_factory: Any, reference_case: Callable[[int], Any]
):
    case = reference_case(ENGINE_SEED)
    async with api_factory(seeds=seed_pairs(1)) as env:
        game_id = await make_game(env)
        locations = (await env.client.get(f"/api/games/{game_id}")).json()["locations"]
        await env.client.post(f"/api/games/{game_id}/locations/{locations[0]['id']}/inspection")
        response = await env.client.get(f"/api/games/{game_id}/evidence")
        body = response.json()
        assert set(body) == {"evidence"}
        assert [item["description"] for item in body["evidence"]] == evidence_texts(case, 0)
        for index in range(1, LOCATION_COUNT):
            for text in evidence_texts(case, index):
                assert text not in response.text
        for location in locations[1:]:
            path = f"/api/games/{game_id}/locations/{location['id']}/inspection"
            await env.client.post(path)
        final = (await env.client.get(f"/api/games/{game_id}/evidence")).json()["evidence"]
    assert len(final) == EVIDENCE_COUNT
    assert len({item["id"] for item in final}) == EVIDENCE_COUNT
    for item in final:
        assert set(item) == EVIDENCE_KEYS


@pytest.mark.anyio
async def test_rf03_ac29_a_reopened_case_keeps_its_progress_and_facts(
    api_factory: Any,
):
    async with api_factory(seeds=seed_pairs(1)) as env:
        game_id = await make_game(env)
        first = (await env.client.get(f"/api/games/{game_id}")).json()
        location_id = first["locations"][2]["id"]
        await env.client.post(f"/api/games/{game_id}/locations/{location_id}/inspection")
        reopened = (await env.client.get(f"/api/games/{game_id}")).json()
    assert reopened["title"] == first["title"]
    assert reopened["discovery_time"] == first["discovery_time"]
    assert [loc["inspected"] for loc in reopened["locations"]] == [False, False, True, False]


# ---------------------------------------------------------------------------
# not found
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_rf06_unknown_game_is_404_game_not_found_on_every_route(api_factory: Any):
    unknown = uuid.uuid4()
    async with api_factory(seeds=seed_pairs(1)) as env:
        responses = [
            await env.client.get(f"/api/games/{unknown}"),
            await env.client.get(f"/api/games/{unknown}/evidence"),
            await env.client.post(f"/api/games/{unknown}/locations/{uuid.uuid4()}/inspection"),
        ]
    for response in responses:
        assert response.status_code == 404
        assert response.json() == error_body(MSG_NO_GAME)


@pytest.mark.anyio
async def test_rf06_unknown_location_is_404_location_not_found(api_factory: Any):
    async with api_factory(seeds=seed_pairs(1)) as env:
        game_id = await make_game(env)
        path = f"/api/games/{game_id}/locations/{uuid.uuid4()}/inspection"
        response = await env.client.post(path)
        assert count_rows(env.db_path, "location_inspections") == 0
    assert response.status_code == 404
    assert response.json() == error_body(MSG_NO_LOCATION)


# ---------------------------------------------------------------------------
# concurrency (AC-28) and event loop (R-16)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_rf01_ac28_concurrent_generation_gets_409_while_other_games_still_respond(
    api_factory: Any,
):
    async with api_factory(seeds=seed_pairs(4)) as env:
        first_id = await make_game(env)
        env.fake.push_valid(delay_s=SLOW_S)
        slow = asyncio.create_task(create_game(env))
        await wait_until(lambda: len(env.fake.calls) == 2)

        started = time.perf_counter()
        read = await env.client.get(f"/api/games/{first_id}")
        read_s = time.perf_counter() - started
        assert read.status_code == 200
        assert read_s < SLOW_S / 2

        started = time.perf_counter()
        conflict = await create_game(env)
        conflict_s = time.perf_counter() - started
        assert conflict.status_code == 409
        assert conflict.json() == error_body(MSG_IN_PROGRESS)
        assert conflict_s < SLOW_S / 2

        finished = await slow
        assert finished.status_code == 201
        assert len(env.fake.calls) == 2  # the 409 request never reached the provider
        assert count_rows(env.db_path, "games") == 2
        assert (await create_game(env)).status_code == 201  # the lock was released


@pytest.mark.anyio
async def test_rf01_r16_generation_and_persistence_do_not_block_the_event_loop(
    api_factory: Any,
):
    gaps: list[float] = []
    stop = asyncio.Event()

    async def heartbeat() -> None:
        last = time.perf_counter()
        while not stop.is_set():
            await asyncio.sleep(0.01)
            now = time.perf_counter()
            gaps.append(now - last)
            last = now

    def slow_repository(real: Any) -> SlowSaveRepository:
        return SlowSaveRepository(real, SLOW_SAVE_S)

    async with api_factory(seeds=seed_pairs(1), repository_factory=slow_repository) as env:
        env.fake.push_valid(delay_s=0.2)
        beat = asyncio.create_task(heartbeat())
        response = await create_game(env)
        stop.set()
        await beat
    assert response.status_code == 201
    assert len(gaps) >= 5
    assert max(gaps) < SLOW_SAVE_S / 2  # a blocking save would freeze the loop for 2 s


# ---------------------------------------------------------------------------
# failures (AC-15, AC-20, AC-23, AC-35, AC-36)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_rf01_ac35_invalid_facts_return_a_generic_500_and_persist_nothing(
    api_factory: Any, reference_case: Callable[[int], Any]
):
    valid = reference_case(ENGINE_SEED)
    invalid = valid.model_copy(update={"evidence": valid.evidence[:4]})
    coherence = importlib.import_module("app.domain.coherence")
    assert not coherence.CoherenceValidator().validate(invalid).ok  # precondition
    stub = StubEngine(invalid)
    async with api_factory(seeds=seed_pairs(1), engine_factory=lambda _real: stub) as env:
        response = await create_game(env)
        assert response.status_code == 500
        assert response.json() == error_body(MSG_FAILED)
        assert env.fake.calls == []
        assert stub.calls == 1
        for table in ("games", "case_public", "case_solution", "evidence_public"):
            assert count_rows(env.db_path, table) == 0


@pytest.mark.anyio
async def test_rf01_ac36_two_invalid_narratives_then_a_valid_one_return_201(api_factory: Any):
    async with api_factory(seeds=seed_pairs(1)) as env:
        env.fake.push_broken_json()
        env.fake.push_broken_json()
        env.fake.push_valid()
        response = await create_game(env)
        assert response.status_code == 201
        assert len(env.fake.calls) == 3
        assert query_one(env.db_path, "SELECT attempts FROM games") == 3
        assert query_one(env.db_path, "SELECT origin FROM games") == "llm"


@pytest.mark.anyio
async def test_rf01_ac15_exhausted_narrative_attempts_return_502_and_no_game(api_factory: Any):
    async with api_factory(seeds=seed_pairs(1)) as env:
        for _ in range(3):
            env.fake.push_broken_json()
        response = await create_game(env)
        assert response.status_code == 502
        assert response.json() == error_body(MSG_FAILED)
        assert len(env.fake.calls) == 3
        assert count_rows(env.db_path, "games") == 0
        assert count_rows(env.db_path, "case_solution") == 0


@pytest.mark.anyio
async def test_rf01_ac23_fallback_on_creates_a_template_case_after_invalid_narratives(
    api_factory: Any,
):
    async with api_factory(seeds=seed_pairs(1), fallback=True) as env:
        for _ in range(3):
            env.fake.push_broken_json()
        response = await create_game(env)
        assert response.status_code == 201
        body = (await env.client.get(f"/api/games/{response.json()['game_id']}")).json()
    assert body["origin"] == "template"


@pytest.mark.anyio
async def test_rf01_ac15_unavailable_generator_returns_503_without_echoing_the_cause(
    api_factory: Any, ports: Any, caplog: pytest.LogCaptureFixture
):
    caplog.set_level(logging.DEBUG)
    async with api_factory(seeds=seed_pairs(1)) as env:
        env.fake.push_error(ports.AiUnavailable(MARKER))
        response = await create_game(env)
        assert response.status_code == 503
        assert response.json() == error_body(MSG_UNAVAILABLE)
        assert MARKER not in response.text
        assert len(env.fake.calls) == 1  # no retry
        assert count_rows(env.db_path, "games") == 0
    assert MARKER not in caplog.text


@pytest.mark.anyio
async def test_rf01_ac20_hard_limit_returns_504_persists_nothing_and_frees_the_lock(
    api_factory: Any,
):
    async with api_factory(seeds=seed_pairs(2), hard_limit_s=0.05) as env:
        env.fake.push_valid(delay_s=2.0)
        started = time.perf_counter()
        response = await create_game(env)
        assert time.perf_counter() - started < 1.5
        assert response.status_code == 504
        assert response.json() == error_body(MSG_TIMEOUT)
        assert count_rows(env.db_path, "games") == 0
        assert (await create_game(env)).status_code == 201


# ---------------------------------------------------------------------------
# SPA serving in local production (D12) and unknown /api paths
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_rf03_d12_game_url_without_api_prefix_serves_index_html(
    api_factory: Any, fake_dist: Path
):
    async with api_factory(seeds=seed_pairs(1), frontend_dist=fake_dist) as env:
        game_id = await make_game(env)
        responses = [
            await env.client.get(f"/games/{game_id}"),
            await env.client.get("/"),
            await env.client.get("/games/anything/else"),
        ]
    for response in responses:
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]
        assert INDEX_MARKER in response.text


@pytest.mark.anyio
async def test_rf03_d12_assets_are_served_and_the_api_keeps_priority(
    api_factory: Any, fake_dist: Path
):
    async with api_factory(seeds=seed_pairs(1), frontend_dist=fake_dist) as env:
        asset = await env.client.get("/assets/app.js")
        levels = await env.client.get("/api/levels")
        missing = await env.client.get(f"/api/games/{uuid.uuid4()}")
    assert asset.status_code == 200
    assert ASSET_MARKER in asset.text
    assert levels.json() == LEVELS
    assert missing.status_code == 404
    assert missing.json() == error_body(MSG_NO_GAME)


@pytest.mark.anyio
@pytest.mark.parametrize("with_dist", [True, False], ids=["with-dist", "without-dist"])
async def test_rf03_d12_unknown_api_paths_are_a_json_404(
    api_factory: Any, fake_dist: Path, with_dist: bool
):
    dist = fake_dist if with_dist else None
    async with api_factory(frontend_dist=dist) as env:
        responses = [
            await env.client.get("/api/inexistente"),
            await env.client.get(f"/api/games/{uuid.uuid4()}/inexistente"),
        ]
    for response in responses:
        assert response.status_code == 404
        assert "application/json" in response.headers["content-type"]
        assert response.json() == error_body(MSG_NOT_FOUND)
        assert INDEX_MARKER not in response.text


@pytest.mark.anyio
async def test_rf03_d12_post_to_an_unknown_api_path_is_a_json_404_not_405(
    api_factory: Any, fake_dist: Path
):
    async with api_factory(frontend_dist=fake_dist) as env:
        response = await env.client.post("/api/inexistente")
    assert response.status_code == 404
    assert "application/json" in response.headers["content-type"]
    assert response.json() == error_body(MSG_NOT_FOUND)


@pytest.mark.anyio
@pytest.mark.parametrize("path", ["/api", "/api/"])
async def test_rf03_d12_the_api_root_is_a_json_404(
    api_factory: Any, fake_dist: Path, path: str
):
    async with api_factory(frontend_dist=fake_dist) as env:
        response = await env.client.get(path)
    assert response.status_code == 404
    assert "application/json" in response.headers["content-type"]
    assert response.json() == error_body(MSG_NOT_FOUND)
    assert INDEX_MARKER not in response.text


@pytest.mark.anyio
async def test_rf01_ac14_a_200_character_level_is_invalid_request_without_echo(
    api_factory: Any,
):
    long_level = "Q" * 200
    async with api_factory(seeds=seed_pairs(1)) as env:
        response = await create_game(env, long_level)
        assert response.status_code == 422
        assert response.json() == error_body(MSG_INVALID_REQUEST)
        assert "QQQQ" not in response.text
        assert env.fake.calls == []
        assert count_rows(env.db_path, "games") == 0


@pytest.mark.anyio
async def test_rf03_d12_without_a_built_frontend_non_api_paths_are_404(api_factory: Any):
    async with api_factory() as env:
        response = await env.client.get(f"/games/{uuid.uuid4()}")
    assert response.status_code == 404


# ---------------------------------------------------------------------------
# application factory
# ---------------------------------------------------------------------------
def test_rf01_main_exposes_a_module_level_app_and_a_factory():
    main = importlib.import_module("app.main")
    assert callable(main.create_app)
    assert main.app.title == "Detective AI"


# ---------------------------------------------------------------------------
# composition by the lifespan with AI_PROVIDER=fake (Issue #20, option A)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_rf01_issue20_lifespan_with_fake_provider_labels_the_case_as_template(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    import httpx

    config = importlib.import_module("app.config")
    main = importlib.import_module("app.main")
    db_file = tmp_path / "lifespan.sqlite3"
    monkeypatch.setenv("DETECTIVE_DB_PATH", str(db_file))
    monkeypatch.setenv("AI_PROVIDER", "fake")
    monkeypatch.setenv("FAKE_AI_MODE", "valid")
    monkeypatch.setenv("NARRATIVE_FALLBACK", "off")
    monkeypatch.setenv("FRONTEND_DIST", str(tmp_path / "no-dist"))
    application = main.create_app(config.Settings.from_env())  # no injected service

    async with application.router.lifespan_context(application):
        transport = httpx.ASGITransport(app=application)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            created = await client.post("/api/games", json={"level": "easy"})
            assert created.status_code == 201
            game_id = created.json()["game_id"]
            fetched = await client.get(f"/api/games/{game_id}")

    assert fetched.status_code == 200
    assert fetched.json()["origin"] == "template"
    assert query_one(db_file, "SELECT origin FROM games") == "template"
    assert query_one(db_file, "SELECT model_id FROM games") == "fake"
    for response in (created, fetched):
        lowered = response.text.lower()
        assert "model_id" not in lowered
        assert "fake" not in lowered


# ---------------------------------------------------------------------------
# unexpected errors: INTERNAL_ERROR (Issue #20, D10)
# ---------------------------------------------------------------------------
MSG_INTERNAL = ("INTERNAL_ERROR", "Se produjo un error interno. Inténtalo de nuevo.")
SECRET_PATH = "C:\\Users\\secret\\db.sqlite3"
SECRET_SQL = "SELECT seed FROM case_solution"
SECRET_SEED = "7340182956431002"
LOCKED_TEXT = "database is locked while writing C:\\ruta\\detective.db"
LEAK_TEXTS = (SECRET_PATH, SECRET_SQL, SECRET_SEED, "C:\\ruta", "database is locked")


class LockedOnceRepository:
    """Repository whose first save fails like a lock timeout; later saves delegate."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.saves = 0

    def save_new_case(
        self, approved: Any, *, seed: int, model_id: str | None, attempts: int
    ) -> str:
        self.saves += 1
        if self.saves == 1:
            raise sqlite3.OperationalError(LOCKED_TEXT)
        return self._inner.save_new_case(
            approved, seed=seed, model_id=model_id, attempts=attempts
        )

    def get_public_case(self, game_id: str) -> Any:
        return self._inner.get_public_case(game_id)

    def inspect_location(self, game_id: str, location_id: str) -> Any:
        return self._inner.inspect_location(game_id, location_id)

    def list_discovered_evidence(self, game_id: str) -> Any:
        return self._inner.list_discovered_evidence(game_id)


def quiet_client(app: Any) -> Any:
    """Client that turns an unhandled app exception into a response instead of raising."""
    import httpx

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    return httpx.AsyncClient(transport=transport, base_url="http://testserver")


def assert_no_leak(text: str) -> None:
    found = [value for value in (*LEAK_TEXTS, "Traceback") if value in text]
    assert not found, f"leaked: {found}"


@pytest.mark.anyio
@pytest.mark.parametrize("suffix", ["", "/evidence"], ids=["case-file", "evidence-list"])
async def test_rf03_issue20_unexpected_read_error_is_a_fixed_500_without_leaks(
    api_factory: Any,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    suffix: str,
):
    caplog.set_level(logging.DEBUG)

    async def boom(_game_id: str) -> Any:
        raise RuntimeError(f"{SECRET_PATH} {SECRET_SQL} {SECRET_SEED}")

    async with api_factory(seeds=seed_pairs(1)) as env:
        monkeypatch.setattr(env.service, "get_case", boom)
        async with quiet_client(env.app) as client:
            response = await client.get(f"/api/games/{uuid.uuid4()}{suffix}")
    assert response.status_code == 500
    assert response.json() == error_body(MSG_INTERNAL)
    assert "application/json" in response.headers["content-type"]
    assert_no_leak(response.text)
    assert_no_leak(caplog.text)
    for record in caplog.records:
        assert_no_leak(record.getMessage())


@pytest.mark.anyio
async def test_rf01_issue20_sqlite_lock_on_save_is_a_fixed_500_and_releases_the_lock(
    api_factory: Any, caplog: pytest.LogCaptureFixture
):
    caplog.set_level(logging.DEBUG)
    async with api_factory(
        seeds=seed_pairs(2), repository_factory=LockedOnceRepository
    ) as env:
        async with quiet_client(env.app) as client:
            failed = await client.post("/api/games", json={"level": "easy"})
            rows_after_failure = count_rows(env.db_path, "games")
            retry = await client.post("/api/games", json={"level": "easy"})
        assert failed.status_code == 500
        assert failed.json() == error_body(MSG_INTERNAL)
        assert "OperationalError" not in failed.text
        assert_no_leak(failed.text)
        assert rows_after_failure == 0
        assert retry.status_code == 201  # the generation lock was released
        assert count_rows(env.db_path, "games") == 1
    assert_no_leak(caplog.text)
    for record in caplog.records:
        assert_no_leak(record.getMessage())
