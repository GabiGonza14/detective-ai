"""Red-phase integration tests for the SQLite persistence layer (task T8).

Spec refs: R-7, R-12, R-13, R-14; BR-11; AC-11, AC-15, AC-25, AC-26, AC-27, AC-29,
AC-33 (plan sections 5.1 and 8).

ASSUMED CONTRACT (for the developer; the tests do not import the CaseRepository port):

    from app.infra.sqlite_repository import SqliteCaseRepository
    repo = SqliteCaseRepository(path: str)    # file path; applies infra/schema.sql
                                              # when PRAGMA user_version == 0
    repo.save_new_case(approved, *, seed: int, model_id: str | None, attempts: int) -> str
        # game_id as a UUID string; one BEGIN IMMEDIATE transaction; a failing INSERT
        # propagates the original sqlite3.IntegrityError (not wrapped) and rolls back.
    repo.get_public_case(game_id) -> dict | None      # None for an unknown game
        {"game_id": str, "title": str, "discovery_minute": int, "origin": str,
         "victim": {"name", "relation", "text"}, "item": {"name", "text"},
         "suspects": [{"id", "name", "role", "text"}],            # in case order
         "locations": [{"id", "name", "text", "inspected": bool}]}  # in case order
    repo.inspect_location(game_id, location_id) -> list[dict]
        # public evidences of that place: {"id", "location_id", "text"}; idempotent
    repo.list_discovered_evidence(game_id) -> list[dict]   # same shape, only inspected places

Tables and columns required (plan section 8; ids are free-form strings):
    games(id, level, origin, created_at, engine_version, catalog_version, model_id, attempts)
    case_public(game_id, title, discovery_minute, victim_name, victim_relation, victim_text,
                item_name, item_text); locations(id, game_id, name, text, display_order);
    suspects_public(id, game_id, name, role, text, display_order);
    evidence_public(id, game_id, location_id, text, display_order);
    case_solution(game_id, seed, culprit_suspect_id, method_id, method_text, motive_id,
                  motive_text, timeline_json)  # timeline_json = Timeline.model_dump(mode="json")
    suspect_private(suspect_id, game_id, cooperative, declared_alibi_json, whereabouts_json,
                    secret, authorized_facts_json);
    evidence_private(evidence_id, game_id, kind, stance, subject_suspect_id, fact_json);
    location_inspections(game_id, location_id, inspected_at)  # PK (game_id, location_id)

Atomicity (AC-15) is forced deterministically: after the migration the test installs
`BEFORE INSERT ON <table> ... RAISE(ABORT)` on one table and calls save_new_case.
"""

from __future__ import annotations

import importlib
import json
import re
import sqlite3
import time
import uuid
from pathlib import Path
from typing import Any

import pytest

PRIVATE_LABELS = (
    "method_text", "motive_text", "secret", "alibi_text", "authorized_facts", "seed", "stance",
)
PUBLIC_TABLES = ("games", "case_public", "locations", "suspects_public", "evidence_public")
PRIVATE_TABLES = ("case_solution", "suspect_private", "evidence_private")
FACT_TABLES = (*PUBLIC_TABLES[1:], *PRIVATE_TABLES)
INSERTED_TABLES = (*PUBLIC_TABLES, *PRIVATE_TABLES)
INSPECTIONS = "location_inspections"
ALL_TABLES = (*INSERTED_TABLES, INSPECTIONS)
PROTECTED_GAME_COLUMNS = (
    "level", "origin", "created_at", "engine_version", "catalog_version", "model_id",
    "attempts",
)
FORBIDDEN_PUBLIC_COLUMNS = re.compile(
    r"theft|crime|evidence_count|evidences_count|n_evidence|num_evidence|culprit|seed"
    r"|stance|secret|alibi|whereabouts|timeline|method|motive|authorized",
    re.IGNORECASE,
)
SENTINEL_TIME = "2000-01-01T00:00:00+00:00"


def _open_repo(path: Path) -> Any:
    module = importlib.import_module("app.infra.sqlite_repository")
    return module.SqliteCaseRepository(str(path))


