"""Deterministic coherence validator for canonical case facts and base texts.

Spec refs: R-6 b-f/h-k, R-21, BR-2, BR-3, BR-6, BR-8, BR-13, BR-14; AC-2, AC-5..AC-9,
AC-18, AC-19, AC-32..AC-34, AC-37 (plan sections 3.1, 7 and 7.1).

The validator is pure (no I/O, no clock, no LLM) and reports every violated rule.
It does not assume that the model invariants hold: it must also work on instances
built with `model_construct` (defense in depth). Messages never include private
texts (alibis, secrets, solution texts).

The lexicon below (N-2 internal ids, N-6 authorship, filler list, evidence terms) is
exposed as module constants so that the narrative validator can reuse it.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass

from app.domain.catalogs import easy_v1, hard_v1, medium_v1
from app.domain.levels import LEVEL_RULES
from app.domain.models import (
    AlibiClaim,
    CanonicalCase,
    EventKind,
    EvidenceFact,
    EvidenceKind,
    Level,
    Stance,
    Suspect,
    TimelineEvent,
    normalize_text,
)

_METHOD_IDS = frozenset(m.id for m in easy_v1.METHODS)
_MOTIVE_IDS = frozenset(m.id for m in easy_v1.MOTIVES)

# ---------------------------------------------------------------------------
# Lexicon (normalized text: lowercase, no accents)
# ---------------------------------------------------------------------------
# N-2: internal ids (applied to normalized text, hence lowercase letters only).
INTERNAL_ID_RE = re.compile(r"\b[psel]-?\d{1,2}\b")
INTERNAL_UUID_RE = re.compile(
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b"
)
INTERNAL_WORD_RE = re.compile(r"\b(culprit|points_to|slot|key|seed)\b")
INTERNAL_ID_PATTERNS = (INTERNAL_ID_RE, INTERNAL_UUID_RE, INTERNAL_WORD_RE)

# N-6: authorship statements.
AUTHORSHIP_RE = re.compile(
    r"culpable|\bladr(?:on|ona|ones|onas)\b|\bautor(?:a|es|as)? del robo\b"
    r"|\bresponsables? del robo\b|confes|\bfue quien\b"
)
# N-6: verbs robar/sustraer/llevarse within AUTHORSHIP_WINDOW words of a person name.
AUTHORSHIP_VERBS = frozenset(
    {
        "robar", "roba", "robo", "robaba", "robaron", "robado", "robada", "robe",
        "robando", "llevarse", "llevo", "llevaron", "llevandose",
    }
)  # fmt: skip
AUTHORSHIP_VERB_PREFIXES = ("sustra",)
AUTHORSHIP_WINDOW = 6
# "robo" right after one of these words is the noun ("el robo", "del robo"), not the verb.
NOUN_CONTEXT_WORDS = frozenset(
    {"el", "del", "al", "un", "ese", "este", "aquel", "otro", "ningun", "tras", "de", "por", "su"}
)

# V-d: concrete method/motive.
MIN_CONCRETE_TEXT_CHARS = 20
FILLER_EXACT = frozenset(
    {
        "robo", "vandalismo", "robo y vandalismo", "hurto", "sin motivo", "ninguno",
        "ninguna", "n/a", "nada",
    }
)  # fmt: skip
FILLER_PHRASES = (
    "no especificado",
    "no especificada",
    "no esta especificado",
    "no esta especificada",
    "sin especificar",
    "desconocido",
    "desconocida",
    "no se sabe",
    "por determinar",
)

# V-loc / N-10: evidence terms, hours.
EVIDENCE_TERMS_RE = re.compile(
    r"\b(pistas?|evidencias?|indicios?|pruebas?|huellas?|rastros?|coartadas?)\b"
)
HOUR_RES = (
    re.compile(r"\b\d{1,2}:\d{2}\b"),
    re.compile(r"\blas?\s+\d{1,2}\b"),
    re.compile(r"\b\d{1,2}\s?h\b"),
)

MIN_NAME_TOKEN_CHARS = 3
EXPECTED_LOCATIONS = 4

# V-dis: keywords of every method and motive of the catalog, matched at a word start (same
# criterion as `lexicon.keywords_re`; `lexicon` imports this module, so it is not imported here).
_CATALOG_KEYWORDS_RE = re.compile(
    "|".join(
        rf"\b{re.escape(normalize_text(keyword))}"
        for template in (*easy_v1.METHODS, *easy_v1.MOTIVES)
        for keyword in template.keywords
    )
)
_DISTRACTOR_TEMPLATE_IDS = frozenset(t.id for t in medium_v1.DISTRACTOR_TEMPLATES)
_ROLE_TEMPLATE_IDS = frozenset(t.id for t in hard_v1.EXCULPATORY_ROLE_TEMPLATES)
_DIRECTNESS_VALUES = frozenset({"direct", "indirect"})
HONEST_PAIR_SIZE = 2
# S4-R-32: minimum displacement (minutes, doubled to stay in integers) of the culprit's alibi.
MIN_ALIBI_SHIFT_DOUBLED = 30


def _actor_spans(events: Iterable[TimelineEvent]) -> list[tuple[str, int, int]]:
    """(location, start, end) occupation spans of ONE actor's time-ordered events.

    ARRIVE opens a span closed by the next LEAVE at the same place (open: until 1439).
    STAY events are independent presence points (start == end); they are not merged,
    since a merged [min, max] could wrap a visit elsewhere that lies between them.
    """
    spans: list[tuple[str, int, int]] = []
    open_at: dict[str, int] = {}
    for e in events:
        if e.kind == EventKind.ARRIVE:
            open_at.setdefault(e.location_key, e.minute)
        elif e.kind == EventKind.LEAVE:
            start = open_at.pop(e.location_key, None)
            if start is not None:
                spans.append((e.location_key, start, e.minute))
        elif e.kind == EventKind.STAY:
            spans.append((e.location_key, e.minute, e.minute))
    spans.extend((loc, start, 1439) for loc, start in open_at.items())
    return spans


def _actor_in_two_places(case: CanonicalCase) -> bool:
    by_actor: dict[str, list[TimelineEvent]] = {}
    for e in case.solution.timeline.events:
        if e.actor_key is not None:
            by_actor.setdefault(e.actor_key, []).append(e)
    for actor_events in by_actor.values():
        spans = _actor_spans(sorted(actor_events, key=lambda e: (e.minute, e.seq)))
        for i, (loc_a, start_a, end_a) in enumerate(spans):
            for loc_b, start_b, end_b in spans[i + 1 :]:
                if loc_a != loc_b and start_a <= end_b and start_b <= end_a:
                    return True
    return False


# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Violation:
    code: str
    message: str


@dataclass(frozen=True)
class CoherenceResult:
    ok: bool
    violations: tuple[Violation, ...]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _words(normalized: str) -> list[str]:
    return re.findall(r"\w+", normalized)


def _name_tokens(names: Iterable[str]) -> frozenset[str]:
    return frozenset(
        token
        for name in names
        for token in _words(normalize_text(name))
        if len(token) >= MIN_NAME_TOKEN_CHARS
    )


def _public_texts(case: CanonicalCase) -> Iterator[tuple[str, str]]:
    """(slot, text) of every public base text, title included."""
    yield "title", case.title
    yield "victim", case.victim.name
    yield "victim", case.victim.relation
    yield "victim", case.victim.base_description
    yield "item", case.stolen_item.name
    yield "item", case.stolen_item.base_description
    for loc in case.locations:
        yield "location", loc.name
        yield "location", loc.base_description
    for suspect in case.suspects:
        yield "suspect", suspect.public.name
        yield "suspect", suspect.public.role
        yield "suspect", suspect.public.base_description
    for ev in case.evidence:
        yield "evidence", ev.base_text


def _authorship_texts(case: CanonicalCase) -> Iterator[tuple[str, str]]:
    yield "victim", case.victim.base_description
    yield "item", case.stolen_item.base_description
    for loc in case.locations:
        yield "location", loc.base_description
    for suspect in case.suspects:
        yield "suspect", suspect.public.base_description
    for ev in case.evidence:
        yield "evidence", ev.base_text


def _has_authorship_verb_near_name(normalized: str, names: frozenset[str]) -> bool:
    words = _words(normalized)
    name_positions = [i for i, w in enumerate(words) if w in names]
    if not name_positions:
        return False
    for i, word in enumerate(words):
        is_verb = word in AUTHORSHIP_VERBS or word.startswith(AUTHORSHIP_VERB_PREFIXES)
        if not is_verb:
            continue
        if word == "robo" and i > 0 and words[i - 1] in NOUN_CONTEXT_WORDS:
            continue
        if any(abs(i - j) <= AUTHORSHIP_WINDOW for j in name_positions):
            return True
    return False


def _crime_window(case: CanonicalCase) -> tuple[int, int] | None:
    culprit = case.solution.culprit_key
    events = case.solution.timeline.events
    arrivals = [e.minute for e in events if e.kind == EventKind.ARRIVE and e.actor_key == culprit]
    departures = [e.minute for e in events if e.kind == EventKind.LEAVE and e.actor_key == culprit]
    if not arrivals or not departures:
        return None
    start, end = min(arrivals), max(departures)
    return (start, end) if start <= end else None


class _Collector:
    def __init__(self) -> None:
        self.items: list[Violation] = []

    def add(self, code: str, message: str) -> None:
        self.items.append(Violation(code=code, message=message))


# ---------------------------------------------------------------------------
# Validator
# ---------------------------------------------------------------------------
class CoherenceValidator:
    """BR-14 checks on canonical facts and base texts (plan section 7.1)."""

    def validate(self, case: CanonicalCase) -> CoherenceResult:
        out = _Collector()
        self._check_timeline(case, out)  # V-b
        self._check_duplicates(case, out)  # V-c
        self._check_concrete_solution(case, out)  # V-d
        self._check_internal_ids(case, out)  # V-e
        self._check_level(case, out)  # V-f
        self._check_evidence_stances(case, out)  # V-h
        self._check_distribution(case, out)  # V-i
        self._check_authorship(case, out)  # V-j
        self._check_contradicted_alibi(case, out)  # V-k
        self._check_deducibility(case, out)  # V-ded
        self._check_location_texts(case, out)  # V-loc
        if case.level != Level.EASY:
            _check_distractors(case, out)  # V-dis
            _check_false_alibis(case, out)  # V-fa
            _check_culprit_alibi_shift(case, out)  # V-q8
        if case.level == Level.HARD:
            _check_indirect(case, out)  # V-ind
            _check_companions(case, out)  # V-t
        violations = tuple(out.items)
        return CoherenceResult(ok=not violations, violations=violations)

    # -- V-b -----------------------------------------------------------------
    @staticmethod
    def _check_timeline(case: CanonicalCase, out: _Collector) -> None:
        events = case.solution.timeline.events
        thefts = [e for e in events if e.kind == EventKind.THEFT]
        discoveries = [e for e in events if e.kind == EventKind.DISCOVERY]

        _check_timeline_shape(events, thefts, discoveries, out)
        if _actor_in_two_places(case):
            out.add("V-b", "an actor is in two places at the same time")
        _check_timeline_references(case, out)
        _check_theft_scene(case, thefts, out)
        _check_discovery_order(case, thefts, discoveries, out)

    # -- V-c -----------------------------------------------------------------
    @staticmethod
    def _check_duplicates(case: CanonicalCase, out: _Collector) -> None:
        evidence = case.evidence
        if len({e.key for e in evidence}) != len(evidence):
            out.add("V-c", "duplicated evidence key")
        if len({(e.template_id, e.subject_key) for e in evidence}) != len(evidence):
            out.add("V-c", "duplicated evidence (template, subject)")
        if len({normalize_text(e.base_text) for e in evidence}) != len(evidence):
            out.add("V-c", "duplicated evidence base text")

    # -- V-d -----------------------------------------------------------------
    @staticmethod
    def _check_concrete_solution(case: CanonicalCase, out: _Collector) -> None:
        sol = case.solution
        for label, ident, text, known in (
            ("method", sol.method_id, sol.method_text, _METHOD_IDS),
            ("motive", sol.motive_id, sol.motive_text, _MOTIVE_IDS),
        ):
            if not ident.strip():
                out.add("V-d", f"{label} id is empty")
            elif ident not in known:
                out.add("V-d", f"{label} id is not a catalog id")
            if not _is_concrete(text):
                out.add("V-d", f"{label} text is empty, too short or filler")

    # -- V-e -----------------------------------------------------------------
    @staticmethod
    def _check_internal_ids(case: CanonicalCase, out: _Collector) -> None:
        for slot, text in _public_texts(case):
            normalized = normalize_text(text)
            if any(pattern.search(normalized) for pattern in INTERNAL_ID_PATTERNS):
                out.add("V-e", f"internal id in a public base text ({slot})")

    # -- V-f -----------------------------------------------------------------
    @staticmethod
    def _check_level(case: CanonicalCase, out: _Collector) -> None:
        suspects = case.suspects
        keys = [s.public.key for s in suspects]
        level = case.level.value
        expected = LEVEL_RULES[case.level].suspects
        if len(suspects) != expected or len(set(keys)) != len(keys):
            out.add("V-f", f"{level} level requires exactly {expected} distinct suspects")
        if case.solution.culprit_key not in keys:
            out.add("V-f", "the culprit must be one of the suspects")
        if case.level == Level.HARD:
            _check_hard_suspects(case, out)
            return
        if any(not s.private.cooperative for s in suspects):
            out.add("V-f", f"all suspects must be cooperative at {level} level")
        if any(e.directness != "direct" for e in case.evidence):
            out.add("V-f", f"all evidence must be direct at {level} level")

    # -- V-h -----------------------------------------------------------------
    @staticmethod
    def _check_evidence_stances(case: CanonicalCase, out: _Collector) -> None:
        culprit = case.solution.culprit_key
        evidence = case.evidence
        innocents = [s.public.key for s in case.suspects if s.public.key != culprit]
        rules = LEVEL_RULES[case.level]
        if len(evidence) != rules.evidence:
            out.add("V-h", f"the case must have exactly {rules.evidence} evidence items")

        incriminating = [e for e in evidence if e.stance == Stance.INCRIMINATING]
        kinds = sorted(str(e.kind) for e in incriminating)
        wanted = sorted(
            str(k) for k in (EvidenceKind.PRESENCE, EvidenceKind.METHOD_TRACE, EvidenceKind.MOTIVE)
        )
        if kinds != wanted or any(e.subject_key != culprit for e in incriminating):
            out.add("V-h", "expected 3 incriminating items (presence, method, motive)")

        exculpatory = Counter(e.subject_key for e in evidence if e.stance == Stance.EXCULPATORY)
        if exculpatory != Counter(innocents):
            out.add("V-h", "expected exactly 1 exculpatory item per innocent suspect")

        neutral = [
            e
            for e in evidence
            if e.stance == Stance.NEUTRAL or e.kind == EvidenceKind.DISTRACTOR
        ]
        if len(neutral) != rules.distractors or any(
            e.stance != Stance.NEUTRAL or e.kind != EvidenceKind.DISTRACTOR for e in neutral
        ):
            out.add("V-h", f"expected exactly {rules.distractors} neutral distractor items")

    # -- V-i -----------------------------------------------------------------
    @staticmethod
    def _check_distribution(case: CanonicalCase, out: _Collector) -> None:
        keys = [loc.key for loc in case.locations]
        known = set(keys)
        scene, motive = case.scene_key, case.motive_location_key
        if len(keys) != EXPECTED_LOCATIONS or len(known) != len(keys):
            out.add("V-i", "the case must have exactly 4 distinct locations")
        if scene not in known or motive not in known or scene == motive:
            out.add("V-i", "scene and motive locations must be two distinct known locations")
        if any(e.location_key not in known for e in case.evidence):
            out.add("V-i", "evidence placed in an unknown location")

        if case.level == Level.HARD:
            if not _is_hard_layout_ok(case, keys, scene, motive):
                out.add("V-i", "evidence distribution violates the 2/2/2/2 layout of the level")
            return
        _check_location_layouts(case, keys, known, out)

    # -- V-j -----------------------------------------------------------------
    @staticmethod
    def _check_authorship(case: CanonicalCase, out: _Collector) -> None:
        names = _name_tokens(s.public.name for s in case.suspects)
        for slot, text in _authorship_texts(case):
            normalized = normalize_text(text)
            if AUTHORSHIP_RE.search(normalized) or _has_authorship_verb_near_name(
                normalized, names
            ):
                out.add("V-j", f"authorship statement in a base text ({slot})")

    # -- V-k -----------------------------------------------------------------
    @staticmethod
    def _check_contradicted_alibi(case: CanonicalCase, out: _Collector) -> None:
        culprit = _find_suspect(case, case.solution.culprit_key)
        if culprit is None:
            out.add("V-k", "culprit not found, alibi cannot be contradicted")
            return
        alibi = culprit.private.declared_alibi
        contradicted = any(
            e.kind == EvidenceKind.PRESENCE
            and e.subject_key == culprit.public.key
            and e.minute is not None
            and e.location_key != alibi.location_key
            and alibi.interval.start <= e.minute <= alibi.interval.end
            for e in case.evidence
        )
        if not contradicted:
            out.add("V-k", "no evidence contradicts the culprit's declared alibi")

    # -- V-ded ---------------------------------------------------------------
    @staticmethod
    def _check_deducibility(case: CanonicalCase, out: _Collector) -> None:
        culprit_key = case.solution.culprit_key
        window = _crime_window(case)
        suspects = case.suspects
        innocents = [s for s in suspects if s.public.key != culprit_key]

        if window is None:
            out.add("V-ded", "the crime window (culprit ARRIVE..LEAVE) cannot be determined")
        else:
            _check_innocents_cleared(case, innocents, window, out)
            _check_presence_in_window(case, window, out)

        for e in case.evidence:
            if e.stance == Stance.INCRIMINATING and e.subject_key != culprit_key:
                out.add("V-ded", "an incriminating item is compatible with an innocent suspect")

        culprit = _find_suspect(case, culprit_key)
        if culprit is not None:
            role = normalize_text(culprit.public.role)
            if any(normalize_text(s.public.role) == role for s in innocents):
                out.add(
                    "V-ded", "the method trace attribute (role) is not exclusive to the culprit"
                )

    # -- V-loc ---------------------------------------------------------------
    @staticmethod
    def _check_location_texts(case: CanonicalCase, out: _Collector) -> None:
        names = _name_tokens(
            [case.victim.name, *(s.public.name for s in case.suspects)]
        )
        for loc in case.locations:
            normalized = normalize_text(loc.base_description)
            if any(r.search(normalized) for r in HOUR_RES):
                out.add("V-loc", "location description contains an hour")
            if EVIDENCE_TERMS_RE.search(normalized):
                out.add("V-loc", "location description contains evidence terms")
            if any(word in names for word in _words(normalized)):
                out.add("V-loc", "location description contains a person name")


def _is_concrete(text: str) -> bool:
    stripped = text.strip()
    if len(stripped) < MIN_CONCRETE_TEXT_CHARS:
        return False
    plain = " ".join(re.sub(r"[^\w\s/]", " ", normalize_text(stripped)).split())
    if not plain or plain in FILLER_EXACT:
        return False
    return not any(re.search(rf"\b{re.escape(p)}\b", plain) for p in FILLER_PHRASES)


def _check_timeline_shape(
    events: Sequence[TimelineEvent],
    thefts: list[TimelineEvent],
    discoveries: list[TimelineEvent],
    out: _Collector,
) -> None:
    """V-b: event cardinality, strict ordering and duplicated events."""
    if len(thefts) != 1:
        out.add("V-b", "timeline must contain exactly one THEFT event")
    if len(discoveries) != 1:
        out.add("V-b", "timeline must contain exactly one DISCOVERY event")

    order = [(e.minute, e.seq) for e in events]
    if any(a >= b for a, b in zip(order, order[1:], strict=False)):
        out.add("V-b", "timeline is not strictly ordered by (minute, seq)")

    counts = Counter((e.minute, str(e.kind), e.actor_key) for e in events)
    if any(n > 1 for n in counts.values()):
        out.add("V-b", "timeline has duplicated events (minute, kind, actor)")


def _check_timeline_references(case: CanonicalCase, out: _Collector) -> None:
    """V-b: every event points to a known location and actor."""
    events = case.solution.timeline.events
    location_keys = {loc.key for loc in case.locations}
    suspect_keys = {s.public.key for s in case.suspects}
    if any(e.location_key not in location_keys for e in events) or any(
        e.actor_key is not None and e.actor_key not in suspect_keys for e in events
    ):
        out.add("V-b", "timeline references an unknown location or actor")


def _check_theft_scene(
    case: CanonicalCase, thefts: list[TimelineEvent], out: _Collector
) -> None:
    """V-b: the culprit is at the scene at the THEFT event."""
    culprit = case.solution.culprit_key
    for theft in thefts:
        if theft.actor_key != culprit or theft.location_key != case.scene_key:
            out.add("V-b", "the culprit must be at the scene at the THEFT event")
            break


def _check_discovery_order(
    case: CanonicalCase,
    thefts: list[TimelineEvent],
    discoveries: list[TimelineEvent],
    out: _Collector,
) -> None:
    """V-b: the discovery minute matches its event and follows the theft."""
    if len(discoveries) == 1 and case.discovery_minute != discoveries[0].minute:
        out.add("V-b", "discovery_minute differs from the DISCOVERY event minute")
    if thefts and case.discovery_minute <= min(t.minute for t in thefts):
        out.add("V-b", "discovery must be later than the theft")
    if thefts and discoveries and min(d.minute for d in discoveries) <= min(
        t.minute for t in thefts
    ):
        out.add("V-b", "DISCOVERY event must be later than the THEFT event")


def _evidence_by_location(
    case: CanonicalCase, known: set[str]
) -> dict[str, list[tuple[str, str]]]:
    """Group the (kind, stance) of each evidence item by known location."""
    by_location: dict[str, list[tuple[str, str]]] = {k: [] for k in known}
    for e in case.evidence:
        if e.location_key in known:
            by_location[e.location_key].append((str(e.kind), str(e.stance)))
    return by_location


def _is_location_distribution_ok(
    key: str, items: list[tuple[str, str]], scene: str, motive: str
) -> bool:
    """V-i: whether a location holds exactly the evidence expected for its role."""
    kinds = sorted(kind for kind, _ in items)
    if key == scene:
        expected = sorted(
            str(k) for k in (EvidenceKind.PRESENCE, EvidenceKind.METHOD_TRACE)
        )
        return kinds == expected
    if key == motive:
        return kinds == [str(EvidenceKind.MOTIVE)]
    return len(items) == 1 and items[0][1] == str(Stance.EXCULPATORY)


def _is_medium_location_distribution_ok(
    key: str, items: list[tuple[str, str]], scene: str, motive: str
) -> bool:
    """V-i' (Medium): scene = presence + trace; motive = motive + exculpatory; others =
    exculpatory + distractor."""
    roles = sorted(
        str(EvidenceKind.DISTRACTOR)
        if kind == str(EvidenceKind.DISTRACTOR)
        else str(Stance.EXCULPATORY)
        if stance == str(Stance.EXCULPATORY)
        else kind
        for kind, stance in items
    )
    if key == scene:
        return roles == sorted(str(k) for k in (EvidenceKind.PRESENCE, EvidenceKind.METHOD_TRACE))
    if key == motive:
        return roles == sorted((str(EvidenceKind.MOTIVE), str(Stance.EXCULPATORY)))
    return roles == sorted((str(EvidenceKind.DISTRACTOR), str(Stance.EXCULPATORY)))


def _check_location_layouts(
    case: CanonicalCase, keys: list[str], known: set[str], out: _Collector
) -> None:
    """V-i (Easy and Medium): the per-location evidence layout of the level."""
    scene, motive = case.scene_key, case.motive_location_key
    by_location = _evidence_by_location(case, known)
    for key in keys:
        items = by_location.get(key, [])
        if case.level == Level.EASY:
            if not _is_location_distribution_ok(key, items, scene, motive):
                out.add("V-i", "evidence distribution violates 2/1/1/1 (BR-13)")
        elif not _is_medium_location_distribution_ok(key, items, scene, motive):
            out.add("V-i", "evidence distribution violates the 2/2/2/2 layout of the level")


def _honest_keys(case: CanonicalCase) -> set[str]:
    """Innocents whose declared place is one of their real whereabouts."""
    culprit = case.solution.culprit_key
    return {
        s.public.key
        for s in case.suspects
        if s.public.key != culprit
        and s.private.declared_alibi.location_key in {loc for loc, _ in s.private.whereabouts}
    }


def _evidence_role(e: EvidenceFact) -> str:
    if e.kind == EvidenceKind.DISTRACTOR:
        return str(EvidenceKind.DISTRACTOR)
    if e.stance == Stance.EXCULPATORY:
        return str(Stance.EXCULPATORY)
    return str(e.kind)


def _is_hard_layout_ok(case: CanonicalCase, keys: list[str], scene: str, motive: str) -> bool:
    """V-i'' (Hard): scene = presence + trace; motive place = motive + exculpatory; of the
    other two places one holds the 2 honest innocents' exculpatory items and the other an
    exculpatory item plus the distractor."""
    items: dict[str, list[EvidenceFact]] = {k: [] for k in keys}
    for e in case.evidence:
        if e.location_key in items:
            items[e.location_key].append(e)

    def roles(key: str) -> list[str]:
        return sorted(_evidence_role(e) for e in items.get(key, []))

    exculpatory = str(Stance.EXCULPATORY)
    distractor = str(EvidenceKind.DISTRACTOR)
    others = [k for k in keys if k not in (scene, motive)]
    pair = [k for k in others if roles(k) == [exculpatory, exculpatory]]
    free = [k for k in others if roles(k) == sorted((distractor, exculpatory))]
    return (
        roles(scene) == sorted((str(EvidenceKind.PRESENCE), str(EvidenceKind.METHOD_TRACE)))
        and roles(motive) == sorted((str(EvidenceKind.MOTIVE), exculpatory))
        and len(pair) == 1
        and len(free) == 1
        and {e.subject_key for e in items[pair[0]]} == _honest_keys(case)
    )


def _check_hard_suspects(case: CanonicalCase, out: _Collector) -> None:
    """V-f (Hard): distinct trades and exactly the required number of evasive suspects."""
    suspects = case.suspects
    if len({normalize_text(s.public.role) for s in suspects}) != len(suspects):
        out.add("V-f", "the suspects of a hard case must have distinct trades")
    required = LEVEL_RULES[case.level].min_evasive
    if sum(not s.private.cooperative for s in suspects) != required:
        out.add("V-f", f"hard level requires exactly {required} evasive suspects")


def _has_role(normalized: str, role: str) -> bool:
    return re.search(rf"\b{re.escape(role)}\b", normalized) is not None


def _identified_by_trade_only(
    e: EvidenceFact, roles: dict[str, str], names: frozenset[str]
) -> bool:
    """V-ind: no mentions, no suspect name, the subject's trade and no other trade."""
    normalized = normalize_text(e.base_text)
    subject_role = roles.get(e.subject_key)
    if e.mentions or subject_role is None or set(_words(normalized)) & names:
        return False
    if not _has_role(normalized, subject_role):
        return False
    return not any(_has_role(normalized, r) for k, r in roles.items() if k != e.subject_key)


