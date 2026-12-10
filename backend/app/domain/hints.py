"""Deterministic hint selection (slice 4, plan 4.2 and 4.4, S4-R-23, S4-R-24, S4-R-26).

Pure: it only sees the public progress of the game and the keys of the hints already given. It
never receives the solution, so a hint cannot depend on it. The fixed texts are the ones approved
by the director on 10/12/2026.
"""

from __future__ import annotations

from collections.abc import Collection
from typing import Literal

from app.domain.models import Frozen

HINT_LIMIT_REACHED = "No quedan pistas en esta investigación."
NO_USEFUL_HINT = "Ahora no hay ninguna pista nueva. Repasa tus notas y las evidencias."

_INSPECT_TEXT = "Aún no has inspeccionado {lugar}. Revísalo: puede aportar evidencias."
_INTERROGATE_TEXT = "Todavía no has interrogado a {nombre}. Pregúntale dónde estaba y qué vio."
_REASON_TEXTS = (
    "Compara la coartada que declara cada sospechoso con los lugares y las horas de las "
    "evidencias.",
    "Busca contradicciones: si una evidencia sitúa a alguien en un lugar distinto del que "
    "declara, pregúntale por ello.",
    "Antes de acusar, repasa tus notas y comprueba que tu conclusión explica todas las "
    "evidencias que has encontrado.",
)


class LocationProgress(Frozen):
    id: str
    name: str
    inspected: bool


class SuspectProgress(Frozen):
    id: str
    name: str
    turns: int


class HintProgress(Frozen):
    locations: tuple[LocationProgress, ...]
    suspects: tuple[SuspectProgress, ...]


class Hint(Frozen):
    key: str
    kind: Literal["inspect", "interrogate", "reason"]
    target_id: str | None
    text: str


def select_hint(progress: HintProgress, used_keys: Collection[str]) -> Hint | None:
    """First pending hint by fixed priority, or `None` when there is nothing new to say."""
    for location in progress.locations:
        key = f"inspect:{location.id}"
        if not location.inspected and key not in used_keys:
            text = _INSPECT_TEXT.replace("{lugar}", location.name)
            return Hint(key=key, kind="inspect", target_id=location.id, text=text)
    for suspect in progress.suspects:
        key = f"interrogate:{suspect.id}"
        if suspect.turns == 0 and key not in used_keys:
            text = _INTERROGATE_TEXT.replace("{nombre}", suspect.name)
            return Hint(key=key, kind="interrogate", target_id=suspect.id, text=text)
    for number, text in enumerate(_REASON_TEXTS, start=1):
        key = f"reason:{number}"
        if key not in used_keys:
            return Hint(key=key, kind="reason", target_id=None, text=text)
    return None