def _rows(conn: sqlite3.Connection, table: str) -> list[tuple[Any, ...]]:
    return conn.execute(f"SELECT * FROM {table}").fetchall()


def _columns(conn: sqlite3.Connection, table: str) -> list[str]:
    return [row[1] for row in conn.execute(f"PRAGMA table_info({table})")]


def _text_of(conn: sqlite3.Connection, tables: tuple[str, ...]) -> str:
    return " | ".join(str(v) for t in tables for row in _rows(conn, t) for v in row)


def _snapshot(conn: sqlite3.Connection) -> dict[str, list[tuple[Any, ...]]]:
    return {t: sorted(_rows(conn, t), key=repr) for t in FACT_TABLES}


def _counts(conn: sqlite3.Connection) -> dict[str, int]:
    return {t: len(_rows(conn, t)) for t in ALL_TABLES}


def _texts_at(case: Any, location_key: str) -> list[str]:
    return sorted(e.base_text for e in case.evidence if e.location_key == location_key)


def _location_ids(public: dict[str, Any], case: Any) -> dict[str, str]:
    """Map canonical location key -> public location id (by unique name)."""
    by_name = {loc["name"]: loc["id"] for loc in public["locations"]}
    return {loc.key: by_name[loc.name] for loc in case.locations}


def _private_values(case: Any, seed: int) -> dict[str, list[str]]:
    return {
        "method_text": [case.solution.method_text],
        "motive_text": [case.solution.motive_text],
        "secret": [s.private.secret for s in case.suspects],
        "alibi_text": [s.private.declared_alibi.base_text for s in case.suspects],
        "authorized_facts": [f for s in case.suspects for f in s.private.authorized_facts],
        "seed": [str(seed)],
        "stance": ["incriminating", "exculpatory"],
    }


# --------------------------------------------------------------------------- AC-11
def test_ac11_save_returns_uuid_and_fills_every_table(
    repo: Any, approved: Any, conn: sqlite3.Connection, engine_seed: int
) -> None:
    game_id = repo.save_new_case(approved, seed=engine_seed, model_id=None, attempts=1)
    other_id = repo.save_new_case(approved, seed=engine_seed, model_id=None, attempts=1)
    case = approved.facts
    n = 2 * len(case.evidence)
    # Order of ALL_TABLES: games, case_public, locations, suspects_public, evidence_public,
    # case_solution, suspect_private, evidence_private, location_inspections.
    expected = dict(zip(ALL_TABLES, (2, 2, 8, 6, n, 2, 6, n, 0), strict=True))
    assert str(uuid.UUID(game_id)) == game_id
    assert game_id != other_id
    assert _counts(conn) == expected


def test_ac11_games_row_records_versions_and_generation_metadata(
    game_id: str, case: Any, conn: sqlite3.Connection, model_id: str, attempts: int
) -> None:
    row = conn.execute(
        "SELECT level, origin, engine_version, catalog_version, model_id, attempts "
        "FROM games WHERE id = ?",
        (game_id,),
    ).fetchone()
    assert row == ("easy", "template", case.engine_version, case.catalog_version,
                   model_id, attempts)


@pytest.mark.parametrize("table", PUBLIC_TABLES)
def test_ac11_public_tables_have_no_private_or_theft_columns(
    table: str, repo: Any, conn: sqlite3.Connection
) -> None:
    offending = [c for c in _columns(conn, table) if FORBIDDEN_PUBLIC_COLUMNS.search(c)]
    assert offending == []


@pytest.mark.parametrize("label", PRIVATE_LABELS)
def test_ac11_private_values_absent_from_public_tables(
    label: str, game_id: str, case: Any, conn: sqlite3.Connection, engine_seed: int
) -> None:
    public_text = _text_of(conn, PUBLIC_TABLES)
    leaked = [v for v in _private_values(case, engine_seed)[label] if v in public_text]
    assert leaked == []


