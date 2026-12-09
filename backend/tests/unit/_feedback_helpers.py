"""Helpers of the evaluator and feedback-validator tests (slice 3, S3-T7 and S3-T8).

Interface fixed here for the developer (plan 2.1, 2.2, 2.4, 3.4). All models are frozen,
`extra="forbid"` and use tuples as the only collections (S1 convention). Identifiers are English,
texts are Spanish.

`app/domain/evaluator_input.py` (new module: `accusation.py` cannot import `scoring` or `revelation`
without a cycle, because both import `accusation`)

    EvaluatorInput(Frozen)                       exactly the fields below, in this shape
        case:       title, victim_name, item_name: str; discovery_time: "HH:MM";
                    suspects: tuple[str, ...] (public order, names); locations: tuple[str, ...]
        solution:   culprit_name, method, motive: str; timeline: tuple[str, ...]
                    (= `revelation.reveal(basis).timeline`)
        accusation: accused_name: str; motive: str (`MotiveTemplate.text` of the chosen motive);
                    cited_evidence: tuple[{text: str, pertinent: bool}, ...] (cited order, each
                    evidence once); reasoning: str (the normalized reasoning, literal)
        result:     verdict: str; culprit_correct, motive_correct: bool;
                    pertinent_cited: int (= min(pertinent cited, 3) = evidence_points // 10);
                    pertinent_total: int (= 3 = MAX_PERTINENT, never the real count of the case);
                    score: int
    build_evaluator_input(basis, accusation, evaluation) -> EvaluatorInput       pure function

`ports.py`: `AiProvider.accusation_feedback(request, *, timeout_s, attempt, seed)
-> NarrativeResult`
and `FeedbackWriter.write(evaluator_input, *, attempt, timeout_s, seed, feedback=()) ->
AccusationFeedbackDraft`.

`app/domain/feedback_validator.py`

    F1, F2, F3, F4, F5, F6, F7 = "F-1" ... "F-7";  MAX_FEEDBACK_ENTRIES = 4
    FeedbackValidator().validate(evaluator_input, text) -> tuple[str, ...]
        codes of the broken rules, unique and ascending; `()` means approved
    feedback_for(codes, *, length=None) -> tuple[str, ...]
        one fixed Spanish phrase per code, in order, without duplicates, at most 4 entries;
        an unknown code raises ValueError
"""

from __future__ import annotations

import functools
import itertools
import re
from dataclasses import dataclass
from typing import Any

import _accusation_helpers as h
from _interrogation_helpers import hhmm, load

from app.domain.catalogs import easy_v1
from app.domain.models import normalize_text

COMBINATIONS = list(itertools.product((True, False), repeat=3))
MANY_SEEDS = tuple(range(1000))  # engine seeds below 1000 are validated in S1
MAX_PERTINENT = 3
MOTIVE_TEXTS = {motive.id: motive.text for motive in easy_v1.MOTIVES}
HOUR_RE = re.compile(r"\d\d:\d\d")
SENTINEL = "ZQX-RAZONAMIENTO-4417"


@dataclass(frozen=True)
class Scenario:
    seed: int
    case: Any
    ids: Any
    basis: Any
    accusation: Any
    evaluation: Any


def make_scenario(
    seed: int,
    culprit_ok: bool = True,
    motive_ok: bool = True,
    has_pertinent: bool = True,
    variant: int = 0,
    reasoning: str = h.REASONING,
    evidence: list[str] | None = None,
) -> Scenario:
    """One of the 8 outcomes: culprit and motive right or wrong, with or without pertinent.

    `evidence` (canonical evidence keys) overrides the cited evidences chosen by `variant`.
    """
    from app.domain.scoring import evaluate

    case = h.unit_case(seed)
    ids = h.make_ids(case)
    basis = h.expected_basis(case, ids)
    pertinent = h.pertinent_keys(case)
    other = h.other_keys(case)
    if evidence is not None:
        keys = list(evidence)
    elif has_pertinent:
        keys = pertinent[: 1 + variant % 3] + other[: variant % 2]
    else:
        keys = other[: 1 + variant % 2]
    accusation = h.make_accusation(
        case,
        ids,
        accused=None if culprit_ok else h.innocent_keys(case)[variant % 2],
        motive_id=case.solution.motive_id if motive_ok else h.wrong_motive_id(case),
        evidence=keys,
        reasoning=reasoning,
    )
    return Scenario(seed, case, ids, basis, accusation, evaluate(basis, accusation))


def build_input(scenario: Scenario) -> Any:
    module = load("app.domain.evaluator_input")
    return module.build_evaluator_input(scenario.basis, scenario.accusation, scenario.evaluation)


