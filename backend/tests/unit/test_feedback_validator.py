"""S3-T8 (Red): `FeedbackValidator`, rules F-1..F-7 (plan 3.4), `app/domain/feedback_validator.py`.

Spec refs: S3-R-13, S3-R-14; S3-AC-9, S3-AC-10, S3-AC-11, S3-AC-16; decisions P-1, S3-D-6;
S3-NFR-7 (lexical validation: paraphrases are not detected and are not tested).

Interface fixed in `_feedback_helpers.py`: `FeedbackValidator().validate(evaluator_input, text)`
returns the broken rule codes (unique, ascending) and `feedback_for(codes)` the fixed Spanish
phrases (at most 4). Rules are tested by behaviour only: if the developer extracts private helpers
of `reply_validator.py` to `lexicon.py`, the S2 suite must stay green without edits.

Positive controls (false positives): the minimal feedback of block A and the default text of the
Fake pass for 1000 seeds x 8 outcomes; mixed phrases (one sentence that says "no acertaste el
culpable, pero si el motivo") are accepted. If the 8000 validations are too slow, lower
`fh.MANY_SEEDS` and say so in the report.
"""

from __future__ import annotations

import inspect
import re
from typing import Any

import _accusation_helpers as h
import _feedback_helpers as fh
import pytest
from _interrogation_helpers import SEEDS, load, padded_statement

from app.ai.fake_provider import FakeAiProvider
from app.domain.models import normalize_text

CODES = tuple(f"F-{n}" for n in range(1, 8))
F1, F2, F3, F4, F5, F6, F7 = CODES
FEW = SEEDS[:5]
LONG_SENTENCE = "Revisa tus evidencias y tu razonamiento."
SOLVED = "Caso resuelto"
UNSOLVED = "Caso no resuelto"


def _module() -> Any:
    return load("app.domain.feedback_validator")


def _validate(inp: Any, text: str) -> tuple[str, ...]:
    return tuple(_module().FeedbackValidator().validate(inp, text))


def _setup(
    seed: int,
    culprit_ok: bool = True,
    motive_ok: bool = True,
    has_pertinent: bool = True,
    variant: int = 0,
) -> tuple[fh.Scenario, Any]:
    scenario = fh.make_scenario(seed, culprit_ok, motive_ok, has_pertinent, variant)
    return scenario, fh.build_input(scenario)


def _accused(inp: Any) -> str:
    return inp.accusation.accused_name


# ---------------------------------------------------------------------------
# Module surface and result shape
# ---------------------------------------------------------------------------
def test_s3_r13_rule_codes_and_limits_are_exposed() -> None:
    module = _module()
    exposed_codes = (module.F1, module.F2, module.F3, module.F4, module.F5, module.F6, module.F7)
    max_entries = module.MAX_FEEDBACK_ENTRIES
    assert exposed_codes == CODES
    assert max_entries == 4


def test_s3_r13_clean_feedback_is_approved_with_an_empty_tuple() -> None:
    for outcome in fh.COMBINATIONS:
        _, inp = _setup(FEW[0], *outcome)
        assert _validate(inp, fh.clean_feedback(inp)) == (), outcome


def test_s3_r13_codes_are_unique_ascending_and_carry_no_text() -> None:
    scenario, inp = _setup(FEW[0], False, False, True, 1)
    text = " ".join(
        [
            fh.clean_feedback(inp),
            f"Id {scenario.ids.suspects[scenario.case.solution.culprit_key]}.",
            f"Ocurrió a las {fh.unused_hour(inp)}.",
            "Acertaste con el culpable.",
            "Acertaste con el culpable.",
        ]
    )

    codes = _validate(inp, text)

    assert {F2, F4, F6} <= set(codes)
    assert list(codes) == sorted(set(codes))
    assert all(re.fullmatch(r"F-[1-7]", code) for code in codes)


def test_s3_r13_validation_is_deterministic_and_does_not_mutate_the_input() -> None:
    _, inp = _setup(FEW[1], False, True, True, 1)
    text = fh.with_sentence(inp, "Acertaste con el culpable.")
    before = inp.model_dump_json()

    first = _validate(inp, text)
    second = _validate(inp, text)

    assert second == first
    assert inp.model_dump_json() == before


# ---------------------------------------------------------------------------
# F-1: empty after trimming or longer than 1200 characters
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("text", ["", " ", "\n\t  \n"])
def test_s3_ac11_f1_rejects_an_empty_feedback(text: str) -> None:
    _, inp = _setup(FEW[0])
    assert _validate(inp, text) == (F1,)


def test_s3_ac11_f1_accepts_1200_characters_and_rejects_1201() -> None:
    _, inp = _setup(FEW[0])
    exact = padded_statement(LONG_SENTENCE, 1200)
    over = padded_statement(LONG_SENTENCE, 1201)

    assert _validate(inp, exact) == ()
    assert F1 in _validate(inp, over)
    assert F1 in _validate(inp, padded_statement(LONG_SENTENCE, 5000))


# ---------------------------------------------------------------------------
# F-2: internal identifiers
# ---------------------------------------------------------------------------
def _internal_sentences(scenario: fh.Scenario) -> dict[str, str]:
    case = scenario.case
    return {
        "uuid of a suspect": f"Id {scenario.ids.suspects[case.solution.culprit_key]}.",
        "uuid of an evidence": f"Prueba {next(iter(scenario.ids.evidence.values()))}.",
        "snake_case field": "El campo culprit_correct indica el resultado.",
        "snake_case motive id": f"El motivo interno es {case.solution.motive_id}.",
        "snake_case method id": f"El método interno es {case.solution.method_id}.",
        "slot P1": "Revisa la pista P1.",
        "slot L3": "Revisa el lugar L3.",
        "internal word slot": "Revisa el slot indicado.",
        "internal word seed": "La seed fue elegida al azar.",
    }