@pytest.mark.parametrize("label", PRIVATE_LABELS)
def test_ac11_private_values_present_in_private_tables(
    label: str, game_id: str, case: Any, conn: sqlite3.Connection, engine_seed: int
) -> None:
    private_text = _text_of(conn, PRIVATE_TABLES)
    missing = [v for v in _private_values(case, engine_seed)[label] if v not in private_text]
    assert missing == []


def test_ac11_seed_is_stored_in_case_solution(
    game_id: str, conn: sqlite3.Connection, engine_seed: int
) -> None:
    stored = conn.execute(
        "SELECT seed FROM case_solution WHERE game_id = ?", (game_id,)
    ).fetchone()
    assert stored == (engine_seed,)


def test_ac11_culprit_is_one_of_the_public_suspect_ids(
    game_id: str, conn: sqlite3.Connection
) -> None:
    culprit = conn.execute(
        "SELECT culprit_suspect_id FROM case_solution WHERE game_id = ?", (game_id,)
    ).fetchone()[0]
    suspect_ids = [r[0] for r in conn.execute("SELECT id FROM suspects_public")]
    assert culprit in suspect_ids


# --------------------------------------------------------------------------- AC-33
def test_ac33_theft_minute_only_inside_solution_timeline(
    game_id: str, case: Any, conn: sqlite3.Connection
) -> None:
    raw = conn.execute(
        "SELECT timeline_json FROM case_solution WHERE game_id = ?", (game_id,)
    ).fetchone()[0]
    events = json.loads(raw)["events"]
    theft_minutes = [e["minute"] for e in events if e["kind"] == "theft"]
    real_theft = next(e.minute for e in case.solution.timeline.events if e.kind == "theft")
    assert theft_minutes == [real_theft]
    assert real_theft != case.discovery_minute


def test_ac33_public_read_has_title_and_discovery_minute_from_engine(
    repo: Any, game_id: str, case: Any
) -> None:
    public = repo.get_public_case(game_id)
    assert public["title"] == case.title
    assert public["discovery_minute"] == case.discovery_minute
    assert public["origin"] == "template"


def test_ac33_public_read_exposes_no_theft_key_or_value(
    repo: Any, game_id: str, case: Any
) -> None:
    public = repo.get_public_case(game_id)
    dumped = json.dumps(public, ensure_ascii=False)
    keys = set(re.findall(r'"([A-Za-z_]+)":', dumped))
    real_theft = next(e.minute for e in case.solution.timeline.events if e.kind == "theft")
    assert [k for k in keys if FORBIDDEN_PUBLIC_COLUMNS.search(k)] == []
    assert public["discovery_minute"] != real_theft


def test_ac33_public_read_content_matches_canonical_case(
    repo: Any, game_id: str, case: Any
) -> None:
    public = repo.get_public_case(game_id)
    assert public["victim"] == {
        "name": case.victim.name,
        "relation": case.victim.relation,
        "text": case.victim.base_description,
    }
    assert public["item"] == {
        "name": case.stolen_item.name,
        "text": case.stolen_item.base_description,
    }
    assert [(s["name"], s["role"], s["text"]) for s in public["suspects"]] == [
        (s.public.name, s.public.role, s.public.base_description) for s in case.suspects
    ]
    assert [(x["name"], x["text"]) for x in public["locations"]] == [
        (x.name, x.base_description) for x in case.locations
    ]
    assert [x["inspected"] for x in public["locations"]] == [False] * len(case.locations)


def test_r14_get_public_case_returns_none_for_unknown_game(repo: Any) -> None:
    assert repo.get_public_case(str(uuid.uuid4())) is None


# --------------------------------------------------------------------------- AC-25
@pytest.mark.parametrize("table", FACT_TABLES)
def test_ac25_update_of_fact_table_is_rejected(
    table: str, game_id: str, conn: sqlite3.Connection
) -> None:
    column = _columns(conn, table)[0]
    statement = f"UPDATE {table} SET {column} = {column}"
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(statement)


