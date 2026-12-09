"""Spec: ADR-0026, option A (S1). Module B writes a merge decision, the merge's durable
intent, into the change set's record in one write conditional on the record's revision, and
admitting a newer fencing token changes that revision. A holder whose claim was taken over
after it passed the fence check therefore cannot record merge intent, whether the takeover
comes before the write or races it. One merge intent stands per head. Fictional data only."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.content.public.reviews import (
    AcknowledgementRequest,
    ReviewDecision,
    ReviewDecisionId,
    ReviewDecisionKind,
    no_author,
)
from dmw.content.public.versioning import ChangeSetState
from dmw.content.services.reviews.reviews import ReviewService
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.fencing import FencingToken
from dmw.kernel.ids import UserId
from tests.content.reviews.test_reviews import MODEL_CURATOR, _renaming_change_set
from tests.support import in_a_team_by_default

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.versioning import ChangeSetRecord
    from tests.content.in_memory_records import InMemoryContentRecords

pytestmark = pytest.mark.asyncio

_STALE: FencingToken = FencingToken(1)
_NEWER: FencingToken = FencingToken(2)


@pytest.mark.parametrize("takeover", ["after_the_rules", "racing_the_write"])
async def test_a_stale_holder_cannot_record_merge_intent(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
    monkeypatch: pytest.MonkeyPatch,
    takeover: str,
) -> None:
    view, module, question = await _renaming_change_set(content_module)
    change_set = view.record.change_set_id
    change_sets = content_module.change_sets
    covered = frozenset({module, question})
    review = await content_module.reviews.review_view(
        change_set, caller_covered=covered, second_reviewer_required=in_a_team_by_default
    )
    assert review.change_set.check_run is not None
    assert review.conflict_check is not None
    acknowledgement = AcknowledgementRequest(
        check_run_id=review.change_set.check_run.check_run_id,
        conflict_check_id=review.conflict_check.conflict_check_id,
        note="Fictional follow-up.",
    )
    await change_sets.raise_effect_fence(change_set, _STALE)

    with monkeypatch.context() as patch:
        if takeover == "after_the_rules":
            admitted = ReviewService._admitted  # noqa: SLF001 - the moment after the check

            async def taken_over_after_rules(self: ReviewService, *args: object, **kwargs: object):  # type: ignore[no-untyped-def]  # noqa: ANN202
                result = await admitted(self, *args, **kwargs)  # type: ignore[arg-type]
                await change_sets.raise_effect_fence(change_set, _NEWER)
                return result

            patch.setattr(ReviewService, "_admitted", taken_over_after_rules)
        else:
            write = content_records.change_sets.replace

            async def taken_over_before_the_write(record: ChangeSetRecord) -> None:
                if (
                    record.pending_decisions
                    and (await change_sets.change_set(change_set)).effect_fence == _STALE
                ):
                    await change_sets.raise_effect_fence(change_set, _NEWER)
                await write(record)

            patch.setattr(content_records.change_sets, "replace", taken_over_before_the_write)
        with pytest.raises(DmwError) as refused:
            await content_module.reviews.merge(
                change_set,
                reviewed_head=view.diff.head,
                covered_items=covered,
                acknowledgement=acknowledgement,
                reason="Fictional stale merge.",
                actor=MODEL_CURATOR,
                second_reviewer_required=no_author,
                fence=_STALE,
            )

    assert refused.value.code is ErrorCode.CONTENT_VERSION_CONFLICT
    assert refused.value.details["reason"] == "stale_fencing_token"
    record = await change_sets.change_set(change_set)
    assert record.state is ChangeSetState.OPEN
    assert record.pending_decisions == ()
    assert await content_records.review_decisions.list_for(change_set) == []


async def test_one_merge_intent_stands_per_head(content_module: ContentModule) -> None:
    """A second merge decision on the same head returns the first, unrecorded."""
    view, module, _ = await _renaming_change_set(content_module)
    change_set = view.record.change_set_id
    first = ReviewDecision(
        decision_id=ReviewDecisionId.generate(),
        change_set_id=change_set,
        reviewed_head=view.diff.head,
        reviewer=MODEL_CURATOR,
        kind=ReviewDecisionKind.MERGE,
        covered_items=frozenset({module}),
        comment="Fictional first merge.",
        acknowledgement=None,
        at=view.record.opened_at,
    )
    second = replace(
        first,
        decision_id=ReviewDecisionId.generate(),
        reviewer=UserId.generate(),
        comment="Fictional second merge.",
    )

    assert await content_module.change_sets.record_decision(first) == first
    assert await content_module.change_sets.record_decision(second) == first
    review = await content_module.reviews.review_view(
        change_set, caller_covered=frozenset(), second_reviewer_required=in_a_team_by_default
    )
    assert [decision.decision_id for decision in review.decisions] == [first.decision_id]
