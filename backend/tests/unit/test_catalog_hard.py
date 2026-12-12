"""S4-T14 (Red, B4): catalog `hard-v1` and uniqueness of the indirect identification.

Spec refs: S4-R-34..R-36, S4-BR-12; S4-AC-16, S4-AC-17, S4-AC-18, S4-AC-39; decisions S4-D-15,
S4-D-21; plan 6.1 (rule 6) and 6.2 (texts pending the approval of the director, 12/12/2026).

ASSUMED API (fixed by plan 6.2)

`app/domain/catalogs/hard_v1.py` (new)
    CATALOG_VERSION = "hard-v1"
    EXCULPATORY_ROLE_TEMPLATES: tuple[TextTemplate, ...]   3 items (id, text), the exact texts
    COMPANION_ALIBI_TEMPLATES: tuple[TextTemplate, ...]    3 items (id, text), the exact texts

The catalog is loaded inside each test (never in a fixture) so that its absence is a FAILED test
with a clear message, not a setup error. The checks of the last section (uniqueness of the role
forms and of the names) read only `easy_v1`: they are characterization tests of the data that
exist today, so they are GREEN from the start unless the data break them (then they are a finding
for the director: the catalog must NOT be edited by the developer to make them pass).
"""

from __future__ import annotations

import importlib
import re
from typing import Any

import pytest

from app.domain.catalogs import easy_v1, medium_v1
from app.domain.models import normalize_text

MODULE = "app.domain.catalogs.hard_v1"

APPROVED_EXCULPATORY_ROLE = {
    "exculpatory_role_log": (
        "El registro {of_place} confirma que {role} permaneció en ese lugar entre las {start} "
        "y las {end}."
    ),
    "exculpatory_role_witness": (
        "Varias personas vieron que {role} estuvo en {place} de forma continua entre las "
        "{start} y las {end}."
    ),
    "exculpatory_role_roster": (
        "Según el parte de servicio {of_place}, {role} no se movió de allí entre las {start} "
        "y las {end}."
    ),
}
APPROVED_COMPANION_ALIBI = {
    "alibi_with_stayed": (
        "Estuve en {place} con {companion} entre las {start} y las {end}, sin moverme de allí."
    ),
    "alibi_with_working": (
        "Me encontraba en {place} con {companion}, ocupándome de mis tareas entre las {start} "
        "y las {end}."
    ),
    "alibi_with_resting": (
        "Pasé ese rato en {place} con {companion}, {calm}, entre las {start} y las {end}."
    ),
}
EXCULPATORY_ROLE_MARKERS = {
    "exculpatory_role_log": {"of_place", "role", "start", "end"},
    "exculpatory_role_witness": {"place", "role", "start", "end"},
    "exculpatory_role_roster": {"of_place", "role", "start", "end"},
}
# Each companion template = the markers of its `easy_v1` alibi + `{companion}`.
COMPANION_TO_EASY = {
    "alibi_with_stayed": "alibi_stayed",
    "alibi_with_working": "alibi_working",
    "alibi_with_resting": "alibi_resting",
}
FORMAT_MARKER_RE = re.compile(r"\{(\w*)\}")
ARTICLE_RE = re.compile(r"^(el|la|los|las)\s+")
EASY_ID_TUPLES = (
    "METHODS",
    "MOTIVES",
    "EVIDENCE_TEMPLATES",
    "ALIBI_TEMPLATES",
    "SECRET_TEMPLATES",
)


def need(module: Any, name: str) -> Any:
    if not hasattr(module, name):
        pytest.fail(f"{module.__name__}.{name} does not exist yet (Red phase)", pytrace=False)
    return getattr(module, name)


def hard() -> Any:
    try:
        return importlib.import_module(MODULE)
    except ModuleNotFoundError:
        pytest.fail(f"{MODULE} does not exist yet (Red phase)", pytrace=False)


def role_templates() -> tuple[Any, ...]:
    value = need(hard(), "EXCULPATORY_ROLE_TEMPLATES")
    assert isinstance(value, tuple)
    return value


def companion_templates() -> tuple[Any, ...]:
    value = need(hard(), "COMPANION_ALIBI_TEMPLATES")
    assert isinstance(value, tuple)
    return value