@pytest.mark.parametrize("table", FACT_TABLES)
def test_ac25_delete_from_fact_table_is_rejected(
    table: str, game_id: str, conn: sqlite3.Connection
) -> None:
    statement = f"DELETE FROM {table}"
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(statement)


@pytest.mark.parametrize("column", PROTECTED_GAME_COLUMNS)
def test_ac25_update_of_protected_games_column_is_rejected(
    column: str, game_id: str, conn: sqlite3.Connection
) -> None:
    statement = f"UPDATE games SET {column} = {column}"
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(statement)


def test_ac25_games_triggers_are_limited_to_protected_columns(
    repo: Any, conn: sqlite3.Connection
) -> None:
    sql_list = [
        r[0] for r in conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'trigger' AND tbl_name = 'games'"
        )
    ]
    assert sql_list != []
    for sql in sql_list:
        assert re.search(r"UPDATE\s+OF\s", sql, re.IGNORECASE) is not None
    joined = " ".join(sql_list)
    assert [c for c in PROTECTED_GAME_COLUMNS if c not in joined] == []


# --------------------------------------------------------------------------- AC-26
def test_ac26_location_inspections_has_only_the_close_trigger(
    repo: Any, conn: sqlite3.Connection
) -> None:
    names = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'trigger' AND tbl_name = ?",
        (INSPECTIONS,),
    ).fetchall()
    # Slice 3 (S3-D-3) adds only the close trigger; inspections stay writable while open.
    assert names == [("inspections_closed",)]


def test_ac26_inspection_inserts_progress_without_touching_facts(
    repo: Any, game_id: str, case: Any, conn: sqlite3.Connection
) -> None:
    ids = _location_ids(repo.get_public_case(game_id), case)
    before = _snapshot(conn)
    repo.inspect_location(game_id, ids[case.scene_key])
    rows = conn.execute("SELECT game_id, location_id FROM location_inspections").fetchall()
    assert rows == [(game_id, ids[case.scene_key])]
    assert _snapshot(conn) == before


def test_ac26_progress_rows_remain_mutable(
    repo: Any, game_id: str, case: Any, conn: sqlite3.Connection
) -> None:
    ids = _location_ids(repo.get_public_case(game_id), case)
    repo.inspect_location(game_id, ids[case.scene_key])
    conn.execute("UPDATE location_inspections SET inspected_at = ?", (SENTINEL_TIME,))
    stored = conn.execute("SELECT inspected_at FROM location_inspections").fetchone()
    assert stored == (SENTINEL_TIME,)


def test_ac26_foreign_keys_enforced_and_no_cascade(repo: Any, conn: sqlite3.Connection) -> None:
    unknown = str(uuid.uuid4())
    statement = (
        "INSERT INTO location_inspections (game_id, location_id, inspected_at) "
        f"VALUES ('{unknown}', '{unknown}', '{SENTINEL_TIME}')"
    )
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(statement)
    schema = " ".join(r[0] or "" for r in conn.execute("SELECT sql FROM sqlite_master"))
    assert re.search(r"ON\s+DELETE\s+CASCADE", schema, re.IGNORECASE) is None


# --------------------------------------------------------------------------- AC-27, R-12
def test_r12_inspect_returns_only_evidence_of_that_location(
    repo: Any, game_id: str, case: Any
) -> None:
    ids = _location_ids(repo.get_public_case(game_id), case)
    found = repo.inspect_location(game_id, ids[case.scene_key])
    assert sorted(e["text"] for e in found) == _texts_at(case, case.scene_key)
    assert {e["location_id"] for e in found} == {ids[case.scene_key]}


def test_ac27_reinspection_is_idempotent(
    repo: Any, game_id: str, case: Any, conn: sqlite3.Connection
) -> None:
    location_id = _location_ids(repo.get_public_case(game_id), case)[case.scene_key]
    first = repo.inspect_location(game_id, location_id)
    conn.execute("UPDATE location_inspections SET inspected_at = ?", (SENTINEL_TIME,))
    conn.commit()
    second = repo.inspect_location(game_id, location_id)
    rows = conn.execute("SELECT inspected_at FROM location_inspections").fetchall()
    assert rows == [(SENTINEL_TIME,)]
    assert sorted(e["id"] for e in second) == sorted(e["id"] for e in first)
    assert len(repo.list_discovered_evidence(game_id)) == len(first)


