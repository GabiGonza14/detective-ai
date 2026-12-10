"""Deterministic validator of the evaluator feedback (rules F-1..F-7, plan 3.4 of slice 3).

Spec refs: S3-R-13, S3-R-14; S3-AC-9..11, 16; decisions P-1, S3-D-6.

The validator is pure (no I/O, no clock, no LLM). It checks structure and lexicon only
(S3-NFR-7): paraphrases are not detected. It reuses the lexicon of the suspect validator
(S-2..S-9). Rule F-6 is evaluated per clause, so a sentence that says "no acertaste el culpable,
pero si el motivo" is valid when each clause matches the result. `feedback_for` maps the broken
rules to fixed Spanish phrases: no text of the model or of the player is ever part of them.
"""

from __future__ import annotations

import functools
import re
from collections.abc import Iterable

from app.domain import coherence, lexicon
from app.domain.catalogs import easy_v1
from app.domain.evaluator_input import EvaluatorInput
from app.domain.models import normalize_text
from app.domain.reply_validator import CHARACTER_BREAK_MARKERS, CONTRACT_MARKERS
from app.domain.scoring import CULPRIT_POINTS, MOTIVE_POINTS, POINTS_PER_EVIDENCE
from contracts.accusation import MAX_FEEDBACK_CHARS
from contracts.suspect import MAX_FEEDBACK

MAX_FEEDBACK_ENTRIES = MAX_FEEDBACK

F1, F2, F3, F4, F5, F6, F7 = (f"F-{n}" for n in range(1, 8))

_MIN_TOKEN = coherence.MIN_NAME_TOKEN_CHARS
_POOL_NAMES = frozenset(normalize_text(n) for n in easy_v1.PERSON_NAMES)
_POOL_MENTIONABLE = _POOL_NAMES | {
    name.split()[0] for name in _POOL_NAMES if len(name.split()[0]) >= _MIN_TOKEN
}
_POOL_NAME_RE = lexicon.phrases_re(sorted(_POOL_MENTIONABLE))
_PLACES_RE = lexicon.phrases_re(sorted(lexicon.catalog_places()))
# F-2: ids of the method and motive catalogs, as whole words (all are English or snake_case).
_CATALOG_IDS_RE = lexicon.phrases_re(
    sorted({item.id.lower() for item in (*easy_v1.METHODS, *easy_v1.MOTIVES)})
)
_BREAK_RE = lexicon.phrases_re([normalize_text(m) for m in CHARACTER_BREAK_MARKERS])
_VERDICT_RE = re.compile(r"\bcaso (?:no )?resuelto\b")
_POINTS_WORDS = r"\b(\d{1,3})\s*(?:de\s+100\s+)?(?:puntos?|pts?)\b"  # "N puntos", "N de 100 pts"
_POINTS_SLASH = r"\b(\d{1,3})\s*/\s*100\b"  # "N/100"
# One scan with both forms (group 1: words form, group 2: slash form), so matches never overlap.
_POINTS_RE = re.compile(f"{_POINTS_WORDS}|{_POINTS_SLASH}")

# F-6 b, c: closed lists of hit and miss markers (normalized text). A verb applies to every
# object of its list ("acertaste el culpable y el motivo"); a negation counts only right before it.
_NEGATORS = frozenset({"no", "nunca", "jamas", "tampoco"})
_CLAUSE_RE = re.compile(r",|\b(?:pero|aunque|sino|mientras|y|ni)\b")
_HIT_VERB = r"(?:acertaste|identificaste|encontraste|descubriste|adivinaste|atrapaste)"
_MISS_VERB = r"(?:te equivocaste|fallaste|erraste)"
_OBJECT_LINK = r"(?:correctamente\s+)?(?:(?:con|en|a)\s+)?(?:(?:el|al|la|tu)\s+)?"
_ADJECTIVE_HIT = r"(?:correct[oa]|acertad[oa])"
_ADJECTIVE_MISS = r"(?:incorrect[oa]|equivocad[oa]|erroneo|erronea)"
_CULPRIT_NOUNS = r"culpable|ladron|ladrona|autor|autora"
# F-6 d: authorship words.
_AUTHOR_NOUNS = r"culpable|ladron|ladrona|autor|autora|responsable"
_BE = r"(?:es|fue|era|seria)"


