"""B's review decisions (SOT-02 slice 1). Spec: the orchestrator's rule of 1 Nov, four eyes
limits what an approval counts for, not who may decide (reviews.md R-1, R-2); every action
offered is one its command accepts. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.reviews import ReviewDecisionKind, review_actions
from tests.content.reviews.test_tool_reviews import AUTHOR, OTHER_CURATOR, _tool_change_set
from tests.support import in_a_team_by_default

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import ItemLocation
    from dmw.kernel.ids import ChangeSetId, UserId


async def _offered(
    content: ContentModule,
    change_set: ChangeSetId,
    caller: UserId,
    curates: frozenset[ItemLocation],
) -> dict[str, str | None]:
    review = await content.reviews.review_view(
        change_set,
        caller_covered=curates,
        caller=caller,
        second_reviewer_required=in_a_team_by_default,
    )
    return {
        action.action: action.refusal
        for action in review_actions(review, may_propose=True, may_comment=True, answering=None)
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "kind",
    [ReviewDecisionKind.APPROVE, ReviewDecisionKind.REQUEST_CHANGES, ReviewDecisionKind.SCRAP],
)
async def test_an_author_curator_decides_on_their_own_tool_but_their_approval_counts_not(
    content_module: ContentModule, kind: ReviewDecisionKind
) -> None:
    view, tool = await _tool_change_set(content_module)
    change_set = view.record.change_set_id

    offered = await _offered(content_module, change_set, AUTHOR, frozenset({tool}))
    decided = await content_module.reviews.decide(
        change_set,
        kind=kind,
        reviewed_head=view.diff.head,
        covered_items=frozenset({tool}),
        comment="A fictional reason.",
        actor=AUTHOR,
        second_reviewer_required=in_a_team_by_default,
    )

    assert offered == {
        "approve": None,
        "request_changes": None,
        "scrap": None,
        "merge": "approvals_missing",
        "resubmit": "change_set_state",
        **dict.fromkeys(("edit", "request_review", "propose_candidate", "rerun_conflict_check")),
    }
    assert decided.summary.uncovered == (tool,), "the author's approval doesn't count"


@pytest.mark.asyncio
async def test_a_curator_of_none_of_the_items_is_refused_every_decision(
    content_module: ContentModule,
) -> None:
    view, _ = await _tool_change_set(content_module)

    offered = await _offered(content_module, view.record.change_set_id, OTHER_CURATOR, frozenset())

    decisions = ("approve", "request_changes", "scrap", "merge")
    refused = {**dict.fromkeys(decisions, "curates_none"), "resubmit": "change_set_state"}
    open_to_members = ("edit", "request_review", "propose_candidate", "rerun_conflict_check")
    assert offered == {**refused, **dict.fromkeys(open_to_members)}


@pytest.mark.asyncio
async def test_a_curator_who_may_not_propose_may_still_check_the_head_again(
    content_module: ContentModule,
) -> None:
    """R-3: an unchecked head blocks the merge until its checks run, so whoever may merge it,
    a curator who may not propose changes included, may ask for them; others may not."""
    view, tool = await _tool_change_set(content_module)
    change_set = view.record.change_set_id

    assert await _rerun_refusal(content_module, change_set, frozenset({tool})) is None
    assert await _rerun_refusal(content_module, change_set, frozenset()) == "missing_permission"


async def _rerun_refusal(
    content: ContentModule, change_set: ChangeSetId, curates: frozenset[ItemLocation]
) -> str | None:
    review = await content.reviews.review_view(
        change_set,
        caller_covered=curates,
        caller=OTHER_CURATOR,
        second_reviewer_required=in_a_team_by_default,
    )
    actions = review_actions(review, may_propose=False, may_comment=True, answering=None)
    return next(action.refusal for action in actions if action.action == "rerun_conflict_check")
