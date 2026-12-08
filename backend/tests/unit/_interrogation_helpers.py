"""Helpers of the interrogation tests (S2-T3): dossier, expected context and leak detection.

This module fixes, for the developer, the shape that `app/domain/interrogation.py` must have.
All models are frozen, `extra="forbid"` and use tuples as the only collections (S1 convention,
see `app/domain/models.py`). Names are English identifiers; texts are Spanish.

InterrogationDossier (private; loaded by the repository, S2-D-1; never leaves the domain)
    title: str                              public title
    discovery_minute: int                   public hour of the discovery (0..1439)
    victim_name: str
    victim_relation: str
    item_name: str                          stolen object (public name)
    locations: tuple[Location, ...]         public order
        key: str                            canonical location key (engine key, e.g. "office")
        name: str                           public name
        description: str                    public approved description
    suspects: tuple[Suspect, ...]           public order
        id: str                             opaque public id (UUID in SQLite)
        name, role, description: str        public profile
        cooperative: bool
        declared_alibi: Alibi               location_key: str, start: int, end: int (minutes),
                                            statement: str (the engine `base_text`)
        whereabouts: tuple[Stay, ...]       location_key: str, start: int, end: int (minutes)
        secret: str
        authorized_facts: tuple[str, ...]
    culprit_id: str                         the only solution datum the dossier carries

The dossier has NO seed, method, motive, timeline, evidence or version fields.

SuspectContext (what `suspect_reply` may receive; plan 2.2; spec section 6 "Recibe")
    case: CaseContext
        title: str
        discovery_time: str                 "HH:MM"
        victim: {name, relation}
        item: {name}
        locations: tuple[{name, description}, ...]    public order, 4 entries
    me: SelfContext
        name, role, description: str
        cooperative: bool
        declared_alibi: {place, start, end, statement}   place = public name, times "HH:MM"
        secret: str
        authorized_facts: tuple[str, ...]
        whereabouts: tuple[{place, start, end}, ...] | None
                                            innocents only (D-2); None for the culprit
    others: tuple[{name, role}, ...]        the other two suspects, public order

`ctx.model_dump(mode="json", exclude_none=True)` must equal `expected_context(case, key)`.
No UUID, canonical key, label of guilt or private datum of other suspects appears in it.

Turn: index: int, player_message: str, suspect_reply: str.
"""

from __future__ import annotations

import functools
import importlib
import re
import uuid
from typing import Any

import pytest

from app.domain import facts_engine
from app.domain.catalogs import easy_v1
from app.domain.models import EventKind, Level, normalize_text

# Seeds below 1000 are the ones whose engine output is validated in S1; three-digit values
# let the test look for the seed as a whole token without clashing with the HH:MM times.
SEEDS = tuple(100 + 17 * i for i in range(50))

_ID_NAMESPACE = uuid.UUID("5b0c6f0e-6c43-4d6a-9d57-2a1f0f6a9a10")
UUID_RE = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.IGNORECASE
)
# Any label that would single out the culprit (or the innocents) in the serialized context.
GUILT_LABEL_RE = re.compile(r"culprit|culpab|guilty|innocent|inocente|ladron|thief")
# Internal enum values of the evidence (kind and stance) that must never reach a suspect.
EVIDENCE_ENUM_VALUES = (
    "presence",
    "method_trace",
    "motive",
    "alibi_proof",
    "incriminating",
    "exculpatory",
)


def load(module_name: str) -> Any:
    """Import a module that may not exist yet; a missing one is a clear Red failure."""
    try:
        return importlib.import_module(module_name)
    except ModuleNotFoundError as exc:
        if exc.name is not None and module_name.startswith(exc.name):
            pytest.fail(f"{module_name} does not exist yet (Red phase)", pytrace=False)
        raise


@functools.cache
def generate_case(seed: int) -> Any:
    """Engine-generated `CanonicalCase` for `seed` (same engine as the S1 tests)."""
    return facts_engine.CaseFactsEngine(catalog=easy_v1).generate(level=Level.EASY, seed=seed)


