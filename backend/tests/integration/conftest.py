"""Shared fixtures for integration tests (task T8: SQLite persistence).

Production modules are imported lazily inside fixtures so that a missing module
fails each test on its own instead of breaking collection of unrelated tests.
"""

from __future__ import annotations

import importlib
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

# Private engine seed. Long and unusual so it cannot collide with other values.
ENGINE_SEED = 7_340_182_956_431_002
ATTEMPTS = 2
MODEL_ID = "fake-model-1"


@pytest.fixture
def engine_seed() -> int:
    return ENGINE_SEED


@pytest.fixture
def attempts() -> int:
    return ATTEMPTS


@pytest.fixture
def model_id() -> str:
    return MODEL_ID


@pytest.fixture
def case(engine_seed: int) -> Any:
    models = importlib.import_module("app.domain.models")
    engine_module = importlib.import_module("app.domain.facts_engine")
    easy = importlib.import_module("app.domain.catalogs.easy_v1")
    engine = engine_module.CaseFactsEngine(catalog=easy)
    return engine.generate(level=models.Level.EASY, seed=engine_seed)


@pytest.fixture
def approved(case: Any) -> Any:
    """ApprovedCase whose texts are the base texts of the canonical case."""
    models = importlib.import_module("app.domain.models")
    texts = models.NarrativeTexts(
        victim=case.victim.base_description,
        item=case.stolen_item.base_description,
        locations=tuple((loc.key, loc.base_description) for loc in case.locations),
        suspects=tuple((s.public.key, s.public.base_description) for s in case.suspects),
        evidence=tuple((e.key, e.base_text) for e in case.evidence),
    )
    return models.ApprovedCase(facts=case, texts=texts, origin="template")


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "detective.db"


@pytest.fixture
def repo(db_path: Path) -> Any:
    module = importlib.import_module("app.infra.sqlite_repository")
    return module.SqliteCaseRepository(str(db_path))


@pytest.fixture
def game_id(
    repo: Any, approved: Any, engine_seed: int, model_id: str, attempts: int
) -> str:
    return repo.save_new_case(approved, seed=engine_seed, model_id=model_id, attempts=attempts)


@pytest.fixture
def conn(db_path: Path, repo: Any) -> Iterator[sqlite3.Connection]:
    """Independent raw connection (foreign keys ON), opened after the migration."""
    connection = sqlite3.connect(str(db_path))
    connection.execute("PRAGMA foreign_keys = ON")
    yield connection
    connection.close()
