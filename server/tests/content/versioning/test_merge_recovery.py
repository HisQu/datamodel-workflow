"""Merge intent survives interruptions between the audit, Git and state writes."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final
from unittest.mock import AsyncMock

import pytest

from dmw.content.public.project import ReplaceItem
from dmw.content.public.reviews import AcknowledgementRequest, ReviewDecisionKind
from dmw.content.public.versioning import ChangeSetState
from dmw.content.services.change_sets.change_sets import ChangeSetService
from dmw.content.services.reviews import reviews as review_service
from dmw.kernel.errors import DmwError, ErrorCode
from tests.content.conflicts.test_conflict_check import CORE, _core
from tests.content.reviews.test_reviews import MODEL_CURATOR, _renaming_change_set
from tests.support import admit_any_pins, in_a_team_by_default, sole_curator

RENAMED: Final = CORE.replace("ex:Monk", "ex:Monastic")
INCONSISTENT: Final = (
    "ex:Monastic owl:disjointWith ex:Monastery .\nex:gerold a ex:Monastic , ex:Monastery .\n"
)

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
    review = await content_module.reviews.review_view(
        change_set, caller_covered=covered, second_reviewer_required=in_a_team_by_default
    )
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
            second_reviewer_required=sole_curator,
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
    recovered = await content_module.reviews.review_view(
        change_set, caller_covered=covered, second_reviewer_required=in_a_team_by_default
    )
    assert recovered.change_set.record.state is ChangeSetState.MERGED
    assert len(recovered.decisions) == 1
    decision = recovered.decisions[0]
    assert decision.kind is ReviewDecisionKind.MERGE
    assert decision.reviewer == MODEL_CURATOR
    assert decision.acknowledgement is not None
    assert decision.acknowledgement.note == acknowledgement.note
    if decisions:
        assert decision == decisions[0]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("stopped", "refused_with"),
    [
        ("before git", ErrorCode.MERGE_BLOCKED_UNCHECKED),
        ("before git, checked since", ErrorCode.MERGE_BLOCKED_BY_INCONSISTENCY),
        ("after git", None),
    ],
)
async def test_a_merge_recorded_on_an_unchecked_head_is_retried_only_once_checked(
    content_module: ContentModule,
    monkeypatch: pytest.MonkeyPatch,
    stopped: str,
    refused_with: ErrorCode | None,
) -> None:
    """R-3: an earlier release recorded merges of heads no check run covered. Retried after
    the upgrade, such a merge publishes nothing unchecked, nor what its checks block since;
    one Git already merged completes as recorded. Fictional: a renamed monk who is also a
    monastery, committed where the write's checks did not run."""
    view, module, question = await _renaming_change_set(content_module)
    change_set = view.record.change_set_id
    covered = frozenset({module, question})
    unchecked = await content_module.project_change_sets.commit_item_edits(
        change_set,
        expected_head=view.diff.head,
        edits=[ReplaceItem(item_id=module.item_id, content=_core(RENAMED + INCONSISTENT))],
        actor=MODEL_CURATOR,
        run_checks=False,
        admit_pins=admit_any_pins,
    )
    assert unchecked.check_run is None

    async def merge() -> object:
        return await content_module.reviews.merge(
            change_set,
            reviewed_head=unchecked.diff.head,
            covered_items=covered,
            acknowledgement=AcknowledgementRequest(
                check_run_id=None, conflict_check_id=None, note="Recorded by an earlier release."
            ),
            reason="Reviewed fictional rename.",
            actor=MODEL_CURATOR,
            second_reviewer_required=sole_curator,
        )

    with monkeypatch.context() as earlier_release:
        earlier_release.setattr(review_service, "require_mergeable", AsyncMock())
        # The record's write follows Git's merge (`ChangeSetService.merge_change_set`).
        boundary = "_record" if stopped == "after git" else "merge_change_set"
        earlier_release.setattr(
            ChangeSetService, boundary, AsyncMock(side_effect=RuntimeError("fault"))
        )
        with pytest.raises(RuntimeError, match="fault"):
            await merge()

    if stopped == "before git, checked since":
        await content_module.project_change_sets.run_checks(change_set)
    if refused_with is None:
        await merge()
    else:
        with pytest.raises(DmwError) as refused:
            await merge()
        assert refused.value.code is refused_with
    after = await content_module.project_change_sets.change_set_view(change_set)
    merged = after.record.state is ChangeSetState.MERGED
    assert merged is (refused_with is None)