def test_r12_undiscovered_evidence_is_not_listed(
    repo: Any, game_id: str, case: Any
) -> None:
    ids = _location_ids(repo.get_public_case(game_id), case)
    assert repo.list_discovered_evidence(game_id) == []
    repo.inspect_location(game_id, ids[case.scene_key])
    listed = sorted(e["text"] for e in repo.list_discovered_evidence(game_id))
    assert listed == _texts_at(case, case.scene_key)
    assert len(listed) < len(case.evidence)


def _inspection_order(case: Any) -> tuple[str, str]:
    """(first, second) location keys whose discovery order differs from display order.

    `first` holds the evidence with the highest lowest-display-order, so inspecting it
    first and `second` (the place of the first listed evidence) later must list first's
    evidence ahead of second's, the opposite of the global display order.
    """
    first_index: dict[str, int] = {}
    for index, fact in enumerate(case.evidence):
        first_index.setdefault(fact.location_key, index)
    first = max(first_index, key=lambda key: first_index[key])
    second = case.evidence[0].location_key
    assert first != second
    return first, second


def test_issue20_list_discovered_evidence_follows_discovery_order(
    repo: Any, game_id: str, case: Any
) -> None:
    ids = _location_ids(repo.get_public_case(game_id), case)
    first, second = _inspection_order(case)
    repo.inspect_location(game_id, ids[first])
    repo.inspect_location(game_id, ids[second])
    expected = [*_texts_in_order(case, first), *_texts_in_order(case, second)]
    assert [e["text"] for e in repo.list_discovered_evidence(game_id)] == expected


def test_issue20_reinspection_does_not_reorder_discovered_evidence(
    repo: Any, game_id: str, case: Any
) -> None:
    ids = _location_ids(repo.get_public_case(game_id), case)
    first, second = _inspection_order(case)
    repo.inspect_location(game_id, ids[first])
    repo.inspect_location(game_id, ids[second])
    before = [e["id"] for e in repo.list_discovered_evidence(game_id)]
    repo.inspect_location(game_id, ids[first])
    repo.inspect_location(game_id, ids[second])
    assert [e["id"] for e in repo.list_discovered_evidence(game_id)] == before


def test_issue20_new_inspections_append_after_the_ones_already_discovered(
    repo: Any, game_id: str, case: Any
) -> None:
    ids = _location_ids(repo.get_public_case(game_id), case)
    first, second = _inspection_order(case)
    repo.inspect_location(game_id, ids[first])
    seen = [e["id"] for e in repo.list_discovered_evidence(game_id)]
    repo.inspect_location(game_id, ids[second])
    after = [e["id"] for e in repo.list_discovered_evidence(game_id)]
    assert after[: len(seen)] == seen
    assert len(after) > len(seen)


def test_issue20_discovery_order_survives_reopening_the_repository(
    repo: Any, game_id: str, case: Any, db_path: Path
) -> None:
    ids = _location_ids(repo.get_public_case(game_id), case)
    first, second = _inspection_order(case)
    repo.inspect_location(game_id, ids[first])
    repo.inspect_location(game_id, ids[second])
    expected = [e["id"] for e in repo.list_discovered_evidence(game_id)]
    reopened = _open_repo(db_path)
    assert [e["id"] for e in reopened.list_discovered_evidence(game_id)] == expected


def _texts_in_order(case: Any, location_key: str) -> list[str]:
    return [e.base_text for e in case.evidence if e.location_key == location_key]


def test_r12_inspecting_every_location_discovers_all_evidence(
    repo: Any, game_id: str, case: Any
) -> None:
    for location_id in _location_ids(repo.get_public_case(game_id), case).values():
        repo.inspect_location(game_id, location_id)
    listed = sorted(e["text"] for e in repo.list_discovered_evidence(game_id))
    assert listed == sorted(e.base_text for e in case.evidence)


