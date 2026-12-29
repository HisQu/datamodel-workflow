"""What the batch page shows: progress (done, failed, cost so far, ETA), the connector's
part, the items and the change-set chunks; and a project's list of batches."""

from __future__ import annotations

from dataclasses import dataclass
from functools import reduce
from typing import TYPE_CHECKING, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import BatchId
from dmw.kernel.json_forms import jcs_digest
from dmw.threads.batches.domain.observation import UsageSum
from dmw.threads.batches.domain.progress import FinishedSpan, batch_progress
from dmw.threads.batches.domain.scheduling import ItemCounts, RouteCondition
from dmw.threads.batches.domain.states import BatchGroup, BatchItemState, BatchState

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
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
    them: the two groups never share a batch and together miss none."""

    total: int
    own_waiting_for_human: int
    """The reader's own unfinished batches, on whatever page, with an item that waits for a
    person; one of them may be paused or running too."""
    own_paused: int
    own_running: int
    pages: Mapping[BatchGroup, Sequence[BatchListing]]
    older: Mapping[BatchGroup, bool]
    """Whether the group has more after its page."""
    membership: str
    """Stands for which batches are in which group."""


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
        after: tuple[BatchGroup, BatchId, str] | None = None,
    ) -> ProjectBatches:
        """The project's batches of several documents, or only those the reader started: of each
        group the newest or, in the group `after` names, those after its batch, if the
        `membership` it was listed under still holds. That is tied to the newest batch of the
        first page, so later arrivals restart no one; once an older one went or changed its
        group, both groups start again. A batch in `after` that exists but is none of this list
        is not found."""
        await self._storage.ensure_ready()
        listed = await self._storage.batches.list_of_several_documents(
            project_id, started_by=None if sees_all else reader
        )
        if (
            after is not None
            and all(batch.batch_id != after[1].value for batch in listed)
            and await self._storage.batches.exists(after[1])
        ):
            raise _not_found(after[1])
        now = _membership(listed, after[2].partition(":")[0] if after else "")
        if after is None or now != after[2]:
            now = _membership(listed, "")
        cap = self._context.policy.maximum_entries_per_page
        sizes = {BatchGroup.UNFINISHED: cap, BatchGroup.FINISHED: min(max(limit, 1), cap)}
        pages: dict[BatchGroup, list[ListedBatch]] = {}
        older: dict[BatchGroup, bool] = {}
        for group, size in sizes.items():
            final = group is BatchGroup.FINISHED
            batches = [batch for batch in listed if batch.state.is_final is final]
            places = [(group, BatchId(batch.batch_id), now) for batch in batches]
            start = places.index(after) + 1 if after in places else 0
            pages[group] = batches[start : start + size]
            older[group] = len(batches) > start + size
        shown = [BatchId(batch.batch_id) for page in pages.values() for batch in page]
        own = {
            BatchId(batch.batch_id): batch.state
            for batch in listed
            if batch.created_by == reader.value and not batch.state.is_final
        }
        counts = await self._storage.items.counts_of({*shown, *own})
        documents = await self._storage.batches.plan_document_counts(shown)
        return ProjectBatches(
            total=len(listed),
            own_waiting_for_human=sum(
                counts[batch_id].of(BatchItemState.WAITING_FOR_HUMAN) > 0 for batch_id in own
            ),
            own_paused=list(own.values()).count(BatchState.PAUSED),
            own_running=list(own.values()).count(BatchState.RUNNING),
            pages={
                group: [
                    BatchListing(batch, documents.get(batch_id), counts[batch_id])
                    for batch_id, batch in ((BatchId(batch.batch_id), batch) for batch in page)
                ]
                for group, page in pages.items()
            },
            older=older,
            membership=now,
        )


def _membership(listed: Sequence[ListedBatch], newest: str) -> str:
    """Which of the batches from `newest` on, else from the first, are in which group."""
    places = [str(batch.batch_id) for batch in listed]
    held = listed[places.index(newest) if newest in places else 0 :]
    digest = jcs_digest([[str(batch.batch_id), batch.state.is_final] for batch in held])
    return f"{held[0].batch_id if held else ''}:{digest}"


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