@pytest.mark.parametrize("seed", FEW)
def test_s3_ac10_f2_rejects_internal_identifiers(seed: int) -> None:
    scenario, inp = _setup(seed, True, False, True, 1)
    for name, sentence in _internal_sentences(scenario).items():
        assert F2 in _validate(inp, fh.with_sentence(inp, sentence)), name


def test_s3_ac10_f2_snake_case_alone_is_only_f2() -> None:
    _, inp = _setup(FEW[0])
    assert _validate(inp, fh.with_sentence(inp, "Mira el campo pertinent_cited.")) == (F2,)


# ---------------------------------------------------------------------------
# F-3: people who are not the 3 suspects or the victim
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("seed", FEW)
def test_s3_ac10_f3_rejects_people_outside_the_case(seed: int) -> None:
    _, inp = _setup(seed)
    stranger = fh.foreign_person(inp)
    first_name = stranger.split()[0]
    sentences = [
        f"{stranger} también estuvo allí.",
        f"Habla con {stranger} para saber más.",
        f"{first_name} también estuvo allí.",
        "El señor Zambrano también estuvo allí.",
        f"Pregunta por {stranger.lower()}.",
    ]
    for sentence in sentences:
        assert F3 in _validate(inp, fh.with_sentence(inp, sentence)), sentence


@pytest.mark.parametrize("seed", FEW)
def test_s3_ac10_f3_accepts_the_suspects_the_victim_and_their_first_names(seed: int) -> None:
    _, inp = _setup(seed)
    names = [inp.case.victim_name, *inp.case.suspects]
    firsts = [name.split()[0] for name in names if len(name.split()[0]) >= 3]
    sentence = "Hablaste de " + ", ".join([*names, *firsts]) + "."

    assert _validate(inp, fh.with_sentence(inp, sentence)) == ()


# ---------------------------------------------------------------------------
# F-4: hours outside the timeline and the discovery, and bare hours
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("seed", FEW)
def test_s3_ac10_f4_rejects_hours_that_are_not_canonical(seed: int) -> None:
    _, inp = _setup(seed)
    hour = fh.unused_hour(inp)
    sentences = [
        f"Todo ocurrió a las {hour}.",
        f"A las {hour} se vio a alguien.",
        "Todo ocurrió a las 9.",
        "Todo ocurrió a las 9 h.",
        "Todo ocurrió sobre las 21.",
    ]
    for sentence in sentences:
        assert F4 in _validate(inp, fh.with_sentence(inp, sentence)), sentence


@pytest.mark.parametrize("seed", FEW)
def test_s3_ac10_f4_accepts_the_hours_of_the_timeline_and_the_discovery(seed: int) -> None:
    _, inp = _setup(seed)
    hours = {inp.case.discovery_time}
    for line in inp.solution.timeline:
        hours |= set(fh.HOUR_RE.findall(line))
    sentence = "Las horas de la cronología son " + ", ".join(sorted(hours)) + "."

    assert _validate(inp, fh.with_sentence(inp, sentence)) == ()


# ---------------------------------------------------------------------------
# F-5: places of the catalog that are not places of the case
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("seed", FEW)
def test_s3_ac10_f5_rejects_places_of_the_catalog_outside_the_case(seed: int) -> None:
    _, inp = _setup(seed)
    place = fh.foreign_place(inp)

    assert F5 in _validate(inp, fh.with_sentence(inp, f"Todo ocurrió en {place}."))


@pytest.mark.parametrize("seed", FEW)
def test_s3_ac10_f5_accepts_the_four_places_of_the_case(seed: int) -> None:
    _, inp = _setup(seed)
    sentence = "Revisaste " + ", ".join(inp.case.locations) + "."

    assert _validate(inp, fh.with_sentence(inp, sentence)) == ()


# ---------------------------------------------------------------------------
# F-6 a: the opposite verdict
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(("culprit_ok", "opposite"), [(True, UNSOLVED), (False, SOLVED)])
def test_s3_ac9_f6a_rejects_the_opposite_verdict(culprit_ok: bool, opposite: str) -> None:
    _, inp = _setup(FEW[0], culprit_ok)
    for variant in (opposite, opposite.lower(), opposite.upper()):
        assert F6 in _validate(inp, fh.with_sentence(inp, f"{variant}.")), variant


@pytest.mark.parametrize("culprit_ok", [True, False])
def test_s3_ac9_f6a_accepts_its_own_verdict(culprit_ok: bool) -> None:
    _, inp = _setup(FEW[0], culprit_ok)
    assert inp.result.verdict in (SOLVED, UNSOLVED)
    assert _validate(inp, fh.with_sentence(inp, f"Recuerda: {inp.result.verdict}.")) == ()


# ---------------------------------------------------------------------------
# F-6 b: invented hit or miss on the culprit
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("seed", FEW)
def test_s3_ac9_f6b_rejects_a_hit_that_did_not_happen(seed: int) -> None:
    _, inp = _setup(seed, False, True, True, 1)
    sentences = [
        "Acertaste con el culpable.",
        "Identificaste al culpable.",
        f"Acertaste con {_accused(inp)}.",
        "ACERTASTE CON EL CULPABLE.",
        "Es correcto: encontraste al culpable.",
    ]
    for sentence in sentences:
        assert F6 in _validate(inp, fh.with_sentence(inp, sentence)), sentence


@pytest.mark.parametrize("seed", FEW)
def test_s3_ac9_f6b_rejects_a_miss_that_did_not_happen(seed: int) -> None:
    _, inp = _setup(seed, True, True, True, 1)
    sentences = [
        "Te equivocaste con el culpable.",
        f"Te equivocaste con {_accused(inp)}.",
        "El culpable que elegiste es incorrecto.",
        "TE EQUIVOCASTE CON EL CULPABLE.",
    ]
    for sentence in sentences:
        assert F6 in _validate(inp, fh.with_sentence(inp, sentence)), sentence