def expected_input(scenario: Scenario) -> dict[str, Any]:
    """Exact "Recibe" content (plan 2.1) of the evaluator for `scenario`, as plain data."""
    from app.domain.revelation import reveal

    basis, accusation, evaluation = scenario.basis, scenario.accusation, scenario.evaluation
    by_id = {item.id: item for item in basis.evidence}
    names = {suspect.id: suspect.name for suspect in basis.suspects}
    cited = list(dict.fromkeys(accusation.evidence_ids))
    return {
        "case": {
            "title": basis.title,
            "victim_name": basis.victim_name,
            "item_name": basis.item_name,
            "discovery_time": hhmm(basis.discovery_minute),
            "suspects": [suspect.name for suspect in basis.suspects],
            "locations": [location.name for location in basis.locations],
        },
        "solution": {
            "culprit_name": names[basis.culprit_id],
            "method": basis.method_text,
            "motive": basis.motive_text,
            "timeline": list(reveal(basis).timeline),
        },
        "accusation": {
            "accused_name": names[accusation.suspect_id],
            "motive": MOTIVE_TEXTS[accusation.motive_id],
            "cited_evidence": [
                {"text": by_id[i].text, "pertinent": by_id[i].pertinent} for i in cited
            ],
            "reasoning": accusation.reasoning,
        },
        "result": {
            "verdict": evaluation.verdict,
            "culprit_correct": evaluation.culprit_correct,
            "motive_correct": evaluation.motive_correct,
            "pertinent_cited": evaluation.evidence_points // 10,
            "pertinent_total": MAX_PERTINENT,
            "score": evaluation.score,
        },
    }


def expected_request(
    scenario: Scenario, feedback: tuple[str, ...] | list[str] | None = None
) -> dict[str, Any]:
    """The `accusation_feedback` request the agent must send for `scenario`."""
    request: dict[str, Any] = {
        "prompt_version": "accusation_feedback.v1",
        "language": "es",
        **expected_input(scenario),
        "limits": {"feedback": 1200},
    }
    if feedback:
        request["feedback"] = list(feedback)
    return request


# ---------------------------------------------------------------------------
# "Nunca recibe" (plan 2.1): values that must be absent from the serialized input
# ---------------------------------------------------------------------------
def private_values(scenario: Scenario) -> dict[str, list[str]]:
    """Full texts (compared accent- and case-insensitively) the evaluator must never receive."""
    case, accusation = scenario.case, scenario.accusation
    cited = set(accusation.evidence_ids)
    uncited = [
        item.base_text for item in case.evidence if scenario.ids.evidence[item.key] not in cited
    ]
    privates = [s.private for s in case.suspects]
    return {
        "alibi statement": [p.declared_alibi.base_text for p in privates],
        "secret": [p.secret for p in privates],
        "authorized fact": [fact for p in privates for fact in p.authorized_facts],
        "uncited evidence": uncited,
    }


def private_tokens(scenario: Scenario) -> dict[str, list[str]]:
    """Identifiers that must never appear as whole tokens."""
    case = scenario.case
    return {
        "suspect key": [s.public.key for s in case.suspects],
        "location key": [loc.key for loc in case.locations],
        "evidence key": [e.key for e in case.evidence],
        "evidence template": [e.template_id for e in case.evidence],
        "method id": [case.solution.method_id],
        "motive id": [motive.id for motive in easy_v1.MOTIVES],
        "seed": [str(scenario.seed)],
        "version": [case.engine_version, case.catalog_version],
    }


def find_leaks(scenario: Scenario, blob: str) -> list[str]:
    """Every "Nunca recibe" value found in `blob`, as readable strings (empty = clean)."""
    from _interrogation_helpers import UUID_RE

    leaks: list[str] = []
    ids = scenario.ids
    if UUID_RE.search(blob):
        leaks.append("uuid-shaped value")
    for public_id in (*ids.suspects.values(), *ids.locations.values(), *ids.evidence.values()):
        if public_id in blob:
            leaks.append(f"public id: {public_id}")
    normalized = normalize_text(blob)
    for category, texts in private_values(scenario).items():
        leaks += [f"{category}: {t}" for t in texts if normalize_text(t) in normalized]
    lowered = blob.lower()
    for category, tokens in private_tokens(scenario).items():
        for token in tokens:
            if re.search(rf"\b{re.escape(token.lower())}\b", lowered):
                leaks.append(f"{category}: {token}")
    return leaks


