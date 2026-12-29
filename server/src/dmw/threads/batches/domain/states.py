"""The state machines of a batch run and of its items (workflows.md, As built: batch runs;
ADR-0004).

A batch runs one Workflow over many documents or segments, one child Thread per item.
Both records move only by a named event along a listed transition, written as a
conditional update on the state and revision the writer read.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final

from dmw.kernel.state_machine import StateMachine, Transition


class BatchState(StrEnum):
    PLANNED = "planned"
    """Its items are planned; nothing has run."""
    RUNNING = "running"
    PAUSED = "paused"
    """No new item starts; items already running finish."""
    COMPLETED = "completed"
    """Every item is done."""
    FAILED = "failed"
    """Every item is finished, and at least one failed. Retrying one runs the batch again."""
    CANCELLED = "cancelled"

    @property
    def is_active(self) -> bool:
        """The scheduler looks after it: it may start, sync or finish items."""
        return self in {BatchState.RUNNING, BatchState.PAUSED}

    @property
    def is_final(self) -> bool:
        """Finished: nothing runs in it again unless a failed item is retried."""
        return self in {BatchState.COMPLETED, BatchState.FAILED, BatchState.CANCELLED}


class BatchGroup(StrEnum):
    """The two groups a project's batches are listed in, by `BatchState.is_final`."""

    UNFINISHED = "unfinished"
    FINISHED = "finished"


class BatchEvent(StrEnum):
    START = "start"
    PAUSE = "pause"
    RESUME = "resume"
    COMPLETE = "complete"
    FAIL = "fail"
    RETRY = "retry"
    CANCEL = "cancel"


BATCH_STATE_MACHINE: Final = StateMachine[BatchState, BatchEvent](
    name="batch",
    transitions=[
        Transition(BatchState.PLANNED, BatchEvent.START, BatchState.RUNNING),
        Transition(BatchState.PLANNED, BatchEvent.CANCEL, BatchState.CANCELLED),
        Transition(BatchState.RUNNING, BatchEvent.PAUSE, BatchState.PAUSED),
        Transition(BatchState.PAUSED, BatchEvent.RESUME, BatchState.RUNNING),
        Transition(BatchState.RUNNING, BatchEvent.COMPLETE, BatchState.COMPLETED),
        Transition(BatchState.RUNNING, BatchEvent.FAIL, BatchState.FAILED),
        Transition(BatchState.FAILED, BatchEvent.RETRY, BatchState.RUNNING),
        Transition(BatchState.RUNNING, BatchEvent.CANCEL, BatchState.CANCELLED),
        Transition(BatchState.PAUSED, BatchEvent.CANCEL, BatchState.CANCELLED),
    ],
)


class PauseReason(StrEnum):
    """Why a batch is paused. Only `connector_offline` ends by itself."""

    REQUESTED = "requested"
    """The starter paused it."""
    CONNECTOR_OFFLINE = "connector_offline"
    """The starter's connector is offline (the PC sleeps or is off); it resumes when the
    connector is back."""
    ROUTE_BLOCKED = "route_blocked"
    """The route's key was refused or its credit is used up; the starter resumes."""
    REPEATED_FAILURES = "repeated_failures"
    """Several items in a row failed: a problem they share (a missing capability, a broken
    step) would fail the rest too, so the starter looks before more run."""
    ITEM_WITHDRAWN = "item_withdrawn"
    """An item the Workflow runs was withdrawn as wrong or unsafe (process-governance.md
    PG-6): every further item would stop too. Not a run of failures."""


class BatchItemState(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    """Its child Thread exists and has agent or tool work to do."""
    WAITING_FOR_HUMAN = "waiting_for_human"
    """Its child Thread waits for a participant's answer; it holds no connector slot."""
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"

    @property
    def is_final(self) -> bool:
        return self in _FINAL_ITEM_STATES


_FINAL_ITEM_STATES: Final = frozenset(
    {BatchItemState.DONE, BatchItemState.FAILED, BatchItemState.CANCELLED}
)


class BatchItemEvent(StrEnum):
    START = "start"
    """The scheduler starts the item's child Thread for its current attempt."""
    HUMAN_STEP_OPENED = "human_step_opened"
    HUMAN_STEP_ANSWERED = "human_step_answered"
    FINISH = "finish"
    FAIL = "fail"
    REQUEUE = "requeue"
    """The provider refused the call before doing work (rate limit, credit, key): the item
    waits for its next attempt."""
    RETRY = "retry"
    """The starter retries a failed item as a new attempt."""
    CANCEL = "cancel"


BATCH_ITEM_STATE_MACHINE: Final = StateMachine[BatchItemState, BatchItemEvent](
    name="batch_item",
    transitions=[
        Transition(BatchItemState.PENDING, BatchItemEvent.START, BatchItemState.RUNNING),
        Transition(BatchItemState.PENDING, BatchItemEvent.FAIL, BatchItemState.FAILED),
        Transition(
            BatchItemState.RUNNING,
            BatchItemEvent.HUMAN_STEP_OPENED,
            BatchItemState.WAITING_FOR_HUMAN,
        ),
        Transition(
            BatchItemState.WAITING_FOR_HUMAN,
            BatchItemEvent.HUMAN_STEP_ANSWERED,
            BatchItemState.RUNNING,
        ),
        Transition(BatchItemState.RUNNING, BatchItemEvent.FINISH, BatchItemState.DONE),
        Transition(BatchItemState.WAITING_FOR_HUMAN, BatchItemEvent.FINISH, BatchItemState.DONE),
        Transition(BatchItemState.RUNNING, BatchItemEvent.FAIL, BatchItemState.FAILED),
        Transition(BatchItemState.WAITING_FOR_HUMAN, BatchItemEvent.FAIL, BatchItemState.FAILED),
        Transition(BatchItemState.RUNNING, BatchItemEvent.REQUEUE, BatchItemState.PENDING),
        Transition(BatchItemState.FAILED, BatchItemEvent.RETRY, BatchItemState.PENDING),
        Transition(BatchItemState.PENDING, BatchItemEvent.CANCEL, BatchItemState.CANCELLED),
        Transition(BatchItemState.RUNNING, BatchItemEvent.CANCEL, BatchItemState.CANCELLED),
        Transition(
            BatchItemState.WAITING_FOR_HUMAN, BatchItemEvent.CANCEL, BatchItemState.CANCELLED
        ),
    ],
)
