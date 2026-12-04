"""The state machines of module C (threads.md, States and lifecycle; ADR-0004).

Every status moves only by a named event along a listed transition. Thread state and
step progress are folded from the log; turn, agent session and host offer records are
written with conditional updates on their current state.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final

from dmw.kernel.state_machine import StateMachine, Transition


class ThreadState(StrEnum):
    SAVED = "saved"
    LIVE = "live"
    CLOSED = "closed"


class ThreadEvent(StrEnum):
    ATTACH = "attach"
    CONNECTOR_RETURNED = "connector_returned"
    DETACH = "detach"
    CONNECTOR_OFFLINE = "connector_offline"
    HAND_OFF_ACCEPTED = "hand_off_accepted"
    CLOSE = "close"
    REOPEN = "reopen"


THREAD_STATE_MACHINE: Final = StateMachine[ThreadState, ThreadEvent](
    name="thread",
    transitions=[
        Transition(ThreadState.SAVED, ThreadEvent.ATTACH, ThreadState.LIVE),
        # The host moves the live Thread to another of their online PCs (TR-B1b-02).
        Transition(ThreadState.LIVE, ThreadEvent.ATTACH, ThreadState.LIVE),
        Transition(ThreadState.SAVED, ThreadEvent.CONNECTOR_RETURNED, ThreadState.LIVE),
        Transition(ThreadState.LIVE, ThreadEvent.DETACH, ThreadState.SAVED),
        Transition(ThreadState.LIVE, ThreadEvent.CONNECTOR_OFFLINE, ThreadState.SAVED),
        Transition(ThreadState.LIVE, ThreadEvent.HAND_OFF_ACCEPTED, ThreadState.LIVE),
        Transition(ThreadState.SAVED, ThreadEvent.HAND_OFF_ACCEPTED, ThreadState.LIVE),
        Transition(ThreadState.LIVE, ThreadEvent.CLOSE, ThreadState.CLOSED),
        Transition(ThreadState.SAVED, ThreadEvent.CLOSE, ThreadState.CLOSED),
        Transition(ThreadState.CLOSED, ThreadEvent.REOPEN, ThreadState.SAVED),
    ],
)


class TurnState(StrEnum):
    QUEUED = "queued"
    DISPATCHED = "dispatched"
    RUNNING = "running"
    CANCELLING = "cancelling"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

    @property
    def is_final(self) -> bool:
        return self in _FINAL_TURN_STATES


_FINAL_TURN_STATES: Final = frozenset({TurnState.COMPLETED, TurnState.FAILED, TurnState.CANCELLED})


class TurnEvent(StrEnum):
    DISPATCH = "dispatch"
    REJECTED_RETRIABLE = "rejected_retriable"
    ACCEPTED = "accepted"
    SERVER_FAILED = "server_failed"
    """The server ends a turn no connector started: a final rejection, access ended, a run
    its connector cannot start (N1, accepted 1 Nov)."""
    CANCEL = "cancel"
    FINISHED_COMPLETED = "finished_completed"
    FINISHED_FAILED = "finished_failed"
    FINISHED_CANCELLED = "finished_cancelled"
    ORPHAN_TIMEOUT = "orphan_timeout"


TURN_STATE_MACHINE: Final = StateMachine[TurnState, TurnEvent](
    name="turn",
    transitions=[
        Transition(TurnState.QUEUED, TurnEvent.DISPATCH, TurnState.DISPATCHED),
        Transition(TurnState.DISPATCHED, TurnEvent.REJECTED_RETRIABLE, TurnState.QUEUED),
        Transition(TurnState.DISPATCHED, TurnEvent.ACCEPTED, TurnState.RUNNING),
        Transition(TurnState.QUEUED, TurnEvent.SERVER_FAILED, TurnState.FAILED),
        Transition(TurnState.DISPATCHED, TurnEvent.SERVER_FAILED, TurnState.FAILED),
        Transition(TurnState.QUEUED, TurnEvent.CANCEL, TurnState.CANCELLED),
        Transition(TurnState.DISPATCHED, TurnEvent.CANCEL, TurnState.CANCELLING),
        Transition(TurnState.RUNNING, TurnEvent.CANCEL, TurnState.CANCELLING),
        Transition(TurnState.RUNNING, TurnEvent.FINISHED_COMPLETED, TurnState.COMPLETED),
        Transition(TurnState.RUNNING, TurnEvent.FINISHED_FAILED, TurnState.FAILED),
        Transition(TurnState.RUNNING, TurnEvent.ORPHAN_TIMEOUT, TurnState.FAILED),
        Transition(TurnState.CANCELLING, TurnEvent.FINISHED_CANCELLED, TurnState.CANCELLED),
        Transition(TurnState.CANCELLING, TurnEvent.FINISHED_COMPLETED, TurnState.COMPLETED),
        Transition(TurnState.CANCELLING, TurnEvent.FINISHED_FAILED, TurnState.FAILED),
        Transition(TurnState.CANCELLING, TurnEvent.ORPHAN_TIMEOUT, TurnState.FAILED),
    ],
)
"""threads.md, Turn. Its guards and the facts beside it are `turn_control.decide`'s; a final
write stores only the end of the path to it, so a `turn.finished` for a turn still
`dispatched` ends as if `accepted`, then finished (connector-protocol.md, Delivery)."""


class StepProgressState(StrEnum):
    NOT_DUE = "not_due"
    DUE = "due"
    IN_PROGRESS = "in_progress"
    DONE = "done"
    FAILED = "failed"
    SKIPPED = "skipped"


class StepProgressEvent(StrEnum):
    BECAME_DUE = "became_due"
    TURN_REQUESTED = "turn_requested"
    HUMAN_STEP_REQUESTED = "human_step_requested"
    OUTPUT_RECORDED = "output_recorded"
    TURN_FAILED = "turn_failed"
    TURN_CANCELLED = "turn_cancelled"
    OUTPUT_MISSING = "output_missing"
    RERUN = "rerun"
    SKIP = "skip"
    REOPENED = "reopened"
    """An earlier step runs again: this one waits for it (D22 (1))."""
    SUPERSEDED = "superseded"
    """An earlier step runs again while this human step waits for an answer (RF-03)."""
    SENT_BACK = "sent_back"
    """A curator sent the change set this review step reviews back (ADR-0026-D2): the step
    waits until the step that produced it ran again."""
    CHANGE_SET_SCRAPPED = "change_set_scrapped"
    """The change set this review step decides was scrapped before the step was asked for
    (ADR-0026: a scrap ends the run's way forward): nobody can answer it."""
    RETAINED_DONE = "retained_done"
    RETAINED_SKIPPED = "retained_skipped"
    """A fork keeps the step as it was at the fork point (T-10, D6)."""


STEP_PROGRESS_STATE_MACHINE: Final = StateMachine[StepProgressState, StepProgressEvent](
    name="step_progress",
    transitions=[
        Transition(StepProgressState.NOT_DUE, StepProgressEvent.BECAME_DUE, StepProgressState.DUE),
        Transition(
            StepProgressState.DUE, StepProgressEvent.TURN_REQUESTED, StepProgressState.IN_PROGRESS
        ),
        Transition(
            StepProgressState.DUE,
            StepProgressEvent.HUMAN_STEP_REQUESTED,
            StepProgressState.IN_PROGRESS,
        ),
        Transition(
            StepProgressState.IN_PROGRESS,
            StepProgressEvent.OUTPUT_RECORDED,
            StepProgressState.DONE,
        ),
        Transition(
            StepProgressState.IN_PROGRESS, StepProgressEvent.TURN_FAILED, StepProgressState.FAILED
        ),
        Transition(
            StepProgressState.IN_PROGRESS,
            StepProgressEvent.TURN_CANCELLED,
            StepProgressState.FAILED,
        ),
        Transition(
            StepProgressState.IN_PROGRESS,
            StepProgressEvent.OUTPUT_MISSING,
            StepProgressState.FAILED,
        ),
        Transition(
            StepProgressState.FAILED, StepProgressEvent.RERUN, StepProgressState.IN_PROGRESS
        ),
        Transition(StepProgressState.DONE, StepProgressEvent.RERUN, StepProgressState.IN_PROGRESS),
        Transition(StepProgressState.DUE, StepProgressEvent.SKIP, StepProgressState.SKIPPED),
        Transition(StepProgressState.FAILED, StepProgressEvent.SKIP, StepProgressState.SKIPPED),
        Transition(
            StepProgressState.IN_PROGRESS, StepProgressEvent.SKIP, StepProgressState.SKIPPED
        ),
        Transition(
            StepProgressState.SKIPPED, StepProgressEvent.RERUN, StepProgressState.IN_PROGRESS
        ),
        *(
            Transition(state, StepProgressEvent.REOPENED, StepProgressState.NOT_DUE)
            for state in (
                StepProgressState.DUE,
                StepProgressState.DONE,
                StepProgressState.FAILED,
                StepProgressState.SKIPPED,
            )
        ),
        Transition(
            StepProgressState.IN_PROGRESS, StepProgressEvent.SUPERSEDED, StepProgressState.NOT_DUE
        ),
        Transition(
            StepProgressState.IN_PROGRESS, StepProgressEvent.SENT_BACK, StepProgressState.NOT_DUE
        ),
        Transition(
            StepProgressState.IN_PROGRESS,
            StepProgressEvent.CHANGE_SET_SCRAPPED,
            StepProgressState.DONE,
        ),
        Transition(
            StepProgressState.NOT_DUE, StepProgressEvent.RETAINED_DONE, StepProgressState.DONE
        ),
        Transition(
            StepProgressState.NOT_DUE,
            StepProgressEvent.RETAINED_SKIPPED,
            StepProgressState.SKIPPED,
        ),
    ],
)


class AgentSessionState(StrEnum):
    ACTIVE = "active"
    CLOSED = "closed"


class AgentSessionEvent(StrEnum):
    CLOSE = "close"


AGENT_SESSION_STATE_MACHINE: Final = StateMachine[AgentSessionState, AgentSessionEvent](
    name="agent_session",
    transitions=[
        Transition(AgentSessionState.ACTIVE, AgentSessionEvent.CLOSE, AgentSessionState.CLOSED)
    ],
)


class HostOfferState(StrEnum):
    """A hand-off of the host role (T-9): `from_user` gives it, `to_user` takes it. Open in
    one of two ways: the host offered it (`pending`, the taker decides) or the taker asked
    for it (`requested`, the host decides)."""

    PENDING = "pending"
    REQUESTED = "requested"
    """Asked for by the would-be host; the host approves or declines (F55)."""
    ACCEPTED = "accepted"
    DECLINED = "declined"
    WITHDRAWN = "withdrawn"
    EXPIRED = "expired"
    """Never stored: observed when an open offer or request reaches its expiry, as in module A."""


OPEN_HOST_OFFER_STATES: Final = frozenset({HostOfferState.PENDING, HostOfferState.REQUESTED})


class HostOfferEvent(StrEnum):
    ACCEPT = "accept"
    """The taker accepts an offer."""
    APPROVE = "approve"
    """The host approves a request."""
    DECLINE = "decline"
    WITHDRAW = "withdraw"
    EXPIRE = "expire"


HOST_OFFER_STATE_MACHINE: Final = StateMachine[HostOfferState, HostOfferEvent](
    name="host_offer",
    transitions=[
        Transition(HostOfferState.PENDING, HostOfferEvent.ACCEPT, HostOfferState.ACCEPTED),
        Transition(HostOfferState.PENDING, HostOfferEvent.DECLINE, HostOfferState.DECLINED),
        Transition(HostOfferState.PENDING, HostOfferEvent.WITHDRAW, HostOfferState.WITHDRAWN),
        Transition(HostOfferState.PENDING, HostOfferEvent.EXPIRE, HostOfferState.EXPIRED),
        Transition(HostOfferState.REQUESTED, HostOfferEvent.APPROVE, HostOfferState.ACCEPTED),
        Transition(HostOfferState.REQUESTED, HostOfferEvent.DECLINE, HostOfferState.DECLINED),
        Transition(HostOfferState.REQUESTED, HostOfferEvent.WITHDRAW, HostOfferState.WITHDRAWN),
        Transition(HostOfferState.REQUESTED, HostOfferEvent.EXPIRE, HostOfferState.EXPIRED),
    ],
)
