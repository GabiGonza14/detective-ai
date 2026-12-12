"""Deterministic canonical case facts engine (easy level).

Spec refs: R-2, R-3, R-19; BR-1, BR-6, BR-8, BR-13; AC-2, AC-3, AC-18, AC-19, AC-30,
AC-33, AC-37 (plan sections 3, 3.1, 4 and 5).

The engine is pure: it only uses a local `random.Random(seed)`, no global state, no
clock and no I/O. No LLM is involved. Catalog templates provide the base texts, while
the engine composes the title, victim, stolen item, suspects and authorized facts.

Reproducibility: the same seed gives the same case only for the same Python version
(3.13) and the same catalog and engine versions, because `random` does not guarantee
its sequence across Python versions.
"""

from __future__ import annotations

import random
import unicodedata
from types import ModuleType
from typing import Any

from app.domain.catalogs import medium_v1
from app.domain.models import (
    AlibiClaim,
    CanonicalCase,
    EventKind,
    EvidenceFact,
    EvidenceKind,
    Interval,
    Level,
    Location,
    Solution,
    Stance,
    StolenItem,
    Suspect,
    SuspectPrivate,
    SuspectPublic,
    Timeline,
    TimelineEvent,
    Victim,
)

ENGINE_VERSION = "facts-engine-2"
MEDIUM_ENGINE_VERSION = "facts-engine-3"

_MEDIUM_SUSPECTS = 4
_EASY_SUSPECTS = 3
# S4-R-32: the culprit's alibi is [theft - a, theft + b]; the midpoint is >= 15 min away.
_ALIBI_BEFORE = range(20, 61)
_ALIBI_AFTER = range(10, 61)
_ALIBI_MIN_GAP = 30

_GRID_START = 19 * 60  # 19:00
_GRID_SLOTS = 13  # 19:00 .. 22:00 every 15 minutes
_GRID_STEP = 15
_LAST_MINUTE = 23 * 60 + 59

_EVIDENCE_KIND = {
    "presence": EvidenceKind.PRESENCE,
    "method_trace": EvidenceKind.METHOD_TRACE,
    "motive": EvidenceKind.MOTIVE,
    "exculpatory": EvidenceKind.ALIBI_PROOF,
    "distractor": EvidenceKind.DISTRACTOR,
}


def _sort_key(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text.casefold())
    return "".join(c for c in decomposed if unicodedata.category(c) != "Mn")


def with_de(name: str) -> str:
    """Prefix ``name`` with "de", contracting a leading "el " into "del "."""
    if name.startswith("el "):
        return "del " + name[3:]
    return "de " + name