# --------------------------------------------------------------------------- AC-29
def test_ac29_reopened_repository_reflects_inspected_locations(
    repo: Any, game_id: str, case: Any, db_path: Path
) -> None:
    ids = _location_ids(repo.get_public_case(game_id), case)
    repo.inspect_location(game_id, ids[case.scene_key])
    reopened = _open_repo(db_path)
    public = reopened.get_public_case(game_id)
    flags = {loc["id"]: loc["inspected"] for loc in public["locations"]}
    assert [k for k, v in flags.items() if v] == [ids[case.scene_key]]
    assert public["title"] == case.title
    assert public["discovery_minute"] == case.discovery_minute
    assert len(reopened.list_discovered_evidence(game_id)) == len(_texts_at(case, case.scene_key))


# --------------------------------------------------------------------------- AC-15
@pytest.mark.parametrize("table", INSERTED_TABLES)
def test_ac15_failure_mid_insertion_leaves_no_rows(
    table: str, repo: Any, approved: Any, conn: sqlite3.Connection, engine_seed: int
) -> None:
    conn.execute(
        f"CREATE TRIGGER forced_failure BEFORE INSERT ON {table} "
        "BEGIN SELECT RAISE(ABORT, 'forced failure'); END"
    )
    conn.commit()
    with pytest.raises(sqlite3.IntegrityError):
        repo.save_new_case(approved, seed=engine_seed, model_id=None, attempts=1)
    assert _counts(conn) == dict.fromkeys(ALL_TABLES, 0)


# --------------------------------------------------------------------------- merge + save
N_MERGE_SEEDS = 20
TAG = "Texto de "


def _tagged_template_draft(case: Any) -> Any:
    """Template draft whose every slot text is unique and names its slot."""
    renderer = importlib.import_module("app.domain.templates").TemplateRenderer()
    draft_cls = importlib.import_module("contracts.narrative").NarrativeDraft
    data = renderer.render(case).model_dump()
    for group in ("locations", "suspects"):  # D19: the draft carries no evidence
        for entry in data[group]:
            entry["text"] = f"{TAG}{entry['slot']}"
    return draft_cls.model_validate(data)


def test_ac3_merged_template_case_is_saved_and_read_back_by_entity(tmp_path: Path) -> None:
    models = importlib.import_module("app.domain.models")
    engine_module = importlib.import_module("app.domain.facts_engine")
    easy = importlib.import_module("app.domain.catalogs.easy_v1")
    merge = importlib.import_module("app.domain.merge").merge_narrative
    build_request = importlib.import_module("app.agents.case_writer").build_narrative_request
    engine = engine_module.CaseFactsEngine(catalog=easy)
    for seed in range(N_MERGE_SEEDS):
        case = engine.generate(level=models.Level.EASY, seed=seed)
        draft = _tagged_template_draft(case)
        request = build_request(case)
        repo = _open_repo(tmp_path / f"merge-{seed}.db")
        approved = merge(case, draft, origin="template")
        game_id = repo.save_new_case(approved, seed=seed, model_id=None, attempts=0)
        public = repo.get_public_case(game_id)
        slot_of_place = {e.name: e.slot for e in request.locations}
        slot_of_suspect = {e.name: e.slot for e in request.suspects}
        assert {loc["name"]: loc["text"] for loc in public["locations"]} == {
            name: f"{TAG}{slot}" for name, slot in slot_of_place.items()
        }, f"seed {seed}"
        assert {s["name"]: s["text"] for s in public["suspects"]} == {
            name: f"{TAG}{slot}" for name, slot in slot_of_suspect.items()
        }, f"seed {seed}"
        for place_id in _location_ids(public, case).values():
            repo.inspect_location(game_id, place_id)
        listed = sorted(e["text"] for e in repo.list_discovered_evidence(game_id))
        # D19 (AC-38): evidences are the exact canonical base_text, once each.
        expected = sorted(e.base_text for e in case.evidence)
        assert listed == expected, f"seed {seed}"
        assert not [text for text in listed if TAG in text], f"seed {seed}"


