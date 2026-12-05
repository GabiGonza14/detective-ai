"""T2 (fase Red): integridad del catalogo `easy-v1`.

Trazabilidad: R-3, R-6 d/e/j; AC-7 (metodo y motivo concretos), AC-8 (sin IDs
internos), AC-32 (sin declaracion de autoria), AC-34 (descripciones de lugar
neutras, V-loc / N-10); plan s3 (catalogos), s5 (variedad), s7 (V-d, V-e, V-j,
V-loc, N-2, N-6, N-10).

API minima asumida de `app.domain.catalogs.easy_v1` (datos inmutables):

- CATALOG_VERSION: str == "easy-v1"
- SCENARIOS: tuple[Scenario, ...]; Scenario (dataclass frozen) con
  id, name, victim_relation: str, objects: tuple[StolenObject, ...],
  roles: tuple[str, ...], places: tuple[PlaceTemplate, ...]
  - StolenObject: id, name
  - PlaceTemplate: id, name, base_description
- PERSON_NAMES: tuple[str, ...]
- METHODS: tuple[MethodTemplate, ...]; MethodTemplate con id, text,
  compatible_place_ids: tuple[str, ...], trace_template: str,
  link_kind: str ("role" | "personal_object"), keywords: tuple[str, ...]
- MOTIVES: tuple[MotiveTemplate, ...]; MotiveTemplate con id, text,
  beneficiary: str, reason: str, keywords: tuple[str, ...]
- EVIDENCE_TEMPLATES: tuple[EvidenceTemplate, ...]; EvidenceTemplate con id,
  kind ("presence" | "method_trace" | "motive" | "exculpatory"), text
- ALIBI_TEMPLATES / SECRET_TEMPLATES: tuple[TextTemplate, ...]; TextTemplate
  con id, text
- estimate_combinatorial_space() -> int

Convenciones: todo campo cuyo nombre es `id`, o termina en `_id` / `_ids`, es
un identificador de catalogo y no se escanea como texto publico. Los demas
campos str (y los str dentro de tuplas) son texto del catalogo.
"""

from __future__ import annotations

import dataclasses
import re
import unicodedata

import pytest

from app.domain.catalogs import easy_v1 as cat
from app.domain.models import normalize_text

# --- Expresiones copiadas literalmente del plan (no son API de dominio) ------

# N-2 (plan s7.2): IDs internos
N2_ID_RE = re.compile(r"\b[pPsSeElL]-?\d{1,2}\b")
N2_UUID_RE = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
N2_WORD_RE = re.compile(r"\b(culprit|points_to|slot|key|seed)\b", re.IGNORECASE)

# N-6 (plan s7.2): declaracion de autoria, sobre texto normalizado
N6_RE = re.compile(
    r"culpable|ladr(on|ona)|autor(a)? del robo|responsable del robo|confes|fue quien"
)
# verbos robar/sustraer/llevarse (formas comunes) en ventana de 6 palabras de un nombre
N6_VERB_STEMS = (
    "robar", "roba", "robo", "robaba", "robaron", "robado",
    "sustra", "llevarse", "llevo", "llevaron",
)

# V-d (plan s7.1): lista de relleno ("no especificado", "desconocido", "robo",
# "vandalismo", ...). Los cuatro primeros son literales del plan; el resto son
# variantes triviales anadidas por QA.
FILLER = {
    "no especificado",
    "desconocido",
    "robo",
    "vandalismo",
    "sin especificar",
    "sin motivo",
    "n/a",
    "ninguno",
}

# V-loc / N-10: terminos de evidencia/recuento
EVIDENCE_TERMS_RE = re.compile(
    r"\b(pistas?|evidencias?|indicios?|pruebas?|huellas?|rastros?|coartadas?)\b"
)
HHMM_RE = re.compile(r"\b\d{1,2}:\d{2}\b")
LAS_N_RE = re.compile(r"\blas?\s+\d{1,2}\b")


def norm(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in decomposed if unicodedata.category(c) != "Mn")


# --- Recorrido generico del catalogo -----------------------------------------

_ID_FIELD = re.compile(r"^(id|.+_ids?)$")


def _public_constants() -> dict[str, object]:
    return {
        n: getattr(cat, n)
        for n in dir(cat)
        if n.isupper() and not n.startswith("_")
    }


def _walk_texts(obj, path="root"):
    """Rinde (ruta, texto) de todo str que no sea un campo identificador."""
    if isinstance(obj, str):
        yield path, obj
    elif dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        for f in dataclasses.fields(obj):
            if _ID_FIELD.match(f.name):
                continue
            yield from _walk_texts(getattr(obj, f.name), f"{path}.{f.name}")
    elif isinstance(obj, (tuple, frozenset)):
        for i, item in enumerate(obj):
            yield from _walk_texts(item, f"{path}[{i}]")