def markers_of(text: str) -> set[str]:
    return set(FORMAT_MARKER_RE.findall(text))


# ---------------------------------------------------------------------------
# version and approved texts
# ---------------------------------------------------------------------------
def test_s4_ac18_the_catalog_version_is_hard_v1() -> None:
    assert need(hard(), "CATALOG_VERSION") == "hard-v1"


def test_s4_ac16_there_are_exactly_the_three_approved_exculpatory_role_templates() -> None:
    items = role_templates()
    assert len(items) == 3
    assert {t.id: t.text for t in items} == APPROVED_EXCULPATORY_ROLE


def test_s4_ac16_there_are_exactly_the_three_approved_companion_alibi_templates() -> None:
    items = companion_templates()
    assert len(items) == 3
    assert {t.id: t.text for t in items} == APPROVED_COMPANION_ALIBI


def test_s4_ac16_the_order_of_the_templates_is_the_one_of_the_plan() -> None:
    """The order matters for `rng.choice` (determinism of the future Hard hash)."""
    assert [t.id for t in role_templates()] == list(APPROVED_EXCULPATORY_ROLE)
    assert [t.id for t in companion_templates()] == list(APPROVED_COMPANION_ALIBI)


# ---------------------------------------------------------------------------
# ids
# ---------------------------------------------------------------------------
def _known_ids() -> set[str]:
    ids: set[str] = set()
    for name in EASY_ID_TUPLES:
        ids.update(t.id for t in getattr(easy_v1, name))
    for scenario in easy_v1.SCENARIOS:
        ids.add(scenario.id)
        ids.update(o.id for o in scenario.objects)
        ids.update(p.id for p in scenario.places)
    ids.update(t.id for t in medium_v1.DISTRACTOR_TEMPLATES)
    ids.update(t.id for t in medium_v1.EXTRA_SECRET_TEMPLATES)
    return ids


def test_s4_ac16_template_ids_are_unique_within_the_hard_catalog() -> None:
    ids = [t.id for t in (*role_templates(), *companion_templates())]
    assert len(ids) == len(set(ids)) == 6
    assert all(i and i == i.strip() for i in ids)


def test_s4_ac16_no_hard_id_collides_with_an_easy_v1_or_medium_v1_id() -> None:
    known = _known_ids()
    assert known, "the helper must collect the ids of the other catalogs"
    clash = {t.id for t in (*role_templates(), *companion_templates())} & known
    assert not clash, f"ids shared with other catalogs: {sorted(clash)}"


def test_s4_ac16_the_exculpatory_role_ids_are_not_the_ones_of_the_direct_templates() -> None:
    direct = {t.id for t in easy_v1.EVIDENCE_TEMPLATES if t.kind == "exculpatory"}
    assert direct, "easy_v1 must keep its direct exculpatory templates"
    assert {t.id for t in role_templates()}.isdisjoint(direct)


# ---------------------------------------------------------------------------
# markers
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("template_id", list(APPROVED_EXCULPATORY_ROLE))
def test_s4_ac16_exculpatory_role_templates_use_the_permitted_markers(template_id: str) -> None:
    by_id = {t.id: t for t in role_templates()}
    assert template_id in by_id, f"missing template {template_id}"
    assert markers_of(by_id[template_id].text) == EXCULPATORY_ROLE_MARKERS[template_id]


def test_s4_ac16_exculpatory_role_templates_have_no_suspect_marker_and_no_a_role() -> None:
    for t in role_templates():
        assert "{suspect}" not in t.text, t.id
        assert "{of_role}" not in t.text, t.id
        assert "a {role}" not in t.text, f"{t.id}: would render `a el ...`"
        assert "{{" not in t.text and "}}" not in t.text, t.id


@pytest.mark.parametrize("template_id", list(COMPANION_TO_EASY))
def test_s4_ac16_companion_templates_add_only_the_companion_marker_to_the_easy_alibi(
    template_id: str,
) -> None:
    easy = {t.id: t for t in easy_v1.ALIBI_TEMPLATES}
    by_id = {t.id: t for t in companion_templates()}
    assert template_id in by_id, f"missing template {template_id}"
    got = markers_of(by_id[template_id].text)
    assert "companion" in got
    assert got == markers_of(easy[COMPANION_TO_EASY[template_id]].text) | {"companion"}


