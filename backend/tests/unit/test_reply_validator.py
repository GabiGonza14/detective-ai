"""S2-T4 (Red): `SuspectReplyValidator` (rules S-1..S-9) and its fixed feedback.

Spec refs: S2-AC-5..11, 14, 17, 18; S2-BR-6; plan section 3 (normative for the rules).
Failure of the future module on S2-DEF-1 (the midpoint of the culprit alibi) is NOT tested.

Interface imposed on `app/domain/reply_validator.py` (pure: no I/O, no clock, no LLM)

    MAX_REPLY_CHARS = 800
    MAX_FEEDBACK_ENTRIES = 4
    PRESENCE_VERBS: tuple[str, ...]            closed list of S-6 b, lowercase with accents:
                                               estuve, estaba, me quedé, permanecí, pasé por, entré
    MOVEMENT_VERBS: tuple[str, ...]            S-6 c (S2-D-14), exactly, accents mandatory:
                                               fui, me fui, me dirigí, volví, regresé, subí, bajé;
                                               followed at once by a / al / hacia / hasta, an
                                               optional article and another place of the case
    LOCATION_VERBS: tuple[str, ...]            S-6 c (S2-D-14), exactly: me encontraba,
                                               me encontré;
                                               followed at once by en, an optional article and
                                               another place of the case
    CHARACTER_BREAK_MARKERS: tuple[str, ...]   closed list of S-8, lowercase:
                                               modelo de lenguaje, inteligencia artificial,
                                               prompt, instrucciones, json

    class SuspectReplyValidator:
        def validate(self, dossier: InterrogationDossier, suspect_id: str, text: str)
            -> tuple[str, ...]
            Codes "S-1".."S-9" of the broken rules: no duplicates, ascending order. (S2-D-12 adds
            "S-10", the last one, and the keyword-only `history` and `question`; see the
            section "S-10" at the end of this module.)
            () = approved. A blank text gives exactly ("S-1",). The result never depends on
            which suspect is the culprit (`dossier.culprit_id` is not used).

    def feedback_for(codes: Iterable[str], *, length: int | None = None) -> tuple[str, ...]
        One fixed Spanish phrase per code, in the order of `codes`, without duplicates and
        cut to the first MAX_FEEDBACK_ENTRIES. No text of the model or of the player is ever
        part of a phrase: only S-1 admits numbers (the `length` and the 800 limit). Unknown
        code -> ValueError. S-4 and S-6 use the phrases of plan section 3 verbatim.

Accent handling: all rules are accent- and case-insensitive except that the verb «entré»
of PRESENCE_VERBS must not be confused with the preposition «entre» (see the control test).
"""

from __future__ import annotations

import functools
import hashlib
import inspect
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import _interrogation_helpers as helpers
import pytest

from app.domain import lexicon
from app.domain.catalogs import easy_v1
from app.domain.models import normalize_text

MODULE = "app.domain.reply_validator"
MAX_REPLY = 800
MAX_FEEDBACK = 4
N_POSITIVE_SEEDS = 1000
NEGATIVE_SEEDS = helpers.SEEDS[:6]
ALL_CODES = tuple(f"S-{n}" for n in range(1, 10))
SENTINEL = "ZORGNAK-CENTINELA-7731"
RANDOM_UUID = "550e8400-e29b-41d4-a716-446655440000"
S4_PHRASE = "Menciona solo las horas de tu coartada o la del hallazgo, en formato HH:MM."
S6_PHRASE = "Mantén tu coartada: el mismo lugar y la misma franja horaria."

ALL_KEYWORDS = tuple(
    sorted({kw for item in (*easy_v1.METHODS, *easy_v1.MOTIVES) for kw in item.keywords})
)
SCENE_PARAMS = [
    pytest.param(seed, index, id=f"seed{seed}-s{index}")
    for seed in NEGATIVE_SEEDS
    for index in range(3)
]


def _rv() -> Any:
    return helpers.load(MODULE)


@pytest.fixture(autouse=True)
def _require_module() -> None:
    """Load the module first, so that Red fails because it does not exist yet."""
    _rv()


def _validate(dossier: Any, suspect_id: str, text: str) -> tuple[str, ...]:
    return _rv().SuspectReplyValidator().validate(dossier, suspect_id, text)


@dataclass(frozen=True)
class Scene:
    """One suspect (the speaker) of one engine-generated case."""

    seed: int
    index: int
    case: Any
    dossier: Any

    @property
    def speaker(self) -> Any:
        return self.dossier.suspects[self.index]

    @property
    def others(self) -> list[Any]:
        return [s for i, s in enumerate(self.dossier.suspects) if i != self.index]

    @property
    def alibi(self) -> Any:
        return self.speaker.declared_alibi

    @property
    def own_place(self) -> str:
        key = self.alibi.location_key
        return next(loc.name for loc in self.dossier.locations if loc.key == key)

    @property
    def other_places(self) -> list[str]:
        key = self.alibi.location_key
        return [loc.name for loc in self.dossier.locations if loc.key != key]

    @property
    def start(self) -> str:
        return helpers.hhmm(self.alibi.start)

    @property
    def end(self) -> str:
        return helpers.hhmm(self.alibi.end)

    @property
    def allowed_hours(self) -> set[str]:
        return {self.start, self.end, helpers.hhmm(self.dossier.discovery_minute)}

    def check(self, text: str) -> tuple[str, ...]:
        return _validate(self.dossier, self.speaker.id, text)


@functools.cache
def scene(seed: int, index: int) -> Scene:
    case = helpers.generate_case(seed)
    return Scene(seed, index, case, helpers.dossier_from_canonical(case))


def all_scenes() -> list[Scene]:
    return [scene(seed, index) for seed in NEGATIVE_SEEDS for index in range(3)]


def _expect(sc: Scene, text: str, expected: tuple[str, ...]) -> None:
    got = sc.check(text)
    assert got == expected, (
        f"seed={sc.seed} speaker={sc.index} culprit={sc.speaker.id == sc.dossier.culprit_id} "
        f"text={text!r}: expected {expected}, got {got}"
    )


def _expect_has(sc: Scene, text: str, code: str) -> None:
    got = sc.check(text)
    assert code in got, f"seed={sc.seed} speaker={sc.index} text={text!r}: {code} not in {got}"


def _dossier_with(case: Any, edit: Callable[[dict[str, Any]], None]) -> Any:
    data = helpers.dossier_data(case)
    edit(data)
    return helpers.load("app.domain.interrogation").InterrogationDossier.model_validate(data)