# --------------------------------------------------------------------------- lock wait (#20)
BUSY_TIMEOUT_S = 0.3
BUSY_MAX_ELAPSED_S = 3.0
DEFAULT_BUSY_TIMEOUT_S = 5.0


def _open_with_timeout(path: Path, busy_timeout_s: float) -> Any:
    module = importlib.import_module("app.infra.sqlite_repository")
    return module.SqliteCaseRepository(str(path), busy_timeout_s=busy_timeout_s)


def test_issue20_busy_timeout_defaults_to_5_seconds_and_is_keyword_only() -> None:
    import inspect

    module = importlib.import_module("app.infra.sqlite_repository")
    parameter = inspect.signature(module.SqliteCaseRepository.__init__).parameters[
        "busy_timeout_s"
    ]
    assert parameter.default == DEFAULT_BUSY_TIMEOUT_S
    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY


@pytest.mark.parametrize("explicit", [None, 1.25], ids=["default", "explicit"])
def test_issue20_every_connection_passes_the_busy_timeout_to_sqlite(
    explicit: float | None, db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = importlib.import_module("app.infra.sqlite_repository")
    timeouts: list[Any] = []
    real_connect = sqlite3.connect

    def spy(*args: Any, **kwargs: Any) -> sqlite3.Connection:
        timeouts.append(kwargs.get("timeout"))
        return real_connect(*args, **kwargs)

    monkeypatch.setattr(module.sqlite3, "connect", spy)
    kwargs: dict[str, Any] = {} if explicit is None else {"busy_timeout_s": explicit}
    repo = module.SqliteCaseRepository(str(db_path), **kwargs)
    repo.get_public_case(str(uuid.uuid4()))
    expected = DEFAULT_BUSY_TIMEOUT_S if explicit is None else explicit
    assert len(timeouts) >= 2  # migration + read
    assert timeouts == [expected] * len(timeouts)


def test_issue20_save_fails_fast_when_another_writer_holds_the_lock(
    db_path: Path, approved: Any, engine_seed: int
) -> None:
    repo = _open_with_timeout(db_path, BUSY_TIMEOUT_S)  # migrates before the lock is taken
    blocker = sqlite3.connect(str(db_path), isolation_level=None)
    try:
        blocker.execute("BEGIN IMMEDIATE")
        started = time.perf_counter()
        with pytest.raises(sqlite3.OperationalError):
            repo.save_new_case(approved, seed=engine_seed, model_id=None, attempts=1)
        elapsed = time.perf_counter() - started
        blocker.execute("ROLLBACK")
    finally:
        blocker.close()
    assert elapsed < BUSY_MAX_ELAPSED_S
    check = sqlite3.connect(str(db_path))
    try:
        assert _counts(check) == dict.fromkeys(ALL_TABLES, 0)
    finally:
        check.close()
    # once the other writer is gone the same repository saves normally
    game_id = repo.save_new_case(approved, seed=engine_seed, model_id=None, attempts=1)
    assert str(uuid.UUID(game_id)) == game_id


# --------------------------------------------------------------------------- migration
def test_r7_migration_sets_user_version(repo: Any, conn: sqlite3.Connection) -> None:
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    assert version == 4


def test_r7_reopening_does_not_reapply_schema(
    repo: Any, game_id: str, db_path: Path, conn: sqlite3.Connection
) -> None:
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    trigger = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'trigger' AND tbl_name = 'case_public' "
        "LIMIT 1"
    ).fetchone()[0]
    conn.execute(f'DROP TRIGGER "{trigger}"')
    conn.commit()
    reopened = _open_repo(db_path)
    remaining = conn.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type = 'trigger' AND name = ?", (trigger,)
    ).fetchone()
    assert remaining == (0,)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == version
    assert reopened.get_public_case(game_id) is not None
    assert len(_rows(conn, "case_public")) == 1
