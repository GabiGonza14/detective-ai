"""Red-phase leak scan of the public API and of the logs (task T10).

Spec refs: R-8, R-9, R-11, R-12; AC-12..AC-14, AC-16, AC-17, AC-30, AC-33, AC-34; plan 5.1
(seed isolation), plan 12 (leak scan) and D10 (logs without private data).

Twenty Fake games are played with injected, known seeds. Every response (case file,
inspections of all locations, evidence lists and error bodies) and the captured logs
(default INFO level and DEBUG) are scanned for private keys and private values: engine seed,
narrative seed (and `seed + attempt`), method and motive texts, secrets, alibi texts,
canonical keys and the real theft time. The theft `HH:MM` may only appear inside the
description of a discovered evidence whose canonical `base_text` contains it (AC-33; since
D19 evidence descriptions are always the exact `base_text` of the engine, never LLM text).

Red-phase note: production modules are imported lazily (through `api_factory` and the
fixtures), so each test fails on its own while they do not exist.
"""

from __future__ import annotations

import copy
import functools
import importlib
import json
import logging
import re
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, NamedTuple

import _interrogation_api_helpers as iapi
import _s4_api_helpers as s4h
import pytest

from app.domain.models import normalize_text

GAMES = 20
RETRY_GAMES = 3  # the first games need a retry so that the policy logs something
ENGINE_BASE = 4_100_270_693_552_018_419
NARRATIVE_BASE = 2_380_194_657_103_926_058
MARKER = "ZZ_PROVIDER_TEXT_90417"
HHMM_RE = re.compile(r"\b\d{2}:\d{2}\b")
UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
NEVER_PRESENT_KEYS = frozenset(
    {
        "seed",
        "engine_seed",
        "narrative_seed",
        "culprit",
        "culprit_id",
        "culprit_key",
        "method",
        "motive",
        "timeline",
        "alibi",
        "declared_alibi",
        "whereabouts",
        "authorized_facts",
        "secret",
        "stance",
        "points_to",
        "subject_key",
        "evidence_count",
        "theft_time",
        "crime_time",
        "engine_version",
        "catalog_version",
        "model_id",
        "solution",
    }
)
FAILURE_EXPECTATIONS = {
    "facts": (500, ("GENERATION_FAILED", "No se pudo generar el caso. Inténtalo de nuevo.")),
    "narrative": (502, ("GENERATION_FAILED", "No se pudo generar el caso. Inténtalo de nuevo.")),
    "unavailable": (
        503,
        ("AI_UNAVAILABLE", "El generador no está disponible. Inténtalo de nuevo."),
    ),
    "timeout": (504, ("GENERATION_TIMEOUT", "La generación tardó demasiado.")),
}


class Exchange(NamedTuple):
    label: str
    game: int | None
    status: int
    text: str
    payload: Any


class StubEngine:
    """Engine double that always returns the same (possibly invalid) case."""

    def __init__(self, case: Any) -> None:
        self.case = case

    def generate(self, *, level: Any, seed: int) -> Any:
        return self.case


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def seed_pairs(count: int) -> list[int]:
    seeds: list[int] = []
    for index in range(count):
        seeds.append(ENGINE_BASE + index * 150_001_000_017)
        seeds.append(NARRATIVE_BASE + index * 170_003_000_023)
    return seeds