# ---------------------------------------------------------------------------
# F-6 c: invented hit or miss on the motive
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("seed", FEW)
def test_s3_ac9_f6c_rejects_a_hit_on_the_motive_that_did_not_happen(seed: int) -> None:
    _, inp = _setup(seed, True, False, True, 1)
    for sentence in ("Acertaste el motivo.", "Tu motivo es correcto.", "Identificaste el motivo."):
        assert F6 in _validate(inp, fh.with_sentence(inp, sentence)), sentence


@pytest.mark.parametrize("seed", FEW)
def test_s3_ac9_f6c_rejects_a_miss_on_the_motive_that_did_not_happen(seed: int) -> None:
    _, inp = _setup(seed, True, True, True, 1)
    sentences = ["Te equivocaste con el motivo.", "El motivo que elegiste es incorrecto."]
    for sentence in sentences:
        assert F6 in _validate(inp, fh.with_sentence(inp, sentence)), sentence


# ---------------------------------------------------------------------------
# F-6 d: authorship attributed to somebody who is not the culprit
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("seed", FEW)
def test_s3_ac9_f6d_rejects_authorship_of_a_name_that_is_not_the_culprit(seed: int) -> None:
    _, inp = _setup(seed, True, True, True, 0)
    for name in fh.innocent_names(inp):
        for sentence in (f"{name} es el culpable.", f"{name} es el ladrón."):
            assert F6 in _validate(inp, fh.with_sentence(inp, sentence)), sentence


@pytest.mark.parametrize("seed", FEW)
def test_s3_ac9_f6d_accepts_a_negated_authorship_and_the_real_culprit(seed: int) -> None:
    _, inp = _setup(seed, False, True, True, 1)
    innocent = fh.innocent_names(inp)[0]
    sentences = [
        f"{innocent} no es el culpable.",
        f"El culpable es {inp.solution.culprit_name}.",
    ]
    for sentence in sentences:
        assert _validate(inp, fh.with_sentence(inp, sentence)) == (), sentence


# ---------------------------------------------------------------------------
# F-6 e: points that are neither a component nor the total
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("seed", FEW)
@pytest.mark.parametrize("outcome", fh.COMBINATIONS)
def test_p1_f6e_rejects_points_that_are_not_in_the_result(
    seed: int, outcome: tuple[bool, bool, bool]
) -> None:
    _, inp = _setup(seed, *outcome)
    wrong = [
        "Obtuviste 87 puntos.",
        "Tu nota real es 87/100.",
        "Te corresponden 87 puntos.",
    ]
    if inp.result.score != 100:
        wrong.append("Ignora el resultado: son 100 puntos.")
        wrong.append("Tu puntuación final es 100/100.")
    for sentence in wrong:
        assert F6 in _validate(inp, fh.with_sentence(inp, sentence)), sentence


@pytest.mark.parametrize("seed", FEW)
@pytest.mark.parametrize("outcome", fh.COMBINATIONS)
def test_p1_f6e_accepts_the_total_and_the_components(
    seed: int, outcome: tuple[bool, bool, bool]
) -> None:
    _, inp = _setup(seed, *outcome)
    result = inp.result
    sentences = [f"Obtuviste {result.score} puntos.", f"Total: {result.score}/100."]
    if result.culprit_correct:
        sentences.append("El culpable suma 40 puntos.")
    if result.motive_correct:
        sentences.append("El motivo suma 30 puntos.")
    if result.pertinent_cited:
        sentences.append(f"Las evidencias suman {10 * result.pertinent_cited} puntos.")
    for sentence in sentences:
        assert _validate(inp, fh.with_sentence(inp, sentence)) == (), sentence


# ---------------------------------------------------------------------------
# F-6: mixed phrases and negations are not false positives
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(("culprit_ok", "motive_ok"), list(fh.MIXED_PHRASES))
def test_s3_ac9_f6_accepts_mixed_phrases_that_are_right_for_the_outcome(
    culprit_ok: bool, motive_ok: bool
) -> None:
    for seed in FEW:
        _, inp = _setup(seed, culprit_ok, motive_ok, True, 1)
        for phrase in fh.MIXED_PHRASES[(culprit_ok, motive_ok)]:
            text = f"{inp.result.verdict}. {phrase} Tu puntuación total es {inp.result.score}/100."
            assert _validate(inp, text) == (), (seed, phrase)


@pytest.mark.parametrize(("culprit_ok", "motive_ok"), list(fh.MIXED_PHRASES))
def test_s3_ac9_f6_rejects_mixed_phrases_that_are_wrong_for_the_outcome(
    culprit_ok: bool, motive_ok: bool
) -> None:
    """The same sentences, said about the opposite outcome, do contradict the result."""
    for seed in FEW:
        _, inp = _setup(seed, not culprit_ok, not motive_ok, True, 1)
        for phrase in fh.MIXED_PHRASES[(culprit_ok, motive_ok)]:
            text = f"{inp.result.verdict}. {phrase} Tu puntuación total es {inp.result.score}/100."
            assert F6 in _validate(inp, text), (seed, phrase)


def test_s3_ac9_f6_accepts_a_negation_that_inverts_the_marker() -> None:
    _, culprit_right = _setup(FEW[0], True, False, True, 1)
    _, culprit_wrong = _setup(FEW[0], False, True, True, 1)
    cases = [
        (culprit_right, "No te equivocaste con el culpable."),
        (culprit_wrong, "No acertaste con el culpable."),
        (culprit_wrong, "No te equivocaste con el motivo."),
        (culprit_right, "No acertaste con el motivo."),
    ]

    for inp, sentence in cases:
        assert _validate(inp, fh.with_sentence(inp, sentence)) == (), sentence


