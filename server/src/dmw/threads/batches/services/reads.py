"""What the batch page shows: progress (done, failed, cost so far, ETA), the connector's
part, the items and the change-set chunks; and a project's list of batches."""

from __future__ import annotations

from dataclasses import dataclass
from functools import reduce
from typing import TYPE_CHECKING, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import BatchId
from dmw.threads.batches.domain.observation import UsageSum
from dmw.threads.batches.domain.progress import FinishedSpan, batch_progress
from dmw.threads.batches.domain.scheduling import ItemCounts, RouteCondition
from dmw.threads.batches.domain.states import BatchItemState, BatchState

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from dmw.kernel.ids import ProjectId, ThreadId, UserId
    from dmw.threads.batches.domain.progress import BatchProgress
    from dmw.threads.batches.persistence.batches import BatchRecord, ListedBatch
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
    batch: ListedBatch
    document_count: int | None
    counts: ItemCounts


@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectBatches:
    """The batches of several documents one reader reads in a project, all from one read of
    them, so each stands in one group."""

    total: int
    own_waiting_for_human: int
    """The reader's own unfinished batches, listed or not, with an item that waits for a
    person; one of them may be paused or running too."""
    own_paused: int
    own_running: int
    unfinished: Sequence[BatchListing]
    more_unfinished: bool
    """Whether there are more than the configured page holds."""
    finished: Sequence[BatchListing]
    more_finished: bool
    restarted: bool
    """Whether the finished ones start at the newest again: their cursor is none any more."""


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
            raise _not_found(batch_id)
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
        self,
        project_id: ProjectId,
        *,
        reader: UserId,
        sees_all: bool,
        limit: int,
        before: BatchId | None = None,
    ) -> ProjectBatches:
        """The project's batches of several documents, or only those the reader started: the
        unfinished ones up to the configured page, and the newest finished ones; or, with
        `before`, only the finished ones older than that batch, by creation, then ID. A batch
        that changes its group while someone pages can be missing from the pages already read; a
        reload shows it. A cursor deleted or retried since restarts the finished ones; one that
        is none of this list is not found."""
        await self._storage.ensure_ready()
        listed = await self._storage.batches.list_of_several_documents(
            project_id, started_by=None if sees_all else reader
        )
        if (
            before is not None
            and all(batch.batch_id != before.value for batch in listed)
            and await self._storage.batches.exists(before)
        ):
            raise _not_found(before)
        cap = self._context.policy.maximum_entries_per_page
        unfinished = [batch for batch in listed if not batch.state.is_final]
        finished = [batch for batch in listed if batch.state.is_final]
        places = [BatchId(batch.batch_id) for batch in finished]
        start = places.index(before) + 1 if before in places else 0
        end = start + min(max(limit, 1), cap)
        first = unfinished[:cap] if before is None else []
        shown = [BatchId(batch.batch_id) for batch in (*first, *finished[start:end])]
        own = {
            BatchId(batch.batch_id): batch.state
            for batch in unfinished
            if batch.created_by == reader.value
        }
        counts = await self._storage.items.counts_of({*shown, *own})
        documents = await self._storage.batches.plan_document_counts(shown)
        lines = [
            BatchListing(batch, documents.get(batch_id), counts[batch_id])
            for batch_id, batch in zip(shown, (*first, *finished[start:end]), strict=True)
        ]
        return ProjectBatches(
            total=len(listed),
            own_waiting_for_human=sum(
                counts[batch_id].of(BatchItemState.WAITING_FOR_HUMAN) > 0 for batch_id in own
            ),
            own_paused=list(own.values()).count(BatchState.PAUSED),
            own_running=list(own.values()).count(BatchState.RUNNING),
            unfinished=lines[: len(first)],
            more_unfinished=before is None and len(unfinished) > cap,
            finished=lines[len(first) :],
            more_finished=len(finished) > end,
            restarted=before is not None and start == 0,
        )


def _not_found(batch_id: BatchId) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        "No batch has this ID.",
        details={"resource_kind": "batch", "batch_id": str(batch_id)},
    )


def _counts(items: Sequence[BatchItemRecord]) -> ItemCounts:
    by_state: dict[BatchItemState, int] = dict.fromkeys(BatchItemState, 0)
    for item in items:
        by_state[item.state] += 1
    return ItemCounts(by_state=by_state)
