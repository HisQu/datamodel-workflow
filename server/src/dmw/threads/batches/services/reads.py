"""What the batch page shows: progress (done, failed, cost so far, ETA), the connector's
part, the items and the change-set chunks."""

from __future__ import annotations

from dataclasses import dataclass
from functools import reduce
from typing import TYPE_CHECKING, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.batches.domain.observation import UsageSum
from dmw.threads.batches.domain.progress import FinishedSpan, batch_progress
from dmw.threads.batches.domain.scheduling import ItemCounts, RouteCondition
from dmw.threads.batches.domain.states import BatchItemState

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from dmw.kernel.ids import BatchId, ProjectId, ThreadId, UserId
    from dmw.threads.batches.domain.progress import BatchProgress
    from dmw.threads.batches.persistence.batches import BatchRecord
    from dmw.threads.batches.persistence.chunks import ChunkRecord
    from dmw.threads.batches.persistence.items import BatchItemRecord
    from dmw.threads.batches.persistence.storage import BatchStorage
    from dmw.threads.batches.services.scheduler import BatchScheduler
    from dmw.threads.services.dependencies import ServiceContext


@dataclass(frozen=True, slots=True)
class BatchView:
    batch: BatchRecord
    progress: BatchProgress
    concurrency: int
    """The limit in force: the batch's own, or the connector's capacity, capped."""
    connector_online: bool
    route: RouteCondition
    held: bool
    """No item starts for now: the provider asked to slow down, or the route's budget
    allows no call yet."""
    held_until: datetime | None
    """When the hold ends, if known."""
    chunks: tuple[ChunkRecord, ...]


@dataclass(frozen=True, slots=True)
class BatchListing:
    batch: BatchRecord
    counts: ItemCounts


@final
class BatchReads:
    __slots__ = ("_context", "_scheduler", "_storage")

    def __init__(
        self, context: ServiceContext, storage: BatchStorage, scheduler: BatchScheduler
    ) -> None:
        self._context = context
        self._storage = storage
        self._scheduler = scheduler

    async def batch(self, batch_id: BatchId) -> BatchRecord:
        await self._storage.ensure_ready()
        found = await self._storage.batches.find(batch_id)
        if found is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No batch has this ID.",
                details={"resource_kind": "batch", "batch_id": str(batch_id)},
            )
        return found

    async def runs_in_batch(self, thread_id: ThreadId) -> bool:
        """Whether the Thread runs one item of a batch, which follows its batch's Workflow."""
        await self._storage.ensure_ready()
        return await self._storage.items.find_by_thread(thread_id) is not None

    async def view(self, batch_id: BatchId) -> BatchView:
        batch = await self.batch(batch_id)
        items = await self._storage.items.all_of(batch_id)
        concurrency = await self._scheduler.concurrency(batch)
        route = await self._scheduler.route_condition(batch)
        now = self._context.now()
        holds = [
            until
            for until in (batch.held_until, await self._scheduler.route_budget_until(batch))
            if until is not None and now < until
        ]
        return BatchView(
            batch=batch,
            progress=batch_progress(
                _counts(items),
                reduce(lambda total, item: total.merged(item.total_usage), items, UsageSum()),
                [
                    FinishedSpan(started_at=item.started_at, finished_at=item.finished_at)
                    for item in items
                    if item.state is BatchItemState.DONE
                    and item.started_at is not None
                    and item.finished_at is not None
                ],
                concurrency=concurrency,
            ),
            concurrency=concurrency,
            connector_online=self._context.presence.is_online(batch.connector_id),
            route=route,
            held=route is RouteCondition.RATE_LIMITED or bool(holds),
            held_until=max(holds) if holds else None,
            chunks=tuple(await self._storage.chunks.of_batch(batch_id)),
        )

    async def items(
        self,
        batch_id: BatchId,
        *,
        from_index: int,
        limit: int,
        states: Sequence[BatchItemState] | None,
    ) -> list[BatchItemRecord]:
        await self.batch(batch_id)
        page_limit = min(max(limit, 1), self._context.policy.maximum_entries_per_page)
        return await self._storage.items.page(
            batch_id, from_index=max(from_index, 0), limit=page_limit, states=states
        )

    async def list_of_project(
        self, project_id: ProjectId, *, started_by: UserId | None, limit: int
    ) -> list[BatchListing]:
        """The project's batches, or only those `started_by` started."""
        await self._storage.ensure_ready()
        page_limit = min(max(limit, 1), self._context.policy.maximum_entries_per_page)
        batches = await self._storage.batches.list_of_project(
            project_id, started_by=started_by, limit=page_limit
        )
        return [
            BatchListing(
                batch=batch,
                counts=ItemCounts(by_state=await self._storage.items.counts(batch.batch_id)),
            )
            for batch in batches
        ]


def _counts(items: Sequence[BatchItemRecord]) -> ItemCounts:
    by_state: dict[BatchItemState, int] = dict.fromkeys(BatchItemState, 0)
    for item in items:
        by_state[item.state] += 1
    return ItemCounts(by_state=by_state)