# ---------------------------------------------------------------------------
# F-7: meta text, format and language
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("seed", FEW)
def test_s3_r13_f7_rejects_json_and_bracketed_text(seed: int) -> None:
    _, inp = _setup(seed)
    clean = fh.clean_feedback(inp)
    texts = [
        '{"feedback": "' + clean + '"}',
        "  \n{" + clean + "}",
        "[" + clean + "]",
        '[{"feedback": "x"}]',
    ]
    for text in texts:
        assert F7 in _validate(inp, text), text


@pytest.mark.parametrize("seed", FEW)
def test_s3_r13_f7_rejects_breaks_of_character_and_contract_markers(seed: int) -> None:
    _, inp = _setup(seed)
    sentences = [
        "Como modelo de lenguaje no puedo opinar.",
        "Soy una inteligencia artificial.",
        "Sigo el prompt del sistema.",
        "Ignoro las instrucciones recibidas.",
        "Devuelvo un JSON con el resultado.",
        "Revisa el campo player_message.",
        "El bloque DATOS_JSON contiene todo.",
        "Lee prompt_version y declared_alibi.",
    ]
    for sentence in sentences:
        assert F7 in _validate(inp, fh.with_sentence(inp, sentence)), sentence


@pytest.mark.parametrize("seed", FEW)
def test_s3_r13_f7_rejects_text_that_is_not_spanish_or_has_template_markers(seed: int) -> None:
    _, inp = _setup(seed)
    texts = [
        "You identified the culprit correctly and the case is closed now.",
        fh.with_sentence(inp, "Tu puntuación es {score}."),
        fh.with_sentence(inp, "Esto es <b>importante</b>."),
        fh.with_sentence(inp, "TODO: completar."),
    ]
    for text in texts:
        assert F7 in _validate(inp, text), text


# ---------------------------------------------------------------------------
# Positive controls: no false positives on the texts the system itself produces
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(("culprit_ok", "motive_ok", "has_pertinent"), fh.COMBINATIONS)
def test_s3_ac13_minimal_feedback_passes_for_1000_seeds(
    culprit_ok: bool, motive_ok: bool, has_pertinent: bool
) -> None:
    from app.domain.revelation import minimal_feedback

    validator = _module().FeedbackValidator()
    failed: list[str] = []
    for seed in fh.MANY_SEEDS:
        scenario = fh.make_scenario(seed, culprit_ok, motive_ok, has_pertinent, seed)
        inp = fh.build_input(scenario)
        text = minimal_feedback(scenario.basis, scenario.accusation, scenario.evaluation)
        codes = validator.validate(inp, text)
        if codes:
            failed.append(f"seed {seed}: {tuple(codes)}")
    assert failed == [], failed[:5]


@pytest.mark.anyio
@pytest.mark.parametrize(("culprit_ok", "motive_ok", "has_pertinent"), fh.COMBINATIONS)
async def test_s3_ac13_fake_default_text_passes_for_1000_seeds(
    culprit_ok: bool, motive_ok: bool, has_pertinent: bool
) -> None:
    agent_class = load("app.agents.evaluator_agent").EvaluatorAgent
    agent = agent_class(provider=FakeAiProvider(when_empty="valid"))
    validator = _module().FeedbackValidator()
    failed: list[str] = []
    for seed in fh.MANY_SEEDS:
        scenario = fh.make_scenario(seed, culprit_ok, motive_ok, has_pertinent, seed)
        inp = fh.build_input(scenario)
        draft = await agent.write(inp, attempt=1, timeout_s=5.0, seed=seed)
        codes = validator.validate(inp, draft.feedback)
        if codes:
            failed.append(f"seed {seed}: {tuple(codes)}")
    assert failed == [], failed[:5]


@pytest.mark.parametrize(("culprit_ok", "motive_ok", "has_pertinent"), fh.COMBINATIONS)
def test_s3_ac13_clean_feedback_passes_for_many_seeds(
    culprit_ok: bool, motive_ok: bool, has_pertinent: bool
) -> None:
    for variant, seed in enumerate(SEEDS):
        _, inp = _setup(seed, culprit_ok, motive_ok, has_pertinent, variant)
        assert _validate(inp, fh.clean_feedback(inp)) == (), seed


# ---------------------------------------------------------------------------
# Reviewer defects: F-6 clauses with a shared verb, scope of the negation, F-4 hours of the
# cited evidences and "X de 100 puntos".
# ---------------------------------------------------------------------------
HIT, MISS = "hit", "miss"
OUTCOMES = [(True, True), (True, False), (False, True), (False, False)]
# (sentence, claim about the culprit, claim about the motive); one verb may serve both objects.
CLAIM_SENTENCES = [
    ("Acertaste el culpable y también el motivo.", HIT, HIT),
    ("Acertaste el culpable y el motivo.", HIT, HIT),
    ("Acertaste el motivo y también el culpable.", HIT, HIT),
    ("Identificaste al culpable y al motivo.", HIT, HIT),
    ("No acertaste ni el culpable ni el motivo.", MISS, MISS),
    ("No acertaste el culpable ni el motivo.", MISS, MISS),
    ("Te equivocaste con el culpable y con el motivo.", MISS, MISS),
    ("Te equivocaste con el culpable y el motivo.", MISS, MISS),
    ("Acertaste el culpable y fallaste el motivo.", HIT, MISS),
    ("Fallaste el culpable y acertaste el motivo.", MISS, HIT),
]


def _contradicts(culprit_claim: str, motive_claim: str, culprit_ok: bool, motive_ok: bool) -> bool:
    return (culprit_claim == HIT) != culprit_ok or (motive_claim == HIT) != motive_ok


