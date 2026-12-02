"""Spec: an export records what a merge acknowledged from the merge-time evidence (saved_runs.py
`_acknowledged_conflicts`): the findings of the conflict check its acknowledgement names, never
those of a later check, and it stops when that evidence is gone or incomplete. Fictional data,
no server: the export reads its review through a stand-in client.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import pytest

from dmw.seeding import saved_runs
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.saved_runs import RecordedConflict

if TYPE_CHECKING:
    from pydantic import JsonValue

TERM = "https://example.org/fictional#Petition"
EXAMPLE = "01a00000-0000-7000-8000-0000000000e1"
LABELS = "01a00000-0000-7000-8000-0000000000e2"
ACKNOWLEDGED = "01a00000-0000-7000-8000-0000000c0c01"


def _finding(level: str, item_id: str) -> JsonValue:
    return {"level": level, "kind": "term_used", "term": TERM, "item": {"item_id": item_id}}


def _review(
    *,
    check_id: str = ACKNOWLEDGED,
    counted: int = 1,
    acknowledged: int | None = 1,
) -> dict[str, JsonValue]:
    """A merged review whose stored check lists one conflict, one check-level finding, one
    at level info and a dependent; its merge acknowledged `acknowledged` conflicts of
    `ACKNOWLEDGED`, or nothing (`None`)."""
    acknowledgement: JsonValue = (
        None
        if acknowledged is None
        else {
            "conflict_check_id": ACKNOWLEDGED,
            "note": "A fictional curator looked at them.",
            "open_findings": {"conflict_finding_count": acknowledged},
        }
    )
    return {
        "conflict_check": {
            "conflict_check_id": check_id,
            "counts": {"conflict": counted, "check": 1, "info": 1},
            "findings": [
                _finding("conflict", EXAMPLE),
                _finding("check", LABELS),
                _finding("info", "01a00000-0000-7000-8000-0000000000e3"),
            ],
            "dependents": [
                {"level": "conflict", "kind": "result", "term": TERM, "identifier": "thread#1"}
            ],
        },
        "decisions": [
            {"kind": "approve", "acknowledgement": None},
            {"kind": "merge", "acknowledgement": acknowledgement},
        ],
    }


@dataclass
class _StandIn:
    review: dict[str, JsonValue]

    def json(self, *_arguments: object, **_keywords: object) -> JsonValue:
        return self.review


def _recorded(review: dict[str, JsonValue]) -> tuple[RecordedConflict, ...]:
    return saved_runs._acknowledged_conflicts(  # noqa: SLF001 - the export rule under test
        _StandIn(review),  # type: ignore[arg-type]
        "01a00000-0000-7000-8000-00000000c5e7",
    )


def test_a_merge_records_the_findings_of_the_check_it_acknowledged() -> None:
    """What the curator was shown, at levels conflict and check; not information, and not
    the dependents each read computes anew."""
    assert _recorded(_review()) == (
        RecordedConflict(kind="term_used", term=TERM, used_by=EXAMPLE),
        RecordedConflict(kind="term_used", term=TERM, used_by=LABELS),
    )


def test_a_merge_that_acknowledged_nothing_records_no_finding() -> None:
    assert _recorded(_review(acknowledged=None)) == ()


@pytest.mark.parametrize(
    "review",
    [
        _review(check_id="01a00000-0000-7000-8000-0000000c0c02"),  # a check run after the merge
        _review(counted=2, acknowledged=2),  # it counts more than it lists
        _review(acknowledged=3),  # not the check the curator saw
    ],
    ids=["a later check", "an incomplete list", "another count"],
)
def test_an_export_without_the_merge_time_findings_stops(review: dict[str, JsonValue]) -> None:
    with pytest.raises(SeedingFailedError, match="not exported"):
        _recorded(review)


def test_a_merged_change_set_without_its_merge_decision_stops() -> None:
    review = _review()
    review["decisions"] = []

    with pytest.raises(SeedingFailedError, match="no merge decision"):
        _recorded(review)