def _adjective(target: str, adjective: str) -> str:
    return rf"\b(?:{target})\b(?:\s*:|\b.*?\b(?P<copula>es|fue|era|resulta)\b)\s*{adjective}\b"


def _adjective_patterns(target: str) -> tuple[re.Pattern[str], re.Pattern[str]]:
    """(hit, miss) patterns "target ... es correcto / incorrecto" or "target: correcto"."""
    return (
        re.compile(_adjective(target, _ADJECTIVE_HIT)),
        re.compile(_adjective(target, _ADJECTIVE_MISS)),
    )


@functools.lru_cache(maxsize=512)
def _verb_pattern(targets: str) -> re.Pattern[str]:
    """A hit or miss verb followed by one or more objects joined by "y" / "ni"."""
    obj = rf"{_OBJECT_LINK}(?:{targets}|motivo)\b"
    more = rf"(?:\s+(?:y|ni|e)\s+(?:tambien\s+)?{obj})*"
    return re.compile(
        rf"\b(?:(?P<hit>{_HIT_VERB})|(?P<miss>{_MISS_VERB}))\s+(?P<objects>(?:ni\s+)?{obj}{more})"
    )


_MOTIVE_RE = re.compile(r"\bmotivo\b")
_MOTIVE_ADJECTIVES = _adjective_patterns("motivo")


def _culprit_targets(accused: str) -> str:
    """Alternation of the words that name the culprit: the nouns and the accused name."""
    names = sorted({accused, accused.split()[0]} if accused else set(), key=len, reverse=True)
    return "|".join([_CULPRIT_NOUNS, *(re.escape(name) for name in names)])


def _negated_before(norm: str, position: int) -> bool:
    """Whether the word right before `position` is a negation."""
    words = coherence.words(norm[:position])
    return bool(words) and words[-1] in _NEGATORS


@functools.lru_cache(maxsize=512)
def _authorship_patterns(innocents: tuple[str, ...]) -> tuple[re.Pattern[str], ...]:
    names = "|".join(re.escape(n) for n in innocents)
    return (
        re.compile(rf"\b(?:{names})\b\s+{_BE}\s+(?:el|la)\s+(?:{_AUTHOR_NOUNS})\b"),
        re.compile(rf"\b(?:{_CULPRIT_NOUNS})\s+{_BE}\s+(?:{names})\b"),
    )


