"""What the caller may do on a review now (reviews.md R-1 to R-3, SOT-02 slice 1). Pure: the
review B computed, and module A's permission and module C's review step given as values, in;
decisions out.

Each action is refused by the first rule its command refuses from, in the command's order, so
an offer and its command never disagree: merge's empty change set; C's review step, when one
decides the change set; who the caller is (coverage, A's permission); the change set's state;
then what must happen first. Four eyes limits what an approval counts for, not who decides:
deciding follows the items the caller curates; merging, what their coverage counts for
(`caller_can_merge`).
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, override

from dmw.content.domain.change_sets import (
    CHANGE_SET_STATE_MACHINE,
    STATES_THAT_TAKE_COMMITS,
    ChangeSetEvent,
    ChangeSetState,
)
from dmw.kernel.action_decisions import (
    ActionDecision,
    DecisionRefusal,
    PermissionRefusal,
    RefusalConcern,
    StepRefusal,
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
    EDIT = "edit"
    """Change its items and resolve its possible duplicates from the review."""
    REQUEST_REVIEW = "request_review"
    """Ask a project member to look at it."""
    PROPOSE_CANDIDATE = "propose_candidate"
    """Propose that a term it adds may duplicate an existing one."""
    RERUN_CONFLICT_CHECK = "rerun_conflict_check"
    """Check the head again: its checks and its conflict check (`run_checks`), which a head
    no check run covers needs before it merges (R-3)."""


class ReviewRefusal(DecisionRefusal):
    """Why a review action is not open to the caller now."""

    NOTHING_TO_REVIEW = "nothing_to_review"
    """The change set changes no item: there is nothing to merge (R-1)."""
    CHANGE_SET_STATE = "change_set_state"
    """The change set's state doesn't take it: decisions wait for an open change set, a
    resubmission for one sent back, and nothing decides a merged or scrapped one."""
    CURATES_NONE = "curates_none"
    """The caller curates none of the changed items."""
    APPROVALS_MISSING = "approvals_missing"
    """A changed item still needs an approval that counts, by one of its curators, on this
    head (R-2)."""
    MERGE_BLOCKED = "merge_blocked"
    """The head is inconsistent, adds shapes violations or was not checked, and no
    acknowledgement merges it (R-3). Also while what blocks it was not read: conservative,
    not the command's own refusal, a contract choice."""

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


class ReviewAction(
    ActionDecision[ReviewActionName, ReviewRefusal | PermissionRefusal | StepRefusal]
):
    """One review action and whether the caller may take it now; a refusal that is module A's
    permission or module C's review step carries its owner's code."""


def review_actions(
    view: ReviewView,
    *,
    may_propose: bool,
    may_comment: bool,
    answering: StepRefusal | None,
    blocked_beside: bool = False,
) -> list[ReviewAction]:
    """`may_propose`: module A's PROPOSE_CHANGE in the change set's project, which editing,
    a resubmission and a conflict check's rerun need, and the scrapping of a change set that
    changes nothing (R-1). `may_comment`: A's COMMENT there, which asking for a review and
    proposing a possible duplicate need. `answering`: module C's refusal of the Run's review
    step the decisions answer through. `blocked_beside`: a block the review's own rules don't
    read (maintained items, the document view) refuses the merge as theirs do."""
    state = view.change_set.record.state
    touched = bool(view.change_set.diff.items)
    curating = None if view.summary.caller_curates else ReviewRefusal.CURATES_NONE
    proposing = None if may_propose else PermissionRefusal.MISSING_PERMISSION
    blocks = view.merge_blocks
    merging = (
        None if view.summary.caller_can_merge else ReviewRefusal.APPROVALS_MISSING,
        None
        if blocks is not None and not blocks.any and not blocked_beside
        else ReviewRefusal.MERGE_BLOCKED,
    )
    # A merge also covers the caller's own routine work (F-A); approving and marking do not.
    merge_coverage = (
        None if view.summary.caller_curates or view.summary.caller_own_work else curating
    )
    scrapping = curating if touched else proposing
    empty = None if touched else ReviewRefusal.NOTHING_TO_REVIEW
    # Commits, review requests and possible duplicates: while it takes commits
    # (`commit_to_change_set`, `ReviewRequestService.request`, `CandidateService`).
    reviewed = None if state in STATES_THAT_TAKE_COMMITS else ReviewRefusal.CHANGE_SET_STATE
    commenting = None if may_comment else PermissionRefusal.MISSING_PERMISSION
    name, event = ReviewActionName, ChangeSetEvent
    return [
        _decided(name.APPROVE, answering, curating, _taken(state, None)),
        _decided(name.REQUEST_CHANGES, answering, curating, _taken(state, event.SEND_BACK)),
        _decided(name.SCRAP, answering, scrapping, _taken(state, event.SCRAP)),
        _decided(
            name.MERGE, empty, answering, merge_coverage, _taken(state, event.MERGE), *merging
        ),
        _decided(name.RESUBMIT, proposing, _taken(state, event.RESUBMIT)),
        _decided(name.EDIT, proposing, reviewed),
        _decided(name.REQUEST_REVIEW, commenting, reviewed),
        _decided(name.PROPOSE_CANDIDATE, commenting, reviewed),
        # Who curates may check too: an unchecked head's merge waits for it (R-3). A merged or
        # scrapped change set keeps its findings as they were (`require_open_for_checks`).
        _decided(
            name.RERUN_CONFLICT_CHECK,
            None if view.summary.caller_curates else proposing,
            reviewed,
        ),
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
    action: ReviewActionName, *refusals: ReviewRefusal | PermissionRefusal | StepRefusal | None
) -> ReviewAction:
    """Refused by the first rule that refuses, in the order the module says."""
    first = next((refusal for refusal in refusals if refusal is not None), None)
    return ReviewAction(action=action, refusal=first)