def _all_texts() -> list[tuple[str, str]]:
    out = []
    for name, value in _public_constants().items():
        if name == "CATALOG_VERSION":
            continue
        out.extend(_walk_texts(value, name))
    return out


def _find_mutable(obj, path="root"):
    """Rinde rutas de dict/list/set (o dataclass no congelado) en el arbol."""
    if isinstance(obj, (dict, list, set, bytearray)):
        yield path
    elif dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        if not obj.__dataclass_params__.frozen:
            yield f"{path} (dataclass no frozen)"
        for f in dataclasses.fields(obj):
            yield from _find_mutable(getattr(obj, f.name), f"{path}.{f.name}")
    elif isinstance(obj, (tuple, frozenset)):
        for i, item in enumerate(obj):
            yield from _find_mutable(item, f"{path}[{i}]")


def _names_norm() -> list[str]:
    return [norm(n) for n in cat.PERSON_NAMES]


# --- Estructura y cantidades --------------------------------------------------


def test_catalog_version_is_easy_v1():
    assert cat.CATALOG_VERSION == "easy-v1"


def test_person_names_unique_and_at_least_24():
    names = cat.PERSON_NAMES
    assert len(names) >= 24
    assert len({norm(n).strip() for n in names}) == len(names)
    assert all(isinstance(n, str) and n.strip() for n in names)


def test_at_least_4_scenarios_with_unique_ids():
    assert len(cat.SCENARIOS) >= 4
    ids = [s.id for s in cat.SCENARIOS]
    assert len(set(ids)) == len(ids)


def test_each_scenario_has_at_least_3_objects_with_unique_ids():
    for s in cat.SCENARIOS:
        assert len(s.objects) >= 3, s.id
        ids = [o.id for o in s.objects]
        assert len(set(ids)) == len(ids), s.id
        assert all(o.name.strip() for o in s.objects), s.id


def test_each_scenario_has_at_least_6_candidate_places():
    for s in cat.SCENARIOS:
        assert len(s.places) >= 6, s.id
        assert len({p.id for p in s.places}) == len(s.places), s.id
        assert len({norm(p.name) for p in s.places}) == len(s.places), s.id
        assert all(p.base_description.strip() for p in s.places), s.id


def test_each_scenario_has_at_least_8_distinct_roles():
    for s in cat.SCENARIOS:
        assert len(s.roles) >= 8, s.id
        assert len({norm(r) for r in s.roles}) == len(s.roles), s.id


def test_each_scenario_has_victim_relation():
    for s in cat.SCENARIOS:
        assert s.victim_relation.strip(), s.id


def test_at_least_4_methods_with_required_fields():
    assert len(cat.METHODS) >= 4
    assert len({m.id for m in cat.METHODS}) == len(cat.METHODS)
    for m in cat.METHODS:
        assert len(m.compatible_place_ids) >= 1, m.id
        assert m.trace_template.strip(), m.id
        assert m.link_kind in {"role", "personal_object"}, m.id
        assert len(m.keywords) >= 1, m.id
        assert all(k.strip() for k in m.keywords), m.id


def test_at_least_6_motives_with_required_fields():
    assert len(cat.MOTIVES) >= 6
    assert len({m.id for m in cat.MOTIVES}) == len(cat.MOTIVES)
    for m in cat.MOTIVES:
        assert m.beneficiary.strip(), m.id
        assert m.reason.strip(), m.id
        assert len(m.keywords) >= 1, m.id
        assert all(k.strip() for k in m.keywords), m.id


def test_evidence_templates_cover_the_four_kinds():
    kinds = {t.kind for t in cat.EVIDENCE_TEMPLATES}
    assert kinds == {"presence", "method_trace", "motive", "exculpatory"}
    assert len({t.id for t in cat.EVIDENCE_TEMPLATES}) == len(cat.EVIDENCE_TEMPLATES)


def test_alibi_and_secret_templates_present():
    assert len(cat.ALIBI_TEMPLATES) >= 1
    assert len(cat.SECRET_TEMPLATES) >= 1
    assert len({t.id for t in cat.ALIBI_TEMPLATES}) == len(cat.ALIBI_TEMPLATES)
    assert len({t.id for t in cat.SECRET_TEMPLATES}) == len(cat.SECRET_TEMPLATES)


# --- AC-7: metodo y motivo concretos (V-d) -------------------------------------


