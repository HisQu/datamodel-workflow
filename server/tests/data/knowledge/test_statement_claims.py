"""Spec: R6 (workflow design proposal 0.8) adds a claim to each statement of instance data,
and the server's database is permanent: a statement stored before R6 reads as explicit, and
an explicit statement dumps as it did, so recorded facts, their digests and the Thread log
keep their bytes. Only a statement that claims otherwise carries the field."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.data import RecordedStatement
from dmw.kernel.checks import ClaimKind
from dmw.threads.domain.turn_entries import InstanceStatement

_STORED_BEFORE_R6: Final = {
    "triples": ['<urn:dmw:entity:ada> <http://example.invalid/fictional#name> "Ada" .'],
    "evidence": [
        {
            "segment": "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8bd5@" + "1" * 40 + "#entry.1",
            "start": 0,
            "end": 3,
            "quote": "Ada",
        }
    ],
    "note": "",
}


@pytest.mark.parametrize("model", [RecordedStatement, InstanceStatement])
def test_a_statement_stored_before_claims_reads_and_dumps_as_it_did(
    model: type[RecordedStatement | InstanceStatement],
) -> None:
    statement = model.model_validate(_STORED_BEFORE_R6)

    assert statement.claim is ClaimKind.EXPLICIT
    assert statement.model_dump(mode="json") == _STORED_BEFORE_R6


@pytest.mark.parametrize("model", [RecordedStatement, InstanceStatement])
@pytest.mark.parametrize("claim", [ClaimKind.UNRESOLVED, ClaimKind.INTERPRETIVE])
def test_a_statement_that_claims_otherwise_keeps_its_claim(
    model: type[RecordedStatement | InstanceStatement], claim: ClaimKind
) -> None:
    stored = {**_STORED_BEFORE_R6, "claim": claim.value}

    statement = model.model_validate(stored)

    assert statement.claim is claim
    assert statement.model_dump(mode="json") == stored
