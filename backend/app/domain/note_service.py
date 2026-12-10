"""Note service: list, add, edit and delete the notes of a game (slice 4, plan section 3.2).

Spec refs: S4-R-1..R-5, R-30; S4-BR-9; S4-NFR-4, S4-NFR-7; S4-AC-1..6, 32.

No AI and no generation lock: notes never wait for an inference. Order of the checks (the first
failing one wins and nothing is written): text, game, note of that game, closed game, limit, then
one write. The database triggers guarantee the closing and the limit against a race. Logs carry
the game id and the operation, never the text of a note.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, Protocol

import anyio.to_thread

from app.domain.accusation import GameClosed
from app.domain.game_service import GameNotFound
from app.domain.notes import (
    MAX_NOTES,
    InvalidNote,
    NoteLimitReached,
    NoteNotFound,
    validate_note,
)
from app.domain.ports import NoteRepository

__all__ = [
    "GameClosed",
    "GameNotFound",
    "InvalidNote",
    "NoteLimitReached",
    "NoteNotFound",
    "NoteService",
]

logger = logging.getLogger(__name__)


class _Repository(NoteRepository, Protocol):
    """What the service needs: the notes and the public case (it tells whether it is closed)."""

    def get_public_case(self, game_id: str) -> dict[str, Any] | None: ...


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()


class NoteService:
    def __init__(
        self, *, repository: _Repository, now: Callable[[], str] | None = None
    ) -> None:
        self._repository = repository
        self._now = now or _utc_now

    async def list_notes(self, game_id: str) -> list[dict[str, Any]]:
        await self._require_game(game_id)
        return await anyio.to_thread.run_sync(self._repository.list_notes, game_id)

    async def add_note(self, game_id: str, text: str) -> dict[str, Any]:
        clean = validate_note(text)
        closed = await self._require_game(game_id)
        notes = await anyio.to_thread.run_sync(self._repository.list_notes, game_id)
        if closed:
            raise GameClosed
        if len(notes) >= MAX_NOTES:
            raise NoteLimitReached
        note = await anyio.to_thread.run_sync(
            self._repository.add_note, game_id, clean, self._now()
        )
        logger.info("note added: game_id=%s", game_id)
        return note

    async def update_note(self, game_id: str, note_id: str, text: str) -> dict[str, Any]:
        clean = validate_note(text)
        await self._require_note(game_id, note_id)
        note = await anyio.to_thread.run_sync(
            self._repository.update_note, game_id, note_id, clean, self._now()
        )
        if note is None:
            raise NoteNotFound
        logger.info("note updated: game_id=%s", game_id)
        return note

    async def delete_note(self, game_id: str, note_id: str) -> None:
        await self._require_note(game_id, note_id)
        if not await anyio.to_thread.run_sync(self._repository.delete_note, game_id, note_id):
            raise NoteNotFound
        logger.info("note deleted: game_id=%s", game_id)

    async def _require_game(self, game_id: str) -> bool:
        """Raise `GameNotFound` for an unknown game; return whether the game is closed."""
        public = await anyio.to_thread.run_sync(self._repository.get_public_case, game_id)
        if public is None:
            raise GameNotFound
        return bool(public["closed"])

    async def _require_note(self, game_id: str, note_id: str) -> None:
        """The note must belong to the game (`NoteNotFound`) and the game must be open."""
        closed = await self._require_game(game_id)
        notes = await anyio.to_thread.run_sync(self._repository.list_notes, game_id)
        if note_id not in {note["id"] for note in notes}:
            raise NoteNotFound
        if closed:
            raise GameClosed