@pytest.mark.parametrize("kind", ["methods", "motives"])
def test_ac7_method_and_motive_text_min_length_and_not_filler(kind):
    items = cat.METHODS if kind == "methods" else cat.MOTIVES
    for item in items:
        text = item.text.strip()
        assert len(text) >= 20, f"{item.id}: {text!r}"
        assert norm(text).strip(" .") not in FILLER, f"{item.id}: {text!r}"


# --- AC-8: sin IDs internos (N-2) ---------------------------------------------


def test_ac8_no_internal_ids_in_any_catalog_text():
    offenders = []
    for path, text in _all_texts():
        if N2_ID_RE.search(text) or N2_UUID_RE.search(text) or N2_WORD_RE.search(text):
            offenders.append((path, text))
    assert not offenders, offenders


# --- AC-32: sin lexico de autoria (N-6) ---------------------------------------


def test_ac32_no_authorship_lexicon_in_any_catalog_text():
    offenders = [(p, t) for p, t in _all_texts() if N6_RE.search(norm(t))]
    assert not offenders, offenders


def test_ac32_no_theft_verb_near_a_person_name():
    names = _names_norm()
    offenders = []
    for path, text in _all_texts():
        tokens = re.findall(r"\w+", norm(text))
        for i, tok in enumerate(tokens):
            if not tok.startswith(N6_VERB_STEMS):
                continue
            window = " ".join(tokens[max(0, i - 6) : i + 7])
            if any(re.search(rf"\b{re.escape(n)}\b", window) for n in names):
                offenders.append((path, text))
                break
    assert not offenders, offenders


def test_catalog_texts_are_not_empty_and_exist():
    texts = _all_texts()
    assert len(texts) > 0
    assert all(t.strip() for _, t in texts)


# --- AC-34: descripciones base de lugar (V-loc / N-10) -------------------------


def _all_place_descriptions():
    return [
        (f"{s.id}/{p.id}", p.base_description)
        for s in cat.SCENARIOS
        for p in s.places
    ]


def test_ac34_place_descriptions_have_no_hours():
    for ref, d in _all_place_descriptions():
        n = norm(d)
        assert not HHMM_RE.search(n), (ref, d)
        assert not LAS_N_RE.search(n), (ref, d)


def test_ac34_place_descriptions_have_no_person_names():
    names = _names_norm()
    first_names = {n.split()[0] for n in names if len(n.split()[0]) >= 3}
    for ref, d in _all_place_descriptions():
        n = norm(d)
        for name in names:
            assert not re.search(rf"\b{re.escape(name)}\b", n), (ref, name)
        for fn in first_names:
            assert not re.search(rf"\b{re.escape(fn)}\b", n), (ref, fn)


_NAME_PARTICLES = {"de", "del", "la", "las", "los", "y", "van", "von"}


def _surnames_norm() -> set[str]:
    """Normalized tokens of every pool name except the first one (the given name)."""
    return {
        tok
        for n in _names_norm()
        for tok in re.findall(r"\w+", n)[1:]
        if len(tok) >= 3 and tok not in _NAME_PARTICLES
    }


def test_ac34_surname_helper_extracts_surnames_from_the_pool():
    surnames = _surnames_norm()
    assert surnames, "the person-name pool must yield at least one surname"
    assert all(re.fullmatch(r"[a-z0-9_]+", s) for s in surnames)


def test_ac34_place_descriptions_have_no_surnames_as_loose_words():
    surnames = _surnames_norm()
    for ref, d in _all_place_descriptions():
        words = set(re.findall(r"\w+", norm(d)))
        assert not (words & surnames), (ref, sorted(words & surnames))


def test_ac34_place_names_and_other_catalog_texts_have_no_surnames_as_loose_words():
    """Same check on place/object names and the rest of the catalog texts (names pool excluded)."""
    surnames = _surnames_norm()
    offenders = []
    for path, text in _all_texts():
        if path.startswith("PERSON_NAMES"):
            continue
        hit = set(re.findall(r"\w+", norm(text))) & surnames
        if hit:
            offenders.append((path, sorted(hit)))
    assert not offenders, offenders


def test_ac34_place_descriptions_have_no_evidence_or_count_terms():
    for ref, d in _all_place_descriptions():
        n = norm(d)
        assert not EVIDENCE_TERMS_RE.search(n), (ref, d)
        assert not re.search(r"\d", n), (ref, d)