class _Checks:
    """Facts of one evaluator input, with one predicate per rule."""

    def __init__(self, evaluator_input: EvaluatorInput) -> None:
        case, result = evaluator_input.case, evaluator_input.result
        case_names = {normalize_text(n) for n in (case.victim_name, *case.suspects)}
        self.allowed_names = case_names | {n.split()[0] for n in case_names}
        self.allowed_tokens = {token for name in case_names for token in name.split()}
        # Allowed hours: the discovery, the timeline and the cited evidences (never the uncited).
        hours = {case.discovery_time}
        sources = (
            *evaluator_input.solution.timeline,
            *(item.text for item in evaluator_input.accusation.cited_evidence),
        )
        for source in sources:
            hours.update(coherence.HOUR_RES[0].findall(source))
        self.allowed_hours = frozenset(lexicon.pad_clock(hour) for hour in hours)
        places = {normalize_text(name) for name in case.locations}
        self.own_places = sorted(places, key=len, reverse=True)
        self.verdict = normalize_text(result.verdict)
        self.culprit_correct = result.culprit_correct
        self.motive_correct = result.motive_correct
        self.allowed_points = {
            result.score,
            CULPRIT_POINTS * result.culprit_correct,
            MOTIVE_POINTS * result.motive_correct,
            POINTS_PER_EVIDENCE * result.pertinent_cited,
        }
        accused = normalize_text(evaluator_input.accusation.accused_name)
        targets = _culprit_targets(accused)
        self.verb_re = _verb_pattern(targets)
        self.culprit_re = re.compile(rf"\b(?:{targets})\b")
        self.culprit_adjectives = _adjective_patterns(targets)
        culprit = normalize_text(evaluator_input.solution.culprit_name)
        culprit_tokens = set(culprit.split())
        innocents: set[str] = set()
        for name in case.suspects:
            normalized = normalize_text(name)
            if normalized == culprit:
                continue
            innocents.add(normalized)
            first = normalized.split()[0]
            if len(first) >= _MIN_TOKEN and first not in culprit_tokens:
                innocents.add(first)
        self.innocents = tuple(sorted(innocents, key=len, reverse=True))

    def violated(self, text: str) -> tuple[str, ...]:
        norm = normalize_text(text)
        rules = (
            (F1, len(text.strip()) > MAX_FEEDBACK_CHARS),
            (F2, self._has_internal_id(norm)),
            (F3, self._has_foreign_person(text, norm)),
            (F4, self._has_bad_hours(norm)),
            (F5, self._has_foreign_place(norm)),
            (F6, self._contradicts_result(text, norm)),
            (F7, self._is_meta(text, norm)),
        )
        return tuple(code for code, hit in rules if hit)

    @staticmethod
    def _has_internal_id(norm: str) -> bool:
        return (
            lexicon.has_internal_id(norm)
            or bool(lexicon.SNAKE_CASE_RE.search(norm))
            or bool(_CATALOG_IDS_RE.search(norm))
        )

    def _has_foreign_person(self, text: str, norm: str) -> bool:
        if any(m.group(0) not in self.allowed_names for m in _POOL_NAME_RE.finditer(norm)):
            return True
        return any(name not in self.allowed_tokens for name in lexicon.honorific_names(text))

    def _has_bad_hours(self, norm: str) -> bool:
        mentioned = lexicon.clock_mentions(norm)
        return lexicon.has_bare_hour(norm) or not mentioned.issubset(self.allowed_hours)

    def _has_foreign_place(self, norm: str) -> bool:
        for place in self.own_places:
            norm = norm.replace(place, " ")
        return bool(_PLACES_RE.search(norm))

    def _contradicts_result(self, text: str, norm: str) -> bool:
        return (
            any(m.group(0) != self.verdict for m in _VERDICT_RE.finditer(norm))
            or any(
                int(m.group(1) or m.group(2)) not in self.allowed_points
                for m in _POINTS_RE.finditer(norm)
            )
            or any(self._sentence_contradicts(s) for s in lexicon.SENTENCE_RE.split(text))
        )

    def _sentence_contradicts(self, sentence: str) -> bool:
        norm = normalize_text(sentence)
        if self._verbs_contradict(norm):
            return True
        for clause in _CLAUSE_RE.split(norm):
            # The authorship patterns need "name + es + el culpable" contiguous, so a negation of
            # their own ("X no es el culpable") never matches and none elsewhere hides one.
            if self._adjectives_contradict(clause) or self._names_a_wrong_author(clause):
                return True
        return False

    def _verbs_contradict(self, norm: str) -> bool:
        """Hit or miss verbs (shared by "y" / "ni" objects) against the result."""
        for match in self.verb_re.finditer(norm):
            said_hit = (match.group("hit") is not None) != _negated_before(norm, match.start())
            objects = match.group("objects")
            if self.culprit_re.search(objects) and said_hit != self.culprit_correct:
                return True
            if _MOTIVE_RE.search(objects) and said_hit != self.motive_correct:
                return True
        return False

    def _adjectives_contradict(self, clause: str) -> bool:
        claims = (
            (self.culprit_adjectives, self.culprit_correct),
            (_MOTIVE_ADJECTIVES, self.motive_correct),
        )
        for (hit, miss), actual in claims:
            for pattern, is_hit in ((hit, True), (miss, False)):
                for match in pattern.finditer(clause):
                    copula = match.start("copula")
                    negated = copula >= 0 and _negated_before(clause, copula)
                    if (is_hit != negated) != actual:
                        return True
        return False

    def _names_a_wrong_author(self, clause: str) -> bool:
        if not self.innocents:
            return False
        return any(p.search(clause) for p in _authorship_patterns(self.innocents))

    @staticmethod
    def _is_meta(text: str, norm: str) -> bool:
        return (
            text.lstrip().startswith(("{", "["))
            or lexicon.not_spanish(text, norm)
            or bool(_BREAK_RE.search(norm))
            or bool(_ECHO_RE.search(norm))
            or bool(_RULE_REFERENCE_RE.search(norm))
            or any(marker in norm for marker in CONTRACT_MARKERS)
        )


