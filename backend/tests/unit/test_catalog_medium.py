"""S4-T9 (Red): catalog `medium-v1` (distractors and extra secrets) and `easy-v2` untouched.

Spec refs: S4-BR-12, S4-R-14; S4-AC-16, S4-AC-18; plan 5.1 and 5.7 (texts approved by the director,
10/12/2026, Issue #48).

ASSUMED API (fixed by plan 5.1 and 5.7)

`app/domain/catalogs/medium_v1.py` (new)
    CATALOG_VERSION = "medium-v1"
    DISTRACTOR_TEMPLATES: tuple[TextTemplate, ...]      5 items, markers only {suspect} and {place}
    EXTRA_SECRET_TEMPLATES: tuple[TextTemplate, ...]    4 items, no markers, <= 76 characters
    (an item only needs the attributes `id` and `text`, like `easy_v1.TextTemplate`)

`app/domain/catalogs/easy_v1.py` is NOT modified: its tuples and `CATALOG_VERSION = "easy-v2"` stay
(otherwise `rng.sample(SECRET_TEMPLATES, 3)` would change the facts of Easy).

The checks on the rendered texts repeat, as tests, the manual check of plan 5.7: no digits, no
hours, no keyword of any method or motive of the catalog (`lexicon.keywords_re` matches at word
start), no authorship, no evidence terms, no internal ids, no travel verbs in the secrets.

The catalog is loaded inside each test (never in a fixture) so that its absence is a FAILED test
with a clear message, not a setup error and not a collection error.
"""

from __future__ import annotations

import importlib
import re
from typing import Any

import pytest

from app.domain import coherence, lexicon
from app.domain.catalogs import easy_v1
from app.domain.models import normalize_text

MODULE = "app.domain.catalogs.medium_v1"

# Approved texts (plan 5.7), exact.
APPROVED_DISTRACTORS = {
    "distractor_notice": (
        "En {place} cuelga un aviso firmado por {suspect} que pide mantener el orden."
    ),
    "distractor_shift_roster": (
        "En {place} hay un cuadrante de turnos de la próxima semana con el nombre de {suspect}."
    ),
    "distractor_birthday_card": (
        "En {place} hay una tarjeta de felicitación para {suspect}, "
        "firmada por varios colegas."
    ),
    "distractor_poetry_book": (
        "En {place} hay un libro de poesía con una dedicatoria dirigida a {suspect}."
    ),
    "distractor_plant": (
        "En {place} hay una planta con una etiqueta que indica que la cuida {suspect}."
    ),
}
APPROVED_SECRETS = {
    "secret_undeclared_absence": "Cobró horas extra que nunca trabajó y teme que lo descubran.",
    "secret_false_reference": "Falsificó una referencia en su currículum para conseguir su puesto.",
    "secret_private_business": "Tiene un negocio particular que no ha declarado a sus superiores.",
    "secret_fake_certificate": "Presentó un certificado de formación falso y teme que se descubra.",
}
MAX_SECRET_CHARS = 76
SAMPLE_SUSPECT = "Ana Beltran"
SAMPLE_PLACE = "el jardín interior"

# Verbs of movement or presence in a secret (it must justify lying without implying moving, S-6).
TRAVEL_VERBS_RE = re.compile(
    r"\b(sal[ioí]\w*|fue|fui|fueron|ir|iba|ibas|van|vino|vini\w*|lleg\w+|entr[oóe]\w*"
    r"|volv\w+|regres\w+"
    r"|abandon\w+|dej[oó]\w*|march\w+|ausent\w+|desplaz\w+|camin\w+|cruz\w+|estuv\w+|permanec\w+"
    r"|se encontr\w+|vio|visit\w+|pas[oó] por|acudi\w+|asisti\w+|escap\w+|huy\w+)\b"
)
EASY_ID_TUPLES = (
    "METHODS",
    "MOTIVES",
    "EVIDENCE_TEMPLATES",
    "ALIBI_TEMPLATES",
    "SECRET_TEMPLATES",
)
FORMAT_MARKER_RE = re.compile(r"\{(\w*)\}")


def need(module: Any, name: str) -> Any:
    if not hasattr(module, name):
        pytest.fail(f"{module.__name__}.{name} does not exist yet (Red phase)", pytrace=False)
    return getattr(module, name)


def medium() -> Any:
    try:
        return importlib.import_module(MODULE)
    except ModuleNotFoundError:
        pytest.fail(f"{MODULE} does not exist yet (Red phase)", pytrace=False)


def distractors() -> tuple[Any, ...]:
    value = need(medium(), "DISTRACTOR_TEMPLATES")
    assert isinstance(value, tuple)
    return value


def secrets() -> tuple[Any, ...]:
    value = need(medium(), "EXTRA_SECRET_TEMPLATES")
    assert isinstance(value, tuple)
    return value


