"""Change sets: one proposal branch, reviewed and merged as a whole (D-5, FR-VERSION-4).

The state machine is the only way a change set's state changes. Every transition is kept
in the record's history with who, when and why; M5's review decisions are these entries.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.content.domain.corpus_imports import CorpusImportProvenance
    from dmw.content.reviews.history import ReviewHistory
    from dmw.content.reviews.model import ReviewDecision
    from dmw.kernel.fencing import FencingToken
    from dmw.kernel.ids import ChangeSetId, CollectionId, UserId
    from dmw.kernel.refs import GitObjectId, ThreadEntryRef


class ChangeSetState(StrEnum):
    OPEN = "open"
    """Waiting for review; takes commits."""
    SENT_BACK = "sent_back"
    """Returned with feedback; takes commits until resubmitted."""
    MERGED = "merged"
    """Final: its items are new fixed versions."""
    SCRAPPED = "scrapped"
    """Closed as redundant or outdated; its commits are kept and it can be reopened."""


class ChangeSetEvent(StrEnum):
    SEND_BACK = "send_back"
    RESUBMIT = "resubmit"
    MERGE = "merge"
    SCRAP = "scrap"
    REOPEN = "reopen"


CHANGE_SET_STATE_MACHINE: Final = StateMachine(
    name="change_set",
    transitions=[
        Transition(ChangeSetState.OPEN, ChangeSetEvent.SEND_BACK, ChangeSetState.SENT_BACK),
        Transition(ChangeSetState.SENT_BACK, ChangeSetEvent.RESUBMIT, ChangeSetState.OPEN),
        Transition(ChangeSetState.OPEN, ChangeSetEvent.MERGE, ChangeSetState.MERGED),
        Transition(ChangeSetState.OPEN, ChangeSetEvent.SCRAP, ChangeSetState.SCRAPPED),
        Transition(ChangeSetState.SENT_BACK, ChangeSetEvent.SCRAP, ChangeSetState.SCRAPPED),
        Transition(ChangeSetState.SCRAPPED, ChangeSetEvent.REOPEN, ChangeSetState.OPEN),
    ],
)

STATES_THAT_TAKE_COMMITS: Final = frozenset({ChangeSetState.OPEN, ChangeSetState.SENT_BACK})
REVISION_REASON: Final = "Revised after it was sent back."
"""The resubmit a person's commit to a sent-back change set records: that commit is the revision
its review asked for, so it is in review again at once and nobody hands it in (14 Dec). A
commit the server makes itself (a rebuilt part), or an upgrade moving the draft to a new
process ontology, resubmits nothing."""


@dataclass(frozen=True, slots=True)
class ChangeSetHistoryEntry:
    """One transition: which event, by whom, when, and the reason given."""

    event: ChangeSetEvent
    actor: UserId
    at: datetime
    reason: str


@dataclass(frozen=True, slots=True)
class ChangeSetMergeFacts:
    """What was merged: the reviewed head and the merge commit on the target."""

    change_set_head: GitObjectId
    merge_commit: GitObjectId


@dataclass(frozen=True, slots=True)
class ChangeSetOrigin:
    """Where a proposal came from: the Thread entries it was saved from (reviews.md R-8)."""

    thread_entries: tuple[ThreadEntryRef, ...]


@dataclass(frozen=True, slots=True)
class KeyedCommit:
    """The last write a caller gave a retry key, who gave it, and the head that write left.
    Whoever commits after it moves the head away from it, and a key is anyone's to give, so a
    caller resuming its own commits takes this write as its own only if it is the author."""

    client_key: str
    head: GitObjectId
    author: UserId | None
    """`None` only on a record kept before the author was: no caller can take it as its own."""


@dataclass(frozen=True, slots=True)
class ChangeSetErasure:
    """A scrapped change set being erased with the Runs that proposed it: who started it, and
    when. It refuses every transition from then on, until the erasure deletes it or clears
    this because something keeps it (`run_proposal_erasure.py`)."""

    by: UserId
    at: datetime


@dataclass(frozen=True, slots=True)
class ChangeSetRecord:
    """A change set as stored. `revision` counts writes; each write expects the last one."""

    change_set_id: ChangeSetId
    collection_id: CollectionId
    title: str
    target_branch_name: str
    base_commit: GitObjectId
    state: ChangeSetState
    revision: int
    opened_by: UserId
    opened_at: datetime
    merge: ChangeSetMergeFacts | None
    history: tuple[ChangeSetHistoryEntry, ...]
    description: str = ""
    """What the proposal is for, as its author wrote it; may be empty (RGC-18)."""
    origin: ChangeSetOrigin | None = None
    client_key: str | None = None
    """Proposal retry key, unique within the collection and author."""
    key_shared: bool = False
    """`client_key` is module B's own, unique within the collection whoever proposes: the
    first proposer's change set is every later one's (an upstream import's). No caller
    sets it."""
    last_keyed_commit: KeyedCommit | None = None
    """Set by a keyed proposal once it is ready, and by each keyed commit after it."""
    proposal_ready: bool = True
    """False only while a keyed proposal's initial edits and checks are being recovered."""
    corpus_import: CorpusImportProvenance | None = None
    """Set on a corpus change set a tool step proposed: what its documents rest on."""
    imported_review_history: ReviewHistory | None = None
    """External seed evidence, never used by local approval rules (ADR-0027 provisional)."""
    effect_fence: FencingToken | None = None
    """The newest fencing token an effect on this change set was started under, by a
    built-in turn's claim (ADR-0026-D5); an older one is refused."""
    pending_decisions: tuple[ReviewDecision, ...] = ()
    """Review decisions written with this record, in its conditional write, and not yet
    copied to the decision log (ADR-0026, option A). A merge decision here is merge intent."""
    undelivered_outcomes: tuple[int, ...] = ()
    """The outbox: positions in `history` of outcomes whose notices module C has not yet
    confirmed in its Threads (ADR-0026-D4)."""
    undelivered_answers: tuple[str, ...] = ()
    """The outbox: answer keys of decisions whose Thread answer module C has not yet
    confirmed."""
    erasing: ChangeSetErasure | None = None
    """Set while the change set is being erased; no transition is taken then."""

    def after(
        self, entry: ChangeSetHistoryEntry, *, merge: ChangeSetMergeFacts | None = None
    ) -> ChangeSetRecord:
        """The record after `entry`'s event, through the state machine; a transition it
        does not allow raises `IllegalStateTransitionError`, and one while it is being erased
        `ILLEGAL_STATE_TRANSITION`."""
        self.require_not_erasing()
        return replace(
            self,
            state=CHANGE_SET_STATE_MACHINE.apply(self.state, entry.event),
            revision=self.revision + 1,
            merge=merge if merge is not None else self.merge,
            history=(*self.history, entry),
        )

    def require_event(self, event: ChangeSetEvent) -> None:
        """Refuse `event` before anything is written to Git: `ILLEGAL_STATE_TRANSITION` while
        the change set is being erased, `IllegalStateTransitionError` where its state takes no
        such event."""
        self.require_not_erasing()
        CHANGE_SET_STATE_MACHINE.apply(self.state, event)

    def require_not_erasing(self) -> None:
        """`ILLEGAL_STATE_TRANSITION` while the change set is being erased."""
        if self.erasing is not None:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "This change set is being erased with the Runs that proposed it.",
                details={"change_set_id": str(self.change_set_id), "state": self.state.value},
            )

    @property
    def open_for_commits(self) -> bool:
        """Open or sent back; a proposal's own first write needs only this (D-11)."""
        return self.state in STATES_THAT_TAKE_COMMITS

    @property
    def revised_into_review(self) -> bool:
        """In review again by a person's revision, its last transition: the resubmit that follows
        it is already done. Any other open change set refuses a resubmit (illegal transition)."""
        last = self.history[-1].reason if self.history else None
        return self.state is ChangeSetState.OPEN and last == REVISION_REASON

    @property
    def proposal_pending(self) -> bool:
        """A keyed proposal its retry is still finishing: until then it is its retry's alone,
        taking no other commit (D-11) and listed nowhere."""
        return self.open_for_commits and not self.proposal_ready

    def require_takes_commits(self) -> None:
        """`CONTENT_VERSION_CONFLICT` unless it is open for commits and its proposal is
        ready: until then it takes only its proposal's own first write (D-11)."""
        if self.open_for_commits and self.proposal_ready:
            return
        taking = "an unfinished proposal" if self.open_for_commits else self.state.value
        raise DmwError(
            ErrorCode.CONTENT_VERSION_CONFLICT,
            f"A change set that is {taking} takes no commits.",
            details={
                "change_set_id": str(self.change_set_id),
                "state": self.state.value,
                "proposal_ready": self.proposal_ready,
            },
        )