def _indirect_shape_ok(case: CanonicalCase, indirect: list[EvidenceFact]) -> bool:
    """V-ind: the indirect items are the culprit's method trace and an innocent's role item."""
    culprit = case.solution.culprit_key
    traces = [e for e in indirect if e.kind == EvidenceKind.METHOD_TRACE]
    cleared = [e for e in indirect if e.stance == Stance.EXCULPATORY]
    return (
        len(indirect) == LEVEL_RULES[case.level].min_indirect
        and len(traces) == 1
        and len(cleared) == 1
        and traces[0].subject_key == culprit
        and cleared[0].subject_key != culprit
        and cleared[0].template_id in _ROLE_TEMPLATE_IDS
    )


def _check_indirect(case: CanonicalCase, out: _Collector) -> None:
    """V-ind (S4-R-33): exactly the required indirect items, identified only by trade."""
    indirect = [e for e in case.evidence if e.directness == "indirect"]
    if any(e.directness not in _DIRECTNESS_VALUES for e in case.evidence):
        out.add("V-ind", "evidence directness must be direct or indirect")
    if not _indirect_shape_ok(case, indirect):
        out.add("V-ind", "expected the method trace and one exculpatory item as indirect")
    roles = {s.public.key: normalize_text(s.public.role) for s in case.suspects}
    names = _name_tokens(s.public.name for s in case.suspects)
    if not all(_identified_by_trade_only(e, roles, names) for e in indirect):
        out.add("V-ind", "an indirect item must identify its subject only by trade")