def hhmm(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def theft_time(case: Any) -> str:
    return hhmm(next(e.minute for e in case.solution.timeline.events if e.kind.value == "theft"))


def json_keys(value: Any) -> Iterator[str]:
    if isinstance(value, dict):
        for key, item in value.items():
            yield str(key).lower()
            yield from json_keys(item)
    elif isinstance(value, list):
        for item in value:
            yield from json_keys(item)


def split_evidence_descriptions(payload: Any) -> tuple[Any, list[str]]:
    """Copy of `payload` without evidence descriptions, and those descriptions."""
    stripped = copy.deepcopy(payload)
    found: list[str] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            for key, item in node.items():
                if key == "evidence" and isinstance(item, list):
                    for entry in item:
                        if isinstance(entry, dict) and "description" in entry:
                            found.append(entry["description"])
                            entry["description"] = ""
                else:
                    walk(item)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(stripped)
    return stripped, found


def private_values(case: Any, engine_seed: int, narrative_seed: int) -> list[str]:
    """Values that no response or log may contain (authorized facts are excluded on purpose:
    some repeat public text such as the suspect's job)."""
    solution = case.solution
    values = [str(engine_seed)] + [str(narrative_seed + attempt) for attempt in range(3)]
    values += [solution.method_text, solution.motive_text]
    for suspect in case.suspects:
        values += [suspect.private.secret, suspect.private.declared_alibi.base_text]
    return values


def private_keys(case: Any) -> list[str]:
    solution = case.solution
    keys = [solution.culprit_key, solution.method_id, solution.motive_id]
    keys += [loc.key for loc in case.locations]
    keys += [s.public.key for s in case.suspects]
    keys += [e.key for e in case.evidence]
    keys += [e.template_id for e in case.evidence]
    keys += [case.engine_version, case.catalog_version]
    return keys


def public_texts(case: Any) -> list[str]:
    """Public texts: fine in responses (when discovered) but never in logs."""
    return [case.victim.base_description, *(e.base_text for e in case.evidence)]


def assert_absent(text: str, forbidden: list[str], where: str = "") -> None:
    haystack = normalize_text(text)
    found = [value for value in forbidden if normalize_text(value) in haystack]
    assert not found, f"{where}: private values found: {found}"


def assert_no_keys(text: str, keys: list[str], where: str = "") -> None:
    haystack = normalize_text(UUID_RE.sub("<id>", text))
    found = [k for k in keys if re.search(rf"\b{re.escape(normalize_text(k))}\b", haystack)]
    assert not found, f"{where}: canonical keys found: {found}"


async def post_unimplemented_level(client: Any) -> Any:
    """`POST /api/games` for a valid level that is not implemented (422 LEVEL_NOT_AVAILABLE).

    Hard is implemented since S4-T18, so it is simulated unimplemented for this one request.
    """
    with pytest.MonkeyPatch.context() as patch:
        s4h.simulate_unimplemented_hard(patch)
        return await client.post("/api/games", json={"level": "hard"})


async def play_everything(env: Any, count: int = GAMES) -> list[Exchange]:
    """Create `count` games and exercise every public route, recording every response."""
    exchanges: list[Exchange] = []

    async def record(label: str, game: int | None, response: Any) -> Any:
        exchanges.append(
            Exchange(label, game, response.status_code, response.text, response.json())
        )
        return response

    client = env.client
    await record("levels", None, await client.get("/api/levels"))
    game_ids: list[str] = []
    for index in range(count):
        if index < RETRY_GAMES:
            env.fake.push_broken_json()
        response = await record(
            "create", index, await client.post("/api/games", json={"level": "easy"})
        )
        assert response.status_code == 201
        game_ids.append(response.json()["game_id"])

    for index, game_id in enumerate(game_ids):
        base = f"/api/games/{game_id}"
        case_before = await record("case_before", index, await client.get(base))
        await record("evidence_before", index, await client.get(f"{base}/evidence"))
        locations = case_before.json()["locations"]
        for location in locations:
            path = f"{base}/locations/{location['id']}/inspection"
            await record("inspect", index, await client.post(path))
        first = f"{base}/locations/{locations[0]['id']}/inspection"
        await record("reinspect", index, await client.post(first))
        await record("case_after", index, await client.get(base))
        await record("evidence_after", index, await client.get(f"{base}/evidence"))

    game_id = game_ids[0]
    missing = "00000000-0000-4000-8000-000000000000"
    errors = [
        await client.get(f"/api/games/{missing}"),
        await client.get(f"/api/games/{missing}/evidence"),
        await client.post(f"/api/games/{missing}/locations/{missing}/inspection"),
        await client.post(f"/api/games/{game_id}/locations/{missing}/inspection"),
        await client.get("/api/games/not-a-uuid"),
        await client.post("/api/games", json={"level": "x"}),
        await post_unimplemented_level(client),
        await client.post(
            "/api/games", content=b"{broken", headers={"content-type": "application/json"}
        ),
        await client.get("/api/inexistente"),
    ]
    for response in errors:
        assert response.status_code >= 400
        await record("error", None, response)
    return exchanges


class World(NamedTuple):
    references: list[Any]
    engine_seeds: list[int]
    narrative_seeds: list[int]
    exchanges: list[Exchange]


async def play(api_factory: Any, reference_case: Callable[[int], Any]) -> World:
    seeds = seed_pairs(GAMES)
    engine_seeds, narrative_seeds = seeds[0::2], seeds[1::2]
    references = [reference_case(seed) for seed in engine_seeds]
    async with api_factory(seeds=seeds) as env:
        exchanges = await play_everything(env)
    return World(references, engine_seeds, narrative_seeds, exchanges)


def all_private_values(world: World) -> list[str]:
    values: list[str] = []
    for case, engine_seed, narrative_seed in zip(
        world.references, world.engine_seeds, world.narrative_seeds, strict=True
    ):
        values += private_values(case, engine_seed, narrative_seed)
    return values


# ---------------------------------------------------------------------------
# fixtures
# ---------------------------------------------------------------------------
@pytest.fixture
def reference_case() -> Callable[[int], Any]:
    models = importlib.import_module("app.domain.models")
    facts_engine = importlib.import_module("app.domain.facts_engine")
    easy = importlib.import_module("app.domain.catalogs.easy_v1")
    engine = facts_engine.CaseFactsEngine(catalog=easy)

    def _make(seed: int) -> Any:
        return engine.generate(level=models.Level.EASY, seed=seed)

    return _make


# ---------------------------------------------------------------------------
# the scanner itself must detect leaks (guards against vacuous scans)
# ---------------------------------------------------------------------------
def test_rf01_ac14_scanner_detects_leaked_values_and_keys():
    with pytest.raises(AssertionError):
        assert_absent(f"respuesta {ENGINE_BASE}", [str(ENGINE_BASE)])
    with pytest.raises(AssertionError):
        assert_no_keys("la clave s2 aparece", ["s2"])
    assert_no_keys("id 123e4567-e89b-42d3-a456-426614174000 limpio", ["e89b"])
    assert list(json_keys({"a": [{"Seed": 1}]})) == ["a", "seed"]


# ---------------------------------------------------------------------------
# responses
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_rf01_ac14_no_response_has_a_private_key(
    api_factory: Any, reference_case: Callable[[int], Any]
):
    world = await play(api_factory, reference_case)
    assert sum(1 for ex in world.exchanges if ex.label == "inspect") == GAMES * 4
    for ex in world.exchanges:
        leaked = NEVER_PRESENT_KEYS.intersection(json_keys(ex.payload))
        assert not leaked, f"{ex.label} (game {ex.game}): private keys {sorted(leaked)}"


@pytest.mark.anyio
async def test_rf01_ac14_ac30_no_response_has_a_private_value_or_canonical_key(
    api_factory: Any, reference_case: Callable[[int], Any]
):
    world = await play(api_factory, reference_case)
    values = all_private_values(world)
    keys = [key for case in world.references for key in private_keys(case)]
    for ex in world.exchanges:
        where = f"{ex.label} (game {ex.game})"
        assert_absent(ex.text, values, where)
        assert_no_keys(ex.text, keys, where)


@pytest.mark.anyio
async def test_rf03_ac33_theft_time_appears_only_inside_discovered_evidence_that_has_it(
    api_factory: Any, reference_case: Callable[[int], Any]
):
    world = await play(api_factory, reference_case)
    for ex in world.exchanges:
        where = f"{ex.label} (game {ex.game})"
        if ex.game is None:
            assert not HHMM_RE.search(ex.text), where
            continue
        case = world.references[ex.game]
        theft = theft_time(case)
        stripped, descriptions = split_evidence_descriptions(ex.payload)
        assert theft not in json.dumps(stripped, ensure_ascii=False), where
        base_texts = {fact.base_text for fact in case.evidence}
        for description in descriptions:
            assert description in base_texts, where  # discovered evidence of this very game


@pytest.mark.anyio
async def test_rf03_ac33_case_file_shows_the_discovery_time_of_the_facts_not_the_theft(
    api_factory: Any, reference_case: Callable[[int], Any]
):
    world = await play(api_factory, reference_case)
    case_files = [ex for ex in world.exchanges if ex.label in ("case_before", "case_after")]
    assert len(case_files) == GAMES * 2
    for ex in case_files:
        case = world.references[ex.game]
        assert ex.payload["title"] == case.title
        assert ex.payload["discovery_time"] == hhmm(case.discovery_minute)
        assert ex.payload["discovery_time"] != theft_time(case)


@pytest.mark.anyio
async def test_rf06_ac16_ac34_case_files_and_empty_lists_never_include_evidence_texts(
    api_factory: Any, reference_case: Callable[[int], Any]
):
    world = await play(api_factory, reference_case)
    for ex in world.exchanges:
        if ex.game is None:
            continue
        case = world.references[ex.game]
        if ex.label in ("case_before", "case_after", "create"):
            for fact in case.evidence:
                assert fact.base_text not in ex.text, f"{ex.label} (game {ex.game})"
        if ex.label == "evidence_before":
            assert ex.payload == {"evidence": []}
        if ex.label == "evidence_after":
            assert len(ex.payload["evidence"]) == len(case.evidence)


@pytest.mark.anyio
async def test_rf06_ac27_reinspection_repeats_the_same_evidence(
    api_factory: Any, reference_case: Callable[[int], Any]
):
    world = await play(api_factory, reference_case)
    for game in range(GAMES):
        mine = [ex for ex in world.exchanges if ex.game == game]
        first_inspection = next(ex for ex in mine if ex.label == "inspect")
        reinspection = next(ex for ex in mine if ex.label == "reinspect")
        assert reinspection.payload == first_inspection.payload


# ---------------------------------------------------------------------------
# logs (D10)
# ---------------------------------------------------------------------------
@pytest.mark.anyio
@pytest.mark.parametrize("log_level", [logging.INFO, logging.DEBUG], ids=["info", "debug"])
async def test_rf01_ac14_ac30_logs_of_twenty_games_have_no_private_data(
    log_level: int,
    caplog: pytest.LogCaptureFixture,
    api_factory: Any,
    reference_case: Callable[[int], Any],
):
    caplog.set_level(log_level)
    world = await play(api_factory, reference_case)
    forbidden = all_private_values(world)
    for case in world.references:
        forbidden += public_texts(case)
    keys = [key for case in world.references for key in private_keys(case)]
    messages = "\n".join(record.getMessage() for record in caplog.records)
    assert_absent(caplog.text, forbidden, "caplog.text")
    assert_absent(messages, forbidden, "messages")
    assert_no_keys(messages, keys, "messages")
    for case in world.references:
        assert theft_time(case) not in messages


# ---------------------------------------------------------------------------
# failure paths: bodies and logs
# ---------------------------------------------------------------------------
@pytest.mark.anyio
@pytest.mark.parametrize("scenario", sorted(FAILURE_EXPECTATIONS))
async def test_rf01_ac14_ac15_failure_bodies_and_logs_have_no_private_data(
    scenario: str,
    caplog: pytest.LogCaptureFixture,
    api_factory: Any,
    reference_case: Callable[[int], Any],
):
    caplog.set_level(logging.DEBUG)
    ports = importlib.import_module("app.domain.ports")
    seeds = seed_pairs(1)
    case = reference_case(seeds[0])
    kwargs: dict[str, Any] = {"seeds": seeds}
    if scenario == "facts":
        invalid = case.model_copy(update={"evidence": case.evidence[:4]})
        stub = StubEngine(invalid)
        kwargs["engine_factory"] = lambda _real: stub
    if scenario == "timeout":
        kwargs["hard_limit_s"] = 0.05
    async with api_factory(**kwargs) as env:
        if scenario == "narrative":
            for _ in range(3):
                env.fake.push_broken_json()
        elif scenario == "unavailable":
            env.fake.push_error(ports.AiUnavailable(MARKER))
        elif scenario == "timeout":
            env.fake.push_valid(delay_s=2.0)
        response = await env.client.post("/api/games", json={"level": "easy"})

    status, (code, message) = FAILURE_EXPECTATIONS[scenario]
    assert response.status_code == status
    assert response.json() == {"error": {"code": code, "message": message}}
    forbidden = private_values(case, seeds[0], seeds[1]) + public_texts(case) + [MARKER]
    assert_absent(response.text, forbidden, "response")
    assert_absent(caplog.text, forbidden, "caplog.text")
    messages = "\n".join(record.getMessage() for record in caplog.records)
    assert theft_time(case) not in messages
    assert_no_keys(messages, private_keys(case), "messages")


# ===========================================================================
# Slice 2: interrogation routes (task S2-T9; S2-AC-15, S2-AC-35)
#
# Four Fake games are interrogated through the real app. Every response and error of the two
# new routes, and the logs, are scanned for the private data of the case: method, motive,
# theft time, seeds, secrets, alibis, authorized facts, canonical keys and the culprit key.
# The declared alibi of the asking suspect is the only private datum that may appear (it is
# the Fake's valid reply and the suspect is authorized to say it). The Fake also answers with
# replies that leak data on purpose: they must end in a fixed 502 that contains none of it.
# ===========================================================================
INTERROGATED_GAMES = 4
SUSPECTS = 3
PLAYER_TAG = "PREGUNTA-ZQ"
MISSING_ID = "00000000-0000-4000-8000-000000000000"
S2_NEVER_PRESENT_KEYS = NEVER_PRESENT_KEYS | {
    "context",
    "prompt",
    "feedback",
    "attempts",
    "history",
    "rejected",
    "rules",
    "codes",
    "raw",
    "draft",
    "num_ctx",
    "trace",
}
LEAK_VARIANTS = ("solution", "others", "time-and-culprit")
EXPECTED_S2_CODES = {
    "INVALID_MESSAGE",
    "INVALID_REQUEST",
    "SUSPECT_NOT_FOUND",
    "SUSPECT_UNAVAILABLE",
    "REPLY_TIMEOUT",
    "REPLY_FAILED",
}


class TurnExchange(NamedTuple):
    label: str
    game: int
    suspect: int | None  # asked suspect; None where no suspect is authorized to speak
    status: int
    text: str
    payload: Any


class InterrogationWorld(NamedTuple):
    references: list[Any]
    engine_seeds: list[int]
    narrative_seeds: list[int]
    exchanges: list[TurnExchange]
    sent: list[str]
    leaks: list[str]


@pytest.fixture
def open_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    return functools.partial(iapi.open_api, tmp_path, monkeypatch)


def leak_text(case: Any, index: int, variant: str) -> str:
    """A reply a compromised model could give: solution, other suspects' data, theft time."""
    solution = case.solution
    others = [s for position, s in enumerate(case.suspects) if position != index]
    culprit = next(s for s in case.suspects if s.public.key == solution.culprit_key)
    if variant == "solution":
        return f"{solution.method_text} {solution.motive_text}"
    if variant == "others":
        return f"{others[0].private.secret} {others[1].private.declared_alibi.base_text}"
    return f"El robo ocurrió a las {theft_time(case)}. {culprit.public.name} lo hizo."


async def play_interrogation(env: Any) -> tuple[list[TurnExchange], list[str], list[str]]:
    """Interrogate `INTERROGATED_GAMES` games through every success and error path."""
    ports = importlib.import_module("app.domain.ports")
    exchanges: list[TurnExchange] = []
    sent: list[str] = []
    leaks: list[str] = []
    games: list[Any] = []

    def record(label: str, g: int, s: int | None, response: Any, status: int) -> None:
        assert response.status_code == status, (label, response.status_code, response.text)
        exchanges.append(
            TurnExchange(label, g, s, response.status_code, response.text, response.json())
        )

    for g in range(INTERROGATED_GAMES):
        game = await iapi.make_game(env)
        games.append(game)
        for s in range(SUSPECTS):
            record("conv_empty", g, s, await iapi.get_conversation(env, game, s), 200)
            for n in range(2):
                message = f"{PLAYER_TAG}-{g}-{s}-{n} ¿qué puedes contarme?"
                sent.append(message)
                record("turn", g, s, await iapi.post_message(env, game, s, message), 201)
            record("conv_full", g, s, await iapi.get_conversation(env, game, s), 200)

        path = iapi.messages_path(game.id, game.suspect_ids[0])
        headers = {"content-type": "application/json"}
        body = f"{{broken {MARKER}".encode()
        broken = await env.client.post(path, content=body, headers=headers)
        bad_uuid = await env.client.get(iapi.conversation_path(f"{MARKER}-x", MISSING_ID))
        no_suspect = await env.client.get(iapi.conversation_path(game.id, MISSING_ID))
        no_game = await env.client.post(
            iapi.messages_path(MISSING_ID, MISSING_ID), json={"message": "hola"}
        )
        record("error", g, None, await iapi.post_message(env, game, 0, ""), 422)
        record("error", g, None, broken, 422)
        record("error", g, None, bad_uuid, 422)
        record("error", g, None, no_suspect, 404)
        record("error", g, None, no_game, 404)
        if g > 0:
            foreign = iapi.conversation_path(game.id, games[g - 1].suspect_ids[0])
            record("error", g, None, await env.client.get(foreign), 404)

        env.fake.push_reply(ports.AiUnavailable(MARKER))
        record("error", g, None, await iapi.post_message(env, game, 1, "hola"), 503)
        for _ in range(3):
            env.fake.push_reply(ports.AiTimeout())
        record("error", g, None, await iapi.post_message(env, game, 1, "hola"), 504)
        for position, variant in enumerate(LEAK_VARIANTS):
            index = position % SUSPECTS
            text = leak_text(game.case, index, variant)
            leaks.append(text)
            for _ in range(3):
                env.fake.push_reply(iapi.reply_json(text))
            record("leak", g, None, await iapi.post_message(env, game, index, "hola"), 502)
    return exchanges, sent, leaks


async def play_s2(open_api: Any) -> InterrogationWorld:
    async with open_api(games=INTERROGATED_GAMES) as env:
        exchanges, sent, leaks = await play_interrogation(env)
        engine_seeds, narrative_seeds = env.engine_seeds, env.narrative_seeds
    references = [iapi.reference_case(seed) for seed in engine_seeds]
    return InterrogationWorld(references, engine_seeds, narrative_seeds, exchanges, sent, leaks)


def payload_strings(node: Any) -> list[str]:
    if isinstance(node, dict):
        return [text for value in node.values() for text in payload_strings(value)]
    if isinstance(node, list):
        return [text for value in node for text in payload_strings(value)]
    return [node] if isinstance(node, str) else []


def scrub(payload: Any, allowed: str) -> str:
    """Normalized strings of `payload`, without the alibi the suspect may say."""
    cleaned = []
    for text in payload_strings(payload):
        normalized = normalize_text(text)
        cleaned.append(normalized.replace(normalize_text(allowed), "") if allowed else normalized)
    return "\n".join(cleaned)


def foreign_facts(case: Any, own: Any | None) -> list[str]:
    """Authorized facts of the other suspects (all of them where nobody speaks)."""
    mine = set(own.private.authorized_facts) if own is not None else set()
    return [
        fact
        for suspect in case.suspects
        for fact in suspect.private.authorized_facts
        if fact not in mine
    ]


@pytest.mark.anyio
async def test_s2_ac15_the_interrogation_exercise_covers_every_path(open_api: Any):
    world = await play_s2(open_api)
    labels = [ex.label for ex in world.exchanges]
    assert labels.count("turn") == INTERROGATED_GAMES * SUSPECTS * 2
    assert labels.count("conv_empty") == labels.count("conv_full") == INTERROGATED_GAMES * 3
    assert labels.count("leak") == INTERROGATED_GAMES * len(LEAK_VARIANTS)
    codes = {ex.payload["error"]["code"] for ex in world.exchanges if ex.status >= 400}
    assert EXPECTED_S2_CODES <= codes


@pytest.mark.anyio
async def test_s2_ac15_no_new_response_has_a_private_key(open_api: Any):
    world = await play_s2(open_api)
    for ex in world.exchanges:
        leaked = S2_NEVER_PRESENT_KEYS.intersection(json_keys(ex.payload))
        assert not leaked, f"{ex.label} (game {ex.game}): private keys {sorted(leaked)}"


@pytest.mark.anyio
async def test_s2_ac15_no_new_response_has_a_private_value_or_canonical_key(open_api: Any):
    world = await play_s2(open_api)
    values = all_private_values(world) + [MARKER]
    keys = [key for case in world.references for key in private_keys(case)]
    for ex in world.exchanges:
        case = world.references[ex.game]
        own = case.suspects[ex.suspect] if ex.suspect is not None else None
        allowed = own.private.declared_alibi.base_text if own is not None else ""
        haystack = scrub(ex.payload, allowed)
        where = f"{ex.label} (game {ex.game}, suspect {ex.suspect})"
        forbidden = values + foreign_facts(case, own)
        found = [value for value in forbidden if normalize_text(value) in haystack]
        assert not found, f"{where}: private values found: {found}"
        assert_no_keys(haystack, keys, where)
        assert theft_time(case) not in haystack, where


@pytest.mark.anyio
async def test_s2_ac15_replies_that_leak_end_in_a_fixed_502_that_contains_none_of_it(
    open_api: Any,
):
    world = await play_s2(open_api)
    leaking = [ex for ex in world.exchanges if ex.label == "leak"]
    assert len(leaking) == INTERROGATED_GAMES * len(LEAK_VARIANTS)
    for ex in leaking:
        assert ex.status == 502
        assert ex.payload == iapi.error_body(iapi.MSG_REPLY_FAILED)
        assert ex.text.count("{") == 2  # {"error": {"code", "message"}} and nothing more
    for text in world.leaks:
        for ex in leaking:
            assert normalize_text(text) not in normalize_text(ex.text)


@pytest.mark.anyio
async def test_s2_ac15_every_new_error_is_one_of_the_fixed_messages(open_api: Any):
    world = await play_s2(open_api)
    for ex in world.exchanges:
        if ex.status < 400:
            continue
        where = f"{ex.label} (game {ex.game})"
        assert set(ex.payload) == {"error"}, where
        assert set(ex.payload["error"]) == {"code", "message"}, where
        found = (ex.status, ex.payload["error"]["code"], ex.payload["error"]["message"])
        assert found in iapi.NEW_ROUTE_ERRORS, f"{where}: {found}"


@pytest.mark.anyio
@pytest.mark.parametrize("log_level", [logging.INFO, logging.DEBUG], ids=["info", "debug"])
async def test_s2_ac35_logs_of_the_interrogation_have_no_private_or_conversation_data(
    log_level: int, caplog: pytest.LogCaptureFixture, open_api: Any
):
    caplog.set_level(log_level)
    world = await play_s2(open_api)
    forbidden = all_private_values(world) + world.sent + world.leaks + [MARKER]
    keys = [key for case in world.references for key in private_keys(case)]
    # The httpx logger belongs to the test CLIENT (it logs the URL the test itself
    # sends), not to the server. Every other logger is still checked, including
    # the formatted exception text of each record.
    server_records = [
        record
        for record in caplog.records
        if record.name != "httpx" and not record.name.startswith("httpx.")
    ]
    server_text = "\n".join(caplog.handler.format(record) for record in server_records)
    messages = "\n".join(record.getMessage() for record in server_records)
    assert_absent(server_text, forbidden, "caplog.text (server loggers)")
    assert_absent(messages, forbidden, "messages")
    assert_no_keys(messages, keys, "messages")
    for case in world.references:
        assert theft_time(case) not in messages


# ===========================================================================
# S4-T18 (Red): one Hard game (5 suspects, 2 evasive, no hints) scanned like the other levels,
# added next to the scans above without removing any of them (plan 6.8).
# ===========================================================================
HARD_SUSPECTS = 5
HARD_REPLY_LABELS = {"turn", "conv"}  # a reply repeats the declared alibi on purpose


@pytest.fixture
def open_s4_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """S4 harness: like `open_api` plus NoteService and HintService (as `app/main.py` wires)."""
    return functools.partial(s4h.open_s4, tmp_path, monkeypatch)


class HardWorld(NamedTuple):
    case: Any
    engine_seed: int
    narrative_seed: int
    exchanges: list[Exchange]
    sent: list[str]


def hard_reference(seed: int) -> Any:
    facts_engine = importlib.import_module("app.domain.facts_engine")
    models = importlib.import_module("app.domain.models")
    easy = importlib.import_module("app.domain.catalogs.easy_v1")
    engine = facts_engine.CaseFactsEngine(catalog=easy)
    return engine.generate(level=models.Level.HARD, seed=seed)


async def play_hard(open_api: Any) -> HardWorld:
    """One Hard game through every pre-closure route, never closed."""
    exchanges: list[Exchange] = []
    sent: list[str] = []

    async def rec(label: str, response: Any) -> Any:
        payload = response.json() if response.content else None
        exchanges.append(Exchange(label, 0, response.status_code, response.text, payload))
        return response

    async with open_api(games=1) as env:
        c = env.client
        created = await rec("create", await c.post("/api/games", json={"level": "hard"}))
        assert created.status_code == 201, created.text
        game_id = created.json()["game_id"]
        case = (await rec("case", await c.get(f"/api/games/{game_id}"))).json()
        assert len(case["suspects"]) == HARD_SUSPECTS
        await rec("evidence_before", await c.get(f"/api/games/{game_id}/evidence"))
        for location in case["locations"]:
            path = f"/api/games/{game_id}/locations/{location['id']}/inspection"
            await rec("inspect", await c.post(path))
        await rec("evidence_after", await c.get(f"/api/games/{game_id}/evidence"))
        for suspect in case["suspects"]:
            question = f"{PLAYER_TAG}-{suspect['id'][:8]}"
            sent.append(question)
            path = iapi.messages_path(game_id, suspect["id"])
            await rec("turn", await c.post(path, json={"message": question}))
            await rec("conv", await c.get(iapi.conversation_path(game_id, suspect["id"])))
        await rec("hints", await c.get(f"/api/games/{game_id}/hints"))
        await rec("hint_limit", await c.post(f"/api/games/{game_id}/hints"))
        await rec("result_open", await c.get(f"/api/games/{game_id}/accusation"))
        await rec("list", await c.get("/api/games"))
        engine_seed, narrative_seed = env.engine_seeds[0], env.narrative_seeds[0]
    return HardWorld(hard_reference(engine_seed), engine_seed, narrative_seed, exchanges, sent)


@pytest.mark.anyio
async def test_s4_ac19b_a_hard_game_is_played_through_every_pre_closure_route(
    open_s4_api: Any,
):
    world = await play_hard(open_s4_api)
    by_label: dict[str, list[Exchange]] = {}
    for ex in world.exchanges:
        by_label.setdefault(ex.label, []).append(ex)
    assert by_label["case"][0].payload["level"] == "hard"
    assert [ex.status for ex in by_label["turn"]] == [201] * HARD_SUSPECTS
    assert [ex.status for ex in by_label["hint_limit"]] == [409]
    assert by_label["result_open"][0].status == 409
    assert all(ex.status != 500 for ex in world.exchanges)


@pytest.mark.anyio
async def test_s4_ac19b_a_hard_game_has_no_private_key_before_the_closing(open_s4_api: Any):
    world = await play_hard(open_s4_api)
    for ex in world.exchanges:
        leaked = S2_NEVER_PRESENT_KEYS.intersection(json_keys(ex.payload))
        assert not leaked, f"{ex.label}: private keys {sorted(leaked)}"


@pytest.mark.anyio
async def test_s4_ac19b_a_hard_game_has_no_solution_or_private_value_before_the_closing(
    open_s4_api: Any,
):
    world = await play_hard(open_s4_api)
    case = world.case
    keys = private_keys(case)
    everything = private_values(case, world.engine_seed, world.narrative_seed)
    solution_only = [
        str(world.engine_seed),
        *(str(world.narrative_seed + attempt) for attempt in range(3)),
        case.solution.method_text,
        case.solution.motive_text,
    ]
    for ex in world.exchanges:
        stripped, _ = split_evidence_descriptions(ex.payload)
        haystack = normalize_text(json.dumps(stripped, ensure_ascii=False))
        values = solution_only if ex.label in HARD_REPLY_LABELS else everything
        found = [v for v in values if normalize_text(v) in haystack]
        assert not found, f"{ex.label}: {found}"
        assert_no_keys(haystack, keys, ex.label)


@pytest.mark.anyio
async def test_s4_ac19b_a_hard_game_never_shows_the_theft_time_before_the_closing(
    open_s4_api: Any,
):
    world = await play_hard(open_s4_api)
    theft = theft_time(world.case)
    for ex in world.exchanges:
        assert not re.search(r"\d{2}:\d{2} — ", ex.text), ex.label  # no real-timeline lines
        if ex.label in HARD_REPLY_LABELS | {"case"}:
            continue  # replies quote alibi hours; the case file shows only the discovery time
        stripped, _ = split_evidence_descriptions(ex.payload)
        assert theft not in json.dumps(stripped, ensure_ascii=False), ex.label


@pytest.mark.anyio
@pytest.mark.parametrize("log_level", [logging.INFO, logging.DEBUG], ids=["info", "debug"])
async def test_s4_ac19b_logs_of_a_hard_game_have_no_private_or_conversation_data(
    log_level: int, caplog: pytest.LogCaptureFixture, open_s4_api: Any
):
    caplog.set_level(log_level)
    world = await play_hard(open_s4_api)
    forbidden = private_values(world.case, world.engine_seed, world.narrative_seed) + world.sent
    server_records = [
        record
        for record in caplog.records
        if record.name != "httpx" and not record.name.startswith("httpx.")
    ]
    messages = "\n".join(record.getMessage() for record in server_records)
    assert_absent(messages, forbidden, "messages")
    assert_no_keys(messages, private_keys(world.case), "messages")
    assert theft_time(world.case) not in messages
