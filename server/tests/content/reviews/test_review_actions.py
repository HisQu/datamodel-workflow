"""B's review decisions (SOT-02 slice 1). Spec: the orchestrator's rule of 1 Nov, four eyes
limits what an approval counts for, not who may decide (reviews.md R-1, R-2); every action
offered is one its command accepts. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.reviews import ReviewDecisionKind, review_actions
from dmw.content.reviews.actions import ReviewActionName, ReviewRefusal
from tests.content.reviews.test_tool_reviews import AUTHOR, OTHER_CURATOR, _tool_change_set

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import ItemLocation
    from dmw.kernel.action_decisions import PermissionRefusal
    from dmw.kernel.ids import ChangeSetId, UserId

NAME: Final = ReviewActionName
DECISIONS: Final = (NAME.APPROVE, NAME.REQUEST_CHANGES, NAME.SCRAP, NAME.MERGE)


async def _offered(
    content: ContentModule,
    change_set: ChangeSetId,
    caller: UserId,
    curates: frozenset[ItemLocation],
) -> dict[ReviewActionName, ReviewRefusal | PermissionRefusal | None]:
    review = await content.reviews.review_view(change_set, caller_covered=curates, caller=caller)
    return {action.action: action.refusal for action in review_actions(review, may_propose=True)}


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
        second_reviewer_required=True,
    )

    assert offered == {
        NAME.APPROVE: None,
        NAME.REQUEST_CHANGES: None,
        NAME.SCRAP: None,
        NAME.MERGE: ReviewRefusal.APPROVALS_MISSING,
        NAME.RESUBMIT: ReviewRefusal.CHANGE_SET_STATE,
    }
    assert decided.summary.uncovered == (tool,), "the author's approval doesn't count"


@pytest.mark.asyncio
async def test_a_curator_of_none_of_the_items_is_refused_every_decision(
    content_module: ContentModule,
) -> None:
    view, _ = await _tool_change_set(content_module)

    offered = await _offered(content_module, view.record.change_set_id, OTHER_CURATOR, frozenset())

    assert offered == {
        **dict.fromkeys(DECISIONS, ReviewRefusal.CURATES_NONE),
        NAME.RESUBMIT: ReviewRefusal.CHANGE_SET_STATE,
    }