def _named_suspects(case: CanonicalCase, text: str) -> set[str]:
    normalized = normalize_text(text)
    return {
        s.public.key
        for s in case.suspects
        if re.search(rf"\b{re.escape(normalize_text(s.public.name))}\b", normalized)
    }


def _companions(case: CanonicalCase, out: _Collector) -> dict[str, str]:
    """V-t (a): the single other suspect named in the alibi and in authorized_facts[1]."""
    companions: dict[str, str] = {}
    for s in case.suspects:
        facts = s.private.authorized_facts
        in_alibi = _named_suspects(case, s.private.declared_alibi.base_text)
        in_fact = _named_suspects(case, facts[1]) if len(facts) > 1 else set()
        if len(in_alibi) == 1 and in_alibi == in_fact and s.public.key not in in_alibi:
            companions[s.public.key] = next(iter(in_alibi))
        else:
            out.add("V-t", "a suspect must name exactly one other suspect as companion")
    return companions


def _check_honest_pair(
    case: CanonicalCase, companions: dict[str, str], declared: dict[str, str], out: _Collector
) -> None:
    """V-t (b): the honest innocents name each other and share the place of their evidence."""
    pair = sorted(_honest_keys(case))
    if len(pair) != HONEST_PAIR_SIZE:
        out.add("V-t", f"expected exactly {HONEST_PAIR_SIZE} honest innocent suspects")
        return
    first, second = pair
    if companions.get(first) != second or companions.get(second) != first:
        out.add("V-t", "the honest innocent suspects must name each other")
    if declared[first] != declared[second]:
        out.add("V-t", "the honest innocent suspects must declare the same place")
        return
    held = {
        e.subject_key
        for e in case.evidence
        if e.stance == Stance.EXCULPATORY and e.location_key == declared[first]
    }
    if not set(pair) <= held:
        out.add("V-t", "the honest pair's exculpatory items must be at their declared place")