def _clock(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def _role_draw(template: Any, gender: str) -> dict[str, Any]:
    """Role data of a suspect: template, form with article and public label."""
    form = template.forms.for_gender(gender)
    bare = form.split(" ", 1)[1]
    return {"template": template, "form": form, "role": bare[0].upper() + bare[1:]}


def _draw_suspects(
    *,
    names: list[str],
    roles: list[Any],
    genders: dict[str, str],
    culprit_index: int,
    motive_place_id: str,
    innocent_place_ids: list[str],
    count: int = _EASY_SUSPECTS,
) -> list[dict[str, Any]]:
    """Build the suspect draws, sorted alphabetically and keyed s1..sN (no rng)."""
    # Suspects in a random draw order; the public order is alphabetical afterwards.
    draws: list[dict[str, Any]] = [
        {
            "name": names[1 + i],
            "culprit": i == culprit_index,
            **_role_draw(roles[i], genders[names[1 + i]]),
        }
        for i in range(count)
    ]
    spare_places = iter(innocent_place_ids)
    for draw in draws:
        draw["place"] = motive_place_id if draw["culprit"] else next(spare_places)
    draws.sort(key=lambda d: _sort_key(d["name"]))
    for position, draw in enumerate(draws, start=1):
        draw["key"] = f"s{position}"
    return draws


def _build_timeline(
    rng: random.Random,
    *,
    draws: list[dict[str, Any]],
    culprit_key: str,
    scene_id: str,
) -> tuple[Timeline, int, int, int, int]:
    """Draw the crime times and build the timeline.

    Returns ``(timeline, theft, arrive, leave, discovery)``.
    """
    theft = _GRID_START + _GRID_STEP * rng.randrange(_GRID_SLOTS)
    arrive = theft - rng.randint(10, 20)
    leave = theft + rng.randint(5, 10)
    discovery = theft + rng.randint(45, min(120, _LAST_MINUTE - theft))
    events: list[tuple[int, EventKind, str | None, str]] = [
        (arrive, EventKind.ARRIVE, culprit_key, scene_id),
        (theft, EventKind.THEFT, culprit_key, scene_id),
        (leave, EventKind.LEAVE, culprit_key, scene_id),
    ]
    for draw in draws:
        if not draw["culprit"]:
            stay = rng.randint(theft - 45, theft + 45)
            events.append((stay, EventKind.STAY, draw["key"], draw["place"]))
    events.append((discovery, EventKind.DISCOVERY, None, scene_id))
    events.sort(key=lambda e: e[0])  # stable: ties keep the insertion order
    timeline = Timeline(
        events=tuple(
            TimelineEvent(
                seq=seq, minute=minute, kind=kind, actor_key=actor, location_key=loc
            )
            for seq, (minute, kind, actor, loc) in enumerate(events)
        )
    )
    return timeline, theft, arrive, leave, discovery


def _evidence_specs(
    rng: random.Random,
    *,
    draws: list[dict[str, Any]],
    culprit_key: str,
    scene_id: str,
    motive_place_id: str,
    crime: tuple[int, int],
) -> tuple[list[dict[str, Any]], dict[str, tuple[int, int]]]:
    """Draw the evidence specs (2/1/1/1) and the innocents' cover windows."""
    arrive, leave = crime
    presence_minute = rng.randint(arrive, leave)
    specs: list[dict[str, Any]] = [
        {
            "kind": "presence",
            "place": scene_id,
            "subject": culprit_key,
            "stance": Stance.INCRIMINATING,
            "minute": presence_minute,
            "window": (arrive, leave),
        },
        {
            "kind": "method_trace",
            "place": scene_id,
            "subject": culprit_key,
            "stance": Stance.INCRIMINATING,
            "minute": None,
            "window": None,
        },
        {
            "kind": "motive",
            "place": motive_place_id,
            "subject": culprit_key,
            "stance": Stance.INCRIMINATING,
            "minute": None,
            "window": None,
        },
    ]
    cover: dict[str, tuple[int, int]] = {}
    for draw in draws:
        if draw["culprit"]:
            continue
        cover[draw["key"]] = (
            arrive - rng.randint(5, 30),
            leave + rng.randint(5, 30),
        )
        specs.append(
            {
                "kind": "exculpatory",
                "place": draw["place"],
                "subject": draw["key"],
                "stance": Stance.EXCULPATORY,
                "minute": None,
                "window": cover[draw["key"]],
            }
        )
    return specs, cover


def _distractor_specs(
    rng: random.Random,
    *,
    draws: list[dict[str, Any]],
    place_ids: list[str],
    templates: tuple[Any, ...],
) -> list[dict[str, Any]]:
    """Medium: one neutral, timeless distractor per place in ``place_ids`` (S4-D-8)."""
    chosen = rng.sample(templates, len(place_ids))
    return [
        {
            "kind": "distractor",
            "place": place_id,
            "subject": rng.choice(draws)["key"],
            "stance": Stance.NEUTRAL,
            "minute": None,
            "window": None,
            "template": template,
        }
        for place_id, template in zip(place_ids, chosen, strict=True)
    ]


def _assign_liar(
    rng: random.Random,
    *,
    draws: list[dict[str, Any]],
    place_ids: list[str],
    scene_id: str,
) -> None:
    """Medium (S4-R-33): one innocent declares a place other than the scene and his own."""
    liar = rng.choice([d for d in draws if not d["culprit"]])
    candidates = sorted(set(place_ids) - {scene_id, liar["place"]})
    liar["alibi_place"] = rng.choice(candidates)


def _draw_culprit_alibi(rng: random.Random, theft: int) -> tuple[int, int]:
    """Medium (S4-R-32): ``[theft - a, theft + b]`` with its midpoint >= 15 min from the theft."""
    sign = rng.choice((-1, 1))
    pairs = [
        (before, after)
        for before in _ALIBI_BEFORE
        for after in _ALIBI_AFTER
        if sign * (after - before) >= _ALIBI_MIN_GAP
    ]
    before, after = rng.choice(pairs)
    return theft - before, theft + after


class CaseFactsEngine:
    """Builds a `CanonicalCase` from a seed and a catalog module (plan section 3)."""

    def __init__(self, *, catalog: ModuleType, medium_catalog: ModuleType = medium_v1) -> None:
        self._catalog = catalog
        self._medium_catalog = medium_catalog

    def generate(self, *, level: Level, seed: int) -> CanonicalCase:
        if level not in (Level.EASY, Level.MEDIUM):
            raise ValueError(f"unsupported level: {level!r}")
        medium = level == Level.MEDIUM
        count = _MEDIUM_SUSPECTS if medium else _EASY_SUSPECTS
        cat = self._catalog
        rng = random.Random(seed)

        # 1. Scenario, stolen object and people.
        scenario = rng.choice(cat.SCENARIOS)
        item = rng.choice(scenario.objects)
        names = rng.sample(cat.PERSON_NAMES, count + 1)
        victim_name = names[0]
        genders = dict(cat.PERSON_GENDERS)
        victim_relation = scenario.victim_relation.for_gender(genders[victim_name])
        roles = rng.sample(scenario.roles, count)
        culprit_index = rng.randrange(count)

        # 2. Method, motive and places (scene + motive place + one per innocent).
        method = rng.choice(cat.METHODS)
        motive = rng.choice(cat.MOTIVES)
        scene_id = rng.choice(method.compatible_place_ids)
        remaining = [p.id for p in scenario.places if p.id != scene_id]
        picked = rng.sample(remaining, 3)
        motive_place_id = picked[0]
        # Easy: the 2 other places hold the 2 innocents. Medium: each of the 3 places
        # (motive included) holds one of the 3 innocents.
        innocent_place_ids = picked if medium else picked[1:]
        places = {p.id: p for p in scenario.places}

        draws = _draw_suspects(
            names=names,
            roles=roles,
            genders=genders,
            culprit_index=culprit_index,
            motive_place_id=motive_place_id,
            innocent_place_ids=innocent_place_ids,
            count=count,
        )
        culprit_draw = next(d for d in draws if d["culprit"])
        culprit_key = culprit_draw["key"]

        # 3. Timeline.
        timeline, theft, arrive, leave, discovery = _build_timeline(
            rng, draws=draws, culprit_key=culprit_key, scene_id=scene_id
        )

        # 4. Evidence (2/1/1/1; Medium 2/2/2/2), shuffled so that the list order carries
        # no information.
        extra_specs: list[dict[str, Any]] = []
        secret_pool = cat.SECRET_TEMPLATES
        culprit_alibi: tuple[int, int] | None = None
        if medium:
            medium_cat = self._medium_catalog
            extra_specs = _distractor_specs(
                rng,
                draws=draws,
                place_ids=picked[1:],
                templates=medium_cat.DISTRACTOR_TEMPLATES,
            )
            _assign_liar(rng, draws=draws, place_ids=[scene_id, *picked], scene_id=scene_id)
            culprit_alibi = _draw_culprit_alibi(rng, theft)
            secret_pool = (*cat.SECRET_TEMPLATES, *medium_cat.EXTRA_SECRET_TEMPLATES)
        evidence, cover = self._build_evidence(
            rng,
            draws=draws,
            places=places,
            motive=motive,
            method=method,
            culprit_key=culprit_key,
            scene_id=scene_id,
            motive_place_id=motive_place_id,
            crime=(arrive, leave),
            extra_specs=extra_specs,
        )

        # 5. Suspects: public data and authorized private context.
        secrets = rng.sample(secret_pool, count)
        suspects = []
        for draw, secret in zip(draws, secrets, strict=True):
            suspects.append(
                self._build_suspect(
                    draw=draw,
                    secret=secret.text,
                    rng=rng,
                    places=places,
                    scenario=scenario,
                    victim_name=victim_name,
                    victim_relation=victim_relation,
                    item_name=item.name,
                    scene_id=scene_id,
                    theft=theft,
                    crime=(arrive, leave),
                    cover=cover.get(draw["key"]),
                    discovery=discovery,
                    culprit_alibi=culprit_alibi,
                )
            )

        # 6. Public locations in alphabetical order.
        used = [scene_id, *picked]
        locations = tuple(
            Location(key=p.id, name=p.name, base_description=p.base_description)
            for p in sorted((places[i] for i in used), key=lambda p: _sort_key(p.name))
        )

        return CanonicalCase(
            engine_version=MEDIUM_ENGINE_VERSION if medium else ENGINE_VERSION,
            catalog_version=(
                self._medium_catalog.CATALOG_VERSION if medium else cat.CATALOG_VERSION
            ),
            level=Level.MEDIUM if medium else Level.EASY,
            setting_id=scenario.id,
            title="Robo " + with_de(item.name),
            discovery_minute=discovery,
            victim=Victim(
                name=victim_name,
                relation=victim_relation,
                base_description=(
                    f"{victim_name}, {victim_relation}, denunció la desaparición "
                    + with_de(item.name)
                    + "."
                ),
            ),
            stolen_item=StolenItem(
                name=item.name,
                base_description=(
                    f"Pieza valiosa conservada en {scenario.in_text}, cuya desaparición "
                    "motivó la denuncia."
                ),
            ),
            scene_key=scene_id,
            motive_location_key=motive_place_id,
            locations=locations,  # type: ignore[arg-type]
            suspects=tuple(suspects),
            evidence=evidence,
            solution=Solution(
                culprit_key=culprit_key,
                method_id=method.id,
                method_text=method.text,
                motive_id=motive.id,
                motive_text=motive.text,
                timeline=timeline,
            ),
        )

    def _build_evidence(
        self,
        rng: random.Random,
        *,
        draws: list[dict[str, Any]],
        places: dict[str, Any],
        motive: Any,
        method: Any,
        culprit_key: str,
        scene_id: str,
        motive_place_id: str,
        crime: tuple[int, int],
        extra_specs: list[dict[str, Any]],
    ) -> tuple[tuple[EvidenceFact, ...], dict[str, tuple[int, int]]]:
        """Build the shuffled evidence and the innocents' cover windows."""
        by_key = {d["key"]: d for d in draws}
        specs, cover = _evidence_specs(
            rng,
            draws=draws,
            culprit_key=culprit_key,
            scene_id=scene_id,
            motive_place_id=motive_place_id,
            crime=crime,
        )
        specs.extend(extra_specs)
        evidence_items = [
            self._evidence_item(
                rng,
                spec=spec,
                subject=by_key[spec["subject"]],
                places=places,
                motive=motive,
                method=method,
            )
            for spec in specs
        ]
        rng.shuffle(evidence_items)
        evidence = tuple(
            EvidenceFact(key=f"e{i}", **item)
            for i, item in enumerate(evidence_items, start=1)
        )
        return evidence, cover

    def _evidence_item(
        self,
        rng: random.Random,
        *,
        spec: dict[str, Any],
        subject: dict[str, Any],
        places: dict[str, Any],
        motive: Any,
        method: Any,
    ) -> dict[str, Any]:
        """Pick a template with ``rng`` and render one evidence item."""
        # Distractors carry their own template (drawn earlier): no `rng` call for them.
        template = spec.get("template") or rng.choice(
            [t for t in self._catalog.EVIDENCE_TEMPLATES if t.kind == spec["kind"]]
        )
        place_text = places[spec["place"]].in_text
        values = {
            "place": place_text,
            "of_place": with_de(place_text),
            "suspect": subject["name"],
            "role": subject["form"],
            "of_role": with_de(subject["form"]),
            "reason": motive.reason,
            "beneficiary": motive.beneficiary,
            "start": "",
            "end": "",
        }
        interval = None
        if spec["kind"] == "presence" and "{end}" not in template.text:
            values["start"] = _clock(spec["minute"])
        elif spec["window"] is not None:
            interval = Interval(start=spec["window"][0], end=spec["window"][1])
            values["start"] = _clock(interval.start)
            values["end"] = _clock(interval.end)
        if spec["kind"] == "method_trace":
            values["trace"] = method.trace_template.format(**values)
        return {
            "kind": _EVIDENCE_KIND[spec["kind"]],
            "template_id": template.id,
            "location_key": spec["place"],
            "subject_key": spec["subject"],
            "stance": spec["stance"],
            "directness": "direct",
            "minute": spec["minute"],
            "interval": interval,
            "mentions": (subject["name"],) if "{suspect}" in template.text else (),
            "base_text": template.text.format(**values),
        }

    def _build_suspect(
        self,
        *,
        draw: dict[str, Any],
        secret: str,
        rng: random.Random,
        places: dict[str, Any],
        scenario: Any,
        victim_name: str,
        victim_relation: str,
        item_name: str,
        scene_id: str,
        theft: int,
        crime: tuple[int, int],
        cover: tuple[int, int] | None,
        discovery: int,
        culprit_alibi: tuple[int, int] | None = None,
    ) -> Suspect:
        cat = self._catalog
        arrive, leave = crime
        # Place declared in the alibi: the real one, except for the Medium liar.
        declared_place = draw.get("alibi_place", draw["place"])
        place_in_text = places[declared_place].in_text
        calm = cat.CALM_FORMS.for_gender(dict(cat.PERSON_GENDERS)[draw["name"]])
        if draw["culprit"]:
            # False alibi (BR-8): the motive place on [t-30, t+30] (Medium: displaced).
            start, end = culprit_alibi or (theft - 30, theft + 30)
            alibi_interval = Interval(start=start, end=end)
            whereabouts = ((scene_id, Interval(start=arrive, end=leave)),)
        else:
            assert cover is not None
            alibi_interval = Interval(start=cover[0], end=cover[1])
            whereabouts = ((draw["place"], alibi_interval),)
        alibi_template = rng.choice(cat.ALIBI_TEMPLATES)
        alibi_text = alibi_template.text.format(
            place=place_in_text,
            calm=calm,
            start=_clock(alibi_interval.start),
            end=_clock(alibi_interval.end),
        )
        predicate = draw["template"].predicate.format(
            role=draw["role"].lower(),
            scenario=scenario.in_text,
            of_scenario=with_de(scenario.in_text),
        )
        facts = (
            predicate[0].upper() + predicate[1:] + ".",
            f"Declara haber estado en {place_in_text} entre las {_clock(alibi_interval.start)} "
            f"y las {_clock(alibi_interval.end)}.",
            f"Conoce a {victim_name}, {victim_relation}.",
            f"Sabe que {item_name} desapareció y que la desaparición se descubrió a las "
            f"{_clock(discovery)}.",
        )
        return Suspect(
            public=SuspectPublic(
                key=draw["key"],
                name=draw["name"],
                role=draw["role"],
                base_description=f"{draw['name']} {predicate}.",
            ),
            private=SuspectPrivate(
                cooperative=True,
                declared_alibi=AlibiClaim(
                    location_key=declared_place, interval=alibi_interval, base_text=alibi_text
                ),
                whereabouts=whereabouts,
                secret=secret,
                authorized_facts=facts,
            ),
        )
