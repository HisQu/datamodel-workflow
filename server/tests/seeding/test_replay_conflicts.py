"""Spec: a replay acknowledges again only the conflicts its recorded merge acknowledged
(change_set_replay.py `_merge`). Any other conflict, such as an item that uses the changed term
since, stops seeding for a curator, as the loader's own change sets do. Fictional data, no
server: the replay reads its review through a stand-in client.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pytest

from dmw.seeding import change_set_replay
from dmw.seeding.change_set_answers import ReviewState
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.review_reads import REVIEWED_LEVELS, open_conflicts
from dmw.seeding.saved_runs import RecordedConflict, ReplayedChangeSet

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

TERM = "https://example.org/fictional#Petition"
EXAMPLE = "01a00000-0000-7000-8000-0000000000e1"
LABELS = "01a00000-0000-7000-8000-0000000000e2"
HEAD = "c0ffee0000000000000000000000000000000000"


def _findings(conflicts: int) -> dict[str, JsonValue]:
    """What is open at the head, as the review reads it: `conflicts` conflict findings."""
    return {
        "check_run_missing": False,
        "failing_check_ids": [],
        "not_runnable_check_ids": [],
        "conflict_check_missing": False,
        "conflict_finding_count": conflicts,
        "needs_acknowledgement": conflicts > 0,
    }


def _review(*users: str, counted: int | None = None) -> dict[str, JsonValue]:
    """A review read with one conflict-level `term_used` finding per item in `users`, and a
    finding at level info, which needs no look."""
    found = [RecordedConflict(kind="term_used", term=TERM, used_by=user) for user in users]
    return review_of(found, counted=counted)


def review_of(
    found: Sequence[RecordedConflict], *, counted: int | None = None
) -> dict[str, JsonValue]:
    """A review read with a conflict-level finding for each of `found`, and a finding at level
    info, which needs no look."""
    conflicts = len(found) if counted is None else counted
    findings: list[JsonValue] = [
        {"level": "conflict", "kind": f.kind, "term": f.term, "item": {"item_id": f.used_by}}
        for f in found
    ]
    notice: JsonValue = {
        "level": "info",
        "kind": "term_used",
        "term": TERM,
        "item": {"item_id": "n"},
    }
    findings.append(notice)
    return {
        "review": {"checks": {"check_run_id": "fictional-check-run"}},
        "open_findings": _findings(conflicts),
        "conflict_check": {
            "conflict_check_id": "fictional-conflict-check",
            "counts": {"conflict": conflicts},
            "findings": findings,
            "dependents": [],
        },
    }


def _state(conflicts: int) -> ReviewState:
    return ReviewState.model_validate(
        {
            "review": {
                "change_set": {"change_set_id": "replay", "title": "t", "state": "open"},
                "head": HEAD,
                "items": [],
            },
            "summary": {"caller_can_merge": True},
            "open_findings": _findings(conflicts),
        }
    )


def _recorded(*users: str, recorded: bool = True) -> ReplayedChangeSet:
    return ReplayedChangeSet(
        recorded_change_set_id="01a00000-0000-7000-8000-00000000c5e7",
        title="Fictional repin",
        merged=True,
        merge_reason="A fictional repin a curator merged.",
        items=(),
        acknowledged_conflicts=tuple(
            RecordedConflict(kind="term_used", term=TERM, used_by=user) for user in users
        )
        if recorded
        else None,
    )


@dataclass
class _StandIn:
    """Answers the review read with `review` and records each merge."""

    review: dict[str, JsonValue]
    merges: list[JsonValue] = field(default_factory=list)

    def json(self, *_arguments: object, **_keywords: object) -> JsonValue:
        return self.review

    def merge(self, *_arguments: object, acknowledgement: JsonValue = None) -> None:
        self.merges.append(acknowledgement)


def _merge(api: _StandIn, change_set: ReplayedChangeSet, conflicts: int) -> None:
    change_set_replay._merge(  # noqa: SLF001 - the merge rule under test
        api,  # type: ignore[arg-type]
        "replay",
        change_set,
        _state(conflicts),
        historical=True,
    )


def test_conflicts_the_record_holds_are_acknowledged_again() -> None:
    api = _StandIn(_review(EXAMPLE))

    _merge(api, _recorded(EXAMPLE, LABELS), conflicts=1)

    (acknowledgement,) = api.merges
    assert isinstance(acknowledgement, dict)
    assert acknowledgement["conflict_check_id"] == "fictional-conflict-check"


@pytest.mark.parametrize(
    ("review", "record"),
    [
        (_review(EXAMPLE, LABELS), _recorded(EXAMPLE)),  # an item that uses the term since
        (_review(EXAMPLE, counted=2), _recorded(EXAMPLE)),  # more counted than listed
    ],
    ids=["a new user of the term", "unlisted conflicts"],
)
def test_a_conflict_the_record_does_not_name_stops_seeding_unmerged(
    review: dict[str, JsonValue], record: ReplayedChangeSet
) -> None:
    api = _StandIn(review)

    with pytest.raises(SeedingFailedError, match="curator's look"):
        _merge(api, record, conflicts=2)

    assert api.merges == []


def test_a_record_from_before_conflicts_were_recorded_is_acknowledged_as_before() -> None:
    """Histories exported before records named their conflicts (RG's 01 to 05) hold no
    finding to compare: their replay acknowledges with the recorded reason, as before."""
    api = _StandIn(_review(EXAMPLE))

    _merge(api, _recorded(recorded=False), conflicts=1)

    assert len(api.merges) == 1


def test_what_a_curator_was_shown_is_conflicts_and_checks_not_information() -> None:
    """An export records what the merged review showed its curator (conflict and check
    levels), so a replay that grades a shown finding more severely still matches it."""
    review = _review(EXAMPLE)
    check = review["conflict_check"]
    assert isinstance(check, dict)
    findings = check["findings"]
    assert isinstance(findings, list)
    findings.append(
        {"level": "check", "kind": "term_used", "term": TERM, "item": {"item_id": LABELS}}
    )

    assert open_conflicts(review, REVIEWED_LEVELS) == frozenset(
        {("term_used", TERM, EXAMPLE), ("term_used", TERM, LABELS)}
    )
    assert open_conflicts(review) == frozenset({("term_used", TERM, EXAMPLE)})


def test_a_review_names_its_conflict_level_findings_and_dependents_only() -> None:
    review = _review(EXAMPLE)
    check = review["conflict_check"]
    assert isinstance(check, dict)
    check["dependents"] = [
        {"level": "conflict", "kind": "result", "term": TERM, "identifier": "thread#1"},
        {"level": "info", "kind": "result", "term": TERM, "identifier": "thread#2"},
    ]

    assert open_conflicts(review) == frozenset(
        {
            ("term_used", TERM, EXAMPLE),
            ("dependent result", TERM, "thread#1"),
        }
    )
    assert open_conflicts(_review(EXAMPLE, counted=3)) is None