def render(template: Any) -> str:
    return template.text.format(suspect=SAMPLE_SUSPECT, place=SAMPLE_PLACE)


def _keyword_patterns() -> list[tuple[str, re.Pattern[str]]]:
    patterns = [(f"method:{m.id}", lexicon.keywords_re(m.keywords)) for m in easy_v1.METHODS]
    patterns += [(f"motive:{m.id}", lexicon.keywords_re(m.keywords)) for m in easy_v1.MOTIVES]
    return patterns


def lexical_problems(text: str, *, names: frozenset[str] = frozenset()) -> list[str]:
    """Every rule of plan 5.7 that a rendered text breaks (empty list = clean)."""
    normalized = normalize_text(text)
    problems: list[str] = []
    if re.search(r"\d", text):
        problems.append("digit")
    if any(r.search(normalized) for r in coherence.HOUR_RES):
        problems.append("hour")
    problems += [label for label, r in _keyword_patterns() if r.search(normalized)]
    if coherence.AUTHORSHIP_RE.search(normalized):
        problems.append("authorship")
    if coherence.has_authorship_verb_near_name(normalized, names):
        problems.append("authorship verb near a name")
    if coherence.EVIDENCE_TERMS_RE.search(normalized):
        problems.append("evidence term")
    if any(p.search(normalized) for p in coherence.INTERNAL_ID_PATTERNS):
        problems.append("internal id")
    return problems


# ---------------------------------------------------------------------------
# version and approved texts
# ---------------------------------------------------------------------------
def test_s4_ac18_the_catalog_version_is_medium_v1() -> None:
    assert need(medium(), "CATALOG_VERSION") == "medium-v1"


def test_s4_ac16_there_are_exactly_the_five_approved_distractors() -> None:
    items = distractors()
    assert len(items) == 5
    assert {t.id: t.text for t in items} == APPROVED_DISTRACTORS


def test_s4_ac16_there_are_exactly_the_four_approved_extra_secrets() -> None:
    items = secrets()
    assert len(items) == 4
    assert {t.id: t.text for t in items} == APPROVED_SECRETS


def test_s4_br12_medium_draws_its_secrets_from_eight_distinct_templates() -> None:
    union = (*easy_v1.SECRET_TEMPLATES, *secrets())
    assert len(union) == 8
    assert len({t.id for t in union}) == 8
    assert len({normalize_text(t.text) for t in union}) == 8


def test_s4_br12_there_are_at_least_four_distractor_templates() -> None:
    assert len(distractors()) >= 4  # S4-BR-12 (the approved catalog has 5)


# ---------------------------------------------------------------------------
# ids
# ---------------------------------------------------------------------------
def _easy_ids() -> set[str]:
    ids: set[str] = set()
    for name in EASY_ID_TUPLES:
        ids.update(t.id for t in getattr(easy_v1, name))
    for scenario in easy_v1.SCENARIOS:
        ids.add(scenario.id)
        ids.update(o.id for o in scenario.objects)
        ids.update(p.id for p in scenario.places)
    return ids


def test_s4_ac16_template_ids_are_unique_within_the_medium_catalog() -> None:
    ids = [t.id for t in (*distractors(), *secrets())]
    assert len(ids) == len(set(ids)) == 9
    assert all(i and i == i.strip() for i in ids)


def test_s4_ac16_no_medium_id_collides_with_an_easy_v1_id() -> None:
    easy_ids = _easy_ids()
    assert easy_ids, "the helper must collect the ids of easy_v1"
    clash = {t.id for t in (*distractors(), *secrets())} & easy_ids
    assert not clash, f"ids shared with easy_v1: {sorted(clash)}"


def test_s4_ac16_the_distractor_ids_are_not_evidence_template_ids_of_easy() -> None:
    assert {t.id for t in distractors()}.isdisjoint({t.id for t in easy_v1.EVIDENCE_TEMPLATES})


# ---------------------------------------------------------------------------
# distractors: markers and lexicon
# ---------------------------------------------------------------------------
def test_s4_ac16_distractors_use_only_the_suspect_and_place_markers() -> None:
    for t in distractors():
        markers = set(FORMAT_MARKER_RE.findall(t.text))
        assert markers == {"suspect", "place"}, f"{t.id}: {sorted(markers)}"
        assert "{{" not in t.text and "}}" not in t.text


def test_s4_ac16_distractors_render_with_suspect_and_place_only() -> None:
    for t in distractors():
        rendered = render(t)
        assert SAMPLE_SUSPECT in rendered
        assert SAMPLE_PLACE in rendered
        assert "{" not in rendered and "}" not in rendered


def test_s4_ac16_distractor_texts_have_no_digits() -> None:
    for t in distractors():
        assert not re.search(r"\d", t.text), t.id


