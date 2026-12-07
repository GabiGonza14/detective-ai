"""Deterministic narrative validator (rules N-1..N-11, plan section 7.2).

Spec refs: R-6 a, c, e, g, j; R-11; R-22; BR-7, BR-14; AC-3, AC-4, AC-6, AC-8, AC-10, AC-14,
AC-32, AC-33, AC-34.

The validator is pure (no I/O, no clock, no LLM). It checks structure and lexicon only
(NFR-7): it does not guarantee semantic coherence. Messages are generic and never
include the checked text or any private fact.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass

from app.domain import coherence
from app.domain.catalogs import easy_v1
from app.domain.models import CanonicalCase, EventKind, normalize_text
from app.domain.templates import format_clock
from contracts.narrative import (
    LOCATION_PREFIX,
    SUSPECT_PREFIX,
    NarrativeDraft,
    NarrativeLimits,
    SlotText,
    slot_id,
)

N1, N2, N3, N4, N5, N6 = "N-1", "N-2", "N-3", "N-4", "N-5", "N-6"
N7, N8, N9, N10, N11 = "N-7", "N-8", "N-9", "N-10", "N-11"

_MESSAGES = {
    N1: "slot set, emptiness or length is wrong",
    N2: "internal id in a text",
    N3: "name not allowed in this slot",
    N4: "hour not allowed or not preserved",
    N5: "place not allowed in this slot",
    N6: "authorship statement",
    N7: "private information in a text",
    N8: "reserved: no longer emitted since D19",
    N9: "text is not Spanish or has template markers",
    N10: "location text with hours, names or evidence terms",
    N11: "hour of the victim text or the real theft hour",
}

# Slot kinds (the slots of the victim and of the item use their own kind as id).
_VICTIM = "victim"
_ITEM = "item"
_LOCATION = "location"
_SUSPECT = "suspect"

MIN_STOPWORD_RATIO = 0.05

# N-9: normalized (lowercase, no accents) Spanish function words.
SPANISH_STOPWORDS = frozenset(
    {
        "a", "al", "como", "con", "cuando", "de", "del", "desde", "donde", "durante", "e",
        "el", "en", "entre", "era", "es", "esa", "ese", "esta", "este", "fue", "hacia",
        "hasta", "hay", "la", "las", "le", "lo", "los", "mas", "muy", "no", "o", "para",
        "pero", "por", "que", "se", "si", "sin", "sobre", "su", "sus", "tambien", "todo",
        "u", "un", "una", "unas", "unos", "y", "ya",
    }
)  # fmt: skip
TODO_RE = re.compile(r"\bTODO\b")  # case sensitive: "todo" is a Spanish word

# N-3: honorific followed by a capitalized name, on accent-free text ("senor", "dona").
HONORIFIC_RE = re.compile(r"\b(?:[Ss]enora?|[Ss]ra?\.|[Dd]ona?)\s+([A-Z][a-z]+)")

_NEVER = re.compile(r"\b\B")  # never matches: a position cannot be both a word boundary and not one
_METHODS = {m.id: m for m in easy_v1.METHODS}
_MOTIVES = {m.id: m for m in easy_v1.MOTIVES}


@dataclass(frozen=True)
class NarrativeViolation:
    code: str
    slot: str | None
    message: str
    detail: str | None = None  # N-1 only: too_long, empty, missing, duplicate, unknown
    length: int | None = None  # N-1 too_long only
    limit: int | None = None  # N-1 too_long only


@dataclass(frozen=True)
class NarrativeValidationResult:
    ok: bool
    violations: tuple[NarrativeViolation, ...]


@dataclass(frozen=True)
class _Spec:
    """What one generated slot may contain: allowed names and hours."""

    slot: str
    kind: str
    limit: int
    names: frozenset[str] = frozenset()
    times: frozenset[str] = frozenset()
    places: frozenset[str] = frozenset()


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(c for c in decomposed if unicodedata.category(c) != "Mn")


def _phrases_re(phrases: list[str]) -> re.Pattern[str]:
    """Whole-word alternation of normalized phrases (longest first)."""
    if not phrases:
        return _NEVER
    ordered = sorted(phrases, key=len, reverse=True)
    return re.compile(r"\b(?:" + "|".join(re.escape(p) for p in ordered) + r")\b")


def _keywords_re(keywords: tuple[str, ...]) -> re.Pattern[str]:
    """Keywords matched at a word start, so that inflections are caught too."""
    if not keywords:
        return _NEVER
    return re.compile("|".join(rf"\b{re.escape(normalize_text(k))}" for k in keywords))


def _pad_clock(value: str) -> str:
    hour, minute = value.split(":")
    return f"{int(hour):02d}:{minute}"


def _clock_mentions(normalized: str) -> set[str]:
    return {_pad_clock(m) for m in coherence.HOUR_RES[0].findall(normalized)}


def _has_bare_hour(normalized: str) -> bool:
    """An hour written without minutes ("las 9", "9 h"); "las 20:15" is not bare."""
    return any(
        not normalized.startswith(":", m.end())
        for pattern in coherence.HOUR_RES[1:]
        for m in pattern.finditer(normalized)
    )


def _not_spanish(text: str, normalized: str) -> bool:
    if "{" in text or "<" in text or TODO_RE.search(text):
        return True
    tokens = coherence.words(normalized)
    if not tokens:
        return True
    stopwords = sum(token in SPANISH_STOPWORDS for token in tokens)
    return stopwords / len(tokens) < MIN_STOPWORD_RATIO


def _build_specs(case: CanonicalCase) -> list[_Spec]:
    limits = NarrativeLimits()
    victim = frozenset({normalize_text(case.victim.name)})
    discovery = frozenset({format_clock(case.discovery_minute)})
    specs = [
        _Spec(_VICTIM, _VICTIM, limits.victim, names=victim, times=discovery),
        _Spec(_ITEM, _ITEM, limits.item),
    ]
    specs += [
        _Spec(
            slot_id(LOCATION_PREFIX, i),
            _LOCATION,
            limits.location,
            places=frozenset({normalize_text(loc.name)}),
        )
        for i, loc in enumerate(case.locations)
    ]
    specs += [
        _Spec(
            slot_id(SUSPECT_PREFIX, i),
            _SUSPECT,
            limits.suspect,
            names=frozenset({normalize_text(s.public.name)}),
        )
        for i, s in enumerate(case.suspects)
    ]
    return specs


def _name_index(case: CanonicalCase) -> tuple[dict[str, str], re.Pattern[str]]:
    """Map every full name and first name of the pool and the case to its full name."""
    full_names = {normalize_text(n) for n in easy_v1.PERSON_NAMES}
    full_names.add(normalize_text(case.victim.name))
    full_names.update(normalize_text(s.public.name) for s in case.suspects)
    lookup: dict[str, str] = {}
    for full in full_names:
        lookup[full] = full
        first = full.split()[0]
        if len(first) >= coherence.MIN_NAME_TOKEN_CHARS:
            lookup.setdefault(first, full)
    return lookup, _phrases_re(list(lookup))


def _slot_set_issues(expected: list[str], actual: list[str]) -> list[tuple[str, str]]:
    """(slot, detail) of the slots that are unknown, duplicated or missing."""
    counts = Counter(actual)
    bad = [
        (slot, "unknown" if slot not in expected else "duplicate")
        for slot, n in counts.items()
        if slot not in expected or n > 1
    ]
    bad.extend((slot, "missing") for slot in expected if slot not in counts)
    return bad


def _structure(
    draft: NarrativeDraft, specs: list[_Spec]
) -> tuple[dict[str, str], list[NarrativeViolation]]:
    """Texts by expected slot and the N-1 violations of the slot sets."""
    texts = {_VICTIM: draft.victim, _ITEM: draft.item}
    issues: list[NarrativeViolation] = []
    groups: tuple[tuple[str, list[SlotText]], ...] = (
        (_LOCATION, draft.locations),
        (_SUSPECT, draft.suspects),
    )
    for kind, entries in groups:
        expected = [s.slot for s in specs if s.kind == kind]
        for slot, detail in _slot_set_issues(expected, [e.slot for e in entries]):
            issues.append(_violation(N1, slot, detail=detail))
        for entry in entries:
            if entry.slot in expected:
                texts.setdefault(entry.slot, entry.text)
    return texts, issues


def _violation(
    code: str,
    slot: str | None,
    *,
    detail: str | None = None,
    length: int | None = None,
    limit: int | None = None,
) -> NarrativeViolation:
    return NarrativeViolation(
        code=code, slot=slot, message=_MESSAGES[code], detail=detail, length=length, limit=limit
    )


# ---------------------------------------------------------------------------
# per-case checks
# ---------------------------------------------------------------------------
class _Checks:
    """Lexicon and facts of one case, with one predicate per rule."""

    def __init__(self, case: CanonicalCase) -> None:
        solution = case.solution
        method = _METHODS.get(solution.method_id)
        motive = _MOTIVES.get(solution.motive_id)
        method_keywords = method.keywords if method else ()
        motive_keywords = motive.keywords if motive else ()
        events = solution.timeline.events
        theft = next((e.minute for e in events if e.kind == EventKind.THEFT), None)
        own_places = [normalize_text(loc.name) for loc in case.locations]
        catalog_places = {normalize_text(p.name) for sc in easy_v1.SCENARIOS for p in sc.places}

        self.specs = _build_specs(case)
        self.theft = None if theft is None else format_clock(theft)
        self.method_re = _keywords_re(method_keywords)
        self.motive_re = _keywords_re(motive_keywords)
        self.evidence_words_re = _keywords_re(method_keywords + motive_keywords)
        self.private_texts = tuple(
            normalize_text(text)
            for s in case.suspects
            for text in (s.private.secret, s.private.declared_alibi.base_text)
        )
        self.suspect_tokens = coherence.name_tokens(s.public.name for s in case.suspects)
        self.person_tokens = coherence.name_tokens(
            [case.victim.name, *(s.public.name for s in case.suspects)]
        )
        self.name_lookup, self.name_re = _name_index(case)
        self.foreign_places_re = _phrases_re(sorted(catalog_places - set(own_places)))
        self.own_places_re = _phrases_re(own_places)

    def violated(self, spec: _Spec, text: str) -> list[str]:
        """Codes of the rules N-2..N-7 and N-9..N-11 broken by one non-empty text.

        N-8 is reserved and never emitted (D19).
        """
        norm = normalize_text(text)
        rules = (
            (N2, self._has_internal_id(norm)),
            (N3, self._has_foreign_name(spec, text, norm)),
            (N4, self._has_bad_hours(spec, norm)),
            (N5, self._has_bad_place(spec, norm)),
            (N6, self._has_authorship(norm)),
            (N7, self._leaks_private(norm)),
            (N9, _not_spanish(text, norm)),
            (N10, spec.kind == _LOCATION and self._bad_location_text(norm)),
            (N11, self._has_bad_theft_or_victim_hour(spec, norm)),
        )
        return [code for code, hit in rules if hit]

    @staticmethod
    def _has_internal_id(norm: str) -> bool:
        return any(p.search(norm) for p in coherence.INTERNAL_ID_PATTERNS)

    def _has_foreign_name(self, spec: _Spec, text: str, norm: str) -> bool:
        present = {self.name_lookup[m.group(0)] for m in self.name_re.finditer(norm)}
        if not present <= spec.names:
            return True
        allowed = {token for name in spec.names for token in name.split()}
        return any(
            m.group(1).lower() not in allowed
            for m in HONORIFIC_RE.finditer(_strip_accents(text))
        )

    @staticmethod
    def _has_bad_hours(spec: _Spec, norm: str) -> bool:
        return _has_bare_hour(norm) or not _clock_mentions(norm) <= spec.times

    def _has_bad_place(self, spec: _Spec, norm: str) -> bool:
        """Catalog places foreign to the case fail anywhere; case places only in their own slot."""
        if self.foreign_places_re.search(norm):
            return True
        return any(m.group(0) not in spec.places for m in self.own_places_re.finditer(norm))

    def _has_authorship(self, norm: str) -> bool:
        return bool(coherence.AUTHORSHIP_RE.search(norm)) or (
            coherence.has_authorship_verb_near_name(norm, self.suspect_tokens)
        )

    def _leaks_private(self, norm: str) -> bool:
        return (
            bool(self.method_re.search(norm))
            or bool(self.motive_re.search(norm))
            or any(private in norm for private in self.private_texts)
        )

    def _bad_location_text(self, norm: str) -> bool:
        return (
            any(pattern.search(norm) for pattern in coherence.HOUR_RES)
            or bool(coherence.EVIDENCE_TERMS_RE.search(norm))
            or any(word in self.person_tokens for word in coherence.words(norm))
            or bool(self.evidence_words_re.search(norm))
        )

    def _has_bad_theft_or_victim_hour(self, spec: _Spec, norm: str) -> bool:
        mentioned = _clock_mentions(norm)
        if spec.kind == _VICTIM and not mentioned <= spec.times:
            return True
        return self.theft is not None and self.theft in mentioned


# ---------------------------------------------------------------------------
# validator
# ---------------------------------------------------------------------------
class NarrativeValidator:
    """BR-14 checks on the narrative texts (plan section 7.2)."""

    def validate(self, case: CanonicalCase, draft: NarrativeDraft) -> NarrativeValidationResult:
        checks = _Checks(case)
        texts, found = _structure(draft, checks.specs)
        for spec in checks.specs:
            text = texts.get(spec.slot)
            if text is not None:
                found.extend(self._check_text(checks, spec, text))
        violations = tuple(found)
        return NarrativeValidationResult(ok=not violations, violations=violations)

    @staticmethod
    def _check_text(checks: _Checks, spec: _Spec, text: str) -> list[NarrativeViolation]:
        if not text.strip():
            return [_violation(N1, spec.slot, detail="empty")]
        found = [_violation(code, spec.slot) for code in checks.violated(spec, text)]
        if len(text) > spec.limit:
            too_long = _violation(
                N1, spec.slot, detail="too_long", length=len(text), limit=spec.limit
            )
            found.insert(0, too_long)
        return found