def _check_companions(case: CanonicalCase, out: _Collector) -> None:
    """V-t (S4-R-35): companions, honest pair and contradictory testimonies."""
    companions = _companions(case, out)
    declared = {s.public.key: s.private.declared_alibi.location_key for s in case.suspects}
    _check_honest_pair(case, companions, declared, out)
    honest = _honest_keys(case)
    for key, companion in companions.items():
        if key not in honest and declared[key] == declared[companion]:
            out.add("V-t", "a dishonest suspect must not declare the companion's place")
    contradictory = {
        frozenset((key, companion))
        for key, companion in companions.items()
        if declared[key] != declared[companion]
    }
    if len(contradictory) < LEVEL_RULES[case.level].min_contradictory_pairs:
        out.add("V-t", "not enough contradictory pairs of testimonies")


def _theft_minute(case: CanonicalCase) -> int | None:
    thefts = [e.minute for e in case.solution.timeline.events if e.kind == EventKind.THEFT]
    return thefts[0] if len(thefts) == 1 else None


def _distractor_text_problem(case: CanonicalCase, text: str) -> bool:
    """V-dis: hours, method/motive keywords, authorship or evidence terms in a distractor."""
    normalized = normalize_text(text)
    names = _name_tokens(s.public.name for s in case.suspects)
    return (
        any(r.search(normalized) for r in HOUR_RES)
        or _CATALOG_KEYWORDS_RE.search(normalized) is not None
        or AUTHORSHIP_RE.search(normalized) is not None
        or _has_authorship_verb_near_name(normalized, names)
        or EVIDENCE_TERMS_RE.search(normalized) is not None
    )