def test_s4_ac16_rendered_distractors_have_no_hours_keywords_authorship_or_evidence_terms() -> None:
    names = coherence.name_tokens([SAMPLE_SUSPECT])
    for t in distractors():
        assert lexical_problems(render(t), names=names) == [], t.id


def test_s4_ac16_no_distractor_names_a_method_or_motive_keyword_of_the_catalog() -> None:
    for t in distractors():
        normalized = normalize_text(render(t))
        for label, pattern in _keyword_patterns():
            assert not pattern.search(normalized), f"{t.id} matches {label}"


def test_s4_ac16_no_distractor_has_presence_or_alibi_wording() -> None:
    banned = re.compile(
        r"\b(estuvo|llego|vio|entro|permanecio|paso por|se encontraba|durante todo"
        r"|de forma continua|confirma|intervalo)\b"
    )
    for t in distractors():
        assert not banned.search(normalize_text(render(t))), t.id


def test_s4_ac16_no_distractor_uses_role_or_a_catalog_place_name() -> None:
    places = lexicon.catalog_places()
    for t in distractors():
        normalized = normalize_text(t.text)
        assert "{role}" not in t.text and "{of_role}" not in t.text
        assert not any(place in normalized for place in places), t.id


# ---------------------------------------------------------------------------
# extra secrets
# ---------------------------------------------------------------------------
def test_s4_br12_secrets_have_no_markers() -> None:
    for t in secrets():
        assert "{" not in t.text and "}" not in t.text, t.id


@pytest.mark.parametrize("name", list(APPROVED_SECRETS))
def test_s4_br12_each_secret_has_at_most_76_characters(name: str) -> None:
    by_id = {t.id: t for t in secrets()}
    assert name in by_id, f"missing secret {name}"
    assert len(by_id[name].text) <= MAX_SECRET_CHARS


def test_s4_br12_secrets_have_no_digits_hours_keywords_authorship_or_evidence_terms() -> None:
    for t in secrets():
        assert lexical_problems(t.text) == [], t.id


def test_s4_br12_secrets_have_no_travel_or_presence_verbs() -> None:
    for t in secrets():
        found = TRAVEL_VERBS_RE.search(normalize_text(t.text))
        assert found is None, f"{t.id}: {found.group(0) if found else ''}"


def test_s4_br12_the_travel_verb_check_detects_a_movement_secret() -> None:
    """Guard of the check itself: the discarded proposal `secret_left_post` implied moving."""
    assert TRAVEL_VERBS_RE.search(normalize_text("Abandonó su puesto un rato sin avisar."))
    assert TRAVEL_VERBS_RE.search(normalize_text("Salió a fumar fuera del edificio."))


def test_s4_br12_secrets_do_not_repeat_the_catalog_motives() -> None:
    """`secret_gambling_debt` was rejected: it matched the motive keywords `deuda`, `apuestas`."""
    for t in secrets():
        normalized = normalize_text(t.text)
        for motive in easy_v1.MOTIVES:
            assert not lexicon.keywords_re(motive.keywords).search(normalized), (t.id, motive.id)
        assert t.id != "secret_gambling_debt"


# ---------------------------------------------------------------------------
# easy_v1 intact (S4-T0')
# ---------------------------------------------------------------------------
def test_s4_ac18_easy_v1_keeps_its_version() -> None:
    assert easy_v1.CATALOG_VERSION == "easy-v2"


def test_s4_ac18_easy_v1_keeps_its_four_secrets_in_order() -> None:
    assert [(t.id, t.text) for t in easy_v1.SECRET_TEMPLATES] == [
        (
            "secret_job_offer",
            "Guarda en privado que negoció en secreto una oferta de empleo de la competencia.",
        ),
        (
            "secret_personal_loan",
            "Prefiere que nadie sepa que pidió un préstamo personal a un compañero.",
        ),
        (
            "secret_romance",
            "Mantiene una relación sentimental con un compañero y quiere que siga oculta.",
        ),
        ("secret_old_mistake", "Cometió un error grave hace meses y lo ocultó a sus superiores."),
    ]


def test_s4_ac18_easy_v1_keeps_the_size_of_its_other_tuples() -> None:
    assert len(easy_v1.METHODS) == 6
    assert len(easy_v1.MOTIVES) == 7
    assert len(easy_v1.EVIDENCE_TEMPLATES) == 10
    assert len(easy_v1.ALIBI_TEMPLATES) == 3
    assert [t.id for t in easy_v1.ALIBI_TEMPLATES] == [
        "alibi_stayed",
        "alibi_working",
        "alibi_resting",
    ]


def test_s4_ac18_easy_v1_does_not_hold_the_medium_templates() -> None:
    assert not hasattr(easy_v1, "DISTRACTOR_TEMPLATES")
    assert not hasattr(easy_v1, "EXTRA_SECRET_TEMPLATES")
    assert not any(t.id.startswith("distractor_") for t in easy_v1.EVIDENCE_TEMPLATES)