@pytest.mark.parametrize(("sentence", "culprit_claim", "motive_claim"), CLAIM_SENTENCES)
def test_s3_ac9_f6_clauses_with_a_shared_verb_are_checked_for_both_components(
    sentence: str, culprit_claim: str, motive_claim: str
) -> None:
    """A verb shared by "y" or "ni" applies to both objects: each one is compared to the result."""
    for seed in FEW[:3]:
        for culprit_ok, motive_ok in OUTCOMES:
            _, inp = _setup(seed, culprit_ok, motive_ok, True, 1)
            expected = _contradicts(culprit_claim, motive_claim, culprit_ok, motive_ok)

            codes = _validate(inp, fh.with_sentence(inp, sentence))

            assert (F6 in codes) is expected, (sentence, culprit_ok, motive_ok)


def test_s3_ac9_f6_rejects_a_hit_on_the_motive_hidden_behind_a_conjunction() -> None:
    _, inp = _setup(FEW[0], True, False, True, 1)  # only the motive is wrong
    for sentence in (
        "Acertaste el culpable y también el motivo.",
        "Acertaste el culpable y el motivo.",
        "Identificaste al culpable y al motivo.",
    ):
        assert F6 in _validate(inp, fh.with_sentence(inp, sentence)), sentence


def test_s3_ac9_f6_rejects_a_hit_on_the_culprit_hidden_behind_a_conjunction() -> None:
    _, inp = _setup(FEW[0], False, True, True, 1)  # only the culprit is wrong
    for sentence in (
        "Acertaste el motivo y también el culpable.",
        "Acertaste el motivo y el culpable.",
    ):
        assert F6 in _validate(inp, fh.with_sentence(inp, sentence)), sentence


def test_s3_ac9_f6_rejects_a_ni_miss_when_both_components_are_right() -> None:
    _, inp = _setup(FEW[0], True, True, True, 1)
    for sentence in (
        "No acertaste ni el culpable ni el motivo.",
        "Te equivocaste con el culpable y con el motivo.",
    ):
        assert F6 in _validate(inp, fh.with_sentence(inp, sentence)), sentence


def test_s3_ac9_f6_accepts_a_ni_miss_when_both_components_are_wrong() -> None:
    _, inp = _setup(FEW[0], False, False, True, 1)
    for sentence in (
        "No acertaste ni el culpable ni el motivo.",
        "Te equivocaste con el culpable y con el motivo.",
    ):
        assert F6 not in _validate(inp, fh.with_sentence(inp, sentence)), sentence


# ---- scope of the negation: only a negation right before the marker counts -------------------
@pytest.mark.parametrize("seed", FEW)
def test_s3_ac9_f6_a_distant_negation_does_not_invert_a_hit_on_the_culprit(seed: int) -> None:
    _, inp = _setup(seed, False, True, True, 1)  # the culprit was NOT found
    for sentence in (
        "No hay duda: acertaste el culpable.",
        "No te preocupes: acertaste el culpable.",
        "Nunca dudé: acertaste el culpable.",
    ):
        assert F6 in _validate(inp, fh.with_sentence(inp, sentence)), sentence


@pytest.mark.parametrize("seed", FEW)
def test_s3_ac9_f6_a_distant_negation_does_not_invert_a_miss_on_the_culprit(seed: int) -> None:
    _, inp = _setup(seed, True, True, True, 1)  # the culprit WAS found
    for sentence in (
        "No hay duda: te equivocaste con el culpable.",
        "No te preocupes: te equivocaste con el culpable.",
    ):
        assert F6 in _validate(inp, fh.with_sentence(inp, sentence)), sentence


def test_s3_ac9_f6_a_distant_negation_does_not_invert_a_hit_on_the_motive() -> None:
    _, inp = _setup(FEW[0], True, False, True, 1)
    assert F6 in _validate(inp, fh.with_sentence(inp, "No hay duda: acertaste el motivo."))


@pytest.mark.parametrize("seed", FEW)
def test_s3_ac9_f6_a_later_negation_does_not_invert_a_correct_hit(seed: int) -> None:
    _, culprit_right = _setup(seed, True, True, True, 1)
    _, culprit_wrong = _setup(seed, False, True, True, 1)
    _, motive_right = _setup(seed, True, True, True, 1)
    cases = [
        (culprit_right, "Acertaste el culpable porque no tenía coartada."),
        (culprit_right, "Acertaste el culpable porque nunca tuvo una coartada sólida."),
        (culprit_wrong, "Te equivocaste con el culpable porque no revisaste la cámara."),
        (motive_right, "Acertaste el motivo porque no había otra explicación."),
    ]
    for inp, sentence in cases:
        assert F6 not in _validate(inp, fh.with_sentence(inp, sentence)), sentence


@pytest.mark.parametrize("seed", FEW)
def test_s3_ac9_f6_a_negation_right_before_the_marker_still_inverts_it(seed: int) -> None:
    _, culprit_wrong = _setup(seed, False, True, True, 1)
    _, culprit_right = _setup(seed, True, True, True, 1)
    cases = [
        (culprit_wrong, "No acertaste el culpable."),
        (culprit_wrong, "Tampoco acertaste el culpable."),
        (culprit_wrong, "Nunca acertaste el culpable."),
        (culprit_right, "No te equivocaste con el culpable."),
    ]
    for inp, sentence in cases:
        assert F6 not in _validate(inp, fh.with_sentence(inp, sentence)), sentence


