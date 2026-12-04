"""Spec: #100 and the orchestrator's decision of 19 Nov (on Johannes's delegation of 15:27; he
may reverse): a decision given to several results together is stored as one optional `bulk`
on each result's own decision. The reader ships before the writer, so a server that reads it
can stand in for one that writes it; a decision without it keeps its stored bytes. Fictional
values only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.data import CurationDecision
from dmw.data.knowledge.persistence.stored_values import stored_value
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from pydantic import JsonValue

_SINGLE: dict[str, JsonValue] = {
    "decision_id": "01900000-0000-7000-8000-000000000001",
    "extraction": "01900000-0000-7000-8000-000000000002#4",
    "kind": "accept",
    "curator": "01900000-0000-7000-8000-000000000003",
    "comment": "",
    "at": "2026-11-19T15:00:00Z",
    "answer_key": "01900000-0000-7000-8000-000000000002:human-input:bulk-1",
}


def test_a_stored_bulk_decision_reads_back_and_a_single_one_keeps_its_bytes() -> None:
    together = stored_value(CurationDecision, {**_SINGLE, "bulk": {"bulk_id": "bulk-1", "size": 3}})
    assert together.bulk is not None
    assert (together.bulk.bulk_id, together.bulk.size) == ("bulk-1", 3)

    single = stored_value(CurationDecision, _SINGLE)
    assert single.bulk is None
    assert "bulk" not in single.model_dump(mode="json")


def test_a_bulk_of_fewer_than_two_results_is_no_stored_decision() -> None:
    with pytest.raises(DmwError) as refused:
        stored_value(CurationDecision, {**_SINGLE, "bulk": {"bulk_id": "bulk-1", "size": 1}})
    assert refused.value.code is ErrorCode.STORED_DATA_INVALID