def test_s4_ac16_companion_templates_have_no_suspect_marker() -> None:
    for t in companion_templates():
        assert "{suspect}" not in t.text, t.id
        assert t.text.count("{companion}") == 1, t.id


def test_s4_ac16_every_template_renders_without_leftover_markers() -> None:
    values = {
        "role": "el guardia de sala",
        "place": "la sala principal",
        "of_place": "de la sala principal",
        "start": "19:10",
        "end": "20:05",
        "companion": "Valeria Montoya",
        "calm": "tranquilo",
    }
    for t in (*role_templates(), *companion_templates()):
        rendered = t.text.format(**values)
        assert "{" not in rendered and "}" not in rendered, t.id
        assert " a el " not in rendered, t.id
        assert rendered.endswith("."), t.id
    for t in role_templates():
        rendered = t.text.format(**values)
        assert "el guardia de sala" in rendered
        assert "Valeria" not in rendered
    for t in companion_templates():
        assert "Valeria Montoya" in t.text.format(**values)


# ---------------------------------------------------------------------------
# easy_v1 and medium_v1 intact (plan 6.1 rule 6)
# ---------------------------------------------------------------------------
def test_s4_ac18_easy_v1_and_medium_v1_keep_their_versions_and_sizes() -> None:
    assert easy_v1.CATALOG_VERSION == "easy-v2"
    assert medium_v1.CATALOG_VERSION == "medium-v1"
    assert len(easy_v1.METHODS) == 6
    assert len(easy_v1.MOTIVES) == 7
    assert len(easy_v1.EVIDENCE_TEMPLATES) == 10
    assert len(easy_v1.ALIBI_TEMPLATES) == 3
    assert len(easy_v1.SECRET_TEMPLATES) == 4
    assert len(easy_v1.SCENARIOS) == 4
    assert len(easy_v1.PERSON_NAMES) == 28
    assert [t.id for t in medium_v1.DISTRACTOR_TEMPLATES] == [
        "distractor_notice",
        "distractor_shift_roster",
        "distractor_birthday_card",
        "distractor_poetry_book",
        "distractor_plant",
    ]
    assert [t.id for t in medium_v1.EXTRA_SECRET_TEMPLATES] == [
        "secret_undeclared_absence",
        "secret_false_reference",
        "secret_private_business",
        "secret_fake_certificate",
    ]


def test_s4_ac18_the_hard_templates_live_only_in_hard_v1() -> None:
    for module in (easy_v1, medium_v1):
        assert not hasattr(module, "EXCULPATORY_ROLE_TEMPLATES")
        assert not hasattr(module, "COMPANION_ALIBI_TEMPLATES")
    assert not any(t.id.startswith("exculpatory_role_") for t in easy_v1.EVIDENCE_TEMPLATES)
    assert not any(t.id.startswith("alibi_with_") for t in easy_v1.ALIBI_TEMPLATES)


def test_s4_ac18_easy_v1_keeps_its_alibi_and_exculpatory_texts() -> None:
    assert {t.id: t.text for t in easy_v1.ALIBI_TEMPLATES} == {
        "alibi_stayed": "Estuve en {place} entre las {start} y las {end}, sin moverme de allí.",
        "alibi_working": (
            "Me encontraba en {place} ocupándome de mis tareas entre las {start} y las {end}."
        ),
        "alibi_resting": "Pasé ese rato en {place}, {calm}, entre las {start} y las {end}.",
    }
    exculpatory = {t.id for t in easy_v1.EVIDENCE_TEMPLATES if t.kind == "exculpatory"}
    assert exculpatory == {"exculpatory_camera", "exculpatory_log", "exculpatory_witness"}


# ---------------------------------------------------------------------------
# uniqueness of the indirect identification (plan 6.2, "verificar en T14")
# Characterization of `easy_v1`: green unless the data break the property.
# ---------------------------------------------------------------------------
def _words(text: str) -> tuple[str, ...]:
    return tuple(normalize_text(text).split())