def _check_distractors(case: CanonicalCase, out: _Collector) -> None:
    """V-dis: the distractors are neutral, timeless, from the catalog and lexically clean."""
    distractors = [e for e in case.evidence if e.kind == EvidenceKind.DISTRACTOR]
    expected = LEVEL_RULES[case.level].distractors
    if len(distractors) != expected:
        out.add("V-dis", f"expected exactly {expected} distractor items")
    for e in distractors:
        if e.stance != Stance.NEUTRAL:
            out.add("V-dis", "a distractor must have a neutral stance")
        if e.minute is not None or e.interval is not None:
            out.add("V-dis", "a distractor must not carry a minute or an interval")
        if e.template_id not in _DISTRACTOR_TEMPLATE_IDS:
            out.add("V-dis", "a distractor must come from a distractor template")
        if _distractor_text_problem(case, e.base_text):
            out.add(
                "V-dis", "a distractor text has an hour, a keyword, authorship or evidence term"
            )


def _check_false_alibis(case: CanonicalCase, out: _Collector) -> None:
    """V-fa (S4-R-33): exactly the required number of lying innocents, each one cleared.

    A liar declares a place that is not among their real whereabouts. They never declare the
    scene, their declared interval equals the interval of the exculpatory evidence that clears
    them (so it adds nothing), neither end is the theft minute and that evidence is placed
    elsewhere than the declared place. An honest innocent declares their real place and the
    same interval as their exculpatory evidence.
    """
    culprit = case.solution.culprit_key
    theft = _theft_minute(case)
    liars = 0
    for suspect in case.suspects:
        if suspect.public.key == culprit:
            continue
        claim = suspect.private.declared_alibi
        cleared = [
            e
            for e in case.evidence
            if e.stance == Stance.EXCULPATORY and e.subject_key == suspect.public.key
        ]
        if claim.interval not in [e.interval for e in cleared]:
            out.add("V-fa", "an innocent's declared interval differs from their exculpatory one")
        if claim.location_key in {loc for loc, _ in suspect.private.whereabouts}:
            continue
        liars += 1
        _check_liar(case, claim, cleared, theft, out)
    required = LEVEL_RULES[case.level].min_innocent_false_alibis
    if liars != required:
        out.add("V-fa", f"expected exactly {required} innocent suspects with a false alibi")