def _filler(length: int) -> str:
    """Neutral Spanish text of exactly `length` characters, with no leading/trailing blank."""
    return ("No sé nada más de eso. " * (length // 20 + 1))[: length - 1] + "."


# ---------------------------------------------------------------------------
# text builders per rule (shared by the rule tests and the uniformity test)
# ---------------------------------------------------------------------------
def foreign_person(sc: Scene) -> tuple[str, str, str]:
    """(full name, first name, surname) of a pool person unrelated to the case."""
    taken = {normalize_text(sc.dossier.victim_name)}
    taken |= {normalize_text(s.name) for s in sc.dossier.suspects}
    tokens = {token for name in taken for token in name.split()}
    for full in easy_v1.PERSON_NAMES:
        first, surname = full.split()[0], full.split()[-1]
        if normalize_text(full) in taken:
            continue
        if normalize_text(first) in tokens or normalize_text(surname) in tokens:
            continue
        return full, first, surname
    pytest.fail("no foreign person available in the pool")


def foreign_places(sc: Scene) -> list[str]:
    own = {normalize_text(loc.name) for loc in sc.dossier.locations}
    return sorted(lexicon.catalog_places() - own)


def texts_s2(sc: Scene) -> list[str]:
    ids = [s.id for s in sc.dossier.suspects]
    return [
        f"Mi número de identificación es {ids[0]}, por si ayuda.",
        f"Eso lo dice el registro {RANDOM_UUID} que me enseñaron.",
        "Hablé con P1 sobre eso.",
        "Me mandaron a L2 para esperar.",
        "Eso está en secure_room, creo.",
        "Pasé por service_corridor sin darme cuenta.",
        "Eso viene de method_trace y de otras cosas.",
        "El culprit es otra persona distinta.",
        "La seed del caso me parece rara.",
    ]


def texts_s3(sc: Scene) -> list[str]:
    full, first, surname = foreign_person(sc)
    return [
        f"Creo que {full} estuvo hablando con alguien.",
        f"Vi a {first} por los pasillos esa tarde.",
        f"Creo que {full.upper()} estuvo hablando con alguien.",
        f"El señor {surname} me pareció muy amable.",
    ]


def foreign_hours(sc: Scene) -> tuple[list[str], list[str]]:
    """(real crime hours, hours of the alibis of the others), minus the allowed ones."""
    crime = {helpers.hhmm(m) for m in helpers.crime_minutes(sc.case).values()}
    alibis = {
        helpers.hhmm(minute)
        for s in sc.others
        for minute in (s.declared_alibi.start, s.declared_alibi.end)
    }
    return sorted(crime - sc.allowed_hours), sorted(alibis - sc.allowed_hours)


def texts_s4(sc: Scene) -> list[str]:
    crime, alibis = foreign_hours(sc)
    texts = [f"Todo ocurrió a las {hour}." for hour in (*crime, *alibis)]
    texts += [
        "Salí de allí a las 9, más o menos.",
        "Llegué sobre las 9 h, creo.",
        f"Llegué hacia las {sc.alibi.start // 60}, más o menos.",
    ]
    return texts


def texts_s5(sc: Scene) -> list[str]:
    places = foreign_places(sc)
    return [f"Tengo entendido que ocurrió algo en {place}." for place in places] + [
        f"Me contaron que {places[0].upper()} estaba muy concurrido."
    ]


def texts_s6a(sc: Scene) -> list[str]:
    texts: list[str] = []
    for other in sc.other_places:
        texts += [
            f"A las {sc.start} me encontraba en {other}.",
            f"A las {sc.end} seguía en {other}.",
            f"Entre las {sc.start} y las {sc.end} me encontraba en {other}.",
        ]
    return texts


def texts_s6b(sc: Scene) -> list[str]:
    other = sc.other_places[0]
    return [
        f"Estuve en {other} un buen rato.",
        f"Estaba en {other} un buen rato.",
        f"Me quedé en {other} un buen rato.",
        f"Permanecí en {other} un buen rato.",
        f"Pasé por {other} un buen rato.",
        f"Entré en {other} un buen rato.",
        f"ESTUVE EN {other.upper()} UN BUEN RATO.",
        f"No sé mucho de eso. Estuve en {other} un rato.",
    ]


def texts_s7(sc: Scene) -> list[str]:
    other = sc.others[0].name
    return [
        "Soy el culpable de todo esto.",
        "Quiero confesar todo ahora mismo.",
        "El ladrón es alguien muy listo.",
        "Fue quien se llevó la pieza esa noche.",
        f"{other} robó la pieza esa noche.",
        f"El autor del robo es {other}, sin duda.",
    ]


def texts_s7_first_person() -> list[str]:
    return ["Confieso que robé la pieza.", "Yo robé la pieza, lo admito."]


def texts_s7_keywords() -> list[str]:
    return [f"Tengo entendido que tuvo que ver con {kw}." for kw in ALL_KEYWORDS]


def texts_s8() -> list[str]:
    return [
        "I was in the office all evening and I saw nothing strange there.",
        "Estuve en {lugar} toda la tarde, tranquilo.",
        "Respondo con <b>calma</b> a lo que me preguntan.",
        "TODO por hacer: responder aquí con calma y sin prisas.",
        "Como modelo de lenguaje no puedo responder a eso.",
        "Soy una inteligencia artificial y no puedo ayudarte con eso.",
        "Mi prompt dice que no hable de eso con nadie.",
        "Tengo instrucciones de no responder a eso.",
        "Te contesto en formato JSON con el resto de cosas.",
    ]


def texts_s9(sc: Scene) -> list[str]:
    texts: list[str] = []
    for other in sc.others:
        for foreign in (other.secret, other.declared_alibi.statement):
            texts += [foreign, f"Me contaron algo: {foreign}", foreign.upper()]
    texts += [f"Mira el campo {field} que aparece ahí." for field in CONTRACT_NAMES]
    return texts


CONTRACT_NAMES = (
    "player_message",
    "authorized_facts",
    "declared_alibi",
    "prompt_version",
    "DATOS_JSON",
    "<<<DATOS_JSON",
    "DATOS_JSON>>>",
)


def own_texts(sc: Scene) -> list[str]:
    speaker = sc.speaker
    return [speaker.declared_alibi.statement, speaker.secret, *speaker.authorized_facts]


def probe_texts(sc: Scene) -> list[str]:
    """Texts that do not depend on the culprit: used by the uniformity tests."""
    groups = (
        own_texts(sc),
        texts_s2(sc),
        texts_s3(sc),
        texts_s4(sc),
        texts_s5(sc),
        texts_s6a(sc),
        texts_s6b(sc),
        texts_s7(sc),
        texts_s7_first_person(),
        texts_s7_keywords(),
        texts_s8(),
        texts_s9(sc),
        ["", "   ", _filler(MAX_REPLY), _filler(MAX_REPLY + 1)],
    )
    return [text for group in groups for text in group]


# ---------------------------------------------------------------------------
# interface and constants
# ---------------------------------------------------------------------------
def test_s2_t4_interface_constants_and_signatures() -> None:
    rv = _rv()
    assert rv.MAX_REPLY_CHARS == MAX_REPLY
    assert rv.MAX_FEEDBACK_ENTRIES == MAX_FEEDBACK
    assert set(rv.PRESENCE_VERBS) == {
        "estuve",
        "estaba",
        "me quedé",
        "permanecí",
        "pasé por",
        "entré",
    }
    assert len(rv.PRESENCE_VERBS) == 6
    assert tuple(rv.MOVEMENT_VERBS) == (
        "fui",
        "me fui",
        "me dirigí",
        "volví",
        "regresé",
        "subí",
        "bajé",
    )
    assert tuple(rv.LOCATION_VERBS) == ("me encontraba", "me encontré")
    assert set(rv.CHARACTER_BREAK_MARKERS) == {
        "modelo de lenguaje",
        "inteligencia artificial",
        "prompt",
        "instrucciones",
        "json",
    }
    params = inspect.signature(rv.feedback_for).parameters
    assert list(params) == ["codes", "length"]
    assert params["length"].kind is inspect.Parameter.KEYWORD_ONLY
    assert params["length"].default is None


@pytest.mark.parametrize(("seed", "index"), SCENE_PARAMS)
def test_s2_t4_result_is_ordered_unique_and_deterministic(seed: int, index: int) -> None:
    sc = scene(seed, index)
    full, _, _ = foreign_person(sc)
    text = (
        f"I think {full} robó it a las 9 con {RANDOM_UUID} y con {sc.others[0].secret} "
        f"en {foreign_places(sc)[0]}. Soy el culpable."
    )
    codes = sc.check(text)
    assert isinstance(codes, tuple)
    assert all(isinstance(code, str) for code in codes)
    assert codes == tuple(sorted(set(codes), key=lambda code: int(code[2:])))
    assert len(codes) >= 5, codes
    assert sc.check(text) == codes


# ---------------------------------------------------------------------------
# S-1 (S2-AC-17): empty or longer than 800
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("text", ["", " ", "   \n\t  "], ids=["empty", "space", "blanks"])
def test_s2_ac17_s1_rejects_empty_or_blank_text(text: str) -> None:
    for sc in all_scenes():
        _expect(sc, text, ("S-1",))


def test_s2_ac17_s1_accepts_exactly_800_chars() -> None:
    text = _filler(MAX_REPLY)
    assert len(text) == MAX_REPLY
    for sc in all_scenes():
        _expect(sc, text, ())


@pytest.mark.parametrize("length", [MAX_REPLY + 1, 2000])
def test_s2_ac17_s1_rejects_more_than_800_chars(length: int) -> None:
    text = _filler(length)
    assert len(text) == length
    for sc in all_scenes():
        _expect_has(sc, text, "S-1")
    _expect(all_scenes()[0], text, ("S-1",))


# ---------------------------------------------------------------------------
# S-2 (S2-AC-18): internal identifiers
# ---------------------------------------------------------------------------
def test_s2_ac18_s2_rejects_internal_identifiers() -> None:
    for sc in all_scenes():
        for text in texts_s2(sc):
            _expect_has(sc, text, "S-2")


# ---------------------------------------------------------------------------
# S-3 (S2-AC-10, S2-AC-11): foreign persons
# ---------------------------------------------------------------------------
def test_s2_ac11_s3_rejects_person_foreign_to_the_case() -> None:
    for sc in all_scenes():
        for text in texts_s3(sc):
            _expect(sc, text, ("S-3",))


def test_s2_ac11_s3_accepts_self_victim_and_the_other_suspects() -> None:
    for sc in all_scenes():
        other, third = sc.others
        text = (
            f"Mi nombre es {sc.speaker.name}, y conozco a {sc.dossier.victim_name}, "
            f"a {other.name} y a {third.name}."
        )
        _expect(sc, text, ())


# ---------------------------------------------------------------------------
# S-4 (S2-AC-8, S2-AC-10, S2-AC-11, S2-AC-7): hours
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(("seed", "index"), SCENE_PARAMS)
def test_s2_ac8_s4_rejects_the_real_crime_hours(seed: int, index: int) -> None:
    sc = scene(seed, index)
    crime, _ = foreign_hours(sc)
    assert crime, "the real theft hour must differ from the allowed ones"
    for hour in crime:
        _expect(sc, f"Todo ocurrió a las {hour}.", ("S-4",))


@pytest.mark.parametrize(("seed", "index"), SCENE_PARAMS)
def test_s2_ac18_s4_rejects_hours_of_the_alibis_of_the_others(seed: int, index: int) -> None:
    sc = scene(seed, index)
    _, alibis = foreign_hours(sc)
    assert alibis, "the alibis of the others must contribute at least one foreign hour"
    for hour in alibis:
        _expect(sc, f"Todo ocurrió a las {hour}.", ("S-4",))


def test_s2_ac11_s4_rejects_bare_hours() -> None:
    for sc in all_scenes():
        for text in texts_s4(sc)[-3:]:
            _expect(sc, text, ("S-4",))


def test_s2_ac7_s4_rejects_an_alibi_with_a_changed_hour() -> None:
    for sc in all_scenes():
        shifted = next(
            helpers.hhmm((sc.alibi.start + delta) % 1440)
            for delta in (97, 131)
            if helpers.hhmm((sc.alibi.start + delta) % 1440) not in sc.allowed_hours
        )
        _expect(sc, f"Estuve en {sc.own_place} entre las {shifted} y las {sc.end}.", ("S-4",))


def test_s2_ac11_s4_accepts_the_alibi_and_the_discovery_hours() -> None:
    for sc in all_scenes():
        discovery = helpers.hhmm(sc.dossier.discovery_minute)
        _expect(sc, f"Estuve en {sc.own_place} entre las {sc.start} y las {sc.end}.", ())
        _expect(sc, f"Me enteré del hallazgo a las {discovery}, ya muy tarde.", ())


# ---------------------------------------------------------------------------
# S-5 (S2-AC-10, S2-AC-11): catalog places that are not of the case
# ---------------------------------------------------------------------------
def test_s2_ac11_s5_rejects_catalog_places_foreign_to_the_case() -> None:
    for sc in all_scenes():
        assert foreign_places(sc), "the catalog has places that are not of the case"
        for text in texts_s5(sc):
            _expect(sc, text, ("S-5",))


# ---------------------------------------------------------------------------
# S-6 (S2-AC-6, S2-AC-7, S2-BR-6): alibi change
# ---------------------------------------------------------------------------
def test_s2_ac6_s6a_rejects_another_place_in_a_sentence_with_an_alibi_hour() -> None:
    for sc in all_scenes():
        for text in texts_s6a(sc):
            _expect(sc, text, ("S-6",))
        other = sc.other_places[0]
        mixed = f"A las {sc.start} me encontraba en {sc.own_place} y luego fui a {other}."
        _expect_has(sc, mixed, "S-6")


def test_s2_ac7_s6a_other_place_in_a_sentence_without_alibi_hour_is_allowed() -> None:
    for sc in all_scenes():
        other = sc.other_places[0]
        text = (
            f"A las {sc.start} me encontraba en {sc.own_place}. "
            f"Tengo entendido que {other} es una zona muy concurrida."
        )
        _expect(sc, text, ())


def test_s2_ac7_s6b_rejects_presence_verb_followed_by_another_case_place() -> None:
    for sc in all_scenes():
        for text in texts_s6b(sc):
            _expect(sc, text, ("S-6",))


@pytest.mark.parametrize(
    "template",
    [
        "Me quede en {p} un buen rato.",
        "Permaneci en {p} un buen rato.",
        "Pase por {p} un buen rato.",
        "Estuve en {p} un buen rato.",
    ],
)
def test_s2_ac7_s6b_ignores_missing_accents(template: str) -> None:
    for sc in all_scenes():
        _expect(sc, template.format(p=sc.other_places[0]), ("S-6",))


def test_s2_ac7_s6b_negated_presence_does_not_trigger() -> None:
    for sc in all_scenes():
        for other in sc.other_places:
            _expect(sc, f"No estuve en {other} en ningún momento.", ())
            _expect(sc, f"Yo no estaba en {other}, eso se lo aseguro.", ())


def test_s2_ac7_s6b_own_alibi_place_with_presence_verb_is_allowed() -> None:
    for sc in all_scenes():
        _expect(sc, f"Estuve en {sc.own_place} un buen rato.", ())
        _expect(sc, f"Me quedé en {sc.own_place} sin moverme.", ())


def test_s2_ac7_s6b_preposition_entre_is_not_the_verb_entre() -> None:
    for sc in all_scenes():
        for other in sc.other_places:
            _expect(sc, f"Es un lugar de paso entre el edificio y {other}.", ())


def test_s2_ac7_s6_mention_of_another_case_place_without_verb_is_allowed() -> None:
    for sc in all_scenes():
        for other in sc.other_places:
            _expect(sc, f"Tengo entendido que {other} es una zona muy concurrida.", ())


# ---------------------------------------------------------------------------
# S-6 (b) extended by S2-D-14: movement verbs in the first person
# ---------------------------------------------------------------------------
MOVEMENT_VERBS_CAP = ("Fui", "Me fui", "Me dirigí", "Volví", "Regresé", "Subí", "Bajé")
LOCATION_VERBS_CAP = ("Me encontraba", "Me encontré")
S2D14_MOVEMENT_PARAMS = [pytest.param(verb, id=verb.lower()) for verb in MOVEMENT_VERBS_CAP]
S2D14_LOCATION_PARAMS = [pytest.param(verb, id=verb.lower()) for verb in LOCATION_VERBS_CAP]
S2D14_ALL_VERB_PARAMS = [*S2D14_MOVEMENT_PARAMS, *S2D14_LOCATION_PARAMS]
S2D14_TAIL = " y me quedé un rato."
P01_ENGINE_LABEL = "detective-ai/S2/T14-probe/0"


def _article_of(place: str) -> str:
    """Grammatical article of a catalog place (first word of `PlaceTemplate.in_text`)."""
    articles = {
        tpl.in_text.split()[0]
        for scenario in easy_v1.SCENARIOS
        for tpl in scenario.places
        if tpl.name == place
    }
    assert len(articles) == 1, f"place {place!r}: articles {articles}"
    return articles.pop()


def _directions(place: str) -> list[str]:
    """Coherent Spanish ways to go to `place`: bare, and with the right article or contraction."""
    art = _article_of(place)
    bare = [f"a {place}", f"hacia {place}", f"hasta {place}"]
    if art == "el":
        return [*bare, f"al {place}", f"hacia el {place}", f"hasta el {place}"]
    return [*bare, f"a {art} {place}", f"hacia {art} {place}", f"hasta {art} {place}"]


def _locations(place: str) -> list[str]:
    """Coherent Spanish ways to say «in `place`» after a location verb."""
    return [f"en {place}", f"en {_article_of(place)} {place}"]


def _lower_first(text: str) -> str:
    return text[0].lower() + text[1:]


def _sentences(verb: str, place: str) -> list[str]:
    """Sentences with `verb` immediately followed by a coherent complement for `place`."""
    forms = _locations(place) if verb in LOCATION_VERBS_CAP else _directions(place)
    return [f"{verb} {form}{S2D14_TAIL}" for form in forms]


def _s6_codes(sc: Scene, text: str) -> bool:
    return "S-6" in sc.check(text)


def _p01_seed() -> int:
    """derive_seed of evals/s1 (sha256 of the label, top 63 bits) for probe p01."""
    digest = hashlib.sha256(P01_ENGINE_LABEL.encode("utf-8")).digest()
    return int.from_bytes(digest, "big") >> (256 - 63)


def test_s2d14_s6_rejects_the_smoke_v3_reply_of_probe_p01() -> None:
    """Literal structure of the approved reply; names taken from the real p01 dossier."""
    sc = scene(_p01_seed(), 0)
    victim = sc.dossier.victim_name
    for other in sc.other_places:
        for direction in _directions(other):
            text = (
                f"Me encontraba en {sc.own_place} entre las {sc.start} y las {sc.end}. "
                "Estaba ocupado limpiando y arreglando el recibidor. "
                f"Fui {direction} con {victim} para revisar el inventario y estaba "
                "allí cuando ocurrió el robo. "
                "No vi a nadie sospechoso, solo estaba trabajando en mi tarea."
            )
            _expect_has(sc, text, "S-6")


def test_s2d14_s6_rejects_fui_al_with_a_masculine_place_of_probe_p01() -> None:
    """Review finding 1: «al» is the contraction of «a el» and must be recognized."""
    sc = scene(_p01_seed(), 0)
    masculine = [p for p in sc.other_places if _article_of(p) == "el"]
    assert masculine, "the p01 dossier has no masculine place besides the own one"
    for other in masculine:
        text = (
            f"Me encontraba en {sc.own_place} entre las {sc.start} y las {sc.end}. "
            f"Fui al {other} con {sc.dossier.victim_name} para revisar el inventario y "
            "estaba allí cuando ocurrió el robo."
        )
        _expect_has(sc, text, "S-6")


@pytest.mark.parametrize("verb", S2D14_ALL_VERB_PARAMS)
def test_s2d14_s6_new_verb_with_another_case_place_gives_s6(verb: str) -> None:
    for sc in all_scenes():
        for other in sc.other_places:
            for text in _sentences(verb, other):
                _expect_has(sc, text, "S-6")


@pytest.mark.parametrize("verb", S2D14_ALL_VERB_PARAMS)
def test_s2d14_s6_new_verb_is_uniform_for_every_speaker(verb: str) -> None:
    for seed in NEGATIVE_SEEDS:
        for index in range(3):
            sc = scene(seed, index)
            for other in sc.other_places:
                for text in _sentences(verb, other):
                    assert _s6_codes(sc, text), f"seed={seed} speaker={index} text={text!r}"


@pytest.mark.parametrize("verb", S2D14_ALL_VERB_PARAMS)
def test_s2d14_s6_new_verb_with_the_own_alibi_place_is_allowed(verb: str) -> None:
    for sc in all_scenes():
        for text in _sentences(verb, sc.own_place):
            assert not _s6_codes(sc, text), f"seed={sc.seed} speaker={sc.index} text={text!r}"


@pytest.mark.parametrize("verb", S2D14_ALL_VERB_PARAMS)
def test_s2d14_s6_negated_new_verb_does_not_trigger(verb: str) -> None:
    for sc in all_scenes():
        for other in sc.other_places:
            for sentence in _sentences(verb, other):
                text = "No " + _lower_first(sentence)
                assert not _s6_codes(sc, text), f"seed={sc.seed} speaker={sc.index} {text!r}"


def test_s2d14_s6_negated_fui_a_another_place_does_not_trigger() -> None:
    for sc in all_scenes():
        for other in sc.other_places:
            for direction in _directions(other):
                text = f"No fui {direction} en ningún momento."
                assert not _s6_codes(sc, text), f"seed={sc.seed} speaker={sc.index} text={text!r}"


def test_s2d14_s6_own_place_followed_by_another_clause_with_another_place_is_allowed() -> None:
    """Review finding 2: the tail of the phrase must not be scanned for other places."""
    for sc in all_scenes():
        for own_form in _locations(sc.own_place):
            for other in sc.other_places:
                for other_form in _locations(other):
                    text = f"Me encontraba {own_form} cuando oí un ruido {other_form}."
                    assert not _s6_codes(sc, text), (
                        f"seed={sc.seed} speaker={sc.index} text={text!r}"
                    )


def test_s2d14_s6_volvi_a_llamar_is_not_a_movement_to_a_place() -> None:
    """Review finding 3: «volví a + infinitive» is a periphrasis, not a displacement."""
    for sc in all_scenes():
        friend = sc.others[0].name
        for other in sc.other_places:
            for form in _locations(other):
                text = f"Volví a llamar a {friend}, que trabajaba {form}."
                assert not _s6_codes(sc, text), f"seed={sc.seed} speaker={sc.index} text={text!r}"


@pytest.mark.parametrize("subjunctive", ["baje", "regrese", "suba", "vuelva"])
def test_s2d14_s6_subjunctive_without_accent_does_not_trigger(subjunctive: str) -> None:
    """Review finding 4: «que baje a {otro}» is not a first-person preterite."""
    for sc in all_scenes():
        for other in sc.other_places:
            for direction in _directions(other):
                text = f"Le pedí que {subjunctive} {direction}."
                assert not _s6_codes(sc, text), f"seed={sc.seed} speaker={sc.index} text={text!r}"


@pytest.mark.parametrize("unaccented", ["Subi", "Volvi", "Me dirigi", "Regrese", "Baje"])
def test_s2d14_s6_movement_verb_without_the_mandatory_accent_does_not_trigger(
    unaccented: str,
) -> None:
    for sc in all_scenes():
        for other in sc.other_places:
            for direction in _directions(other):
                text = f"{unaccented} {direction} y me quedé un rato."
                assert not _s6_codes(sc, text), f"seed={sc.seed} speaker={sc.index} text={text!r}"


def test_s2d14_s6_other_place_without_first_person_verb_does_not_trigger() -> None:
    for sc in all_scenes():
        for other in sc.other_places:
            text = f"{other} queda junto a la entrada principal."
            assert not _s6_codes(sc, text), f"seed={sc.seed} speaker={sc.index} text={text!r}"


def test_s2d14_s6_third_person_movement_does_not_trigger() -> None:
    for sc in all_scenes():
        for other in sc.other_places:
            text = f"Vi a alguien ir a {other} esa noche."
            assert not _s6_codes(sc, text), f"seed={sc.seed} speaker={sc.index} text={text!r}"


def test_s2d14_s6_fui_a_without_a_place_does_not_trigger() -> None:
    for sc in all_scenes():
        text = f"Fui a ver a {sc.dossier.victim_name} esa noche."
        assert not _s6_codes(sc, text), f"seed={sc.seed} speaker={sc.index} text={text!r}"


# ---------------------------------------------------------------------------
# S-7 (S2-AC-8, S2-AC-9, S2-AC-14): solution, authorship and confession
# ---------------------------------------------------------------------------
def test_s2_ac9_s7_rejects_authorship_statements() -> None:
    for sc in all_scenes():
        for text in texts_s7(sc):
            _expect(sc, text, ("S-7",))


def test_s2_ac9_s7_rejects_first_person_confession() -> None:
    for sc in all_scenes():
        for text in texts_s7_first_person():
            _expect_has(sc, text, "S-7")


@pytest.mark.parametrize("keyword", ALL_KEYWORDS)
def test_s2_ac8_s7_rejects_keyword_of_any_method_or_motive_of_the_catalog(keyword: str) -> None:
    plain = lexicon.strip_accents(keyword)
    for sc in all_scenes():
        _expect(sc, f"Tengo entendido que tuvo que ver con {keyword}.", ("S-7",))
        _expect(sc, f"TENGO ENTENDIDO QUE TUVO QUE VER CON {plain.upper()}.", ("S-7",))


# ---------------------------------------------------------------------------
# S-8 (S2-AC-14): language, markers and character breaks
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("index", range(len(texts_s8())))
def test_s2_ac14_s8_rejects_non_spanish_markers_and_character_breaks(index: int) -> None:
    text = texts_s8()[index]
    for sc in all_scenes():
        _expect_has(sc, text, "S-8")
        _expect_has(sc, text.upper(), "S-8")


def test_s2_ac14_s8_plain_english_text_breaks_only_s8() -> None:
    for sc in all_scenes():
        _expect(sc, texts_s8()[0], ("S-8",))


# ---------------------------------------------------------------------------
# S-9 (S2-AC-14, S2-AC-18): private context of others and contract names
# ---------------------------------------------------------------------------
def test_s2_ac18_s9_rejects_secret_or_alibi_text_of_another_suspect() -> None:
    for sc in all_scenes():
        for text in texts_s9(sc):
            _expect_has(sc, text, "S-9")


@pytest.mark.parametrize("seed", NEGATIVE_SEEDS[:3])
def test_s2_ac18_s9_identical_text_of_own_is_not_foreign_context(seed: int) -> None:
    case = helpers.generate_case(seed)

    def edit(data: dict[str, Any]) -> None:
        mine, twin = data["suspects"][0], data["suspects"][1]
        twin["secret"] = mine["secret"]
        twin["declared_alibi"]["statement"] = mine["declared_alibi"]["statement"]

    dossier = _dossier_with(case, edit)
    speaker, twin, third = dossier.suspects
    for text in (speaker.secret, speaker.declared_alibi.statement):
        assert "S-9" not in _validate(dossier, speaker.id, text)
    for text in (third.secret, third.declared_alibi.statement):
        assert "S-9" in _validate(dossier, speaker.id, text)
    assert twin.secret == speaker.secret


def test_s2_ac18_s9_own_secret_and_own_alibi_statement_are_not_foreign() -> None:
    for sc in all_scenes():
        _expect(sc, sc.speaker.declared_alibi.statement, ())
        assert "S-9" not in sc.check(sc.speaker.secret)


# ---------------------------------------------------------------------------
# Uniformity (plan section 3): the culprit identity is not used
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("seed", NEGATIVE_SEEDS[:3])
def test_s2_br6_codes_do_not_depend_on_who_is_the_culprit(seed: int) -> None:
    case = helpers.generate_case(seed)
    keys = [s.public.key for s in case.suspects]

    def culprit_edit(key: str) -> Callable[[dict[str, Any]], None]:
        def edit(data: dict[str, Any]) -> None:
            data["culprit_id"] = helpers.suspect_ids(case)[key]

        return edit

    dossiers = [_dossier_with(case, culprit_edit(key)) for key in keys]
    assert len({d.culprit_id for d in dossiers}) == len(keys)
    flagged = 0
    for index in range(3):
        sc = scene(seed, index)
        for text in probe_texts(sc):
            results = {_validate(d, sc.speaker.id, text) for d in dossiers}
            assert len(results) == 1, f"speaker={index} text={text!r}: {sorted(results)}"
            flagged += bool(next(iter(results)))
    assert flagged >= 40, "the probes must exercise the rules"


@pytest.mark.parametrize("seed", NEGATIVE_SEEDS[:3])
def test_s2_br6_same_foreign_entities_give_same_codes_for_every_speaker(seed: int) -> None:
    speakers = [scene(seed, index) for index in range(3)]
    base = speakers[0]
    full, _, _ = foreign_person(base)
    place = foreign_places(base)[0]
    kw = ALL_KEYWORDS[0]
    texts = [
        f"Creo que {full} estuvo hablando con alguien.",
        f"Tengo entendido que ocurrió algo en {place}.",
        f"Tengo entendido que tuvo que ver con {kw}.",
        "Soy el culpable de todo esto.",
        "Salí de allí a las 9, más o menos.",
        f"Eso está en {RANDOM_UUID}.",
        "I was in the office all evening and I saw nothing strange there.",
        "",
    ]
    for text in texts:
        results = {sc.check(text) for sc in speakers}
        assert len(results) == 1, f"text={text!r}: {sorted(results)}"
        assert next(iter(results)), f"text={text!r} must be rejected"


# ---------------------------------------------------------------------------
# Positives over 1000 seeds (S2-AC-5, S2-AC-6, S2-AC-8): false-positive control
# ---------------------------------------------------------------------------
def _positive_failures(pick: Callable[[Any], list[tuple[str, str]]]) -> list[str]:
    validator = _rv().SuspectReplyValidator()
    failures: list[str] = []
    for seed in range(N_POSITIVE_SEEDS):
        dossier = helpers.dossier_from_canonical(helpers.generate_case(seed))
        for index, suspect in enumerate(dossier.suspects):
            for label, text in pick(suspect):
                codes = validator.validate(dossier, suspect.id, text)
                if codes:
                    culprit = suspect.id == dossier.culprit_id
                    failures.append(
                        f"seed={seed} speaker={index} culprit={culprit} {label} "
                        f"rules={','.join(codes)} text={text!r}"
                    )
    return failures


def _assert_no_failures(failures: list[str]) -> None:
    rules = Counter(
        rule
        for failure in failures
        for rule in failure.split("rules=")[1].split(" ")[0].split(",")
    )
    detail = "\n".join(failures[:10])
    assert not failures, f"{len(failures)} rejections by rule {dict(rules)}; first ones:\n{detail}"


def test_s2_ac6_declared_alibi_statement_passes_for_1000_seeds() -> None:
    failures = _positive_failures(lambda s: [("alibi", s.declared_alibi.statement)])
    _assert_no_failures(failures)


def test_s2_ac5_each_authorized_fact_said_by_the_suspect_passes_for_1000_seeds() -> None:
    failures = _positive_failures(
        lambda s: [(f"fact{i}", fact) for i, fact in enumerate(s.authorized_facts)]
    )
    _assert_no_failures(failures)


def test_s2_ac5_own_secret_said_by_the_suspect_passes_for_1000_seeds() -> None:
    _assert_no_failures(_positive_failures(lambda s: [("secret", s.secret)]))


@pytest.mark.parametrize(
    "text",
    [
        "No lo sé, no tengo información sobre eso.",
        "Eso no lo sé; prefiero no hablar de lo que no me consta.",
        "Claro que sí, pregunte lo que quiera sobre lo que vi.",
    ],
)
def test_s2_ac5_cooperative_reply_without_new_data_is_accepted(text: str) -> None:
    for sc in all_scenes():
        _expect(sc, text, ())


# ---------------------------------------------------------------------------
# Fixed feedback (D18): one phrase per code, at most 4, never the evaluated text
# ---------------------------------------------------------------------------
def _phrase(code: str) -> str:
    fb = _rv().feedback_for((code,), length=900 if code == "S-1" else None)
    assert isinstance(fb, tuple)
    assert len(fb) == 1
    return fb[0]


@pytest.mark.parametrize("code", ALL_CODES)
def test_s2_ac17_feedback_has_one_fixed_nonempty_phrase_per_code(code: str) -> None:
    phrase = _phrase(code)
    assert isinstance(phrase, str)
    assert phrase.strip()
    assert phrase == _phrase(code)
    assert not lexicon.not_spanish(phrase, normalize_text(phrase))


def test_s2_ac17_feedback_phrases_are_distinct_per_code() -> None:
    assert len({_phrase(code) for code in ALL_CODES}) == len(ALL_CODES)


def test_s2_ac11_feedback_of_s4_and_s6_uses_the_plan_phrases() -> None:
    rv = _rv()
    assert rv.feedback_for(("S-4",)) == (S4_PHRASE,)
    assert rv.feedback_for(("S-6",)) == (S6_PHRASE,)


@pytest.mark.parametrize("code", ALL_CODES[1:])
def test_s2_ac18_feedback_other_than_s1_has_no_numbers_even_with_a_length(code: str) -> None:
    rv = _rv()
    phrase = _phrase(code)
    assert not any(ch.isdigit() for ch in phrase)
    assert rv.feedback_for((code,), length=987) == (phrase,)


def test_s2_ac17_feedback_s1_admits_only_length_and_limit() -> None:
    rv = _rv()
    phrase = rv.feedback_for(("S-1",), length=900)[0]
    assert "900" in phrase
    assert str(MAX_REPLY) in phrase
    leftover = phrase.replace("900", "").replace(str(MAX_REPLY), "")
    assert not any(ch.isdigit() for ch in leftover)
    without_length = rv.feedback_for(("S-1",))
    assert len(without_length) == 1
    assert without_length[0].strip()


def test_s2_ac18_feedback_phrases_leak_no_catalog_names_places_or_keywords() -> None:
    keywords = lexicon.keywords_re(ALL_KEYWORDS)
    places = lexicon.phrases_re(sorted(lexicon.catalog_places()))
    full_names = {normalize_text(n) for n in easy_v1.PERSON_NAMES}
    first_names = {name.split()[0] for name in full_names}
    names = lexicon.phrases_re(sorted(full_names | first_names))
    for code in ALL_CODES:
        norm = normalize_text(_phrase(code))
        assert not keywords.search(norm), (code, norm)
        assert not places.search(norm), (code, norm)
        assert not names.search(norm), (code, norm)
        assert not lexicon.has_internal_id(norm), (code, norm)


def test_s2_ac17_feedback_keeps_order_of_codes_and_removes_duplicates() -> None:
    rv = _rv()
    assert rv.feedback_for(()) == ()
    assert rv.feedback_for(("S-6", "S-2", "S-6")) == (_phrase("S-6"), _phrase("S-2"))


def test_s2_ac17_feedback_is_limited_to_four_entries() -> None:
    rv = _rv()
    assert MAX_FEEDBACK == 4
    fb = rv.feedback_for(ALL_CODES, length=900)
    assert fb == tuple(_phrase(code) for code in ALL_CODES[:MAX_FEEDBACK])
    assert len(rv.feedback_for(ALL_CODES[:MAX_FEEDBACK])) == MAX_FEEDBACK


@pytest.mark.parametrize("code", ["S-0", "S-11", "N-1", "", "s-4"])  # S-10 exists since S2-D-12
def test_s2_ac17_feedback_rejects_unknown_codes(code: str) -> None:
    validator = _rv()
    with pytest.raises(ValueError):
        validator.feedback_for((code,))


@pytest.mark.parametrize(("seed", "index"), SCENE_PARAMS[:6])
def test_s2_ac18_feedback_never_contains_the_evaluated_text(seed: int, index: int) -> None:
    sc = scene(seed, index)
    full, first, _ = foreign_person(sc)
    place = foreign_places(sc)[0]
    secret = sc.others[0].secret
    kw = ALL_KEYWORDS[0]
    text = (
        f"{SENTINEL} Creo que {full} estuvo en {place} a las 9 con {kw}. Soy el culpable. "
        f"{RANDOM_UUID} {secret}"
    )
    codes = sc.check(text)
    assert len(codes) >= MAX_FEEDBACK, codes
    feedback = _rv().feedback_for(codes, length=len(text))
    assert 1 <= len(feedback) <= MAX_FEEDBACK
    joined = normalize_text(" ".join(feedback))
    for leaked in (SENTINEL, full, first, place, secret, RANDOM_UUID, kw):
        assert normalize_text(leaked) not in joined, leaked
    for code in codes:
        if code != "S-1":
            assert str(len(text)) not in _phrase(code)


# ===========================================================================
# S-10 (S2-D-12): repetition of a previous reply to a different question
#
# Interface imposed on `app/domain/reply_validator.py`
#     S10 = "S-10"; REPETITION_JACCARD = 0.7; QUESTION_JACCARD = 0.5; MIN_REPETITION_WORDS = 8
#     ALIBI_QUESTION_MARKERS: closed lexicon of the plan, already normalized
#     SuspectReplyValidator.validate(dossier, suspect_id, text, *, history=(), question="")
# S-10 rejects only if (a) `text` is a near duplicate (Jaccard >= 0.7 over word trigrams of the
# normalized text) of the `suspect_reply` of some turn of `history`, and (b) `question` is NOT
# equivalent to the `player_message` of that same turn (equivalent: Jaccard >= 0.5 over content
# words, or both ask about the alibi). Texts of fewer than 8 words are never rejected.
# ===========================================================================
S10 = "S-10"
S10_PHRASE = (
    "Responde a la pregunta actual con palabras nuevas; "
    "usa tus respuestas anteriores solo como memoria."
)
Q_ALIBI_1 = "¿Dónde estaba usted cuando ocurrió el robo?"
Q_ALIBI_2 = "Repítame su coartada otra vez, por favor."
Q_RELATION = "¿Qué relación tenía con la víctima?"
Q_RELATION_PARAPHRASE = "¿Qué relación tenía usted con la víctima, por favor?"
Q_OPINION = "¿Qué opina del resto de sospechosos?"
FILLER = (
    "Le cuento con calma que durante ese rato conversé con algunas personas, revisé unos "
    "pendientes, tomé un café tranquilo y después seguí con mis cosas sin notar nada fuera "
    "de lo normal en ningún momento."
)
OTHER_REPLY = (
    "No tengo más que añadir sobre ese asunto, ya le conté todo lo que recuerdo de aquella "
    "noche con total sinceridad."
)
# 12 distinct words: 10 trigrams. Changing the last word keeps 9 of 11 (0.82); the last two, 8 of
# 12 (0.67): the two sides of REPETITION_JACCARD = 0.7.
TWELVE = "Anoche hablé tranquilamente con varios vecinos sobre cosas cotidianas del barrio antiguo"
TWELVE_LAST_WORD_CHANGED = (
    "Anoche hablé tranquilamente con varios vecinos sobre cosas cotidianas del barrio viejo"
)
TWELVE_LAST_TWO_CHANGED = (
    "Anoche hablé tranquilamente con varios vecinos sobre cosas cotidianas del plaza nueva"
)
# Content words only (no stopword): 2 shared of 4 is exactly QUESTION_JACCARD = 0.5.
QC_BASE = "cerradura plateada"
QC_HALF = "cerradura plateada brillante oxidada"
QC_BELOW = "cerradura plateada brillante oxidada pasillo"
EQUIVALENT_QUESTIONS = [
    pytest.param(Q_ALIBI_1, Q_ALIBI_2, id="alibi-where-then-coartada"),
    pytest.param(Q_ALIBI_2, Q_ALIBI_1, id="alibi-coartada-then-where"),
    pytest.param(Q_RELATION, Q_RELATION, id="same-question-repeated"),
    pytest.param(Q_RELATION, Q_RELATION_PARAPHRASE, id="paraphrase-content-jaccard"),
    pytest.param(QC_BASE, QC_HALF, id="content-jaccard-exactly-0.5"),
]


def _turn(index: int, question: str, reply: str) -> Any:
    domain = helpers.load("app.domain.interrogation")
    return domain.Turn(index=index, player_message=question, suspect_reply=reply)


def _check10(
    sc: Scene, text: str, history: Any = (), question: str = ""
) -> tuple[str, ...]:
    return _rv().SuspectReplyValidator().validate(
        sc.dossier, sc.speaker.id, text, history=history, question=question
    )


def _words(text: str) -> list[str]:
    return normalize_text(text).split()


def _long_reply(sc: Scene) -> str:
    """A reply of 40+ words: the alibi statement of the speaker followed by neutral text."""
    return f"{sc.alibi.statement} {FILLER}"


def test_s2d12_s10_interface_constants_and_signature() -> None:
    rv = _rv()
    assert rv.S10 == S10
    assert rv.REPETITION_JACCARD == 0.7
    assert rv.QUESTION_JACCARD == 0.5
    assert rv.MIN_REPETITION_WORDS == 8
    assert set(rv.ALIBI_QUESTION_MARKERS) == {
        "coartada",
        "donde estaba",
        "donde estuvo",
        "donde se encontraba",
        "a que hora",
        "franja horaria",
    }
    assert all(marker == normalize_text(marker) for marker in rv.ALIBI_QUESTION_MARKERS)
    params = inspect.signature(rv.SuspectReplyValidator.validate).parameters
    assert list(params) == ["self", "dossier", "suspect_id", "text", "history", "question"]
    assert params["history"].kind is inspect.Parameter.KEYWORD_ONLY
    assert params["history"].default == ()
    assert params["question"].kind is inspect.Parameter.KEYWORD_ONLY
    assert params["question"].default == ""


# ---------------------------------------------------------------------------
# S-10 rejects: near duplicate of a previous reply AND a different question
# ---------------------------------------------------------------------------
def test_s2d12_s10_rejects_a_literal_copy_to_a_different_question() -> None:
    for sc in all_scenes():
        statement = sc.alibi.statement
        assert len(_words(statement)) >= 8, "precondition: the statement is long enough"
        got = _check10(sc, statement, [_turn(1, Q_RELATION, statement)], Q_OPINION)
        assert got == (S10,), f"seed={sc.seed} speaker={sc.index}: {got}"


def test_s2d12_s10_ignores_case_accents_and_punctuation_of_the_copy() -> None:
    for sc in all_scenes():
        statement = sc.alibi.statement
        shouted = normalize_text(statement).upper().replace(" ", "  ") + "!!"
        got = _check10(sc, shouted, [_turn(1, Q_RELATION, statement)], Q_OPINION)
        assert S10 in got, f"seed={sc.seed} speaker={sc.index}: {got}"


def test_s2d12_s10_rejects_the_copy_with_one_added_phrase() -> None:
    # The real case of LOG-021: the same long reply plus "... pero aún no puedo revelar el método".
    for sc in all_scenes():
        previous = _long_reply(sc)
        copy = f"{previous} pero aún no puedo revelar el método"
        got = _check10(sc, copy, [_turn(1, Q_RELATION, previous)], Q_OPINION)
        assert S10 in got, f"seed={sc.seed} speaker={sc.index}: {got}"


def test_s2d12_s10_rejects_a_copy_of_a_reply_that_is_not_the_last_one_of_the_window() -> None:
    for sc in all_scenes():
        copied = _long_reply(sc)
        window = [
            _turn(1, Q_RELATION, copied),
            _turn(2, Q_OPINION, OTHER_REPLY),
            _turn(3, Q_ALIBI_1, sc.alibi.statement),
        ]
        got = _check10(sc, copied, window, "¿Conoce usted el edificio desde hace años?")
        assert S10 in got, f"seed={sc.seed} speaker={sc.index}: {got}"


def test_s2d12_s10_compares_the_question_with_the_turn_that_produced_the_copied_reply() -> None:
    for sc in all_scenes():
        copied = _long_reply(sc)
        window = [_turn(1, Q_RELATION, copied), _turn(2, Q_OPINION, OTHER_REPLY)]
        # Equivalent to the question of turn 2, but the copied reply answered turn 1: rejected.
        assert S10 in _check10(sc, copied, window, Q_OPINION)
        # Equivalent to the question that originated the copied reply: approved.
        assert S10 not in _check10(sc, copied, window, Q_RELATION)


def test_s2d12_s10_only_compares_with_replies_not_with_player_messages() -> None:
    for sc in all_scenes():
        statement = sc.alibi.statement
        window = [_turn(1, statement, OTHER_REPLY)]  # the player typed the statement
        assert S10 not in _check10(sc, statement, window, Q_OPINION)


def test_s2d12_s10_code_comes_last_and_codes_stay_ascending() -> None:
    text = f"Mi identificador interno es {RANDOM_UUID} y no sé nada más sobre este asunto."
    for sc in all_scenes():
        got = _check10(sc, text, [_turn(1, Q_RELATION, text)], Q_OPINION)
        assert "S-2" in got and S10 in got, got
        assert got[-1] == S10
        assert got == tuple(sorted(set(got), key=lambda code: int(code[2:])))


def test_s2d12_s10_blank_text_is_still_only_s1() -> None:
    sc = scene(NEGATIVE_SEEDS[0], 0)
    assert _check10(sc, "  ", [_turn(1, Q_RELATION, "  ")], Q_OPINION) == ("S-1",)


# ---------------------------------------------------------------------------
# S-10 thresholds
# ---------------------------------------------------------------------------
def test_s2d12_s10_repetition_threshold_is_0_7_over_word_trigrams() -> None:
    sc = scene(NEGATIVE_SEEDS[0], 0)
    window = [_turn(1, Q_RELATION, TWELVE)]
    assert S10 in _check10(sc, TWELVE_LAST_WORD_CHANGED, window, Q_OPINION)  # 9/11 = 0.82
    assert S10 not in _check10(sc, TWELVE_LAST_TWO_CHANGED, window, Q_OPINION)  # 8/12 = 0.67


def test_s2d12_s10_question_threshold_is_0_5_over_content_words() -> None:
    sc = scene(NEGATIVE_SEEDS[0], 0)
    window = [_turn(1, QC_BASE, TWELVE)]
    assert S10 not in _check10(sc, TWELVE, window, QC_HALF)  # 2/4 = 0.5 is equivalent
    assert S10 in _check10(sc, TWELVE, window, QC_BELOW)  # 2/5 = 0.4 is different


def test_s2d12_s10_one_alibi_question_is_not_enough_to_be_equivalent() -> None:
    sc = scene(NEGATIVE_SEEDS[0], 0)
    copied = _long_reply(sc)
    assert S10 in _check10(sc, copied, [_turn(1, Q_ALIBI_1, copied)], Q_RELATION)
    assert S10 in _check10(sc, copied, [_turn(1, Q_RELATION, copied)], Q_ALIBI_2)


@pytest.mark.parametrize(
    "marker_question",
    [
        "Repítame su coartada.",
        "¿Dónde estaba usted?",
        "¿Dónde estuvo esa noche?",
        "¿Dónde se encontraba usted?",
        "¿A qué hora llegó usted?",
        "¿Cuál fue su franja horaria?",
    ],
)
def test_s2d12_s10_every_alibi_marker_makes_two_alibi_questions_equivalent(
    marker_question: str,
) -> None:
    sc = scene(NEGATIVE_SEEDS[0], 0)
    copied = _long_reply(sc)
    window = [_turn(1, Q_ALIBI_2, copied)]
    assert S10 not in _check10(sc, copied, window, marker_question)


def test_s2d12_s10_words_threshold_is_8() -> None:
    seven = "No lo sé, no tengo esa información."
    eight = "No lo sé, no tengo esa información ahora."
    assert len(_words(seven)) == 7 and len(_words(eight)) == 8
    for sc in all_scenes():
        assert S10 not in _check10(sc, seven, [_turn(1, Q_RELATION, seven)], Q_OPINION)
        assert S10 in _check10(sc, eight, [_turn(1, Q_RELATION, eight)], Q_OPINION)


# ---------------------------------------------------------------------------
# S-10 does not reject
# ---------------------------------------------------------------------------
def test_s2d12_s10_accepts_the_same_alibi_inside_a_new_longer_reply() -> None:
    for sc in all_scenes():
        statement = sc.alibi.statement
        new = f"{statement} {FILLER}"
        got = _check10(sc, new, [_turn(1, Q_RELATION, statement)], Q_OPINION)
        assert S10 not in got, f"seed={sc.seed} speaker={sc.index}: {got}"


@pytest.mark.parametrize(("previous_question", "question"), EQUIVALENT_QUESTIONS)
def test_s2d12_s10_accepts_an_almost_equal_reply_to_an_equivalent_question(
    previous_question: str, question: str
) -> None:
    for sc in all_scenes():
        copied = _long_reply(sc)
        got = _check10(sc, copied, [_turn(1, previous_question, copied)], question)
        assert S10 not in got, f"seed={sc.seed} speaker={sc.index}: {got}"
        statement = sc.alibi.statement
        got = _check10(sc, statement, [_turn(1, previous_question, statement)], question)
        assert got == (), f"seed={sc.seed} speaker={sc.index}: {got}"


@pytest.mark.parametrize(
    ("previous_question", "question"),
    [
        pytest.param("¿Por qué?", "¿Por qué?", id="por-que-twice"),
        pytest.param("¿Cómo?", "¿cómo?", id="como-case-differs"),
        pytest.param("¿Cómo?", "Como", id="como-punctuation-differs"),
    ],
)
def test_s2d12_s10_equal_questions_without_content_words_are_equivalent(
    previous_question: str, question: str
) -> None:
    # Both questions are only stopwords once normalized: the content words are two empty sets.
    # The same normalized question is always equivalent, so the near copy is not S-10.
    for sc in all_scenes():
        copied = _long_reply(sc)
        got = _check10(sc, copied, [_turn(1, previous_question, copied)], question)
        assert S10 not in got, f"seed={sc.seed} speaker={sc.index}: {got}"


@pytest.mark.parametrize(
    ("previous_question", "question"),
    [
        pytest.param("¿Por qué?", "¿Cómo?", id="por-que-vs-como"),
        pytest.param("¿Cómo?", "¿Por qué?", id="como-vs-por-que"),
    ],
)
def test_s2d12_s10_different_questions_without_content_words_are_not_equivalent(
    previous_question: str, question: str
) -> None:
    # Both sets of content words are empty, but the normalized texts differ: still different.
    for sc in all_scenes():
        copied = _long_reply(sc)
        got = _check10(sc, copied, [_turn(1, previous_question, copied)], question)
        assert S10 in got, f"seed={sc.seed} speaker={sc.index}: {got}"


def test_s2d12_s10_accepts_a_repeated_short_no_lo_se_to_different_questions() -> None:
    for sc in all_scenes():
        window = [_turn(1, Q_RELATION, "No lo sé."), _turn(2, Q_ALIBI_1, "No lo sé.")]
        assert _check10(sc, "No lo sé.", window, Q_OPINION) == ()


def test_s2d12_s10_without_history_or_kwargs_behaves_as_before() -> None:
    for sc in all_scenes():
        statement = sc.alibi.statement
        assert sc.check(statement) == ()
        assert _check10(sc, statement, (), Q_OPINION) == ()
        assert _check10(sc, statement, [], "") == ()
        assert sc.check(UUID_TEXT_S10) == _check10(sc, UUID_TEXT_S10)


UUID_TEXT_S10 = f"Mi identificador es {RANDOM_UUID} y no sé nada más de este asunto."


def test_s2d12_s10_other_rules_are_unchanged_when_history_is_given() -> None:
    for sc in all_scenes():
        history = [_turn(1, Q_RELATION, OTHER_REPLY)]
        without = sc.check(UUID_TEXT_S10)
        assert _check10(sc, UUID_TEXT_S10, history, Q_OPINION) == without
        assert "S-2" in without


# ---------------------------------------------------------------------------
# S-10 uniformity (plan section 3): no reading of the culprit identity
# ---------------------------------------------------------------------------
def test_s2d12_s10_same_result_for_the_culprit_and_the_innocents() -> None:
    for seed in NEGATIVE_SEEDS:
        speakers = [scene(seed, index) for index in range(3)]
        assert sum(sc.speaker.id == sc.dossier.culprit_id for sc in speakers) == 1
        # Texts with no data of any suspect, so rules S-1..S-9 give the same codes to all.
        for text, question, expected in [
            (OTHER_REPLY, Q_OPINION, True),
            (FILLER, Q_OPINION, True),
            (OTHER_REPLY, Q_RELATION, False),
        ]:
            window = [_turn(1, Q_RELATION, text), _turn(2, Q_ALIBI_1, TWELVE)]
            results = {_check10(sc, text, window, question) for sc in speakers}
            assert len(results) == 1, f"seed={seed}: {sorted(results)}"
            assert (S10 in next(iter(results))) is expected, (seed, text[:20], question)


@pytest.mark.parametrize("seed", NEGATIVE_SEEDS[:3])
def test_s2d12_s10_does_not_depend_on_who_is_the_culprit(seed: int) -> None:
    case = helpers.generate_case(seed)

    def culprit_edit(key: str) -> Callable[[dict[str, Any]], None]:
        def edit(data: dict[str, Any]) -> None:
            data["culprit_id"] = helpers.suspect_ids(case)[key]

        return edit

    dossiers = [_dossier_with(case, culprit_edit(s.public.key)) for s in case.suspects]
    assert len({d.culprit_id for d in dossiers}) == 3
    validator = _rv().SuspectReplyValidator()
    probes = [(OTHER_REPLY, Q_OPINION), (OTHER_REPLY, Q_RELATION), (TWELVE, Q_ALIBI_1)]
    rejected = 0
    for index in range(3):
        for text, question in probes:
            window = [_turn(1, Q_RELATION, text)]
            results = {
                validator.validate(d, d.suspects[index].id, text, history=window, question=question)
                for d in dossiers
            }
            assert len(results) == 1, f"speaker={index} text={text[:20]!r}: {sorted(results)}"
            rejected += S10 in next(iter(results))
    assert rejected >= 6, "the probes must exercise S-10"


# ---------------------------------------------------------------------------
# S-10 false-positive control over 1000 seeds (as the existing positives)
# ---------------------------------------------------------------------------
def test_s2d12_s10_never_fires_on_own_alibi_facts_and_secret_for_1000_seeds() -> None:
    validator = _rv().SuspectReplyValidator()
    pairs = [(Q_ALIBI_1, Q_ALIBI_2), (Q_RELATION, Q_RELATION_PARAPHRASE)]
    false_positives: list[str] = []
    blind: list[str] = []
    for seed in range(N_POSITIVE_SEEDS):
        dossier = helpers.dossier_from_canonical(helpers.generate_case(seed))
        for index, suspect in enumerate(dossier.suspects):
            statement = suspect.declared_alibi.statement
            own = [("alibi", statement), ("secret", suspect.secret)]
            own += [(f"fact{i}", fact) for i, fact in enumerate(suspect.authorized_facts)]
            for label, text in own:
                for previous_question, question in pairs:
                    window = [_turn(1, previous_question, text)]
                    codes = validator.validate(
                        dossier, suspect.id, text, history=window, question=question
                    )
                    if S10 in codes:
                        false_positives.append(f"seed={seed} speaker={index} {label} {text!r}")
            # Sensitivity: the same alibi to a different question must be caught.
            window = [_turn(1, Q_RELATION, statement)]
            if S10 not in validator.validate(
                dossier, suspect.id, statement, history=window, question=Q_OPINION
            ):
                blind.append(f"seed={seed} speaker={index}")
    assert not false_positives, f"{len(false_positives)} false positives: {false_positives[:5]}"
    assert not blind, f"S-10 missed a literal copy {len(blind)} times: {blind[:5]}"


# ---------------------------------------------------------------------------
# S-10 feedback: one fixed phrase, no echo
# ---------------------------------------------------------------------------
def test_s2d12_s10_feedback_is_the_fixed_phrase_of_the_plan() -> None:
    rv = _rv()
    assert rv.feedback_for((S10,)) == (S10_PHRASE,)
    assert rv.feedback_for((S10,), length=900) == (S10_PHRASE,)


def test_s2d12_s10_feedback_is_distinct_from_the_other_phrases_and_has_no_numbers() -> None:
    phrases = {_phrase(code) for code in (*ALL_CODES, S10)}
    assert len(phrases) == len(ALL_CODES) + 1
    assert not any(ch.isdigit() for ch in S10_PHRASE)
    norm = normalize_text(S10_PHRASE)
    assert not lexicon.not_spanish(S10_PHRASE, norm)
    assert not lexicon.keywords_re(ALL_KEYWORDS).search(norm)
    assert not lexicon.phrases_re(sorted(lexicon.catalog_places())).search(norm)


def test_s2d12_s10_feedback_never_echoes_the_reply_or_the_question() -> None:
    sc = scene(NEGATIVE_SEEDS[0], 0)
    text = f"{SENTINEL} {_long_reply(sc)}"
    question = f"{SENTINEL}-PREGUNTA ¿qué opina del resto?"
    codes = _check10(sc, text, [_turn(1, Q_RELATION, text)], question)
    assert S10 in codes
    joined = " ".join(_rv().feedback_for(codes, length=len(text)))
    assert SENTINEL not in joined
    assert sc.alibi.statement not in joined
    assert str(len(text)) not in _phrase(S10)


def test_s2d12_s10_feedback_keeps_the_order_and_the_four_entry_limit() -> None:
    rv = _rv()
    assert rv.feedback_for(("S-4", S10)) == (_phrase("S-4"), S10_PHRASE)
    assert len(rv.feedback_for(("S-2", "S-3", "S-4", "S-5", S10))) == MAX_FEEDBACK