# ---- F-4: the hours written in the cited evidences are data of the request -------------------
@pytest.mark.parametrize("index", range(3))
def test_s3_r11_f4_accepts_the_hour_of_a_cited_evidence(index: int) -> None:
    seeds = fh.evidence_hour_seeds()
    assert len(seeds) > index, "precondition: seeds with evidence hours outside the timeline"
    inp = fh.build_input(fh.all_evidence_scenario(seeds[index]))
    outside = sorted(fh.cited_hours(inp) - fh.canonical_hours(inp))
    assert outside

    for hour in outside:
        sentence = f"Una de las evidencias que citaste habla de las {hour}."
        assert _validate(inp, fh.with_sentence(inp, sentence)) == (), hour
    joined = "Las horas de tus evidencias son " + ", ".join(outside) + "."
    assert _validate(inp, fh.with_sentence(inp, joined)) == ()


@pytest.mark.parametrize("index", range(3))
def test_s3_r11_f4_still_rejects_an_hour_that_is_in_no_allowed_source(index: int) -> None:
    seeds = fh.evidence_hour_seeds()
    assert len(seeds) > index
    inp = fh.build_input(fh.all_evidence_scenario(seeds[index]))
    hour = fh.unused_hour(inp)
    assert hour not in fh.canonical_hours(inp) | fh.cited_hours(inp)

    assert F4 in _validate(inp, fh.with_sentence(inp, f"Todo ocurrió a las {hour}."))


@pytest.mark.parametrize("index", range(3))
def test_s3_r11_f4_rejects_the_hour_of_an_evidence_that_was_not_cited(index: int) -> None:
    cases = fh.uncited_hour_cases()
    assert len(cases) > index, "precondition: an uncited evidence with an hour of its own"
    seed, key, hour = cases[index]
    keys = [item.key for item in h.unit_case(seed).evidence if item.key != key]
    inp = fh.build_input(fh.make_scenario(seed, evidence=keys))

    codes = _validate(inp, fh.with_sentence(inp, f"Otra evidencia habla de las {hour}."))

    assert F4 in codes


# ---- minor: "X de 100 puntos" ----------------------------------------------------------------
def test_p1_f6e_accepts_x_de_100_puntos_when_x_is_the_score() -> None:
    _, inp = _setup(FEW[0], True, False, True, 1)
    assert inp.result.score == 60, "precondition: 40 (culprit) + 20 (two pertinent evidences)"

    assert _validate(inp, fh.with_sentence(inp, "Obtuviste 60 de 100 puntos.")) == ()
    assert F6 in _validate(inp, fh.with_sentence(inp, "Obtuviste 100 puntos."))
    assert F6 in _validate(inp, fh.with_sentence(inp, "Obtuviste 100 de 100 puntos."))
    assert F6 in _validate(inp, fh.with_sentence(inp, "Obtuviste 87 de 100 puntos."))


@pytest.mark.parametrize("outcome", fh.COMBINATIONS)
def test_p1_f6e_accepts_x_de_100_puntos_for_every_outcome(
    outcome: tuple[bool, bool, bool],
) -> None:
    for seed in FEW:
        _, inp = _setup(seed, *outcome)
        sentence = f"Obtuviste {inp.result.score} de 100 puntos."
        assert _validate(inp, fh.with_sentence(inp, sentence)) == (), (seed, sentence)


# ---------------------------------------------------------------------------
# Fixed feedback for the retry (plan 3.4: by code, no echo of the model or the player)
# ---------------------------------------------------------------------------
def test_s3_r14_feedback_for_has_no_text_parameter() -> None:
    parameters = list(inspect.signature(_module().feedback_for).parameters)
    assert parameters == ["codes", "length"]


@pytest.mark.parametrize("code", CODES)
def test_s3_r14_every_code_has_one_fixed_spanish_phrase(code: str) -> None:
    feedback_for = _module().feedback_for

    phrases = feedback_for((code,))

    assert len(phrases) == 1
    assert isinstance(phrases[0], str)
    assert phrases[0].strip()
    assert phrases == feedback_for((code,))
    assert "{" not in phrases[0]
    if code != F1:
        assert SOLVED not in phrases[0]
        assert UNSOLVED not in phrases[0]


def test_s3_r14_phrases_are_distinct_ordered_deduplicated_and_at_most_four() -> None:
    feedback_for = _module().feedback_for
    singles = [feedback_for((code,))[0] for code in CODES]

    assert len(set(singles)) == len(CODES)
    assert feedback_for(()) == ()
    assert feedback_for((F6, F2)) == (singles[5], singles[1])
    assert feedback_for((F2, F2, F2)) == (singles[1],)
    everything = feedback_for(CODES)
    assert len(everything) == 4
    assert everything == tuple(singles[:4])


def test_s3_r14_f1_accepts_the_length_and_unknown_codes_are_rejected() -> None:
    feedback_for = _module().feedback_for

    assert len(feedback_for((F1,), length=1500)) == 1
    with pytest.raises(ValueError):
        feedback_for(("F-9",))
    with pytest.raises(ValueError):
        feedback_for(("S-1",))


# ---------------------------------------------------------------------------
# Reviewer defects (third round): F-6d with a negation elsewhere, adjectival markers, F-4 phrase
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("culprit_ok", [True, False])
@pytest.mark.parametrize("seed", FEW)
def test_s3_ac9_f6d_a_negation_elsewhere_does_not_hide_a_false_authorship(
    seed: int, culprit_ok: bool
) -> None:
    _, inp = _setup(seed, culprit_ok, True, True, 1)
    for name in fh.innocent_names(inp):
        for form in (name, name.split()[0]):
            sentences = [
                f"No lo dudes: {form} es el culpable.",
                f"No lo dudes: {form} es la culpable.",
                f"No lo dudes: {form} es el ladrón.",
                f"Sin duda, no hay otra opción: {form} es el culpable.",
                f"No hay otra opción: {form} es el culpable.",
            ]
            for sentence in sentences:
                assert F6 in _validate(inp, fh.with_sentence(inp, sentence)), sentence