def _check_liar(
    case: CanonicalCase,
    claim: AlibiClaim,
    cleared: list[EvidenceFact],
    theft: int | None,
    out: _Collector,
) -> None:
    """V-fa: the rules that only apply to a lying innocent."""
    if claim.location_key == case.scene_key:
        out.add("V-fa", "a lying innocent must not declare the scene")
    if theft is not None and theft in (claim.interval.start, claim.interval.end):
        out.add("V-fa", "a lying innocent's declared interval must not end at the theft")
    if any(e.location_key == claim.location_key for e in cleared):
        out.add("V-fa", "the exculpatory item of a liar must not be at the declared place")


def _check_culprit_alibi_shift(case: CanonicalCase, out: _Collector) -> None:
    """V-q8 (S4-R-32): the culprit's alibi is displaced from the theft and no end gives it away."""
    culprit = _find_suspect(case, case.solution.culprit_key)
    theft = _theft_minute(case)
    if culprit is None or theft is None:
        return
    interval = culprit.private.declared_alibi.interval
    shift_doubled = abs(interval.start + interval.end - 2 * theft)
    if shift_doubled < MIN_ALIBI_SHIFT_DOUBLED or theft in (interval.start, interval.end):
        out.add("V-q8", "the culprit's alibi is centered on, or has an end at, the theft")