def test_ac34_place_descriptions_have_no_method_or_motive_keywords():
    keywords = {
        norm(k).strip()
        for item in (*cat.METHODS, *cat.MOTIVES)
        for k in item.keywords
        if k.strip()
    }
    for ref, d in _all_place_descriptions():
        n = norm(d)
        for k in keywords:
            assert not re.search(rf"\b{re.escape(k)}\b", n), (ref, k)


# --- Descripciones de lugar sin referencias a otros lugares (N-5) ---------------

_CONTROL_PLACE = "Sala de Exhibición"
_CONTROL_PLACE_NORM = "sala de exhibicion"
_CONTROL_OTHER_PLACE = "Muelle Trasero"


def _referenced_place_names(text: str, own_name: str, place_names: tuple[str, ...]) -> list[str]:
    """Normalized place names (other than `own_name`) that appear in `text` as whole phrases."""
    normalized_text = normalize_text(text)
    own = normalize_text(own_name)
    found = []
    for name in place_names:
        candidate = normalize_text(name)
        if candidate == own:
            continue
        if re.search(rf"\b{re.escape(candidate)}\b", normalized_text):
            found.append(candidate)
    return found


def test_n5_detector_finds_full_place_name_ignoring_case_and_accents():
    text = "Lleva desde la SALA DE EXHIBICIÓN hasta el fondo."
    found = _referenced_place_names(text, _CONTROL_OTHER_PLACE, (_CONTROL_PLACE,))
    assert found == [_CONTROL_PLACE_NORM]


def test_n5_detector_ignores_loose_words_of_a_place_name():
    text = "Una sala amplia con vitrinas y una exhibicion de cuadros."
    assert _referenced_place_names(text, _CONTROL_OTHER_PLACE, (_CONTROL_PLACE,)) == []


def test_n5_detector_ignores_the_places_own_name():
    text = f"La {_CONTROL_PLACE} es amplia."
    assert _referenced_place_names(text, _CONTROL_PLACE, (_CONTROL_PLACE,)) == []


def test_n5_detector_requires_word_boundaries():
    text = "Pasa por la ultrasala de exhibicion y por las salas de exhibicion."
    assert _referenced_place_names(text, _CONTROL_OTHER_PLACE, (_CONTROL_PLACE,)) == []


def test_n5_place_descriptions_do_not_mention_other_catalog_places():
    place_names = tuple(p.name for s in cat.SCENARIOS for p in s.places)
    offenders = []
    for s in cat.SCENARIOS:
        for p in s.places:
            found = _referenced_place_names(p.base_description, p.name, place_names)
            if found:
                offenders.append(f"escenario={s.id} lugar={p.name!r} menciona={found}")
    assert not offenders, offenders


# --- Inmutabilidad -------------------------------------------------------------


def test_catalog_is_immutable_no_mutable_containers_exposed():
    constants = _public_constants()
    assert constants, "el catalogo no expone constantes publicas"
    offenders = []
    for name, value in constants.items():
        offenders.extend(_find_mutable(value, name))
    assert not offenders, offenders


def test_catalog_dataclasses_reject_attribute_assignment():
    sample = [
        cat.SCENARIOS[0],
        cat.SCENARIOS[0].objects[0],
        cat.SCENARIOS[0].places[0],
        cat.METHODS[0],
        cat.MOTIVES[0],
        cat.EVIDENCE_TEMPLATES[0],
    ]
    for obj in sample:
        field_name = dataclasses.fields(obj)[0].name
        with pytest.raises(dataclasses.FrozenInstanceError):
            setattr(obj, field_name, "x")


def test_collections_are_tuples():
    assert isinstance(cat.SCENARIOS, tuple)
    assert isinstance(cat.PERSON_NAMES, tuple)
    assert isinstance(cat.METHODS, tuple)
    assert isinstance(cat.MOTIVES, tuple)
    assert isinstance(cat.EVIDENCE_TEMPLATES, tuple)


# --- Espacio combinatorio (informativo) ----------------------------------------


def test_estimate_combinatorial_space_is_positive_int_and_printed():
    space = cat.estimate_combinatorial_space()
    assert isinstance(space, int)
    assert not isinstance(space, bool)
    assert space > 0
    print(f"\n[T2] catalog={cat.CATALOG_VERSION} estimate_combinatorial_space={space}")


def test_estimate_combinatorial_space_is_deterministic():
    first = cat.estimate_combinatorial_space()
    second = cat.estimate_combinatorial_space()
    assert first == second


def test_estimate_combinatorial_space_matches_known_value_for_easy_v1():
    """Valor conocido para easy-v1; revisar solo si cambia la version de catalogo."""
    assert cat.estimate_combinatorial_space() == 1168347608064000
