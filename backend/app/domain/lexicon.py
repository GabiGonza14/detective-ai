"""Shared lexical helpers of the deterministic validators (extracted in S2-T2).

Used by `NarrativeValidator` (rules N-1..N-11) and by the future `SuspectReplyValidator`.
Every function is pure (no I/O, no clock, no LLM). They check structure and lexicon only.
"""

from __future__ import annotations

import re
import unicodedata

from app.domain import coherence
from app.domain.catalogs import easy_v1
from app.domain.models import CanonicalCase, normalize_text

MIN_STOPWORD_RATIO = 0.05

# Normalized (lowercase, no accents) Spanish function words.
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

# Honorific followed by a capitalized name, on accent-free text ("senor", "dona").
HONORIFIC_RE = re.compile(r"\b(?:[Ss]enora?|[Ss]ra?\.|[Dd]ona?)\s+([A-Z][a-z]+)")

INTERNAL_ID_PATTERNS = coherence.INTERNAL_ID_PATTERNS

# Field-like identifiers ("culprit_correct"), sentence boundaries and negation words, shared by
# the reply validator (S-2, S-6) and the feedback validator (F-2, F-6).
SNAKE_CASE_RE = re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b")
SENTENCE_RE = re.compile(r"[.!?;\n]+")
NEGATIONS = frozenset({"no", "nunca", "jamas", "tampoco", "ni", "nada", "ningun", "ninguna"})

_NEVER = re.compile(r"\b\B")  # never matches: a position cannot be both a word boundary and not one


def strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(c for c in decomposed if unicodedata.category(c) != "Mn")


def phrases_re(phrases: list[str]) -> re.Pattern[str]:
    """Whole-word alternation of normalized phrases (longest first)."""
    if not phrases:
        return _NEVER
    ordered = sorted(phrases, key=len, reverse=True)
    return re.compile(r"\b(?:" + "|".join(re.escape(p) for p in ordered) + r")\b")


def keywords_re(keywords: tuple[str, ...]) -> re.Pattern[str]:
    """Keywords matched at a word start, so that inflections are caught too."""
    if not keywords:
        return _NEVER
    return re.compile("|".join(rf"\b{re.escape(normalize_text(k))}" for k in keywords))


def pad_clock(value: str) -> str:
    hour, minute = value.split(":")
    return f"{int(hour):02d}:{minute}"


def clock_mentions(normalized: str) -> set[str]:
    """Hours written as HH:MM, zero-padded."""
    return {pad_clock(m) for m in coherence.HOUR_RES[0].findall(normalized)}


def has_bare_hour(normalized: str) -> bool:
    """An hour written without minutes ("las 9", "9 h"); "las 20:15" is not bare."""
    return any(
        not normalized.startswith(":", m.end())
        for pattern in coherence.HOUR_RES[1:]
        for m in pattern.finditer(normalized)
    )


def not_spanish(text: str, normalized: str) -> bool:
    """Template markers, or too few Spanish function words (rule N-9)."""
    if "{" in text or "<" in text or TODO_RE.search(text):
        return True
    tokens = coherence.words(normalized)
    if not tokens:
        return True
    stopwords = sum(token in SPANISH_STOPWORDS for token in tokens)
    return stopwords / len(tokens) < MIN_STOPWORD_RATIO


def has_internal_id(normalized: str) -> bool:
    """Internal ids (slots P1/L1, UUID, internal words) in a normalized text."""
    return any(p.search(normalized) for p in INTERNAL_ID_PATTERNS)


def honorific_names(text: str) -> list[str]:
    """Lowercase names that follow an honorific ("Senora Vega" -> "vega")."""
    return [m.group(1).lower() for m in HONORIFIC_RE.finditer(strip_accents(text))]


def name_index(case: CanonicalCase) -> tuple[dict[str, str], re.Pattern[str]]:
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
    return lookup, phrases_re(list(lookup))


def catalog_places() -> frozenset[str]:
    """Normalized names of every place of the catalog."""
    return frozenset(normalize_text(p.name) for sc in easy_v1.SCENARIOS for p in sc.places)
