"""Runtime configuration (plan section 9 and D12). Localhost only, single worker."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

FakeMode = Literal["valid", "unavailable"]

HOST = "127.0.0.1"
PORT = 8000

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_REPO_DIR = _BACKEND_DIR.parent
_FAKE_MODES = ("valid", "unavailable")
_PROVIDERS = ("fake", "mcp")


@dataclass(frozen=True)
class Settings:
    db_path: Path
    ai_provider: str
    fake_mode: FakeMode
    narrative_fallback: bool
    frontend_dist: Path
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:3b"
    gateway_record_dir: Path | None = None

    @classmethod
    def from_env(cls) -> Settings:
        provider = os.environ.get("AI_PROVIDER", "fake")
        if provider not in _PROVIDERS:
            raise ValueError("unsupported AI_PROVIDER")
        raw_mode = os.environ.get("FAKE_AI_MODE", "valid")
        if raw_mode not in _FAKE_MODES:
            raise ValueError("unsupported FAKE_AI_MODE")
        fake_mode: FakeMode = "unavailable" if raw_mode == "unavailable" else "valid"
        fallback = os.environ.get("NARRATIVE_FALLBACK", "off")
        if fallback not in ("on", "off"):
            raise ValueError("unsupported NARRATIVE_FALLBACK")
        db_path = os.environ.get("DETECTIVE_DB_PATH")
        dist = os.environ.get("FRONTEND_DIST")
        record_dir = os.environ.get("GATEWAY_RECORD_DIR")
        return cls(
            db_path=Path(db_path) if db_path else _BACKEND_DIR / "var" / "detective.sqlite3",
            ai_provider=provider,
            fake_mode=fake_mode,
            narrative_fallback=fallback == "on",
            frontend_dist=Path(dist) if dist else _REPO_DIR / "frontend" / "dist",
            ollama_base_url=os.environ.get("OLLAMA_BASE_URL") or "http://127.0.0.1:11434",
            ollama_model=os.environ.get("OLLAMA_MODEL") or "qwen2.5:3b",
            gateway_record_dir=Path(record_dir) if record_dir else None,
        )
