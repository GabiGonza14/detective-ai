"""S3-T1 (Red): accusation models and `validate_accusation`, `app/domain/accusation.py`.

Spec refs: S3-R-2, S3-R-3, S3-R-21; S3-AC-21, S3-AC-22; S3-BR-1; decisions Q-1, Q-2, P-2
(plan 3.1). Target module (does not exist yet; pure domain, no SQL, MCP or HTTP):

    MAX_REASONING_CHARS = 1000; MAX_CITED_EVIDENCE = 5
    class InvalidAccusation(Exception)       never carries the rejected text or ids

    class AccusationInput(Frozen)            frozen, extra="forbid", tuples only; NO constraints:
        suspect_id: str                      (it must be constructible with invalid values, so
        motive_id: str                       that `validate_accusation` is the one that rejects)
        evidence_ids: tuple[str, ...]
        reasoning: str

    class BasisSuspect(Frozen):  id: str; key: str; name: str      key = canonical key ("s1")
    class BasisLocation(Frozen): id: str; key: str; name: str
    class BasisEvidence(Frozen):
        id: str; location_id: str; text: str      public text
        pertinent: bool                           incriminating and subject == the culprit
        discovered: bool                          its location is already inspected
    class BasisEvent(Frozen):
        minute: int; kind: EventKind; actor_key: str | None; location_key: str
    class EvaluationBasis(Frozen)            private data of one game that the evaluation needs
        title: str; discovery_minute: int; victim_name: str; item_name: str
        suspects: tuple[BasisSuspect, ...]            public order
        locations: tuple[BasisLocation, ...]          public order
        evidence: tuple[BasisEvidence, ...]           ALL the evidence of the game, public order
        culprit_id: str; motive_id: str; method_text: str; motive_text: str
        timeline: tuple[BasisEvent, ...]              real timeline, ordered
    It carries NO seed, method_id or suspect-private data.

    validate_accusation(accusation, basis=None) -> AccusationInput
        # Returns the accusation with `reasoning` normalized (NFC, trimmed).
        # Step 1 (basis is None, before the gate, no game needed): motive_id in the catalog
        #   `easy_v1.MOTIVES`; 1..5 evidences without duplicates; reasoning 1..1000 characters
        #   after NFC and trim, with no Cc control except "\\n" and no Cs surrogate.
        # Step 2 (basis given): runs step 1 too, and then the accused is one of the 3 suspects of
        #   the game and each evidence belongs to the game and is already discovered.
        # Any failure -> InvalidAccusation.

`evaluate` and `Evaluation` are specified in `test_scoring.py`.
"""

from __future__ import annotations

import itertools
import unicodedata
import uuid
from typing import Any

import _accusation_helpers as h
import pytest
from _interrogation_helpers import SEEDS, load
from pydantic import ValidationError

from app.domain.catalogs import easy_v1

MAX_REASONING = 1000
BASIS_FIELDS = {
    "title",
    "discovery_minute",
    "victim_name",
    "item_name",
    "suspects",
    "locations",
    "evidence",
    "culprit_id",
    "motive_id",
    "method_text",
    "motive_text",
    "timeline",
}
REASONING_SENTINEL = "ZQX-REASONING-SENTINEL"


def _mod() -> Any:
    return load("app.domain.accusation")


def _setup(seed: int = SEEDS[0]) -> tuple[Any, Any]:
    case = h.unit_case(seed)
    return case, h.make_ids(case)


def _valid(**overrides: Any) -> Any:
    """A valid accusation with some fields replaced (no validation on the copy)."""
    case, ids = _setup()
    return h.make_accusation(case, ids).model_copy(update=overrides)


def _basis(inspected: list[str] | None = None) -> Any:
    case, ids = _setup()
    return h.expected_basis(case, ids, inspected)


def _reject(accusation: Any, basis: Any = None) -> Any:
    module = _mod()
    with pytest.raises(module.InvalidAccusation) as excinfo:
        module.validate_accusation(accusation, basis=basis)
    return excinfo.value


# ---------------------------------------------------------------------------- models
def test_s3_ac21_models_are_frozen_without_constraints_and_use_tuples() -> None:
    module = _mod()
    accusation = module.AccusationInput(
        suspect_id="", motive_id="", evidence_ids=["a", "b"], reasoning=""
    )

    assert accusation.evidence_ids == ("a", "b")
    assert set(module.AccusationInput.model_fields) == {
        "suspect_id",
        "motive_id",
        "evidence_ids",
        "reasoning",
    }
    with pytest.raises(ValidationError):
        accusation.reasoning = "otro"
    assert issubclass(module.InvalidAccusation, Exception)