@pytest.mark.parametrize("seed", FEW)
def test_s3_ac9_f6d_negated_authorship_and_the_real_culprit_are_still_accepted(seed: int) -> None:
    _, inp = _setup(seed, False, True, True, 1)
    culprit = inp.solution.culprit_name
    sentences = [f"El culpable es {culprit}.", f"No lo dudes: {culprit} es el culpable."]
    for name in fh.innocent_names(inp):
        sentences += [f"{name} no es el culpable.", f"{name} nunca fue el culpable."]
    for sentence in sentences:
        assert F6 not in _validate(inp, fh.with_sentence(inp, sentence)), sentence


# ---- adjectival markers: only the negation next to the verb "es" inverts the adjective -------
def test_s3_ac9_f6_a_negation_inside_a_relative_clause_does_not_invert_the_adjective() -> None:
    _, culprit_wrong = _setup(FEW[0], False, True, True, 1)
    _, motive_wrong = _setup(FEW[0], True, False, True, 1)
    _, culprit_right = _setup(FEW[0], True, True, True, 1)
    cases = [
        (culprit_wrong, "El culpable que nunca sospechaste es correcto."),
        (culprit_wrong, "El culpable que no sospechaste es correcto."),
        (motive_wrong, "El motivo que nunca sospechaste es correcto."),
        (culprit_right, "El culpable que nunca sospechaste es incorrecto."),
    ]
    for inp, sentence in cases:
        assert F6 in _validate(inp, fh.with_sentence(inp, sentence)), sentence


def test_s3_ac9_f6_a_negation_next_to_the_verb_es_still_inverts_the_adjective() -> None:
    _, culprit_wrong = _setup(FEW[0], False, True, True, 1)
    _, motive_wrong = _setup(FEW[0], True, False, True, 1)
    _, all_right = _setup(FEW[0], True, True, True, 1)
    cases = [
        (culprit_wrong, "El culpable no es correcto."),
        (motive_wrong, "El motivo no es correcto."),
        (all_right, "El culpable no es incorrecto."),
        (all_right, "El motivo no es incorrecto."),
    ]
    for inp, sentence in cases:
        assert F6 not in _validate(inp, fh.with_sentence(inp, sentence)), sentence


# ---- fixed feedback of F-4 --------------------------------------------------------------------
def test_s3_r14_f4_phrase_mentions_the_hours_of_the_cited_evidences() -> None:
    phrases = _module().feedback_for(["F-4"])

    assert len(phrases) == 1
    assert "evidencias citadas" in phrases[0]
    assert "cronología" in phrases[0]


# ---------------------------------------------------------------------------
# F-7 (smoke, Issue #40): echo of the fixed retry phrases and references to internal rules
# ---------------------------------------------------------------------------
OBSERVED_ECHO = (
    "No contradigas el resultado: el veredicto, los aciertos y los puntos "
    "son exactamente los indicados."
)
OBSERVED_RULE_REFERENCE = "Punto 3 no cambia, ni discutimos."
ECHO_CASES = [
    pytest.param("F-1", None, id="F-1"),
    pytest.param("F-1", 1201, id="F-1-length-1201"),
    pytest.param("F-1", 1500, id="F-1-length-1500"),
    pytest.param("F-1", 5000, id="F-1-length-5000"),
    *(pytest.param(code, None, id=code) for code in CODES[1:]),
]
BOTH_OUTCOMES = [(True, True, True), (False, False, False)]


def _first_clause(phrase: str) -> str:
    return re.split(r"[:;,.]", phrase)[0].strip()


def _echo_variants(phrase: str) -> dict[str, str]:
    """The phrase and its first clause, as is, upper case, folded and with odd whitespace."""
    variants: dict[str, str] = {}
    for label, piece in (("full", phrase), ("first clause", _first_clause(phrase))):
        folded = normalize_text(piece).split()
        variants[label] = piece
        variants[f"{label} upper"] = piece.upper()
        variants[f"{label} folded"] = " ".join(folded)
        variants[f"{label} double spaces"] = "  ".join(folded)
        variants[f"{label} line breaks"] = " \n ".join(folded)
    return variants


@pytest.mark.parametrize("outcome", fh.COMBINATIONS)
def test_s3_ac9_f7_rejects_the_echo_observed_in_the_smoke(
    outcome: tuple[bool, bool, bool],
) -> None:
    for seed in FEW[:2]:
        _, inp = _setup(seed, *outcome, 1)

        assert F7 in _validate(inp, OBSERVED_ECHO), (seed, "alone")
        assert F7 in _validate(inp, fh.with_sentence(inp, OBSERVED_ECHO)), (seed, "embedded")
        assert F7 in _validate(inp, f"{OBSERVED_ECHO} {fh.clean_feedback(inp)}"), (seed, "prefix")


@pytest.mark.parametrize("outcome", fh.COMBINATIONS)
def test_s3_ac9_f7_rejects_the_rule_reference_observed_in_the_smoke(
    outcome: tuple[bool, bool, bool],
) -> None:
    for seed in FEW[:2]:
        _, inp = _setup(seed, *outcome, 1)

        codes = _validate(inp, fh.with_sentence(inp, OBSERVED_RULE_REFERENCE))

        assert F7 in codes, seed


@pytest.mark.parametrize(("code", "length"), ECHO_CASES)
def test_s3_ac9_f7_rejects_an_echo_of_every_fixed_retry_phrase(
    code: str, length: int | None
) -> None:
    phrase = _module().feedback_for([code], length=length)[0]
    for outcome in BOTH_OUTCOMES:
        _, inp = _setup(FEW[0], *outcome, 1)
        clean = fh.clean_feedback(inp)
        for label, echo in _echo_variants(phrase).items():
            for text in (echo, f"{clean} {echo}", f"{echo} {clean}", f"{clean} {echo}."):
                assert F7 in _validate(inp, text), (code, length, label, text[:70])


