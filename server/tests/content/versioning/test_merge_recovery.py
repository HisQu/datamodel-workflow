"""Merge intent survives interruptions between the audit, Git and state writes."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock

import pytest

from dmw.content.public.reviews import AcknowledgementRequest, ReviewDecisionKind
from dmw.content.public.versioning import ChangeSetState
from dmw.content.services.change_sets.change_sets import ChangeSetService
from tests.content.reviews.test_reviews import MODEL_CURATOR, _renaming_change_set

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from tests.content.in_memory_records import InMemoryContentRecords


@pytest.mark.asyncio
@pytest.mark.parametrize("boundary", ["decision", "git", "state", "response"])
async def test_merge_retry_preserves_one_decision_and_acknowledgement(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
    monkeypatch: pytest.MonkeyPatch,
    boundary: str,
) -> None:
    view, module, question = await _renaming_change_set(content_module)
    change_set = view.record.change_set_id
    covered = frozenset({module, question})
    review = await content_module.reviews.review_view(change_set, caller_covered=covered)
    assert review.change_set.check_run is not None
    assert review.conflict_check is not None
    acknowledgement = AcknowledgementRequest(
        check_run_id=review.change_set.check_run.check_run_id,
        conflict_check_id=review.conflict_check.conflict_check_id,
        note="Follow-up will repair the fictional example.",
    )

    async def merge() -> object:
        return await content_module.reviews.merge(
            change_set,
            reviewed_head=view.diff.head,
            covered_items=covered,
            acknowledgement=acknowledgement,
            reason="Reviewed fictional rename.",
            actor=MODEL_CURATOR,
        )

    with monkeypatch.context() as patch:
        if boundary == "decision":
            patch.setattr(
                content_records.review_decisions,
                "insert",
                AsyncMock(side_effect=RuntimeError("fault")),
            )
        elif boundary == "git":
            patch.setattr(
                ChangeSetService, "merge_change_set", AsyncMock(side_effect=RuntimeError("fault"))
            )
        elif boundary == "state":
            patch.setattr(ChangeSetService, "_record", AsyncMock(side_effect=RuntimeError("fault")))
        else:
            original = ChangeSetService.merge_change_set

            async def fail_after_merge(
                self: ChangeSetService, *args: object, **kwargs: object
            ) -> None:
                await original(self, *args, **kwargs)  # type: ignore[arg-type]
                message = "fault"
                raise RuntimeError(message)

            patch.setattr(ChangeSetService, "merge_change_set", fail_after_merge)
        with pytest.raises(RuntimeError, match="fault"):
            await merge()

    decisions = await content_records.review_decisions.list_for(change_set)
    assert len(decisions) == (0 if boundary == "decision" else 1)
    await merge()
    await merge()
    recovered = await content_module.reviews.review_view(change_set, caller_covered=covered)
    assert recovered.change_set.record.state is ChangeSetState.MERGED
    assert len(recovered.decisions) == 1
    decision = recovered.decisions[0]
    assert decision.kind is ReviewDecisionKind.MERGE
    assert decision.reviewer == MODEL_CURATOR
    assert decision.acknowledgement is not None
    assert decision.acknowledgement.note == acknowledgement.note
    if decisions:
        assert decision == decisions[0]