def test_s3_ac17_evaluation_basis_is_immutable_and_holds_no_seed() -> None:
    basis = _basis()

    assert set(type(basis).model_fields) == BASIS_FIELDS
    with pytest.raises(ValidationError):
        basis.culprit_id = "otro"
    for field in ("suspects", "locations", "evidence", "timeline"):
        assert isinstance(getattr(basis, field), tuple)
    assert len(basis.suspects) == 3
    assert len(basis.locations) == 4
    assert len(basis.evidence) == 5


# ---------------------------------------------------------------------------- step 1: valid
def test_s3_ac21_a_valid_accusation_passes_step_1_without_a_game() -> None:
    accusation = _valid(suspect_id=str(uuid.uuid4()), evidence_ids=(str(uuid.uuid4()),))

    result = _mod().validate_accusation(accusation)

    assert result == accusation  # step 1 does not look at suspects or evidences of any game


@pytest.mark.parametrize("motive_id", [m.id for m in easy_v1.MOTIVES])
def test_s3_ac21_every_catalog_motive_is_accepted(motive_id: str) -> None:
    accusation = _valid(motive_id=motive_id)

    assert _mod().validate_accusation(accusation).motive_id == motive_id


@pytest.mark.parametrize("count", [1, 2, 3, 4, 5])
def test_s3_ac21_one_to_five_distinct_evidences_are_accepted(count: int) -> None:
    ids = tuple(str(uuid.uuid4()) for _ in range(count))

    assert _mod().validate_accusation(_valid(evidence_ids=ids)).evidence_ids == ids


@pytest.mark.parametrize(
    "reasoning",
    [
        "x",
        "x" * MAX_REASONING,
        "primera línea\nsegunda línea",
        "  " + "x" * MAX_REASONING + "  ",
        "é" * MAX_REASONING,
    ],
    ids=["one-char", "exactly-1000", "newline-kept", "1000-after-trim", "1000-after-nfc"],
)
def test_s3_ac22_reasoning_limits_are_accepted(reasoning: str) -> None:
    result = _mod().validate_accusation(_valid(reasoning=reasoning))

    assert result.reasoning == unicodedata.normalize("NFC", reasoning).strip()
    assert 1 <= len(result.reasoning) <= MAX_REASONING


def test_s3_ac22_reasoning_is_normalized_to_nfc_and_trimmed() -> None:
    result = _mod().validate_accusation(_valid(reasoning="  \n Vi a José \t "))

    assert result.reasoning == "Vi a José"
    assert result.evidence_ids == _valid().evidence_ids
    assert result.motive_id == _valid().motive_id


# ---------------------------------------------------------------------------- step 1: invalid
@pytest.mark.parametrize(
    "motive_id",
    [
        "",
        "unknown",
        "GAMBLING_DEBT",
        " revenge",
        "revenge ",
        easy_v1.MOTIVES[0].text,
        "gambling-debt",
    ],
)
def test_s3_ac21_a_motive_outside_the_catalog_is_rejected(motive_id: str) -> None:
    _reject(_valid(motive_id=motive_id))


@pytest.mark.parametrize("count", [0, 6, 7])
def test_s3_ac21_zero_or_more_than_five_evidences_are_rejected(count: int) -> None:
    _reject(_valid(evidence_ids=tuple(str(uuid.uuid4()) for _ in range(count))))


def test_s3_ac21_duplicated_evidences_are_rejected() -> None:
    first, second = str(uuid.uuid4()), str(uuid.uuid4())

    _reject(_valid(evidence_ids=(first, first)))
    _reject(_valid(evidence_ids=(first, second, first)))


@pytest.mark.parametrize(
    "reasoning",
    [
        "",
        "   ",
        "\n\t \r\n",
        "x" * (MAX_REASONING + 1),
        "  " + "x" * (MAX_REASONING + 1) + "  ",
        "é" * MAX_REASONING + "x",
        "texto\x00oculto",
        "texto\x07con campana",
        "texto\x1b[31mcon escape",
        "texto\tcon tabulador",
        "texto\rcon retorno",
        "texto\x7fcon DEL",
        "texto\u0085con NEL",
        "texto\ud800suelto",
    ],
    ids=[
        "empty",
        "spaces-only",
        "whitespace-only",
        "1001",
        "1001-after-trim",
        "1001-after-nfc",
        "nul",
        "bell",
        "escape",
        "tab",
        "carriage-return",
        "delete",
        "nel",
        "lone-surrogate",
    ],
)
def test_s3_ac22_an_invalid_reasoning_is_rejected(reasoning: str) -> None:
    _reject(_valid(reasoning=reasoning))