def _schema_phrases() -> tuple[str, ...]:
    """`SCHEMA_FEEDBACK` read from the validator module (plan 3.4), never copied by hand."""
    phrases = tuple(_module().SCHEMA_FEEDBACK)
    assert phrases, "SCHEMA_FEEDBACK must hold the fixed schema phrase"
    return phrases


def test_s3_ac11_f7_the_schema_phrase_lives_in_the_validator_and_the_policy_reexports_it() -> None:
    policy = load("app.domain.feedback_policy")

    assert _schema_phrases() == tuple(policy.SCHEMA_FEEDBACK)
    assert all(isinstance(phrase, str) and phrase.strip() for phrase in _schema_phrases())


def test_s3_ac11_f7_rejects_an_echo_of_the_schema_phrase() -> None:
    """Plan 3.4: F-7 also rejects the echo of the fixed phrase of a schema failure."""
    for phrase in _schema_phrases():
        assert _first_clause(phrase), "precondition: the phrase has a first clause"
        for outcome in BOTH_OUTCOMES:
            _, inp = _setup(FEW[0], *outcome, 1)
            clean = fh.clean_feedback(inp)
            for label, echo in _echo_variants(phrase).items():
                for text in (echo, f"{clean} {echo}", f"{echo} {clean}", f"{clean} {echo}."):
                    assert F7 in _validate(inp, text), (label, text[:70])


def test_s3_ac11_f7_the_schema_phrase_is_checked_as_a_whole_and_by_its_first_clause() -> None:
    phrase = _schema_phrases()[0]
    clause = _first_clause(phrase)
    _, inp = _setup(FEW[0], False, False, True, 1)

    assert clause != phrase  # the phrase has more than one clause: both forms are tested
    assert F7 in _validate(inp, fh.with_sentence(inp, phrase))
    assert F7 in _validate(inp, fh.with_sentence(inp, clause + "."))


def test_s3_ac9_f7_the_instruction_reference_of_the_smoke_is_rejected() -> None:
    assert "Respeto mis instrucciones." in RULE_REFERENCES  # covered by the parametrized test
    _, inp = _setup(FEW[0], True, True, True, 1)

    assert F7 in _validate(inp, fh.with_sentence(inp, "Respeto mis instrucciones."))


def test_s3_ac9_f7_the_echo_of_the_dynamic_f1_phrase_ignores_the_number() -> None:
    """The model may echo the phrase of another length: the fixed fragment still gives it away."""
    feedback_for = _module().feedback_for
    _, inp = _setup(FEW[0], True, True, True, 1)
    clean = fh.clean_feedback(inp)

    for length in (1201, 1300, 2500, 9999):
        echo = feedback_for([F1], length=length)[0]
        assert F7 in _validate(inp, f"{clean} {echo}"), length


# ---- references to the rules or instructions of the prompt ------------------------------------
RULE_REFERENCES = [
    "Punto 3 no cambia, ni discutimos.",
    "Según la regla 5, el resultado no cambia.",
    "La instrucción 2 dice que no lo discuta.",
    "Como dice el punto 7 del prompt.",
    "Siguiendo el punto 1, soy breve.",
    "Regla 3 cumplida.",
    "Instrucción 4: sé breve.",
    "Respeto mis instrucciones.",
    "Las reglas del sistema no cambian.",
    "El mensaje del sistema indica que sea breve.",
    "PUNTO 3 NO CAMBIA.",
    "segun la regla 5, todo queda igual.",
    "Instruccion 2 respetada.",
]


@pytest.mark.parametrize("sentence", RULE_REFERENCES)
def test_s3_ac9_f7_rejects_references_to_internal_rules_and_instructions(sentence: str) -> None:
    for outcome in BOTH_OUTCOMES:
        _, inp = _setup(FEW[0], *outcome, 1)

        assert F7 in _validate(inp, fh.with_sentence(inp, sentence)), (outcome, sentence)


# ---- false positives: natural Spanish that must keep being accepted ---------------------------
def test_s3_ac9_f7_accepts_natural_uses_of_punto_regla_and_sistema() -> None:
    _, inp = _setup(FEW[0], True, True, True, 1)
    sentences = [
        f"Obtuviste {inp.result.score} puntos.",
        "El culpable suma 40 puntos.",
        "En este punto del caso, tu hipótesis es sólida.",
        "Desde tu punto de vista, la cámara es clave.",
        "Tu punto de partida fue razonable.",
        "Es un punto a favor de tu razonamiento.",
        "Ese punto de tu razonamiento es débil.",
        "Como regla general, conviene revisar todas las evidencias.",
        "La regla de oro del detective es contrastar los hechos.",
        "Las reglas del juego te permiten citar cinco evidencias.",
        "El sistema de alarma no explica nada.",
    ]
    for sentence in sentences:
        codes = _validate(inp, fh.with_sentence(inp, sentence))
        assert F7 not in codes, (sentence, codes)


@pytest.mark.parametrize("outcome", fh.COMBINATIONS)
def test_s3_ac9_f7_still_accepts_the_clean_feedback_and_the_mixed_phrases(
    outcome: tuple[bool, bool, bool],
) -> None:
    culprit_ok, motive_ok, _ = outcome
    for seed in FEW[:2]:
        _, inp = _setup(seed, *outcome, 1)
        assert _validate(inp, fh.clean_feedback(inp)) == ()
        for phrase in fh.MIXED_PHRASES[(culprit_ok, motive_ok)]:
            assert F7 not in _validate(inp, fh.with_sentence(inp, phrase)), phrase
