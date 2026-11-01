"""What the caller may do on a review now (reviews.md R-1 to R-3, SOT-02 slice 1). Pure: the
review B computed and module A's permission, given as a value, in; decisions out.

Each action is refused by the rule its command refuses from, so an offer and its command
never disagree: the change set's state first, then who the caller is, then what must happen
first. Four eyes limits what an approval counts for, not who decides: deciding follows the
items the caller curates; merging, what their coverage counts for (`caller_can_merge`).
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, override

from dmw.content.domain.change_sets import (
    CHANGE_SET_STATE_MACHINE,
    ChangeSetEvent,
    ChangeSetState,
)
from dmw.kernel.action_decisions import (
    ActionDecision,
    DecisionRefusal,
    PermissionRefusal,
    RefusalConcern,
)

if TYPE_CHECKING:
    from dmw.content.reviews.model import ReviewView


class ReviewActionName(StrEnum):
    APPROVE = "approve"
    REQUEST_CHANGES = "request_changes"
    SCRAP = "scrap"
    MERGE = "merge"
    RESUBMIT = "resubmit"
    """Send a change set that was sent back to review again."""


class ReviewRefusal(DecisionRefusal):
    """Why a review action is not open to the caller now."""

    NOTHING_TO_REVIEW = "nothing_to_review"
    """The change set changes no item: it is only scrapped (R-1)."""
    CHANGE_SET_STATE = "change_set_state"
    """The change set's state doesn't take it: decisions wait for an open change set, a
    resubmission for one sent back, and nothing decides a merged or scrapped one."""
    CURATES_NONE = "curates_none"
    """The caller curates none of the changed items."""
    APPROVALS_MISSING = "approvals_missing"
    """A changed item still needs an approval that counts, by one of its curators, on this
    head (R-2)."""
    MERGE_BLOCKED = "merge_blocked"
    """The head is inconsistent or adds shapes violations, and no acknowledgement merges it
    (R-3); also while what blocks it was not read."""

    @property
    @override
    def concern(self) -> RefusalConcern:
        match self:
            case ReviewRefusal.NOTHING_TO_REVIEW | ReviewRefusal.CHANGE_SET_STATE:
                return RefusalConcern.STATE
            case ReviewRefusal.CURATES_NONE:
                return RefusalConcern.VIEWER
            case ReviewRefusal.APPROVALS_MISSING | ReviewRefusal.MERGE_BLOCKED:
                return RefusalConcern.PREREQUISITE


class ReviewAction(ActionDecision[ReviewActionName, ReviewRefusal | PermissionRefusal]):
    """One review action and whether the caller may take it now; a permission module A
    refuses carries A's code."""


def review_actions(view: ReviewView, *, may_propose: bool) -> list[ReviewAction]:
    """`may_propose`: module A's PROPOSE_CHANGE in the change set's project, which a
    resubmission needs, and the scrapping of a change set that changes nothing (R-1)."""
    state = view.change_set.record.state
    touched = bool(view.change_set.diff.items)
    unreviewed = None if touched else ReviewRefusal.NOTHING_TO_REVIEW
    curating = None if view.summary.caller_curates else ReviewRefusal.CURATES_NONE
    proposing = None if may_propose else PermissionRefusal.MISSING_PERMISSION
    blocks = view.merge_blocks
    merging = (
        None if view.summary.caller_can_merge else ReviewRefusal.APPROVALS_MISSING,
        None if blocks is not None and not blocks.any else ReviewRefusal.MERGE_BLOCKED,
    )
    name = ReviewActionName
    return [
        _decided(name.APPROVE, unreviewed, _taken(state, None), curating),
        _decided(
            name.REQUEST_CHANGES, unreviewed, _taken(state, ChangeSetEvent.SEND_BACK), curating
        ),
        _decided(
            name.SCRAP, _taken(state, ChangeSetEvent.SCRAP), curating if touched else proposing
        ),
        _decided(name.MERGE, unreviewed, _taken(state, ChangeSetEvent.MERGE), curating, *merging),
        _decided(name.RESUBMIT, _taken(state, ChangeSetEvent.RESUBMIT), proposing),
    ]


def _taken(state: ChangeSetState, event: ChangeSetEvent | None) -> ReviewRefusal | None:
    """Whether the state takes the transition; an approval, which makes none, needs an open
    change set (`ReviewService.decide`)."""
    taken = (
        state is ChangeSetState.OPEN
        if event is None
        else event in CHANGE_SET_STATE_MACHINE.allowed_events(state)
    )
    return None if taken else ReviewRefusal.CHANGE_SET_STATE


def _decided(
    action: ReviewActionName, *refusals: ReviewRefusal | PermissionRefusal | None
) -> ReviewAction:
    """Refused by the first rule that refuses, in the order the module says."""
    first = next((refusal for refusal in refusals if refusal is not None), None)
    return ReviewAction(action=action, refusal=first)