def hhmm(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def padded_statement(statement: str, length: int) -> str:
    """`statement` repeated, joined by spaces, with exactly `length` characters.

    Only whitespace is added (extra spaces in the first gap), so the lexicon of the text
    is the one of the statement. It has no leading or trailing whitespace.
    """
    copies = (length + 1) // (len(statement) + 1)
    assert copies >= 2, "precondition: the statement must be short enough to repeat"
    extra = length - (copies * len(statement) + copies - 1)
    parts = [statement] * copies
    text = parts[0] + " " * (1 + extra) + " ".join(parts[1:])
    assert len(text) == length
    assert text == text.strip()
    return text


def crime_minutes(case: Any) -> dict[str, int]:
    """Real theft, arrival and leaving minutes of the culprit (solution timeline)."""
    events = case.solution.timeline.events
    wanted = {"theft": EventKind.THEFT, "arrive": EventKind.ARRIVE, "leave": EventKind.LEAVE}
    return {
        label: next(e.minute for e in events if e.kind is kind) for label, kind in wanted.items()
    }


def place_name(case: Any, location_key: str) -> str:
    return next(loc.name for loc in case.locations if loc.key == location_key)


def suspect_ids(case: Any) -> dict[str, str]:
    """Deterministic UUIDs per canonical suspect key (SQLite assigns random ones)."""
    prefix = case.model_dump_json() + "|"  # distinct per case, so ids never repeat across games
    return {
        s.public.key: str(uuid.uuid5(_ID_NAMESPACE, prefix + s.public.key)) for s in case.suspects
    }


def _span(location_key: str, interval: Any) -> dict[str, Any]:
    return {"location_key": location_key, "start": interval.start, "end": interval.end}


def dossier_data(case: Any) -> dict[str, Any]:
    """Plain-dict form of the `InterrogationDossier` of `case` (see the module docstring)."""
    ids = suspect_ids(case)
    suspects = []
    for suspect in case.suspects:
        private = suspect.private
        alibi = private.declared_alibi
        suspects.append(
            {
                "id": ids[suspect.public.key],
                "name": suspect.public.name,
                "role": suspect.public.role,
                "description": suspect.public.base_description,
                "cooperative": private.cooperative,
                "declared_alibi": {
                    **_span(alibi.location_key, alibi.interval),
                    "statement": alibi.base_text,
                },
                "whereabouts": [_span(key, interval) for key, interval in private.whereabouts],
                "secret": private.secret,
                "authorized_facts": list(private.authorized_facts),
            }
        )
    return {
        "title": case.title,
        "discovery_minute": case.discovery_minute,
        "victim_name": case.victim.name,
        "victim_relation": case.victim.relation,
        "item_name": case.stolen_item.name,
        "locations": [
            {"key": loc.key, "name": loc.name, "description": loc.base_description}
            for loc in case.locations
        ],
        "suspects": suspects,
        "culprit_id": ids[case.solution.culprit_key],
    }


def dossier_from_canonical(case: Any) -> Any:
    """`InterrogationDossier` of `case`: the exact shape the repository must produce (S2-T5)."""
    domain = load("app.domain.interrogation")
    return domain.InterrogationDossier.model_validate(dossier_data(case))


def _clock_span(case: Any, location_key: str, interval: Any) -> dict[str, str]:
    return {
        "place": place_name(case, location_key),
        "start": hhmm(interval.start),
        "end": hhmm(interval.end),
    }


def expected_context(case: Any, suspect_key: str) -> dict[str, Any]:
    """Exact "Recibe" content (spec section 6, plan 2.2) of suspect `suspect_key`."""
    suspect = next(s for s in case.suspects if s.public.key == suspect_key)
    private = suspect.private
    alibi = private.declared_alibi
    me: dict[str, Any] = {
        "name": suspect.public.name,
        "role": suspect.public.role,
        "description": suspect.public.base_description,
        "cooperative": private.cooperative,
        "declared_alibi": {
            **_clock_span(case, alibi.location_key, alibi.interval),
            "statement": alibi.base_text,
        },
        "secret": private.secret,
        "authorized_facts": list(private.authorized_facts),
    }
    if suspect_key != case.solution.culprit_key:
        me["whereabouts"] = [_clock_span(case, key, iv) for key, iv in private.whereabouts]
    return {
        "case": {
            "title": case.title,
            "discovery_time": hhmm(case.discovery_minute),
            "victim": {"name": case.victim.name, "relation": case.victim.relation},
            "item": {"name": case.stolen_item.name},
            "locations": [
                {"name": loc.name, "description": loc.base_description} for loc in case.locations
            ],
        },
        "me": me,
        "others": [
            {"name": s.public.name, "role": s.public.role}
            for s in case.suspects
            if s.public.key != suspect_key
        ],
    }


def key_paths(node: Any, prefix: str = "") -> set[str]:
    """Dotted paths of every dict key in `node` (lists collapse into `[]`)."""
    paths: set[str] = set()
    if isinstance(node, dict):
        for key, value in node.items():
            path = f"{prefix}.{key}" if prefix else key
            paths.add(path)
            paths |= key_paths(value, path)
    elif isinstance(node, list):
        for value in node:
            paths |= key_paths(value, f"{prefix}[]")
    return paths


# ---------------------------------------------------------------------------
# "Nunca recibe" (spec section 6): values that must be absent from a serialized context
# ---------------------------------------------------------------------------
def private_texts(case: Any, suspect_key: str) -> dict[str, list[str]]:
    """Full texts (compared accent- and case-insensitively) a suspect must never receive."""
    solution = case.solution
    own = next(s for s in case.suspects if s.public.key == suspect_key).private
    others = [s.private for s in case.suspects if s.public.key != suspect_key]
    shared_facts = set(own.authorized_facts)  # "Conoce a ..." and "Sabe que ..." are common
    other_facts = [f for p in others for f in p.authorized_facts if f not in shared_facts]
    return {
        "method": [solution.method_text],
        "motive": [solution.motive_text],
        "other secret": [p.secret for p in others],
        "other alibi": [p.declared_alibi.base_text for p in others],
        "other authorized fact": other_facts,
        "evidence text": [e.base_text for e in case.evidence],
    }


def private_tokens(case: Any, seed: int) -> dict[str, list[str]]:
    """Identifiers and values that must never appear as whole tokens in a context."""
    times = crime_minutes(case)
    return {
        "solution id": [case.solution.method_id, case.solution.motive_id],
        "real crime time": [hhmm(times[label]) for label in ("theft", "arrive", "leave")],
        "seed": [str(seed)],
        "suspect key": [s.public.key for s in case.suspects],
        "location key": [loc.key for loc in case.locations],
        "evidence key": [e.key for e in case.evidence],
        "evidence template": [e.template_id for e in case.evidence],
        "evidence enum": list(EVIDENCE_ENUM_VALUES),
        "internal id": list(suspect_ids(case).values()),
        "version": [case.engine_version, case.catalog_version],
    }


def find_leaks(blob: str, case: Any, suspect_key: str, seed: int) -> list[str]:
    """Every "Nunca recibe" value found in `blob`, as readable strings (empty = clean)."""
    leaks: list[str] = []
    normalized = normalize_text(blob)
    for category, texts in private_texts(case, suspect_key).items():
        leaks += [f"{category}: {t}" for t in texts if normalize_text(t) in normalized]
    lowered = blob.lower()
    for category, tokens in private_tokens(case, seed).items():
        for token in tokens:
            if re.search(rf"\b{re.escape(token.lower())}\b", lowered):
                leaks.append(f"{category}: {token}")
    if UUID_RE.search(blob):
        leaks.append("uuid-shaped value")
    if GUILT_LABEL_RE.search(normalized):
        leaks.append("label of guilt")
    return leaks
