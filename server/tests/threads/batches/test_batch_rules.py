"""Batch runs, the pure rules: the two state machines, a scheduling round, how an item
follows its child Thread, identity keys, the ETA, and how many documents a plan takes. No
database."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from dmw.content.public.process import BatchUnit, BatchUnitVita
from dmw.kernel.ids import BatchId
from dmw.kernel.state_machine import IllegalStateTransitionError
from dmw.threads.batches.domain.identity import BatchItemKey
from dmw.threads.batches.domain.observation import ChildStatus, UsageSum
from dmw.threads.batches.domain.progress import FinishedSpan, batch_progress, item_events
from dmw.threads.batches.domain.scheduling import (
    HoldReason,
    ItemCounts,
    RouteCondition,
    SchedulingFacts,
    plan_round,
)
from dmw.threads.batches.domain.source import plan_document_count
from dmw.threads.batches.domain.states import (
    BATCH_ITEM_STATE_MACHINE,
    BATCH_STATE_MACHINE,
    BatchEvent,
    BatchItemEvent,
    BatchItemState,
    BatchState,
    PauseReason,
)

NOW = datetime(2026, 10, 20, 12, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("state", "event", "target"),
    [
        (BatchState.PLANNED, BatchEvent.START, BatchState.RUNNING),
        (BatchState.RUNNING, BatchEvent.PAUSE, BatchState.PAUSED),
        (BatchState.PAUSED, BatchEvent.RESUME, BatchState.RUNNING),
        (BatchState.RUNNING, BatchEvent.COMPLETE, BatchState.COMPLETED),
        (BatchState.RUNNING, BatchEvent.FAIL, BatchState.FAILED),
        (BatchState.FAILED, BatchEvent.RETRY, BatchState.RUNNING),
        (BatchState.PAUSED, BatchEvent.CANCEL, BatchState.CANCELLED),
    ],
)
def test_the_batch_moves_only_along_its_transitions(
    state: BatchState, event: BatchEvent, target: BatchState
) -> None:
    assert BATCH_STATE_MACHINE.apply(state, event) is target


@pytest.mark.parametrize(
    ("state", "event"),
    [
        (BatchState.COMPLETED, BatchEvent.RESUME),
        (BatchState.CANCELLED, BatchEvent.START),
        (BatchState.PLANNED, BatchEvent.PAUSE),
        (BatchState.COMPLETED, BatchEvent.RETRY),
    ],
)
def test_a_finished_batch_does_not_start_again(state: BatchState, event: BatchEvent) -> None:
    with pytest.raises(IllegalStateTransitionError):
        BATCH_STATE_MACHINE.apply(state, event)


def test_an_item_retries_only_after_it_failed() -> None:
    assert BATCH_ITEM_STATE_MACHINE.apply(BatchItemState.FAILED, BatchItemEvent.RETRY) is (
        BatchItemState.PENDING
    )
    for state in (BatchItemState.DONE, BatchItemState.RUNNING, BatchItemState.CANCELLED):
        with pytest.raises(IllegalStateTransitionError):
            BATCH_ITEM_STATE_MACHINE.apply(state, BatchItemEvent.RETRY)


def _facts(**overrides: object) -> SchedulingFacts:
    values: dict[str, object] = {
        "state": BatchState.RUNNING,
        "pause_reason": None,
        "counts": ItemCounts(by_state={BatchItemState.PENDING: 5, BatchItemState.RUNNING: 1}),
        "concurrency": 3,
        "connector_online": True,
        "route": RouteCondition.USABLE,
        "held_until": None,
        "route_budget_until": None,
        "consecutive_failures": 0,
        "failure_limit": 3,
        "now": NOW,
        **overrides,
    }
    return SchedulingFacts(**values)  # type: ignore[arg-type]


def test_a_round_fills_free_slots_up_to_the_concurrency() -> None:
    assert plan_round(_facts()).items_to_start == 2
    full = ItemCounts(by_state={BatchItemState.PENDING: 5, BatchItemState.RUNNING: 3})
    assert plan_round(_facts(counts=full)).items_to_start == 0
    waiting = ItemCounts(by_state={BatchItemState.PENDING: 5, BatchItemState.WAITING_FOR_HUMAN: 9})
    assert plan_round(_facts(counts=waiting)).items_to_start == 3, "humans hold no slot"


def test_an_offline_connector_pauses_and_its_return_resumes() -> None:
    paused = plan_round(_facts(connector_online=False))
    assert paused.event is BatchEvent.PAUSE
    assert paused.pause_reason is PauseReason.CONNECTOR_OFFLINE
    assert paused.items_to_start == 0
    resumed = plan_round(
        _facts(state=BatchState.PAUSED, pause_reason=PauseReason.CONNECTOR_OFFLINE)
    )
    assert resumed.event is BatchEvent.RESUME
    by_hand = plan_round(_facts(state=BatchState.PAUSED, pause_reason=PauseReason.REQUESTED))
    assert by_hand.event is None, "a pause the starter asked for ends only when they resume"


def test_refused_credit_pauses_and_a_rate_limit_holds() -> None:
    blocked = plan_round(_facts(route=RouteCondition.BLOCKED))
    assert (blocked.event, blocked.pause_reason) == (BatchEvent.PAUSE, PauseReason.ROUTE_BLOCKED)
    limited = plan_round(_facts(route=RouteCondition.RATE_LIMITED))
    assert (limited.event, limited.items_to_start, limited.held) == (
        None,
        0,
        HoldReason.RATE_LIMITED,
    )
    backing_off = plan_round(_facts(held_until=NOW + timedelta(seconds=30)))
    assert backing_off.items_to_start == 0
    assert plan_round(_facts(held_until=NOW - timedelta(seconds=1))).items_to_start == 2


def test_failures_in_a_row_pause_the_batch_before_the_rest_meet_them() -> None:
    assert plan_round(_facts(consecutive_failures=2)).items_to_start == 2
    stopped = plan_round(_facts(consecutive_failures=3))
    assert (stopped.event, stopped.pause_reason) == (
        BatchEvent.PAUSE,
        PauseReason.REPEATED_FAILURES,
    )


def test_a_route_budget_holds_the_batch_without_failing_an_item() -> None:
    held = plan_round(_facts(route_budget_until=NOW + timedelta(hours=9)))
    assert (held.event, held.items_to_start, held.held) == (None, 0, HoldReason.ROUTE_BUDGET)
    assert plan_round(_facts(route_budget_until=NOW)).items_to_start == 2


def test_the_batch_finishes_when_no_item_is_left() -> None:
    done = ItemCounts(by_state={BatchItemState.DONE: 4})
    assert plan_round(_facts(counts=done)).event is BatchEvent.COMPLETE
    some_failed = ItemCounts(by_state={BatchItemState.DONE: 3, BatchItemState.FAILED: 1})
    assert plan_round(_facts(counts=some_failed, connector_online=False)).event is (BatchEvent.FAIL)


@pytest.mark.parametrize(
    ("state", "status", "may_requeue", "events"),
    [
        (BatchItemState.RUNNING, ChildStatus.RUNNING, True, ()),
        (BatchItemState.RUNNING, ChildStatus.DONE, True, (BatchItemEvent.FINISH,)),
        (BatchItemState.RUNNING, ChildStatus.FAILED, True, (BatchItemEvent.FAIL,)),
        (BatchItemState.RUNNING, ChildStatus.REFUSED, True, (BatchItemEvent.REQUEUE,)),
        (BatchItemState.RUNNING, ChildStatus.REFUSED, False, (BatchItemEvent.FAIL,)),
        (
            BatchItemState.RUNNING,
            ChildStatus.WAITING_FOR_HUMAN,
            True,
            (BatchItemEvent.HUMAN_STEP_OPENED,),
        ),
        (BatchItemState.WAITING_FOR_HUMAN, ChildStatus.WAITING_FOR_HUMAN, True, ()),
        (
            BatchItemState.WAITING_FOR_HUMAN,
            ChildStatus.RUNNING,
            True,
            (BatchItemEvent.HUMAN_STEP_ANSWERED,),
        ),
        (BatchItemState.WAITING_FOR_HUMAN, ChildStatus.DONE, True, (BatchItemEvent.FINISH,)),
        (BatchItemState.DONE, ChildStatus.FAILED, True, ()),
        (BatchItemState.PENDING, ChildStatus.RUNNING, True, ()),
    ],
)
def test_an_item_follows_its_child_thread(
    state: BatchItemState,
    status: ChildStatus,
    may_requeue: bool,  # noqa: FBT001 - a table column
    events: tuple[BatchItemEvent, ...],
) -> None:
    found = item_events(state, status, may_requeue=may_requeue)
    assert found == events
    current = state
    for event in found:
        current = BATCH_ITEM_STATE_MACHINE.apply(current, event)


def test_an_attempt_key_names_one_thread_and_its_steps() -> None:
    batch_id = BatchId.generate()
    key = BatchItemKey(batch_id=batch_id, index=7)
    assert key.attempt(1).thread_creation_key == f"batch:{batch_id}:7:1"
    assert key.attempt(1).thread_creation_key == key.attempt(1).thread_creation_key
    assert key.attempt(2).thread_creation_key != key.attempt(1).thread_creation_key
    assert key.attempt(2).turn_key("annotate") == f"batch:{batch_id}:7:2:annotate"


def test_the_eta_assumes_the_rest_takes_as_long_as_the_done_items() -> None:
    counts = ItemCounts(
        by_state={BatchItemState.DONE: 2, BatchItemState.PENDING: 3, BatchItemState.RUNNING: 1}
    )
    spans = [
        FinishedSpan(started_at=NOW, finished_at=NOW + timedelta(seconds=10)),
        FinishedSpan(started_at=NOW, finished_at=NOW + timedelta(seconds=30)),
    ]
    progress = batch_progress(counts, UsageSum(), spans, concurrency=2)
    assert progress.average_item_seconds == 20
    assert progress.estimated_remaining_seconds == 40
    assert batch_progress(counts, UsageSum(), [], concurrency=2).estimated_remaining_seconds is None


def test_usage_keeps_unknown_values_unknown() -> None:
    merged = UsageSum(turns=1, input_tokens=None, output_tokens=5, cost={"EUR": 0.5}).merged(
        UsageSum(turns=2, input_tokens=None, output_tokens=None, cost={"EUR": 0.25, "USD": 1.0})
    )
    assert merged == UsageSum(
        turns=3, input_tokens=None, output_tokens=5, cost={"EUR": 0.75, "USD": 1.0}
    )


# Spec: #200, #209 6.1 (Johannes, 12 Nov: "stapel happens when more than one document is run"): the
# batch listing says how many documents a plan takes, so the Documents page reads no batch's own
# record to tell a batch from a Run's one document (integrate-1113, merge condition d).
def test_a_plan_counts_its_distinct_documents() -> None:
    def unit(name: str, *vitae: tuple[int, int, int]) -> BatchUnit:
        """Its vitae as (document, part, parts) of fictional documents."""
        return BatchUnit(
            unit=name,
            vitae=tuple(
                BatchUnitVita(
                    vita=f"0192f0c1-0000-7000-8000-00000000000{document}@{'a' * 40}",
                    head=f"0192f0c1-0000-7000-8000-00000000000{document}@{'a' * 40}#head.1",
                    regests=(),
                    part=part,
                    parts=parts,
                )
                for document, part, parts in vitae
            ),
            depends_on=(),
            estimated_tokens=10,
            reason="fictional",
        )

    assert plan_document_count([unit("u1", (1, 1, 2)), unit("u2", (1, 2, 2))]) == 1
    assert plan_document_count([unit("u1", (1, 1, 1), (2, 1, 1))]) == 2
