"""Pure rules over items: which events bring an item in line with its child Thread, and
how far the batch has come (done, failed, cost so far, ETA)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING

from dmw.threads.batches.domain.observation import ChildStatus
from dmw.threads.batches.domain.states import BatchItemEvent, BatchItemState

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from dmw.threads.batches.domain.observation import UsageSum
    from dmw.threads.batches.domain.scheduling import ItemCounts


def item_events(  # noqa: PLR0911 - one return per pair of states
    state: BatchItemState, status: ChildStatus, *, may_requeue: bool
) -> tuple[BatchItemEvent, ...]:
    """The events, in order, that move an item in `state` to what its child shows.
    `may_requeue`: a refused call may wait for another automatic attempt."""
    match state:
        case BatchItemState.RUNNING:
            prefix: tuple[BatchItemEvent, ...] = ()
        case BatchItemState.WAITING_FOR_HUMAN:
            if status is ChildStatus.WAITING_FOR_HUMAN:
                return ()
            if status in {ChildStatus.DONE, ChildStatus.FAILED}:
                return (_final_event(status),)
            prefix = (BatchItemEvent.HUMAN_STEP_ANSWERED,)
        case _:
            return ()
    match status:
        case ChildStatus.RUNNING:
            return prefix
        case ChildStatus.WAITING_FOR_HUMAN:
            return (*prefix, BatchItemEvent.HUMAN_STEP_OPENED)
        case ChildStatus.REFUSED:
            return (*prefix, BatchItemEvent.REQUEUE if may_requeue else BatchItemEvent.FAIL)
        case ChildStatus.DONE | ChildStatus.FAILED:
            return (*prefix, _final_event(status))


def _final_event(status: ChildStatus) -> BatchItemEvent:
    return BatchItemEvent.FINISH if status is ChildStatus.DONE else BatchItemEvent.FAIL


@dataclass(frozen=True, slots=True)
class FinishedSpan:
    started_at: datetime
    finished_at: datetime


@dataclass(frozen=True, slots=True)
class BatchProgress:
    counts: ItemCounts
    usage: UsageSum
    average_item_seconds: float | None
    """Mean time from start to finish of the items done so far."""
    estimated_remaining_seconds: float | None
    """`None` until an item is done, and once nothing is left."""


def batch_progress(
    counts: ItemCounts, usage: UsageSum, finished: Sequence[FinishedSpan], *, concurrency: int
) -> BatchProgress:
    """The ETA assumes the items left take as long as the ones done, `concurrency` at once."""
    durations = [
        (span.finished_at - span.started_at) / timedelta(seconds=1)
        for span in finished
        if span.finished_at >= span.started_at
    ]
    average = sum(durations) / len(durations) if durations else None
    left = counts.of(BatchItemState.PENDING) + counts.of(BatchItemState.RUNNING)
    remaining = average * left / max(concurrency, 1) if average is not None and left > 0 else None
    return BatchProgress(
        counts=counts,
        usage=usage,
        average_item_seconds=average,
        estimated_remaining_seconds=remaining,
    )
