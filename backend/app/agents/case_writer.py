"""Case Generator Agent: builds the narrative request and parses the draft.

Spec refs: R-4, R-5; NFR-1; AC-4, AC-14, AC-33, AC-34 (plan sections 1 and 6).

The agent never sees the solution: the request is built only from public facts and base
texts (no culprit, method, motive, timeline, alibis, secrets, stance, subject or seeds).
"""

from __future__ import annotations

from collections.abc import Sequence

from app.domain.catalogs import easy_v1
from app.domain.models import CanonicalCase
from app.domain.ports import AiProvider
from app.domain.templates import clock_times, format_clock, slotted
from contracts.narrative import (
    EVIDENCE_PREFIX,
    LOCATION_PREFIX,
    SUSPECT_PREFIX,
    NarrativeDraft,
    NarrativeEvidence,
    NarrativeItem,
    NarrativeLocation,
    NarrativeRequest,
    NarrativeSuspect,
    NarrativeVictim,
)


def _setting_name(case: CanonicalCase) -> str:
    for scenario in easy_v1.SCENARIOS:
        if scenario.id == case.setting_id:
            return scenario.name
    raise ValueError("unknown setting")


def build_narrative_request(
    case: CanonicalCase, *, feedback: Sequence[str] = ()
) -> NarrativeRequest:
    """Public projection of the facts for the LLM; slots follow the public order."""
    place_names = {loc.key: loc.name for loc in case.locations}
    victim = case.victim
    return NarrativeRequest(
        setting=_setting_name(case),
        title=case.title,
        item=NarrativeItem(name=case.stolen_item.name, base=case.stolen_item.base_description),
        victim=NarrativeVictim(
            name=victim.name,
            relation=victim.relation,
            base=victim.base_description,
            times=[format_clock(case.discovery_minute)],
        ),
        locations=[
            NarrativeLocation(
                slot=slot,
                name=loc.name,
                base=loc.base_description,
                times=[],
            )
            for slot, loc in slotted(LOCATION_PREFIX, case.locations)
        ],
        suspects=[
            NarrativeSuspect(
                slot=slot,
                name=s.public.name,
                role=s.public.role,
                base=s.public.base_description,
            )
            for slot, s in slotted(SUSPECT_PREFIX, case.suspects)
        ],
        evidence=[
            NarrativeEvidence(
                slot=slot,
                location=place_names[fact.location_key],
                times=list(clock_times(fact.base_text)),
                mentions=list(fact.mentions),
                base=fact.base_text,
            )
            for slot, fact in slotted(EVIDENCE_PREFIX, case.evidence)
        ],
        feedback=list(feedback) or None,
    )


class CaseWriter:
    """One narrative attempt: request -> provider -> parsed (not yet validated) draft."""

    def __init__(self, *, provider: AiProvider) -> None:
        self._provider = provider

    async def narrate(
        self,
        case: CanonicalCase,
        *,
        narrative_seed: int,
        attempt: int,
        timeout_s: float,
        feedback: Sequence[str] = (),
    ) -> NarrativeDraft:
        """Raise `pydantic.ValidationError` when the answer is not a valid draft."""
        request = build_narrative_request(case, feedback=feedback)
        result = await self._provider.narrate_case(
            request, timeout_s=timeout_s, attempt=attempt, seed=narrative_seed + attempt
        )
        return NarrativeDraft.model_validate_json(result.content)
