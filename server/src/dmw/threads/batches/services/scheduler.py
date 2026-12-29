"""The batch scheduler: rounds of `plan_round`, written as conditional updates
(workflows.md, As built: batch runs).

A round syncs the batch's running items with their child Threads, decides from the counts
and the starter's connector (`plan_round`), records a state change if there is one, and
starts as many pending items as the decision allows. Rounds run on the clock (`sweep`,
also at startup), after a child Thread's entry, and after every control. Rounds for one
batch never overlap in this process: a request during a round makes the round run once
more instead. The records stay right across processes too, because every write is
conditional on what the writer read.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Final, Protocol, final

from dmw.kernel.errors import DmwError
from dmw.kernel.structured_logging import log_fields
from dmw.threads.batches.domain.scheduling import (
    ItemCounts,
    RouteCondition,
    SchedulingFacts,
    plan_round,
)
from dmw.threads.batches.domain.states import BatchEvent, BatchItemState, BatchState
from dmw.threads.capabilities.route_status import blocking_state
from dmw.threads.protocol.capabilities import ProviderRouteState

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.config import BatchRunSettings
    from dmw.kernel.ids import BatchId
    from dmw.threads.batches.domain.states import PauseReason
    from dmw.threads.batches.persistence.batches import BatchRecord
    from dmw.threads.batches.persistence.storage import BatchStorage
    from dmw.threads.batches.services.chunks import ChunkProposals
    from dmw.threads.batches.services.items import BatchItems
    from dmw.threads.batches.services.plan_execution import PlanExecution
    from dmw.threads.batches.services.route_budget import RouteBudget
    from dmw.threads.events import ThreadEntryAppended
    from dmw.threads.services.dependencies import ServiceContext

_logger: Final = logging.getLogger(__name__)


class ParentFollower(Protocol):
    """The Workflow step a batch runs for (E4): after each round it renews the step turn's
    lease, and once the batch is final it records the step's result."""

    async def follow_batch(self, batch_id: BatchId, /) -> None: ...


MAXIMUM_ROUNDS: Final = 8
_SYNCED_STATES: Final = (BatchItemState.RUNNING, BatchItemState.WAITING_FOR_HUMAN)


