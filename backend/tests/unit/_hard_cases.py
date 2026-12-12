"""Hand-built Hard-level (B4) cases for the validator tests (S4-T15), plan 6.2-6.4.

The Hard engine (S4-T16) does not exist yet, so the valid case is built by hand and respects
the design of the plan exactly. Theft at 437 (07:17), crime window W = [425, 450]:

    people   s_ana    Ana Beltran     restauradora de obras  culprit, evasive
             s_bruno  Bruno Salcedo   guardia de sala        honest (real place A)
             s_carla  Carla Quispe    guia de visitas        honest (real place A)
             s_dario  Dario Vega      tecnico de iluminacion liar (real place M)
             s_elena  Elena Rojas     archivista             liar (real place B), evasive
    places   scene loc_office, motive M = loc_hall, A = loc_garden, B = loc_storage
    evidence scene: e1 presence(Ana) + e2 method trace(Ana, INDIRECT: only her trade)
             M:     e3 motive(Ana) + e6 exculpatory(Dario)
             A:     e4 exculpatory(Bruno) + e7 exculpatory(Carla, INDIRECT: only her trade)
             B:     e5 exculpatory(Elena) + e8 distractor(Bruno)
    alibis   Bruno <-> Carla: garden, each naming the other (the honest pair).
             Dario: storage with Bruno (garden).    Elena: hall with Dario (storage).
             Ana (culprit): garden 377-457 with Elena (hall); midpoint 417 = theft - 20 (V-q8).
             Every liar and the culprit declares a place different from their companion's:
             3 contradictory pairs.
    timeline 3 events of the culprit + 4 STAY events of the innocents + the discovery = 8.

Mutations use `model_copy` / `model_construct` (no revalidation), as in test_coherence.py.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.domain.catalogs import easy_v1, hard_v1, medium_v1

THEFT = 437
WINDOW = (425, 450)
DISCOVERY = 482

SCENE = "loc_office"
MOTIVE = "loc_hall"
PLACE_A = "loc_garden"
PLACE_B = "loc_storage"

PLACE_IN = {
    "loc_hall": "el vestibulo principal",
    "loc_office": "el despacho de la directora",
    "loc_garden": "el jardin interior",
    "loc_storage": "el almacen de restauracion",
}
PLACE_OF = {
    "loc_hall": "del vestibulo principal",
    "loc_office": "del despacho de la directora",
    "loc_garden": "del jardin interior",
    "loc_storage": "del almacen de restauracion",
}

# key -> (public name, public role, role with article as it appears in indirect texts)
PEOPLE = {
    "s_ana": ("Ana Beltran", "restauradora de obras", "la restauradora de obras"),
    "s_bruno": ("Bruno Salcedo", "guardia de sala", "el guardia de sala"),
    "s_carla": ("Carla Quispe", "guia de visitas", "la guia de visitas"),
    "s_dario": ("Dario Vega", "tecnico de iluminacion", "el tecnico de iluminacion"),
    "s_elena": ("Elena Rojas", "archivista", "la archivista"),
}
EXTRA_PERSON = ("s_fabio", "Fabio Lara", "jardinero")
NON_SUSPECT = "Gonzalo Pinedo"

CULPRIT = "s_ana"
HONEST = ("s_bruno", "s_carla")
LIARS = ("s_dario", "s_elena")
EVASIVE = ("s_ana", "s_elena")

# key -> (declared place, companion key, start, end)
DECLARED = {
    "s_ana": (PLACE_A, "s_elena", 377, 457),
    "s_bruno": (PLACE_A, "s_carla", 420, 480),
    "s_carla": (PLACE_A, "s_bruno", 410, 470),
    "s_dario": (PLACE_B, "s_bruno", 415, 475),
    "s_elena": (MOTIVE, "s_dario", 400, 470),
}
# key -> (real place, start, end)
REAL = {
    "s_ana": (SCENE, 425, 450),
    "s_bruno": (PLACE_A, 420, 480),
    "s_carla": (PLACE_A, 410, 470),
    "s_dario": (MOTIVE, 415, 475),
    "s_elena": (PLACE_B, 400, 470),
}
# innocent key -> key of its exculpatory evidence
EXCULPATORY_OF = {"s_bruno": "e4", "s_elena": "e5", "s_dario": "e6", "s_carla": "e7"}

Mutator = Callable[[Any, dict[str, Any]], None]
KEEP = "__keep__"


def hhmm(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def alibi_texts(place: str, companion: str | None, start: int, end: int) -> tuple[str, str]:
    """(declared alibi base text, authorized_facts[1]) of a companion alibi."""
    clock = f"entre las {hhmm(start)} y las {hhmm(end)}"
    with_ = f" con {companion}" if companion else ""
    return (
        f"Estuve en {PLACE_IN[place]}{with_} {clock}, sin moverme de alli.",
        f"Declara haber estado en {PLACE_IN[place]}{with_} {clock}.",
    )


def role_exculpatory_text(
    template_id: str, subject_key: str, place: str, span: tuple[int, int]
) -> str:
    template = next(t for t in hard_v1.EXCULPATORY_ROLE_TEMPLATES if t.id == template_id)
    return template.text.format(
        role=PEOPLE[subject_key][2],
        place=PLACE_IN[place],
        of_place=PLACE_OF[place],
        start=hhmm(span[0]),
        end=hhmm(span[1]),
    )


def _easy_text(template_id: str, **fields: str) -> str:
    return next(t for t in easy_v1.EVIDENCE_TEMPLATES if t.id == template_id).text.format(**fields)


def distractor_text(template_id: str, place: str, subject_key: str) -> str:
    template = next(t for t in medium_v1.DISTRACTOR_TEMPLATES if t.id == template_id)
    return template.text.format(place=PLACE_IN[place], suspect=PEOPLE[subject_key][0])


def trace_text(place: str, role_form: str) -> str:
    method = next(x for x in easy_v1.METHODS if x.id == "forced_lock")
    return method.trace_template.format(
        of_place=PLACE_OF[place], place=PLACE_IN[place], role=role_form, of_role=f"de {role_form}"
    )


def _suspect(m: Any, key: str) -> Any:
    name, role, _ = PEOPLE[key]
    place, companion_key, start, end = DECLARED[key]
    text, fact = alibi_texts(place, PEOPLE[companion_key][0], start, end)
    real_place, real_start, real_end = REAL[key]
    return m.Suspect(
        public=m.SuspectPublic(
            key=key,
            name=name,
            role=role,
            base_description=f"{name} trabaja como {role} en la galeria desde hace anos.",
        ),
        private=m.SuspectPrivate(
            cooperative=key not in EVASIVE,
            declared_alibi=m.AlibiClaim(
                location_key=place, interval=m.Interval(start=start, end=end), base_text=text
            ),
            whereabouts=((real_place, m.Interval(start=real_start, end=real_end)),),
            secret=f"{name} oculta un asunto personal que no guarda relacion con el caso.",
            authorized_facts=(f"{name} conoce bien su puesto de trabajo.", fact),
        ),
    )


def make_fact(
    m: Any, key: str, kind: Any, template: str, place: str, subject: str, **fields: Any
) -> Any:
    defaults: dict[str, Any] = {
        "stance": m.Stance.EXCULPATORY,
        "directness": "direct",
        "minute": None,
        "interval": None,
        "mentions": (PEOPLE[subject][0],),
    }
    defaults.update(fields)
    return m.EvidenceFact(
        key=key, kind=kind, template_id=template, location_key=place, subject_key=subject,
        **defaults,
    )


def make_exculpatory(
    m: Any, key: str, template: str, subject: str, *, indirect: bool = False
) -> Any:
    place, start, end = REAL[subject]
    span = (start, end)
    if indirect:
        text = role_exculpatory_text(template, subject, place, span)
    else:
        text = _easy_text(
            template,
            suspect=PEOPLE[subject][0],
            place=PLACE_IN[place],
            of_place=PLACE_OF[place],
            start=hhmm(start),
            end=hhmm(end),
        )
    return make_fact(
        m, key, m.EvidenceKind.ALIBI_PROOF, template, place, subject,
        directness="indirect" if indirect else "direct",
        interval=m.Interval(start=start, end=end),
        mentions=() if indirect else (PEOPLE[subject][0],),
        base_text=text,
    )


def evidence(m: Any) -> tuple[Any, ...]:
    ana = PEOPLE["s_ana"][0]
    kind = m.EvidenceKind
    reason = next(x for x in easy_v1.MOTIVES if x.id == "gambling_debt").reason
    return (
        make_fact(
            m, "e1", kind.PRESENCE, "presence_log", SCENE, "s_ana",
            stance=m.Stance.INCRIMINATING, minute=435,
            base_text=_easy_text(
                "presence_log", suspect=ana, of_place=PLACE_OF[SCENE], start=hhmm(435)
            ),
        ),
        make_fact(
            m, "e2", kind.METHOD_TRACE, "trace_generic", SCENE, "s_ana",
            stance=m.Stance.INCRIMINATING, directness="indirect", mentions=(),
            base_text=trace_text(SCENE, PEOPLE["s_ana"][2]),
        ),
        make_fact(
            m, "e3", kind.MOTIVE, "motive_document", MOTIVE, "s_ana",
            stance=m.Stance.INCRIMINATING,
            base_text=_easy_text(
                "motive_document", suspect=ana, of_place=PLACE_OF[MOTIVE], reason=reason
            ),
        ),
        make_exculpatory(m, "e4", "exculpatory_log", "s_bruno"),
        make_exculpatory(m, "e5", "exculpatory_camera", "s_elena"),
        make_exculpatory(m, "e6", "exculpatory_witness", "s_dario"),
        make_exculpatory(m, "e7", "exculpatory_role_witness", "s_carla", indirect=True),
        make_fact(
            m, "e8", kind.DISTRACTOR, "distractor_plant", PLACE_B, "s_bruno",
            stance=m.Stance.NEUTRAL,
            base_text=distractor_text("distractor_plant", PLACE_B, "s_bruno"),
        ),
    )


def _events(m: Any) -> tuple[Any, ...]:
    kind = m.EventKind
    rows = (
        (400, kind.STAY, "s_elena", PLACE_B),
        (410, kind.STAY, "s_carla", PLACE_A),
        (415, kind.STAY, "s_dario", MOTIVE),
        (420, kind.STAY, "s_bruno", PLACE_A),
        (425, kind.ARRIVE, "s_ana", SCENE),
        (THEFT, kind.THEFT, "s_ana", SCENE),
        (450, kind.LEAVE, "s_ana", SCENE),
        (DISCOVERY, kind.DISCOVERY, None, SCENE),
    )
    return tuple(
        m.TimelineEvent(seq=i, minute=minute, kind=k, actor_key=actor, location_key=place)
        for i, (minute, k, actor, place) in enumerate(rows)
    )


def hard_kwargs(build: Any) -> dict[str, Any]:
    """Fresh kwargs of the valid hand-built Hard case (safe to mutate)."""
    m = build.m
    kw = build.case_kwargs()
    kw.update(
        engine_version="facts-engine-4",
        catalog_version="hard-v1",
        level=m.Level.HARD,
        scene_key=SCENE,
        motive_location_key=MOTIVE,
        suspects=tuple(_suspect(m, key) for key in PEOPLE),
        evidence=evidence(m),
        solution=build.solution(timeline=build.timeline(_events(m))),
    )
    return kw


def hard_case(build: Any, mutator: Mutator | None = None, *, strict: bool = False) -> Any:
    kw = hard_kwargs(build)
    if mutator is not None:
        mutator(build.m, kw)
    case = build.m.CanonicalCase
    return case(**kw) if strict else case.model_construct(**kw)


# ---------------------------------------------------------------------------
# kwargs editing helpers (no revalidation)
# ---------------------------------------------------------------------------
def ev(kw: dict[str, Any], key: str, **updates: Any) -> None:
    kw["evidence"] = tuple(
        e.model_copy(update=updates) if e.key == key else e for e in kw["evidence"]
    )


def drop(kw: dict[str, Any], *keys: str) -> None:
    kw["evidence"] = tuple(e for e in kw["evidence"] if e.key not in keys)


def edit_suspect(
    kw: dict[str, Any], key: str, *, public: dict | None = None, private: dict | None = None
) -> None:
    out = []
    for s in kw["suspects"]:
        if s.public.key == key:
            if public:
                s = s.model_copy(update={"public": s.public.model_copy(update=public)})
            if private:
                s = s.model_copy(update={"private": s.private.model_copy(update=private)})
        out.append(s)
    kw["suspects"] = tuple(out)


def get_suspect(kw: dict[str, Any], key: str) -> Any:
    return next(s for s in kw["suspects"] if s.public.key == key)


def set_alibi(
    m: Any,
    kw: dict[str, Any],
    key: str,
    *,
    place: str | None = None,
    companion: str | None = KEEP,
    start: int | None = None,
    end: int | None = None,
) -> None:
    """Rewrite the declared alibi (claim and authorized_facts[1]) keeping them consistent.

    `companion` is the text placed after "con": KEEP keeps the baseline companion, None removes
    it, and any other string is inserted verbatim (a self name, two names, a non-suspect...).
    """
    private = get_suspect(kw, key).private
    claim = private.declared_alibi
    who = PEOPLE[DECLARED[key][1]][0] if companion == KEEP else companion
    where = place or claim.location_key
    interval = m.Interval(
        start=claim.interval.start if start is None else start,
        end=claim.interval.end if end is None else end,
    )
    text, fact = alibi_texts(where, who, interval.start, interval.end)
    edit_suspect(
        kw,
        key,
        private={
            "declared_alibi": claim.model_copy(
                update={"location_key": where, "interval": interval, "base_text": text}
            ),
            "authorized_facts": (private.authorized_facts[0], fact),
        },
    )


def set_span(m: Any, kw: dict[str, Any], key: str, start: int, end: int) -> None:
    """Same interval in the declared alibi and in the exculpatory evidence of an innocent."""
    set_alibi(m, kw, key, start=start, end=end)
    ev(kw, EXCULPATORY_OF[key], interval=m.Interval(start=start, end=end))


def set_evasive(kw: dict[str, Any], evasive: tuple[str, ...]) -> None:
    for key in PEOPLE:
        edit_suspect(kw, key, private={"cooperative": key not in evasive})


def set_whereabouts(m: Any, kw: dict[str, Any], key: str, *places: str) -> None:
    start, end = REAL[key][1], REAL[key][2]
    edit_suspect(
        kw,
        key,
        private={"whereabouts": tuple((p, m.Interval(start=start, end=end)) for p in places)},
    )


def extra_suspect(m: Any, kw: dict[str, Any]) -> Any:
    """A sixth suspect (distinct trade) cloned from Elena's private data."""
    key, name, role = EXTRA_PERSON
    elena = get_suspect(kw, "s_elena")
    public = elena.public.model_copy(update={"key": key, "name": name, "role": role})
    return elena.model_copy(update={"public": public})


def compatible_with_the_crime(case: Any) -> set[str]:
    """Suspects with incriminating presence at the scene in the crime window whose declared
    alibi that presence contradicts. Independent of the validator."""
    culprit_key = case.solution.culprit_key
    events = case.solution.timeline.events
    arrive = [e.minute for e in events if e.kind == "arrive" and e.actor_key == culprit_key]
    leave = [e.minute for e in events if e.kind == "leave" and e.actor_key == culprit_key]
    start, end = min(arrive), max(leave)
    found: set[str] = set()
    for s in case.suspects:
        alibi = s.private.declared_alibi
        for e in case.evidence:
            if (
                e.kind == "presence"
                and e.stance == "incriminating"
                and e.subject_key == s.public.key
                and e.location_key == case.scene_key
                and e.minute is not None
                and start <= e.minute <= end
                and e.location_key != alibi.location_key
                and alibi.interval.start <= e.minute <= alibi.interval.end
            ):
                found.add(s.public.key)
    return found
