"""Difficulty levels: rules per level and the levels that can be played (plan section 4.1).

Spec refs: S4-R-19, S4-R-22, S4-BR-11; S4-AC-21, S4-AC-24b; decisions S4-D-6, Q-3, Q-4.

This is the only source of the per-level parameters (spec section 6). All three levels are
declared here, and the levels in `IMPLEMENTED_LEVELS` (Easy, Medium and Hard) can be created.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from app.domain.models import Level


@dataclass(frozen=True)
class LevelRules:
    suspects: int
    evidence: int
    distractors: int
    min_indirect: int
    min_evasive: int
    min_innocent_false_alibis: int
    min_contradictory_pairs: int
    hint_limit: int


LEVEL_RULES: Mapping[Level, LevelRules] = MappingProxyType(
    {
        Level.EASY: LevelRules(
            suspects=3,
            evidence=5,
            distractors=0,
            min_indirect=0,
            min_evasive=0,
            min_innocent_false_alibis=0,
            min_contradictory_pairs=0,
            hint_limit=3,
        ),
        Level.MEDIUM: LevelRules(
            suspects=4,
            evidence=8,
            distractors=2,
            min_indirect=0,
            min_evasive=0,
            min_innocent_false_alibis=1,
            min_contradictory_pairs=0,
            hint_limit=1,
        ),
        Level.HARD: LevelRules(
            suspects=5,
            evidence=8,
            distractors=1,
            min_indirect=2,
            min_evasive=2,
            min_innocent_false_alibis=2,
            min_contradictory_pairs=1,
            hint_limit=0,
        ),
    }
)

IMPLEMENTED_LEVELS: frozenset[Level] = frozenset({Level.EASY, Level.MEDIUM, Level.HARD})