@final
class BatchScheduler:
    __slots__ = (
        "_again",
        "_budget",
        "_chunks",
        "_context",
        "_execution",
        "_items",
        "_parent",
        "_policy",
        "_running",
        "_storage",
    )

    def __init__(  # noqa: PLR0913 - the parts a round needs
        self,
        context: ServiceContext,
        storage: BatchStorage,
        *,
        items: BatchItems,
        execution: PlanExecution,
        chunks: ChunkProposals,
        policy: BatchRunSettings,
        budget: RouteBudget,
    ) -> None:
        self._budget = budget
        self._context = context
        self._storage = storage
        self._items = items
        self._execution = execution
        self._chunks = chunks
        self._policy = policy
        self._running: set[BatchId] = set()
        self._again: set[BatchId] = set()
        self._parent: ParentFollower | None = None

    def connect_parent(self, follower: ParentFollower) -> None:
        """Connected once the built-in tools are built: they run the steps' batches."""
        self._parent = follower

    async def follow_parent(self, batch_id: BatchId) -> None:
        """Let the step that runs the batch follow it; a failure waits for the next round,
        or for the step's lease to run out and its take-over."""
        if self._parent is None:
            return
        try:
            await self._parent.follow_batch(batch_id)
        except DmwError as error:
            _logger.warning(
                "A batch's step could not follow it; the next round tries again",
                extra=log_fields(batch_id=str(batch_id), error_code=error.code.identifier),
            )
        except Exception:
            _logger.exception(
                "A batch's step failed to follow it; the next round tries again",
                extra=log_fields(batch_id=str(batch_id)),
            )

    async def sweep(self) -> None:
        """A round for every running or paused batch: resume after a reconnect, repair
        what a stop cut off, and start what is due. Runs at startup and on the clock."""
        await self._storage.ensure_ready()
        for batch in await self._storage.batches.list_in_states(
            (BatchState.RUNNING, BatchState.PAUSED)
        ):
            await self.advance(batch.batch_id)

    async def on_entry_appended(self, event: ThreadEntryAppended) -> None:
        """A child Thread moved: sync its item, and run a round if a slot came free."""
        if event.imported_example:
            return
        await self._storage.ensure_ready()
        item = await self._storage.items.find_by_thread(event.thread_id)
        if item is None or item.state.is_final:
            return
        batch = await self._storage.batches.find(item.key.batch_id)
        if batch is None:
            return
        outcome = await self._items.sync(batch, item)
        if outcome.freed_slot or outcome.item.state.is_final:
            await self.advance(batch.batch_id)

    async def advance(self, batch_id: BatchId) -> None:
        if batch_id in self._running:
            self._again.add(batch_id)
            return
        self._running.add(batch_id)
        try:
            # A step cancelled since the last round stops its batch before more units start.
            await self.follow_parent(batch_id)
            for _round in range(MAXIMUM_ROUNDS):
                self._again.discard(batch_id)
                try:
                    await self._round(batch_id)
                except DmwError as error:
                    _logger.warning(
                        "A batch round failed; the next one tries again",
                        extra=log_fields(batch_id=str(batch_id), error_code=error.code.identifier),
                    )
                    return
                if batch_id not in self._again:
                    break
        finally:
            self._running.discard(batch_id)
        await self.follow_parent(batch_id)

    async def _round(self, batch_id: BatchId) -> None:
        batch = await self._storage.batches.find(batch_id)
        # A deleted project's batch starts nothing; its state stays for a restore (F121).
        if (
            batch is None
            or not batch.state.is_active
            or await self._context.project_removed(batch.project_id)
        ):
            return
        for item in await self._storage.items.list_in_states(batch_id, _SYNCED_STATES, limit=None):
            if item.thread_id is None:
                await self._items.ensure_running(batch, item)
            else:
                await self._items.sync(batch, item)
                if batch.state is BatchState.RUNNING:
                    await self._items.ensure_running(batch, item)
        batch = await self._storage.batches.find(batch_id) or batch
        ready = await self._execution.ready(batch)
        # Observe finality before assembling. The returned revision is the one whose
        # manifests were written; a concurrent control or item completion must not be
        # adopted by a later reload before the conditional finish.
        counts = ItemCounts(by_state=await self._storage.items.counts(batch_id))
        assembled = await self._execution.assemble(batch)
        if assembled is None:
            self._again.add(batch_id)
            return
        batch = assembled
        decision = plan_round(
            SchedulingFacts(
                state=batch.state,
                pause_reason=batch.pause_reason,
                counts=counts,
                concurrency=await self.concurrency(batch),
                connector_online=self._context.presence.is_online(batch.connector_id),
                route=await self.route_condition(batch),
                held_until=batch.held_until,
                route_budget_until=await self.route_budget_until(batch),
                consecutive_failures=batch.consecutive_failures,
                failure_limit=self._policy.pause_after_consecutive_failures,
                now=self._context.now(),
            )
        )
        await self._chunks.collect(batch, finishing=counts.unfinished == 0)
        if decision.event in {BatchEvent.COMPLETE, BatchEvent.FAIL} and not (
            await self._chunks.all_proposed(batch)
        ):
            # A batch is finished once its items' proposals reached review.
            return
        if decision.event is not None:
            if await self._record(batch, decision.event, decision.pause_reason) is not None:
                self._again.add(batch_id)
            return
        if decision.items_to_start == 0:
            return
        for item in ready[: decision.items_to_start]:
            await self._items.start(batch, item)
        if ready or (batch.plan is not None and counts.of(BatchItemState.PENDING)):
            self._again.add(batch_id)

    async def _record(
        self, batch: BatchRecord, event: BatchEvent, pause_reason: PauseReason | None
    ) -> BatchRecord | None:
        now = self._context.now()
        changes: dict[str, object] = {
            "pause_reason": pause_reason.value if pause_reason is not None else None
        }
        if event in {BatchEvent.COMPLETE, BatchEvent.FAIL}:
            changes["finished_at"] = now
        return await self._storage.batches.transition(batch, event, now=now, changes=changes)

    async def route_budget_until(self, batch: BatchRecord) -> datetime | None:
        """When the batch's route may take its next call, by the route's own budget."""
        route = batch.thread_settings.route
        if route is None:
            return None
        return await self._budget.next_call_at(batch.connector_id, route, self._context.now())

    async def concurrency(self, batch: BatchRecord) -> int:
        """The batch's own limit, or the connector's reported capacity; never above the
        server's cap."""
        cap = self._policy.maximum_concurrency
        own = batch.settings.concurrency
        if own is None:
            report = await self._context.storage.reports.find(batch.connector_id)
            # The PC owner's agents at once; `None` where they set no limit, so the cap decides.
            own = report.capability_report().maximum_concurrent_turns if report else 1
        return cap if own is None else max(1, min(own, cap))

    async def route_condition(self, batch: BatchRecord) -> RouteCondition:
        """The provider status GTA last reported for the batch's default route (Q-93)."""
        route = batch.thread_settings.route
        if route is None:
            return RouteCondition.USABLE
        stored = await self._context.storage.reports.find(batch.connector_id)
        report = stored.capability_report() if stored is not None else None
        if blocking_state(route, report) is not None:
            return RouteCondition.BLOCKED
        if report is not None and route.kind == "api_key":
            reported = report.api_route(route.route_id)
            status = reported.provider_status if reported is not None else None
            if status is not None and status.state is ProviderRouteState.RATE_LIMITED:
                return RouteCondition.RATE_LIMITED
        return RouteCondition.USABLE