def _check_innocents_cleared(
    case: CanonicalCase,
    innocents: list[Suspect],
    window: tuple[int, int],
    out: _Collector,
) -> None:
    """V-ded: each innocent has exculpatory evidence covering the crime window."""
    start, end = window
    for innocent in innocents:
        covered = any(
            e.stance == Stance.EXCULPATORY
            and e.subject_key == innocent.public.key
            and e.interval is not None
            and e.interval.start <= start
            and e.interval.end >= end
            and e.location_key != case.scene_key
            for e in case.evidence
        )
        if not covered:
            out.add("V-ded", "an innocent suspect is not cleared over the crime window")


def _check_presence_in_window(
    case: CanonicalCase, window: tuple[int, int], out: _Collector
) -> None:
    """V-ded: incriminating presence evidence lies inside the crime window."""
    start, end = window
    for e in case.evidence:
        if e.kind == EvidenceKind.PRESENCE and e.stance == Stance.INCRIMINATING and (
            e.minute is None or not start <= e.minute <= end
        ):
            out.add("V-ded", "presence evidence is outside the crime window")


def _find_suspect(case: CanonicalCase, key: str) -> Suspect | None:
    for suspect in case.suspects:
        if suspect.public.key == key:
            return suspect
    return None


# Public names of the helpers reused by the narrative validator (same objects).
words = _words
name_tokens = _name_tokens
has_authorship_verb_near_name = _has_authorship_verb_near_name
