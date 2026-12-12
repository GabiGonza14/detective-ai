# ruff: noqa: E501
"""Shared fixtures for unit tests.

`app.domain.models` is imported lazily (never at module level) so that a missing
or broken module does not break collection of unrelated unit tests.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable
from typing import Any

import pytest

# Minute of the real theft. Deliberately unusual so tests can assert that it
# never appears in any public projection.
THEFT_MINUTE = 437
DISCOVERY_MINUTE = 482


class CaseBuilder:
    """Hand-builds a minimal valid CanonicalCase and variants of it.

    Valid case layout (passes `CoherenceValidator` with no violations):
    - 4 locations: hall (motive place), office (scene), garden (Bruno), storage (Carla).
    - 3 suspects: Ana (culprit), Bruno, Carla.
    - 5 evidences distributed 2/1/1/1 (office=2: presence + method trace,
      hall=1: motive, garden=1 and storage=1: exculpatory).
    - Timeline: ARRIVE (425), THEFT (437), LEAVE (450), DISCOVERY (482);
      crime window W = [425, 450]; Ana's false alibi (garden, 377-457) is
      contradicted by the presence evidence at minute 435 in the office.
    - method_id / motive_id and their texts are real `easy-v1` catalog entries.
    """

    def __init__(self, models: Any) -> None:
        self.m = models

    # -- small helpers -------------------------------------------------
    def interval(self, start: int = 420, end: int = 480) -> Any:
        return self.m.Interval(start=start, end=end)

    @staticmethod
    def replace(obj: Any, **updates: Any) -> Any:
        """Copy a frozen model with changed fields (no validation on the copy)."""
        return obj.model_copy(update=updates)

    # -- building blocks -----------------------------------------------
    def locations(self) -> tuple[Any, Any, Any, Any]:
        m = self.m
        return (
            m.Location(
                key="loc_hall",
                name="Vestibulo principal",
                base_description="Amplio vestibulo con suelo de marmol y un mostrador de recepcion.",
            ),
            m.Location(
                key="loc_office",
                name="Despacho de la directora",
                base_description="Despacho de paredes verdes con un escritorio de roble y una vitrina.",
            ),
            m.Location(
                key="loc_garden",
                name="Jardin interior",
                base_description="Patio con una fuente seca y bancos de piedra bajo los naranjos.",
            ),
            m.Location(
                key="loc_storage",
                name="Almacen de restauracion",
                base_description="Sala fria con estanterias metalicas llenas de cajas y herramientas.",
            ),
        )

    def victim(self) -> Any:
        return self.m.Victim(
            name="Marta Ibanez",
            relation="propietaria de la galeria",
            base_description="Coleccionista jubilada que dirige la galeria desde hace muchos anos.",
        )

    def stolen_item(self) -> Any:
        return self.m.StolenItem(
            name="relicario de plata",
            base_description="Pequeno relicario de plata labrada con una inscripcion en el reverso.",
        )

    def suspects(self) -> tuple[Any, Any, Any]:
        m = self.m
        ana = m.Suspect(
            public=m.SuspectPublic(
                key="s_ana",
                name="Ana Beltran",
                role="restauradora",
                base_description="Restauradora meticulosa que trabaja en la galeria desde hace seis anos.",
            ),
            private=m.SuspectPrivate(
                cooperative=True,
                declared_alibi=m.AlibiClaim(
                    location_key="loc_garden",
                    # Issue #52: V-q8 also applies to Easy; 420-480 had its midpoint only 13 min
                    # from the theft (437). 377-457: midpoint 417, as in the Medium builder.
                    interval=self.interval(377, 457),
                    base_text="Afirma que estuvo en el jardin interior revisando unas macetas.",
                ),
                whereabouts=(
                    ("loc_hall", self.interval(400, 420)),
                    ("loc_office", self.interval(425, 450)),
                ),
                secret="Ana debia dinero a un anticuario y necesitaba vender el relicario.",
                authorized_facts=("Conoce el valor del relicario.",),
            ),
        )
        bruno = m.Suspect(
            public=m.SuspectPublic(
                key="s_bruno",
                name="Bruno Salcedo",
                role="guardia de seguridad",
                base_description="Guardia nocturno, de pocas palabras, que hace la ronda cada hora.",
            ),
            private=m.SuspectPrivate(
                cooperative=True,
                declared_alibi=m.AlibiClaim(
                    location_key="loc_garden",
                    interval=self.interval(420, 480),
                    base_text="Dice que hizo la ronda por el jardin interior toda la manana.",
                ),
                whereabouts=(("loc_garden", self.interval(420, 480)),),
                secret="Bruno se durmio unos minutos durante su turno.",
                authorized_facts=("Hizo la ronda del jardin.",),
            ),
        )
        carla = m.Suspect(
            public=m.SuspectPublic(
                key="s_carla",
                name="Carla Quispe",
                role="contadora",
                base_description="Contadora externa que revisa las cuentas de la galeria cada mes.",
            ),
            private=m.SuspectPrivate(
                cooperative=True,
                declared_alibi=m.AlibiClaim(
                    location_key="loc_storage",
                    interval=self.interval(400, 470),
                    base_text="Asegura que estuvo en el almacen esperando a un cliente.",
                ),
                whereabouts=(("loc_storage", self.interval(400, 470)),),
                secret="Carla oculta que busca otro empleo.",
                authorized_facts=("Espero a un cliente en el almacen.",),
            ),
        )
        return (ana, bruno, carla)

    def evidence(self) -> tuple[Any, ...]:
        m = self.m
        return (
            m.EvidenceFact(
                key="e1",
                kind=m.EvidenceKind.PRESENCE,
                template_id="presence_camera",
                location_key="loc_office",
                subject_key="s_ana",
                stance=m.Stance.INCRIMINATING,
                directness="direct",
                minute=435,
                interval=None,
                mentions=("Ana Beltran",),
                base_text="Una camara del despacho registro a Ana Beltran frente a la vitrina.",
            ),
            m.EvidenceFact(
                key="e2",
                kind=m.EvidenceKind.METHOD_TRACE,
                template_id="trace_tool",
                location_key="loc_office",
                subject_key="s_ana",
                stance=m.Stance.INCRIMINATING,
                directness="direct",
                minute=None,
                interval=None,
                mentions=(),
                base_text="Una pinza de restauracion con restos de plata quedo junto a la vitrina forzada.",
            ),
            m.EvidenceFact(
                key="e3",
                kind=m.EvidenceKind.MOTIVE,
                template_id="motive_letter",
                location_key="loc_hall",
                subject_key="s_ana",
                stance=m.Stance.INCRIMINATING,
                directness="direct",
                minute=None,
                interval=None,
                mentions=("Ana Beltran",),
                base_text="Una carta de cobro de un anticuario dirigida a Ana Beltran.",
            ),
            m.EvidenceFact(
                key="e4",
                kind=m.EvidenceKind.ALIBI_PROOF,
                template_id="alibi_log",
                location_key="loc_garden",
                subject_key="s_bruno",
                stance=m.Stance.EXCULPATORY,
                directness="direct",
                minute=None,
                interval=self.interval(420, 480),
                mentions=("Bruno Salcedo",),
                base_text="El registro de rondas confirma que Bruno Salcedo recorrio el jardin.",
            ),
            m.EvidenceFact(
                key="e5",
                kind=m.EvidenceKind.ALIBI_PROOF,
                template_id="alibi_ticket",
                location_key="loc_storage",
                subject_key="s_carla",
                stance=m.Stance.EXCULPATORY,
                directness="direct",
                minute=None,
                interval=self.interval(400, 470),
                mentions=("Carla Quispe",),
                base_text="El libro de visitas muestra a Carla Quispe atendiendo a un cliente en el almacen.",
            ),
        )

    def events(self) -> tuple[Any, ...]:
        m = self.m
        return (
            m.TimelineEvent(
                seq=0, minute=425, kind=m.EventKind.ARRIVE, actor_key="s_ana",
                location_key="loc_office",
            ),
            m.TimelineEvent(
                seq=1, minute=THEFT_MINUTE, kind=m.EventKind.THEFT, actor_key="s_ana",
                location_key="loc_office",
            ),
            m.TimelineEvent(
                seq=2, minute=450, kind=m.EventKind.LEAVE, actor_key="s_ana",
                location_key="loc_office",
            ),
            m.TimelineEvent(
                seq=3, minute=DISCOVERY_MINUTE, kind=m.EventKind.DISCOVERY, actor_key=None,
                location_key="loc_office",
            ),
        )

    def timeline(self, events: tuple[Any, ...] | None = None) -> Any:
        return self.m.Timeline(events=self.events() if events is None else events)

    def solution(self, **overrides: Any) -> Any:
        # Real catalog entries (plan 7.1 V-d: ids and texts come from `easy-v1`).
        easy = importlib.import_module("app.domain.catalogs.easy_v1")
        method = next(x for x in easy.METHODS if x.id == "forced_lock")
        motive = next(x for x in easy.MOTIVES if x.id == "gambling_debt")
        kwargs: dict[str, Any] = {
            "culprit_key": "s_ana",
            "method_id": method.id,
            "method_text": method.text,
            "motive_id": motive.id,
            "motive_text": motive.text,
            "timeline": self.timeline(),
        }
        kwargs.update(overrides)
        return self.m.Solution(**kwargs)

    def case_kwargs(self) -> dict[str, Any]:
        """Fresh kwargs for a valid CanonicalCase (safe to mutate in a test)."""
        return {
            "engine_version": "engine-1",
            "catalog_version": "easy-v1",
            "level": self.m.Level.EASY,
            "setting_id": "gallery",
            "title": "Robo de relicario de plata",
            "discovery_minute": DISCOVERY_MINUTE,
            "victim": self.victim(),
            "stolen_item": self.stolen_item(),
            "scene_key": "loc_office",
            "motive_location_key": "loc_hall",
            "locations": self.locations(),
            "suspects": self.suspects(),
            "evidence": self.evidence(),
            "solution": self.solution(),
        }

    def case(self, **overrides: Any) -> Any:
        kwargs = self.case_kwargs()
        kwargs.update(overrides)
        return self.m.CanonicalCase(**kwargs)


@pytest.fixture
def anyio_backend() -> str:
    """Pin the anyio pytest plugin to asyncio (no trio, no real sleeps)."""
    return "asyncio"


@pytest.fixture
def make_case() -> Callable[[int], Any]:
    """Factory of engine-generated canonical cases: `make_case(seed)` (T4 engine)."""
    facts_engine = importlib.import_module("app.domain.facts_engine")
    easy = importlib.import_module("app.domain.catalogs.easy_v1")
    models_mod = importlib.import_module("app.domain.models")
    engine = facts_engine.CaseFactsEngine(catalog=easy)

    def _make(seed: int) -> Any:
        return engine.generate(level=models_mod.Level.EASY, seed=seed)

    return _make


@pytest.fixture
def models() -> Any:
    return importlib.import_module("app.domain.models")


@pytest.fixture
def build(models: Any) -> CaseBuilder:
    return CaseBuilder(models)


@pytest.fixture
def canonical_case(build: CaseBuilder) -> Any:
    return build.case()