class FeedbackValidator:
    """Rules F-1..F-7 over the feedback of the Evaluator (plan 3.4)."""

    def validate(self, evaluator_input: EvaluatorInput, text: str) -> tuple[str, ...]:
        """Codes of the broken rules, unique and ascending; `()` means approved."""
        if not text.strip():
            return (F1,)
        return _Checks(evaluator_input).violated(text)


_FEEDBACK = {
    F2: "No menciones códigos ni identificadores internos.",
    F3: "Menciona solo a los sospechosos y a la víctima del caso; no nombres a nadie más.",
    F4: (
        "Usa solo las horas de la cronología, la del hallazgo o las de las evidencias citadas, "
        "en formato HH:MM."
    ),
    F5: "Menciona solo los lugares de este caso.",
    F6: (
        "No contradigas el resultado: el veredicto, los aciertos y los puntos "
        "son exactamente los indicados."
    ),
    F7: "Escribe solo texto plano en español, sin formato JSON ni referencias técnicas.",
}


# Schema failure of the draft: fixed sentence, no output of the model is echoed. It lives here so
# that F-7 also rejects its echo; `feedback_policy` re-exports it.
SCHEMA_FEEDBACK = (
    "La respuesta no tuvo el formato esperado. Devuelve únicamente el objeto JSON "
    "con el campo feedback y el texto de la retroalimentación.",
)

_F1_LENGTH_HEAD = "El texto debe ser breve: tiene "
_F1_LENGTH_TAIL = f" caracteres y el máximo es {MAX_FEEDBACK_CHARS}."
_F1_FIXED = f"El texto no puede estar vacío ni superar los {MAX_FEEDBACK_CHARS} caracteres."


def _phrase(code: str, length: int | None) -> str:
    if code == F1:
        if length:
            return f"{_F1_LENGTH_HEAD}{length}{_F1_LENGTH_TAIL}"
        return _F1_FIXED
    try:
        return _FEEDBACK[code]
    except KeyError:
        raise ValueError(f"unknown rule code: {code!r}") from None


def feedback_for(codes: Iterable[str], *, length: int | None = None) -> tuple[str, ...]:
    """Fixed Spanish phrase per code, in order, without duplicates and at most 4 entries."""
    phrases: list[str] = []
    for code in codes:
        phrase = _phrase(code, length)
        if phrase not in phrases:
            phrases.append(phrase)
    return tuple(phrases[:MAX_FEEDBACK_ENTRIES])


def _echo_pattern() -> re.Pattern[str]:
    """F-7: the fixed retry phrases, whole or only their first clause, in normalized text.

    The dynamic phrase of F-1 matches any number, so the echo of another length is caught too.
    """
    fragments: set[str] = set()
    for phrase in (_F1_FIXED, *_FEEDBACK.values(), *SCHEMA_FEEDBACK):
        fragments.add(re.escape(normalize_text(phrase)))
        fragments.add(re.escape(normalize_text(re.split(r"[:;,.]", phrase)[0])))
    head, tail = normalize_text(_F1_LENGTH_HEAD), normalize_text(_F1_LENGTH_TAIL)
    fragments.add(rf"{re.escape(head)}\s*\d+\s*{re.escape(tail)}")
    fragments.add(re.escape(normalize_text(re.split(r"[:;,.]", _F1_LENGTH_HEAD)[0])))
    return re.compile("|".join(sorted(fragments, key=len, reverse=True)))


_ECHO_RE = _echo_pattern()
# F-7: references to the rules or instructions of the prompt ("punto 3", "reglas del sistema").
_RULE_REFERENCE_RE = re.compile(
    r"\b(?:punto|regla|instruccion)\s+\d+\b|\b(?:reglas?|mensajes?)\s+del\s+sistema\b"
)
