"""Spec: a bulk decision on results leaves out what must be decided on its own (#100, #180;
Johannes, 13 Nov 19:58: an uncertain result stays unresolved, never accepted or rejected in
bulk). A result already decided is left out, and so is one holding a statement the passage
leaves ambiguous (`unresolved`), and one whose acceptance would close another proposal of its
lineage, which its own decision confirms first. When the curator checks the selection, a
result that fails its checks or cannot be checked is left out too; the checks themselves,
an interpretive statement refused among them, are module B's and tested there. Pure."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

import pytest

from dmw.data import (
    BulkDecisionRefusal,
    CurationDecisionKind,
    CurationState,
    ExtractionRecord,
    InstanceDataFacts,
    RecordedStatement,
    bulk_refusal,
    checks_refusal,
)
from dmw.kernel.checks import CheckStatus, ClaimKind
from tests.data.knowledge.persistence.fictional_records import decision, extraction

_MODEL: Final = "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8bd6@" + "2" * 40
_SEGMENT: Final = "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8bd5@" + "1" * 40 + "#entry.1"


def _statement(claim: ClaimKind) -> RecordedStatement:
    return RecordedStatement.model_validate(
        {
            "triples": ['<urn:dmw:entity:ada> <http://example.invalid/fictional#name> "Ada" .'],
            "evidence": [{"segment": _SEGMENT, "start": 0, "end": 3, "quote": "Ada"}],
            "note": "",
            "claim": claim.value,
        }
    )


def _instance_data(*claims: ClaimKind) -> ExtractionRecord:
    record = extraction()
    facts = record.facts.model_copy(
        update={
            "instance_data": InstanceDataFacts.model_validate(
                {
                    "model": _MODEL,
                    "statements": [_statement(claim).model_dump(mode="json") for claim in claims],
                }
            ),
            "label_list": None,
            "annotations": (),
            "labels": (),
        }
    )
    return record.model_copy(update={"facts": facts})


@pytest.mark.parametrize("claims", [(), (ClaimKind.EXPLICIT,), (ClaimKind.INTERPRETIVE,)])
def test_a_proposed_result_with_nothing_ambiguous_may_be_decided_with_others(
    claims: tuple[ClaimKind, ...],
) -> None:
    record = extraction() if not claims else _instance_data(*claims)

    assert bulk_refusal(record, [record]) is None


def test_a_result_with_an_ambiguous_statement_stays_open_for_its_own_decision() -> None:
    record = _instance_data(ClaimKind.EXPLICIT, ClaimKind.UNRESOLVED)

    assert bulk_refusal(record, [record]) is BulkDecisionRefusal.UNCERTAIN_STATEMENT


@pytest.mark.parametrize(
    ("state", "kind"),
    [
        (CurationState.ACCEPTED, CurationDecisionKind.ACCEPT),
        (CurationState.REJECTED, CurationDecisionKind.REJECT),
    ],
)
def test_a_decided_result_is_never_decided_again_in_bulk(
    state: CurationState, kind: CurationDecisionKind
) -> None:
    record = extraction()
    decided = record.model_copy(update={"state": state, "decisions": (decision(record, kind),)})

    assert bulk_refusal(decided, [decided]) is BulkDecisionRefusal.RESULT_DECIDED


def test_a_result_whose_acceptance_closes_a_newer_proposal_stays_open_for_its_own_decision() -> (
    None
):
    record = extraction()
    newer = extraction(output_entry=8)
    newer = newer.model_copy(
        update={
            "facts": newer.facts.model_copy(
                update={"recorded_at": record.facts.recorded_at + timedelta(minutes=1)}
            )
        }
    )

    assert bulk_refusal(record, [record, newer]) is BulkDecisionRefusal.CLOSES_OTHER_PROPOSALS
    assert bulk_refusal(newer, [record, newer]) is None


@pytest.mark.parametrize(
    ("status", "refusal"),
    [
        (CheckStatus.PASSED, None),
        (CheckStatus.FAILED, BulkDecisionRefusal.FAILS_ITS_CHECKS),
        (CheckStatus.CANNOT_RUN, BulkDecisionRefusal.CHECKS_CANNOT_RUN),
    ],
)
def test_only_a_result_that_passes_its_checks_stays_in_a_checked_selection(
    status: CheckStatus, refusal: BulkDecisionRefusal | None
) -> None:
    assert checks_refusal(status) is refusal