# ---------------------------------------------------------------------------
# Feedback texts for the validator tests
# ---------------------------------------------------------------------------
def clean_feedback(inp: Any) -> str:
    """A plain feedback that is consistent with `inp` and mentions only canonical data."""
    result = inp.result
    culprit = inp.solution.culprit_name
    sentences = [f"{result.verdict}."]
    if result.culprit_correct:
        sentences.append(f"Acertaste el culpable: {culprit}.")
    else:
        sentences.append(f"No acertaste el culpable: era {culprit}.")
    sentences.append("Acertaste el motivo." if result.motive_correct else "No acertaste el motivo.")
    sentences.append(f"Tu puntuación total es {result.score}/100.")
    sentences.append("Compara tus evidencias y tu razonamiento con la solución.")
    return " ".join(sentences)


def with_sentence(inp: Any, sentence: str) -> str:
    """The clean feedback followed by one extra sentence."""
    return f"{clean_feedback(inp)} {sentence}"


# Mixed phrases (one sentence, one clause per component) that are right for the given outcome.
MIXED_PHRASES: dict[tuple[bool, bool], list[str]] = {
    (True, True): ["Acertaste el culpable y también el motivo."],
    (True, False): [
        "Acertaste el culpable, pero no el motivo.",
        "Identificaste al culpable, aunque te equivocaste con el motivo.",
    ],
    (False, True): [
        "No acertaste el culpable, pero sí el motivo.",
        "Te equivocaste con el culpable, pero el motivo es correcto.",
    ],
    (False, False): ["No acertaste el culpable ni el motivo."],
}


def foreign_person(inp: Any) -> str:
    """A name of the catalog pool that shares no token with the victim or the suspects."""
    used: set[str] = set()
    for name in (inp.case.victim_name, *inp.case.suspects):
        used |= set(normalize_text(name).split())
    for name in easy_v1.PERSON_NAMES:
        if not set(normalize_text(name).split()) & used:
            return name
    raise AssertionError("the catalog has no name that is foreign to the case")


def canonical_hours(inp: Any) -> set[str]:
    """Hours of the timeline and the discovery."""
    hours = {inp.case.discovery_time}
    for line in inp.solution.timeline:
        hours |= set(HOUR_RE.findall(line))
    return hours


def cited_hours(inp: Any) -> set[str]:
    """Hours written in the texts of the cited evidences (data of the request)."""
    hours: set[str] = set()
    for item in inp.accusation.cited_evidence:
        hours |= set(HOUR_RE.findall(item.text))
    return hours


def all_evidence_scenario(seed: int, **kwargs: Any) -> Scenario:
    """A scenario that cites every evidence of the case (5, the maximum)."""
    keys = [item.key for item in h.unit_case(seed).evidence]
    return make_scenario(seed, evidence=keys, **kwargs)


@functools.cache
def evidence_hour_seeds() -> tuple[int, ...]:
    """Engine seeds whose cited evidences carry an hour outside the timeline and the discovery."""
    found: list[int] = []
    for seed in MANY_SEEDS:
        inp = build_input(all_evidence_scenario(seed))
        if cited_hours(inp) - canonical_hours(inp):
            found.append(seed)
            if len(found) == 5:
                break
    return tuple(found)


@functools.cache
def uncited_hour_cases() -> tuple[tuple[int, str, str], ...]:
    """(seed, evidence key, hour): the evidence is NOT cited and its hour is cited nowhere."""
    found: list[tuple[int, str, str]] = []
    for seed in MANY_SEEDS:
        case = h.unit_case(seed)
        canonical = canonical_hours(build_input(all_evidence_scenario(seed)))
        for item in case.evidence:
            outside = set(HOUR_RE.findall(item.base_text)) - canonical
            if not outside:
                continue
            others = [other.key for other in case.evidence if other.key != item.key]
            free = outside - cited_hours(build_input(make_scenario(seed, evidence=others)))
            if free:
                found.append((seed, item.key, sorted(free)[0]))
        if len(found) >= 5:
            break
    return tuple(found[:5])


def unused_hour(inp: Any) -> str:
    """An HH:MM that is in no allowed place: timeline, discovery or cited evidence text."""
    allowed = canonical_hours(inp) | cited_hours(inp)
    for candidate in ("03:17", "04:42", "05:55", "02:08"):
        if candidate not in allowed:
            return candidate
    raise AssertionError("no unused hour available")


def foreign_place(inp: Any) -> str:
    """A normalized place of the catalog that is not one of the 4 places of the case."""
    from app.domain import lexicon

    own = [normalize_text(name) for name in inp.case.locations]
    for place in sorted(lexicon.catalog_places()):
        if all(name not in place and place not in name for name in own):
            return place
    raise AssertionError("the catalog has no place that is foreign to the case")


def innocent_names(inp: Any) -> list[str]:
    return [name for name in inp.case.suspects if name != inp.solution.culprit_name]