def _contains_words(haystack: tuple[str, ...], needle: tuple[str, ...]) -> bool:
    n = len(needle)
    return n > 0 and any(haystack[i : i + n] == needle for i in range(len(haystack) - n + 1))


def _role_variants(form: str) -> set[tuple[str, ...]]:
    """A role form with and without its article (the public role has no article)."""
    plain = ARTICLE_RE.sub("", normalize_text(form))
    return {_words(form), _words(plain)}


def _role_overlaps(scenario: Any) -> list[str]:
    problems: list[str] = []
    roles = scenario.roles
    for i, first in enumerate(roles):
        for j, second in enumerate(roles):
            if i == j:
                continue
            for form_a in {first.forms.masculine, first.forms.feminine}:
                for form_b in {second.forms.masculine, second.forms.feminine}:
                    for a in _role_variants(form_a):
                        for b in _role_variants(form_b):
                            if _contains_words(b, a):
                                problems.append(f"{scenario.id}: `{form_a}` in `{form_b}`")
    return sorted(set(problems))


@pytest.mark.parametrize("scenario", easy_v1.SCENARIOS, ids=lambda s: s.id)
def test_s4_ac39_no_role_form_is_a_substring_of_another_role_of_the_same_scenario(
    scenario: Any,
) -> None:
    assert len(scenario.roles) >= 8, "plan 6.2: each scenario has at least 8 roles"
    assert _role_overlaps(scenario) == []


def test_s4_ac39_the_role_overlap_check_detects_a_substring() -> None:
    """Guard of the check itself: `el jefe` is inside `el jefe de cocina`."""
    forms = easy_v1.Forms
    scenario = easy_v1.Scenario(
        id="guard",
        name="x",
        in_text="x",
        victim_relation=forms("a", "b"),
        objects=(),
        roles=(
            easy_v1.RoleTemplate(forms("el jefe", "la jefa")),
            easy_v1.RoleTemplate(forms("el jefe de cocina", "la jefa de cocina")),
        ),
        places=(),
    )
    assert _role_overlaps(scenario)


@pytest.mark.parametrize("scenario", easy_v1.SCENARIOS, ids=lambda s: s.id)
def test_s4_ac39_the_roles_of_a_scenario_are_distinct_after_normalizing(scenario: Any) -> None:
    keys = [ARTICLE_RE.sub("", normalize_text(r.forms.masculine)) for r in scenario.roles]
    assert len(keys) == len(set(keys))


def test_s4_ac39_person_names_are_unique_and_none_is_inside_another() -> None:
    names = [normalize_text(n) for n in easy_v1.PERSON_NAMES]
    assert len(names) == len(set(names))
    inside = [
        (a, b)
        for a in names
        for b in names
        if a != b and _contains_words(tuple(b.split()), tuple(a.split()))
    ]
    assert inside == []


def test_s4_ac39_no_name_is_the_prefix_of_a_word_of_another_name() -> None:
    """Needed to detect the companion: the full name of A must not appear at the start of a word
    of B (`Ana Bel` inside `Ana Beltran`)."""
    names = [normalize_text(n) for n in easy_v1.PERSON_NAMES]
    clash = []
    for a in names:
        for b in names:
            if a == b:
                continue
            words = b.split()
            starts = [" ".join(words[i:]) for i in range(len(words))]
            if any(start.startswith(a) for start in starts):
                clash.append((a, b))
    assert clash == []


def test_s4_ac39_no_name_token_is_a_word_or_word_prefix_of_any_role() -> None:
    """An indirect text has no name token (plan 6.4 V-ind): a role word must not look like one."""
    tokens = {t for n in easy_v1.PERSON_NAMES for t in normalize_text(n).split()}
    role_words = {
        w
        for s in easy_v1.SCENARIOS
        for r in s.roles
        for form in (r.forms.masculine, r.forms.feminine)
        for w in normalize_text(form).split()
    }
    clash = sorted(
        (t, w) for t in tokens for w in role_words if len(t) >= 3 and w.startswith(t)
    )
    assert clash == []
