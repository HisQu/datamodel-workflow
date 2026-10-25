"""One change set per chunk of finished items ("review at the end", Q-43, R-8).

When a batch groups its proposals, its child Threads propose none of their own content
annotations (`collects`). Each time `items_per_change_set` items are done, and once for
the rest when the batch finishes, the batch proposes their annotation sets together: the
same artifacts a Thread would propose, one change set, its origin every output entry it
holds. Curators review it like any change set.
"""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Final, final

from dmw.content.public.project import fitted_name
from dmw.content.public.versioning import ChangeSetOrigin
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads.batches.domain.settings import ChunkedChangeSets
from dmw.threads.batches.persistence.chunks import (
    ChunkRecord,
    ChunkState,
    StoredChunk,
    chunk_record_id,
)
from dmw.threads.batches.persistence.items import StoredProblem
from dmw.threads.domain.turn_entries import TurnFinishedPayload
from dmw.threads.services.mcp_calls.annotation_proposals import (
    annotation_set_edit,
    completed_output,
    content_annotation_set,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.public.project import ItemEdit
    from dmw.kernel.ids import BatchId, ChangeSetId, ThreadId
    from dmw.threads.batches.persistence.batches import BatchRecord
    from dmw.threads.batches.persistence.items import BatchItemRecord
    from dmw.threads.batches.persistence.storage import BatchStorage
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.turn_entries import AnnotationSet, TurnRequestedPayload
    from dmw.threads.services.dependencies import ServiceContext

FAILED_CHUNK_RETRY_AFTER: Final = timedelta(minutes=1)
"""A chunk whose proposal failed is proposed again after this long, so a passing problem
(a conflict, a store that was down) does not lose its items' annotations."""
ORIGIN_SEARCH_LIMIT: Final = 200
"""Recent change sets searched for a chunk whose proposal was cut off before its ID was
recorded."""


@final
class ChunkProposals:
    __slots__ = ("_context", "_grouped", "_storage")

    def __init__(self, context: ServiceContext, storage: BatchStorage) -> None:
        self._context = context
        self._storage = storage
        self._grouped: dict[BatchId, bool] = {}
        """Whether a batch groups its proposals; fixed when it is planned."""

    async def collects(self, thread_id: ThreadId) -> bool:
        """`ProposalGrouping`: a child Thread of a batch that groups its proposals."""
        item = await self._storage.items.find_by_thread(thread_id)
        if item is None:
            return False
        batch_id = item.key.batch_id
        if batch_id not in self._grouped:
            batch = await self._storage.batches.find(batch_id)
            self._grouped[batch_id] = batch is not None and isinstance(
                batch.settings.change_sets, ChunkedChangeSets
            )
        return self._grouped[batch_id]

    async def collect(self, batch: BatchRecord, *, finishing: bool) -> None:
        """Propose every full chunk of done items, and the rest when `finishing`; first
        finish chunks a stop cut off."""
        size = batch.settings.items_per_change_set()
        if size is None:
            return
        chunks = await self._storage.chunks.of_batch(batch.batch_id)
        now = self._context.now()
        for chunk in chunks:
            if (
                chunk.state is ChunkState.FAILED
                and now - chunk.updated_at >= FAILED_CHUNK_RETRY_AFTER
            ):
                reopened = await self._storage.chunks.reopen(chunk, now)
                if reopened is not None:
                    await self._propose(batch, reopened)
            elif chunk.state is ChunkState.PROPOSING:
                await self._propose(batch, chunk)
        number = max((chunk.number for chunk in chunks), default=-1) + 1
        while True:
            ready = await self._storage.items.done_without_chunk(batch.batch_id)
            if not ready or (len(ready) < size and not finishing):
                return
            group = ready[:size]
            now = self._context.now()
            inserted = await self._storage.chunks.insert(
                StoredChunk(
                    record_id=chunk_record_id(batch.batch_id, number),
                    batch_id=batch.batch_id.value,
                    number=number,
                    item_indexes=[item.key.index for item in group],
                    state=ChunkState.PROPOSING,
                    change_set_id=None,
                    problem=None,
                    created_at=now,
                    updated_at=now,
                )
            )
            if not inserted:
                return
            await self._storage.items.assign_chunk(group, number, now)
            written = await self._storage.chunks.find(batch.batch_id, number)
            if written is not None:
                await self._propose(batch, written)
            number += 1

    async def all_proposed(self, batch: BatchRecord) -> bool:
        """No chunk of the batch is still being proposed or waiting to be proposed again."""
        if batch.settings.items_per_change_set() is None:
            return True
        chunks = await self._storage.chunks.of_batch(batch.batch_id)
        return all(chunk.state in {ChunkState.PROPOSED, ChunkState.EMPTY} for chunk in chunks)

    async def _propose(self, batch: BatchRecord, chunk: ChunkRecord) -> None:
        items = await self._storage.items.in_chunk(batch.batch_id, chunk.number)
        try:
            edits, origin = await self._edits(items)
            if not edits:
                await self._finish(chunk, ChunkState.EMPTY)
                return
            existing = await self._proposed_before(batch, origin)
            if existing is not None:
                await self._finish(chunk, ChunkState.PROPOSED, change_set_id=existing)
                return
            first, last = _label(items[0]), _label(items[-1])
            view = await self._context.content.project_change_sets.propose_change_set(
                project_id=batch.project_id,
                title=fitted_name(
                    f"{batch.title}: annotations of {first} to {last} ({len(edits)} sets)"
                ),
                edits=edits,
                actor=batch.created_by,
                origin=ChangeSetOrigin(thread_entries=origin),
            )
        except DmwError as error:
            problem = StoredProblem(code=error.code.identifier, detail=error.message, step_key=None)
            await self._finish(chunk, ChunkState.FAILED, problem=problem)
            return
        await self._finish(chunk, ChunkState.PROPOSED, change_set_id=view.record.change_set_id)

    async def _edits(
        self, items: Sequence[BatchItemRecord]
    ) -> tuple[list[ItemEdit], tuple[ThreadEntryRef, ...]]:
        edits: list[ItemEdit] = []
        origin: list[ThreadEntryRef] = []
        for item in items:
            if item.thread_id is None:
                continue
            loaded = await self._context.runner.load(item.thread_id)
            for request, submitted, number in content_annotation_outputs(loaded.path):
                built = await annotation_set_edit(self._context.content, request, submitted)
                edits.append(built.edit)
                origin.append(ThreadEntryRef(thread_id=item.thread_id, entry_number=number))
        return edits, tuple(origin)

    async def _proposed_before(
        self, batch: BatchRecord, origin: tuple[ThreadEntryRef, ...]
    ) -> ChangeSetId | None:
        recent = await self._context.content.project_change_sets.list_change_sets(
            batch.project_id, state=None, limit=ORIGIN_SEARCH_LIMIT
        )
        return next(
            (
                record.change_set_id
                for record in recent
                if record.origin is not None and record.origin.thread_entries == origin
            ),
            None,
        )

    async def _finish(
        self,
        chunk: ChunkRecord,
        state: ChunkState,
        *,
        change_set_id: ChangeSetId | None = None,
        problem: StoredProblem | None = None,
    ) -> None:
        await self._storage.chunks.finish(
            chunk, state, change_set_id=change_set_id, problem=problem, now=self._context.now()
        )


def _label(item: BatchItemRecord) -> str:
    return item.document_key + (f" #{item.segment_path}" if item.segment_path else "")


def content_annotation_outputs(
    path: Sequence[ThreadEntry],
) -> list[tuple[TurnRequestedPayload, AnnotationSet, int]]:
    """Every completed turn's annotation set meant for project content, with its request
    and output entry number, in log order (the rule of `content_annotation_set`)."""
    by_number = {entry.number: entry.payload for entry in path}
    found: list[tuple[TurnRequestedPayload, AnnotationSet, int]] = []
    for entry in path:
        finished = entry.payload
        if not isinstance(finished, TurnFinishedPayload):
            continue
        number = completed_output(finished)
        if number is None:
            continue
        matched = content_annotation_set(
            by_number.get(finished.request_entry), by_number.get(number)
        )
        if matched is not None:
            found.append((*matched, number))
    return found
