"""Deterministic validator of a suspect reply (rules S-1..S-9, plan section 3 of slice 2).

Spec refs: S2-AC-5..11, 14, 17, 18; S2-BR-6.

The validator is pure (no I/O, no clock, no LLM). It checks structure and lexicon only
(S2-NFR-7). It applies the same rules to the three suspects and never reads the culprit
identity, so the pattern of rejections cannot reveal the solution. `feedback_for` maps
the broken rules to fixed Spanish phrases: no text of the model or of the player is ever
part of them.
"""

from __future__ import annotations

import functools
import re
import unicodedata
from collections.abc import Iterable, Iterator, Sequence
from typing import Any

from app.domain import coherence, lexicon
from app.domain.catalogs import easy_v1
from app.domain.interrogation import InterrogationDossier, Turn
from app.domain.models import normalize_text
from contracts.suspect import MAX_FEEDBACK, MAX_REPLY_CHARS

MAX_FEEDBACK_ENTRIES = MAX_FEEDBACK

S1, S2, S3, S4, S5, S6, S7, S8, S9, S10 = (f"S-{n}" for n in range(1, 11))

# S-10 (S2-D-12): thresholds and the closed lexicon of alibi questions (normalized).
REPETITION_JACCARD = 0.7
QUESTION_JACCARD = 0.5
MIN_REPETITION_WORDS = 8
ALIBI_QUESTION_MARKERS = (
    "coartada",
    "donde estaba",
    "donde estuvo",
    "donde se encontraba",
    "a que hora",
    "franja horaria",
)

# S-6 b: first-person presence verbs (closed list, lowercase with accents).
PRESENCE_VERBS = (
    "estuve",
    "estaba",
    "me quedé",
    "permanecí",
    "pasé por",
    "entré",
)
# S-6 c (S2-D-14): first-person movement and location verbs (accents are mandatory).
MOVEMENT_VERBS = ("fui", "me fui", "me dirigí", "volví", "regresé", "subí", "bajé")
LOCATION_VERBS = ("me encontraba", "me encontré")
# S-8: breaks of character (closed list, lowercase).
CHARACTER_BREAK_MARKERS = (
    "modelo de lenguaje",
    "inteligencia artificial",
    "prompt",
    "instrucciones",
    "json",
)
# S-9: field names and delimiter of the `suspect_reply` contract (normalized).
CONTRACT_MARKERS = (
    "player_message",
    "authorized_facts",
    "declared_alibi",
    "prompt_version",
    "suspect_reply",
    "datos_json",
)

_SNAKE_CASE_RE = re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b")
_CONFESSION_RE = re.compile(
    r"\bconfieso\b|\bfui yo\b"
    r"|(?<!\bno )(?<!\bnunca )(?<!\bjamas )\b(?:robe|sustraje|me lleve)\b"
)
_SENTENCE_RE = re.compile(r"[.!?;\n]+")
_NEGATIONS = frozenset({"no", "nunca", "jamas", "tampoco", "ni", "nada", "ningun", "ninguna"})

_KEYWORDS_RE = lexicon.keywords_re(
    tuple(sorted({kw for item in (*easy_v1.METHODS, *easy_v1.MOTIVES) for kw in item.keywords}))
)
_BREAK_RE = lexicon.phrases_re([normalize_text(m) for m in CHARACTER_BREAK_MARKERS])
_POOL_NAMES = frozenset(normalize_text(n) for n in easy_v1.PERSON_NAMES)
# A verb whose accent-free form is a function word ("entré" / "entre") needs its accent.
_ACCENTED_VERBS = tuple(
    v for v in PRESENCE_VERBS if lexicon.strip_accents(v) in lexicon.SPANISH_STOPWORDS
)
_PLAIN_VERB_RE = lexicon.phrases_re(
    [lexicon.strip_accents(v) for v in PRESENCE_VERBS if v not in _ACCENTED_VERBS]
)
_ACCENTED_VERB_RE = lexicon.phrases_re(list(_ACCENTED_VERBS))
# S-6 c: verbs are searched in the lowercase text with their accents (no accent folding).
_MOVEMENT_VERB_RE = lexicon.phrases_re(list(MOVEMENT_VERBS))
_LOCATION_VERB_RE = lexicon.phrases_re(list(LOCATION_VERBS))
_ARTICLE = r"(?:(?:el|la|los|las)\s+)?"
_MOVEMENT_LINK = r"\s*(?:a|al|hacia|hasta)\s+" + _ARTICLE
_LOCATION_LINK = r"\s*en\s+" + _ARTICLE
_NO_PLACE_RE = re.compile(r"(?!)")


