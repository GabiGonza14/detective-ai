"""Helpers of the Hard-level (B4) model tests: cases with a variable number of suspects."""

from __future__ import annotations

from typing import Any

EXTRA_SUSPECTS = (
    ("s_dario", "Dario Vega", "chofer"),
    ("s_elena", "Elena Rojas", "archivista"),
    ("s_fabio", "Fabio Lara", "jardinero"),
)


def _extra_suspect(m: Any, key: str, name: str, role: str) -> Any:
    return m.Suspect(
        public=m.SuspectPublic(
            key=key,
            name=name,
            role=role,
            base_description=f"{name} trabaja en la galeria desde hace varios anos.",
        ),
        private=m.SuspectPrivate(
            cooperative=True,
            declared_alibi=m.AlibiClaim(
                location_key="loc_hall",
                interval=m.Interval(start=410, end=480),
                base_text="Dice que estuvo en el vestibulo principal.",
            ),
            whereabouts=(("loc_hall", m.Interval(start=410, end=480)),),
            secret=f"{name} oculta un asunto personal sin relacion con el robo.",
            authorized_facts=("Estuvo en el vestibulo principal.",),
        ),
    )


def case_kwargs_for(build: Any, level: Any, n: int) -> dict[str, Any]:
    """Kwargs of a case with `n` (2..6) suspects and `level`; every reference stays valid.

    The first three are the builder's (Ana, the culprit, Bruno, Carla); Dario, Elena and Fabio are
    added for 4, 5 and 6. Evidence whose subject is not among the first `n` suspects is re-pointed
    to Bruno, so a failure can only come from the suspect count.
    """
    m = build.m
    kw = build.case_kwargs()
    pool = (*kw["suspects"], *(_extra_suspect(m, *data) for data in EXTRA_SUSPECTS))
    chosen = pool[:n]
    keys = {s.public.key for s in chosen}
    kw["level"] = level
    kw["suspects"] = chosen
    kw["evidence"] = tuple(
        e if e.subject_key in keys else e.model_copy(update={"subject_key": "s_bruno"})
        for e in kw["evidence"]
    )
    return kw
