"""What waits for one person in review (curation-ui.md CU-10, Q-124). Pure.

Curators do the final inspection and merge; people propose. So the inbox has four
sections: change sets waiting for my decision (I curate a touched item without my
approval on the head, or someone asked me), my proposals sent back to me with comments,
my open proposals and what they wait for, and what was merged recently. A change set I
proposed stays in my own sections, so nothing shows twice.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from dmw.content.domain.change_sets import ChangeSetEvent, ChangeSetState
from dmw.content.reviews.requests import ReviewRequestState

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content.domain.change_sets import ChangeSetHistoryEntry
    from dmw.content.reviews.model import ReviewListEntry
    from dmw.content.reviews.requests import ReviewRequest
    from dmw.kernel.ids import ChangeSetId, ThreadId, UserId


@dataclass(frozen=True, slots=True)
class InboxEntry:
    review: ReviewListEntry
    requests: tuple[ReviewRequest, ...] = ()
    """Waiting for me: open requests to me. My proposals: my open requests to others."""
    open_candidate_count: int = 0
    """Possible duplicates that need a resolution before the merge (CU-6)."""
    sent_back: ChangeSetHistoryEntry | None = None
    """Sent back to me: who sent it back, when, and their comment."""

    @property
    def to_approve(self) -> bool:
        """I curate a touched item and have not approved the shown head."""
        review = self.review
        return (
            review.record.state is ChangeSetState.OPEN
            and bool(review.caller_covered)
            and not review.caller_approved_head
        )


@dataclass(frozen=True, slots=True)
class ReviewInbox:
    waiting_for_me: tuple[InboxEntry, ...]
    sent_back_to_me: tuple[InboxEntry, ...]
    my_open_proposals: tuple[InboxEntry, ...]
    recently_merged: tuple[InboxEntry, ...]


@dataclass(frozen=True, slots=True)
class InboxInputs:
    caller: UserId
    reviewed: Sequence[ReviewListEntry]
    """The project's open and sent-back change sets, newest first."""
    merged: Sequence[ReviewListEntry]
    requests: Mapping[ChangeSetId, Sequence[ReviewRequest]]
    """Every request on the reviewed change sets."""
    open_candidate_counts: Mapping[ChangeSetId, int]


def review_inbox(inputs: InboxInputs) -> ReviewInbox:
    caller = inputs.caller
    waiting: list[InboxEntry] = []
    sent_back: list[InboxEntry] = []
    proposals: list[InboxEntry] = []
    for review in inputs.reviewed:
        change_set_id = review.record.change_set_id
        requests = [
            request
            for request in inputs.requests.get(change_set_id, ())
            if request.state is ReviewRequestState.OPEN
        ]
        if review.record.opened_by == caller:
            entry = InboxEntry(
                review=review,
                requests=tuple(request for request in requests if request.asked_by == caller),
                open_candidate_count=inputs.open_candidate_counts.get(change_set_id, 0),
                sent_back=_last_send_back(review),
            )
            mine = sent_back if review.record.state is ChangeSetState.SENT_BACK else proposals
            mine.append(entry)
            continue
        entry = InboxEntry(
            review=review,
            requests=tuple(request for request in requests if request.asked == caller),
            open_candidate_count=inputs.open_candidate_counts.get(change_set_id, 0),
        )
        if entry.to_approve or entry.requests:
            waiting.append(entry)
    return ReviewInbox(
        waiting_for_me=tuple(waiting),
        sent_back_to_me=tuple(sent_back),
        my_open_proposals=tuple(proposals),
        recently_merged=tuple(InboxEntry(review=review) for review in inputs.merged),
    )


def asked_by_open_runs(inbox: ReviewInbox, closed: frozenset[ThreadId]) -> ReviewInbox:
    """`inbox` without what waits on a closed Run: a closed Run asks no one for anything, and
    Reopen brings it back (the orchestrator, 15 Dec, on Johannes's 1 Dec 13:07 and 15 Dec
    words). The change set itself stays open and undecided; `closed` is module C's answer."""

    def asks(entry: InboxEntry) -> bool:
        subject = entry.review.subject
        return subject is None or subject.thread_id not in closed

    return replace(
        inbox,
        waiting_for_me=tuple(filter(asks, inbox.waiting_for_me)),
        sent_back_to_me=tuple(filter(asks, inbox.sent_back_to_me)),
    )


def _last_send_back(review: ReviewListEntry) -> ChangeSetHistoryEntry | None:
    if review.record.state is not ChangeSetState.SENT_BACK:
        return None
    return next(
        (e for e in reversed(review.record.history) if e.event is ChangeSetEvent.SEND_BACK), None
    )