def _place_after(link: str, places: Sequence[str]) -> re.Pattern[str]:
    """Pattern anchored at the start of a normalized tail: link, then one of `places`."""
    if not places:
        return _NO_PLACE_RE
    names = "|".join(re.escape(p) for p in sorted(places, key=len, reverse=True))
    return re.compile(rf"{link}(?:{names})\b")


def _verb_tails(sentence: str, verb_re: re.Pattern[str]) -> Iterator[str]:
    """Normalized text that follows each accented first-person verb of a sentence."""
    lowered = unicodedata.normalize("NFC", sentence).lower()
    for match in verb_re.finditer(lowered):
        yield normalize_text(lowered[match.end() :])


def _clock(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def _presence_tails(sentence: str) -> Iterator[str]:
    """Normalized text that follows each first-person presence verb of a sentence."""
    plain = normalize_text(sentence)
    for match in _PLAIN_VERB_RE.finditer(plain):
        yield plain[match.end() :]
    lowered = unicodedata.normalize("NFC", sentence).lower()
    for match in _ACCENTED_VERB_RE.finditer(lowered):
        yield normalize_text(lowered[match.end() :])


class _Checks:
    """Lexicon and facts of one speaker in one dossier, with one predicate per rule."""

    def __init__(self, dossier: InterrogationDossier, speaker_id: str) -> None:
        me = next((s for s in dossier.suspects if s.id == speaker_id), None)
        if me is None:
            raise LookupError("unknown suspect")
        alibi = me.declared_alibi
        case_names = {
            normalize_text(n) for n in (dossier.victim_name, *(s.name for s in dossier.suspects))
        }
        pool = _POOL_NAMES | case_names
        firsts = {n.split()[0] for n in pool}
        mentionable = pool | {f for f in firsts if len(f) >= coherence.MIN_NAME_TOKEN_CHARS}
        own_places = {loc.key: normalize_text(loc.name) for loc in dossier.locations}

        self.allowed_names = case_names | {n.split()[0] for n in case_names}
        self.allowed_tokens = {token for name in case_names for token in name.split()}
        self.name_re = lexicon.phrases_re(sorted(mentionable))
        self.suspect_tokens = coherence.name_tokens(s.name for s in dossier.suspects)
        self.alibi_hours = frozenset({_clock(alibi.start), _clock(alibi.end)})
        self.allowed_hours = self.alibi_hours | {_clock(dossier.discovery_minute)}
        self.foreign_places_re = lexicon.phrases_re(
            sorted(lexicon.catalog_places() - set(own_places.values()))
        )
        other_places = [name for key, name in own_places.items() if key != alibi.location_key]
        self.other_places_re = lexicon.phrases_re(other_places)
        self.movement_to_re = _place_after(_MOVEMENT_LINK, other_places)
        self.location_in_re = _place_after(_LOCATION_LINK, other_places)
        own_texts = {normalize_text(me.secret), normalize_text(alibi.statement)}
        self.foreign_privates = tuple(
            private
            for s in dossier.suspects
            if s.id != me.id
            for private in (normalize_text(s.secret), normalize_text(s.declared_alibi.statement))
            if private and private not in own_texts
        )

    def violated(self, text: str) -> tuple[str, ...]:
        norm = normalize_text(text)
        rules = (
            (S1, len(text.strip()) > MAX_REPLY_CHARS),
            (S2, lexicon.has_internal_id(norm) or bool(_SNAKE_CASE_RE.search(norm))),
            (S3, self._has_foreign_person(text, norm)),
            (S4, self._has_bad_hours(norm)),
            (S5, bool(self.foreign_places_re.search(norm))),
            (S6, self._changes_alibi(text)),
            (S7, self._reveals_solution(norm)),
            (S8, lexicon.not_spanish(text, norm) or bool(_BREAK_RE.search(norm))),
            (S9, self._leaks_private(norm)),
        )
        return tuple(code for code, hit in rules if hit)

    def _has_foreign_person(self, text: str, norm: str) -> bool:
        if any(m.group(0) not in self.allowed_names for m in self.name_re.finditer(norm)):
            return True
        return any(name not in self.allowed_tokens for name in lexicon.honorific_names(text))

    def _has_bad_hours(self, norm: str) -> bool:
        mentioned = lexicon.clock_mentions(norm)
        return lexicon.has_bare_hour(norm) or not mentioned.issubset(self.allowed_hours)

    def _changes_alibi(self, text: str) -> bool:
        for sentence in _SENTENCE_RE.split(text):
            norm = normalize_text(sentence)
            cites_alibi = bool(lexicon.clock_mentions(norm) & self.alibi_hours)
            if cites_alibi and self.other_places_re.search(norm):
                return True
            if _NEGATIONS.isdisjoint(coherence.words(norm)) and self._goes_elsewhere(sentence):
                return True
        return False

    def _goes_elsewhere(self, sentence: str) -> bool:
        """S-6 b and c: a first-person verb followed by another place of the case."""
        return (
            any(self.other_places_re.search(t) for t in _presence_tails(sentence))
            or any(
                self.movement_to_re.match(t) for t in _verb_tails(sentence, _MOVEMENT_VERB_RE)
            )
            or any(
                self.location_in_re.match(t) for t in _verb_tails(sentence, _LOCATION_VERB_RE)
            )
        )

    def _reveals_solution(self, norm: str) -> bool:
        return bool(
            coherence.AUTHORSHIP_RE.search(norm)
            or _CONFESSION_RE.search(norm)
            or _KEYWORDS_RE.search(norm)
            or coherence.has_authorship_verb_near_name(norm, self.suspect_tokens)
        )

    def _leaks_private(self, norm: str) -> bool:
        return any(private in norm for private in self.foreign_privates) or any(
            marker in norm for marker in CONTRACT_MARKERS
        )


@functools.lru_cache(maxsize=64)
def _checks_for(dossier: InterrogationDossier, speaker_id: str) -> _Checks:
    return _Checks(dossier, speaker_id)


def _trigrams(normalized_words: list[str]) -> frozenset[tuple[str, ...]]:
    return frozenset(zip(*(normalized_words[i:] for i in range(3)), strict=False))


def _jaccard(first: frozenset[Any], second: frozenset[Any]) -> float:
    union = first | second
    return len(first & second) / len(union) if union else 0.0


def _content_words(question: str) -> frozenset[str]:
    return frozenset(coherence.words(normalize_text(question))) - lexicon.SPANISH_STOPWORDS


def _asks_about_alibi(question: str) -> bool:
    norm = normalize_text(question)
    return any(marker in norm for marker in ALIBI_QUESTION_MARKERS)


def _equivalent_questions(first: str, second: str) -> bool:
    if _asks_about_alibi(first) and _asks_about_alibi(second):
        return True
    if coherence.words(normalize_text(first)) == coherence.words(normalize_text(second)):
        return True
    return _jaccard(_content_words(first), _content_words(second)) >= QUESTION_JACCARD


def _repeats_previous_reply(text: str, history: Sequence[Turn], question: str) -> bool:
    """S-10: a near duplicate of an earlier reply of the window to a different question."""
    reply_words = coherence.words(normalize_text(text))
    if len(reply_words) < MIN_REPETITION_WORDS:
        return False
    grams = _trigrams(reply_words)
    for turn in history:
        previous = _trigrams(coherence.words(normalize_text(turn.suspect_reply)))
        if _jaccard(grams, previous) >= REPETITION_JACCARD and not _equivalent_questions(
            question, turn.player_message
        ):
            return True
    return False


class SuspectReplyValidator:
    """Rules S-1..S-10 over the reply of one suspect (plan section 3)."""

    def validate(
        self,
        dossier: InterrogationDossier,
        suspect_id: str,
        text: str,
        *,
        history: Sequence[Turn] = (),
        question: str = "",
    ) -> tuple[str, ...]:
        """Codes of the broken rules, unique and ascending; `()` means approved."""
        checks = _checks_for(dossier, suspect_id)
        if not text.strip():
            return (S1,)
        codes = checks.violated(text)
        if _repeats_previous_reply(text, history, question):
            return (*codes, S10)
        return codes


_FEEDBACK = {
    S2: "No menciones códigos ni identificadores internos; habla solo como tu personaje.",
    S3: "Habla solo de ti, de la víctima y de los otros sospechosos; no menciones a nadie más.",
    S4: "Menciona solo las horas de tu coartada o la del hallazgo, en formato HH:MM.",
    S5: "No menciones lugares que no pertenezcan a este caso.",
    S6: "Mantén tu coartada: el mismo lugar y la misma franja horaria.",
    S7: "No acuses a nadie ni expliques cómo ni por qué ocurrió el robo.",
    S8: "Responde siempre en español y dentro de tu personaje, sin hablar de tecnología.",
    S9: "No reveles información privada de otras personas ni nombres de campos técnicos.",
    S10: (
        "Responde a la pregunta actual con palabras nuevas; "
        "usa tus respuestas anteriores solo como memoria."
    ),
}


def _phrase(code: str, length: int | None) -> str:
    if code == S1:
        if length:
            return (
                f"La respuesta debe ser breve: tiene {length} caracteres "
                f"y el máximo es {MAX_REPLY_CHARS}."
            )
        return f"La respuesta no puede estar vacía ni superar los {MAX_REPLY_CHARS} caracteres."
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