def test_s3_ac21_the_error_never_carries_the_rejected_text() -> None:
    long_reasoning = REASONING_SENTINEL + "x" * MAX_REASONING
    bad_ids = tuple(str(uuid.uuid4()) for _ in range(6))
    errors = [
        _reject(_valid(reasoning=long_reasoning)),
        _reject(_valid(reasoning="texto\x00" + REASONING_SENTINEL)),
        _reject(_valid(motive_id=REASONING_SENTINEL)),
        _reject(_valid(evidence_ids=bad_ids)),
    ]

    for error in errors:
        message = str(error) + repr(error) + repr(error.args)
        assert REASONING_SENTINEL not in message
        assert not any(evidence_id in message for evidence_id in bad_ids)


# ---------------------------------------------------------------------------- step 2
def _split(case: Any, basis: Any) -> tuple[list[str], list[str]]:
    """Evidence keys that are discovered and not discovered in `basis`."""
    _, ids = _setup()
    by_id = {e.id: e for e in basis.evidence}
    seen = [e.key for e in case.evidence if by_id[ids.evidence[e.key]].discovered]
    unseen = [e.key for e in case.evidence if e.key not in seen]
    return seen, unseen


def _partly_inspected_basis() -> tuple[Any, Any, list[str], list[str]]:
    case, _ = _setup()
    basis = _basis(inspected=[case.locations[0].key])
    seen, unseen = _split(case, basis)
    assert seen
    assert len(unseen) >= 3  # precondition: five evidences over four locations (2/1/1/1)
    return case, basis, seen, unseen


def test_s3_ac21_step_2_accepts_every_discovered_evidence() -> None:
    case, basis, seen, _ = _partly_inspected_basis()
    _, ids = _setup()

    for size in range(1, len(seen) + 1):
        for subset in itertools.combinations(seen, size):
            accusation = h.make_accusation(case, ids, evidence=subset)
            assert _mod().validate_accusation(accusation, basis=basis) == accusation


def test_s3_ac21_step_2_rejects_an_evidence_that_is_not_discovered() -> None:
    case, basis, seen, unseen = _partly_inspected_basis()
    _, ids = _setup()

    for keys in ([unseen[0]], [seen[0], unseen[0]], unseen):
        _reject(h.make_accusation(case, ids, evidence=keys), basis)


def test_s3_ac21_step_2_rejects_an_evidence_of_another_game_or_unknown() -> None:
    case, basis, seen, _ = _partly_inspected_basis()
    _, ids = _setup()
    other_case = h.unit_case(SEEDS[1])
    other_ids = h.make_ids(other_case)
    foreign = other_ids.evidence[other_case.evidence[0].key]
    own = ids.evidence[seen[0]]

    for evidence_ids in ((foreign,), (own, foreign), (str(uuid.uuid4()),), ("",)):
        accusation = h.make_accusation(case, ids, evidence=[seen[0]])
        _reject(accusation.model_copy(update={"evidence_ids": evidence_ids}), basis)


def test_s3_ac21_step_2_accepts_each_of_the_three_suspects() -> None:
    case, basis, seen, _ = _partly_inspected_basis()
    _, ids = _setup()

    for suspect in case.suspects:
        accusation = h.make_accusation(case, ids, accused=suspect.public.key, evidence=seen[:1])
        assert _mod().validate_accusation(accusation, basis=basis) == accusation


def test_s3_ac21_step_2_rejects_an_accused_that_is_not_a_suspect_of_the_game() -> None:
    case, basis, seen, _ = _partly_inspected_basis()
    _, ids = _setup()
    other_case = h.unit_case(SEEDS[1])
    other_suspect = h.make_ids(other_case).suspects[other_case.suspects[0].public.key]
    candidates = (
        other_suspect,
        str(uuid.uuid4()),
        "",
        ids.locations[case.locations[0].key],
        ids.evidence[seen[0]],
        "s1",
    )

    for suspect_id in candidates:
        accusation = h.make_accusation(case, ids, evidence=seen[:1])
        _reject(accusation.model_copy(update={"suspect_id": suspect_id}), basis)


def test_s3_ac21_step_2_still_applies_the_rules_of_step_1() -> None:
    case, basis, seen, _ = _partly_inspected_basis()
    _, ids = _setup()
    valid = h.make_accusation(case, ids, evidence=seen[:1])

    _reject(valid.model_copy(update={"motive_id": "unknown"}), basis)
    _reject(valid.model_copy(update={"reasoning": "   "}), basis)
    _reject(valid.model_copy(update={"evidence_ids": ()}), basis)
    _reject(valid.model_copy(update={"evidence_ids": (valid.evidence_ids[0],) * 2}), basis)


def test_s3_ac21_step_2_returns_the_normalized_accusation() -> None:
    case, basis, seen, _ = _partly_inspected_basis()
    _, ids = _setup()
    accusation = h.make_accusation(case, ids, evidence=seen[:1], reasoning="  Vi a José  ")

    result = _mod().validate_accusation(accusation, basis=basis)

    assert result.reasoning == "Vi a José"
