"""One scheduling round of a batch: a pure decision over its counts and the connector
(workflows.md, As built: batch runs).

The model calls run on the starter's connector only (C-3), so the connector decides the
pace: no item starts while it is offline (the batch pauses and resumes by itself when it
is back), none while the route's credit or key is refused (the batch pauses until the
starter resumes it), and none while the provider asks to slow down (the batch holds).
Otherwise items start until `concurrency` child Threads have work at once.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from dmw.threads.batches.domain.states import BatchEvent, BatchItemState, BatchState, PauseReason

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import datetime


class RouteCondition(StrEnum):
    """The batch route's provider status, as the connector last reported it (Q-93)."""

    USABLE = "usable"
    RATE_LIMITED = "rate_limited"
    BLOCKED = "blocked"
    """A refused key or no credit left."""


class HoldReason(StrEnum):
    RATE_LIMITED = "rate_limited"
    ROUTE_BUDGET = "route_budget"
    """The route's own budget (requests per minute or per day) allows no call yet."""


@dataclass(frozen=True, slots=True)
class ItemCounts:
    by_state: Mapping[BatchItemState, int]

    def of(self, state: BatchItemState) -> int:
        return self.by_state.get(state, 0)

    @property
    def total(self) -> int:
        return sum(self.by_state.values())

    @property
    def unfinished(self) -> int:
        return sum(count for state, count in self.by_state.items() if not state.is_final)


@dataclass(frozen=True, slots=True, kw_only=True)
class SchedulingFacts:
    state: BatchState
    pause_reason: PauseReason | None
    counts: ItemCounts
    concurrency: int
    connector_online: bool
    route: RouteCondition
    held_until: datetime | None
    """No item starts before this time (a provider asked to slow down)."""
    route_budget_until: datetime | None
    """The route's budget allows its next call at this time; `None`: now."""
    consecutive_failures: int
    """Items that failed since the last one was done (or the batch was resumed)."""
    failure_limit: int
    now: datetime


@dataclass(frozen=True, slots=True)
class BatchRound:
    event: BatchEvent | None
    pause_reason: PauseReason | None
    """With `event` `pause`: why."""
    items_to_start: int
    held: HoldReason | None


_NOTHING = BatchRound(event=None, pause_reason=None, items_to_start=0, held=None)


def plan_round(facts: SchedulingFacts) -> BatchRound:
    match facts.state:
        case BatchState.PAUSED:
            if facts.pause_reason is PauseReason.CONNECTOR_OFFLINE and facts.connector_online:
                return BatchRound(
                    event=BatchEvent.RESUME, pause_reason=None, items_to_start=0, held=None
                )
            return _NOTHING
        case BatchState.RUNNING:
            return _running_round(facts)
        case _:
            return _NOTHING


def _running_round(facts: SchedulingFacts) -> BatchRound:  # noqa: PLR0911 - one return per rule
    counts = facts.counts
    if counts.unfinished == 0:
        failed = counts.of(BatchItemState.FAILED)
        event = BatchEvent.FAIL if failed > 0 else BatchEvent.COMPLETE
        return BatchRound(event=event, pause_reason=None, items_to_start=0, held=None)
    if not facts.connector_online:
        return _pause(PauseReason.CONNECTOR_OFFLINE)
    if facts.route is RouteCondition.BLOCKED:
        return _pause(PauseReason.ROUTE_BLOCKED)
    if facts.consecutive_failures >= facts.failure_limit:
        return _pause(PauseReason.REPEATED_FAILURES)
    if facts.route is RouteCondition.RATE_LIMITED or (
        facts.held_until is not None and facts.now < facts.held_until
    ):
        return BatchRound(
            event=None, pause_reason=None, items_to_start=0, held=HoldReason.RATE_LIMITED
        )
    if facts.route_budget_until is not None and facts.now < facts.route_budget_until:
        return BatchRound(
            event=None, pause_reason=None, items_to_start=0, held=HoldReason.ROUTE_BUDGET
        )
    free = facts.concurrency - counts.of(BatchItemState.RUNNING)
    to_start = max(0, min(counts.of(BatchItemState.PENDING), free))
    return BatchRound(event=None, pause_reason=None, items_to_start=to_start, held=None)


def _pause(reason: PauseReason) -> BatchRound:
    return BatchRound(event=BatchEvent.PAUSE, pause_reason=reason, items_to_start=0, held=None)
