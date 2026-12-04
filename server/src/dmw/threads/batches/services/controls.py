"""What the starter does with a batch: start, pause, resume, cancel, retry an item, change
its settings. Only the starter may: the batch spends their subscription on their PC.

Each control is a conditional write on the record it read; if another task wrote first,
it reads again and checks again (audit RC-2).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import TurnId
from dmw.threads.batches.domain.identity import BatchItemKey
from dmw.threads.batches.domain.states import (
    BatchEvent,
    BatchItemEvent,
    BatchItemState,
    BatchState,
    PauseReason,
)
from dmw.threads.batches.services.items import next_attempt_fields

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from dmw.kernel.ids import BatchId, UserId
    from dmw.threads.batches.domain.settings import HumanStepHandling
    from dmw.threads.batches.persistence.batches import BatchRecord
    from dmw.threads.batches.persistence.items import BatchItemRecord
    from dmw.threads.batches.persistence.storage import BatchStorage
    from dmw.threads.batches.services.chunks import ChunkProposals
    from dmw.threads.batches.services.planning import BatchPlanning
    from dmw.threads.batches.services.scheduler import BatchScheduler
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_actions.conversation import Conversation

WRITE_ATTEMPTS: Final = 5
_BATCH: Final = "batch"
_ITEM: Final = "batch_item"
_CANCELLABLE_ITEMS: Final = (
    BatchItemState.PENDING,
    BatchItemState.RUNNING,
    BatchItemState.WAITING_FOR_HUMAN,
)


@final
class BatchControls:
    __slots__ = ("_chunks", "_context", "_conversation", "_planning", "_scheduler", "_storage")

    def __init__(  # noqa: PLR0913 - the parts a control needs
        self,
        context: ServiceContext,
        storage: BatchStorage,
        *,
        planning: BatchPlanning,
        scheduler: BatchScheduler,
        conversation: Conversation,
        chunks: ChunkProposals,
    ) -> None:
        self._chunks = chunks
        self._context = context
        self._storage = storage
        self._planning = planning
        self._scheduler = scheduler
        self._conversation = conversation

    async def start(self, batch_id: BatchId, actor: UserId) -> BatchRecord:
        batch = await self.starters_batch(batch_id, actor)
        await self._planning.check_startable(batch)
        await self._planning.ensure_items(batch)
        now = self._context.now()
        started = await self._write(
            batch_id,
            lambda current: self._storage.batches.transition(
                current, BatchEvent.START, now=now, changes={"started_at": now}
            ),
        )
        await self._scheduler.advance(batch_id)
        return started

    async def pause(self, batch_id: BatchId, actor: UserId) -> BatchRecord:
        await self.starters_batch(batch_id, actor)
        return await self._write(
            batch_id,
            lambda current: self._storage.batches.transition(
                current,
                BatchEvent.PAUSE,
                now=self._context.now(),
                changes={"pause_reason": PauseReason.REQUESTED.value},
            ),
        )

    async def resume(self, batch_id: BatchId, actor: UserId) -> BatchRecord:
        """Resume a paused batch, whatever paused it; if its connector is still offline,
        the next round pauses it again until the connector is back."""
        await self.starters_batch(batch_id, actor)
        resumed = await self._write(
            batch_id,
            lambda current: self._storage.batches.transition(
                current,
                BatchEvent.RESUME,
                now=self._context.now(),
                changes={"pause_reason": None, "held_until": None, "consecutive_failures": 0},
            ),
        )
        await self._scheduler.advance(batch_id)
        return resumed

    async def cancel(self, batch_id: BatchId, actor: UserId) -> BatchRecord:
        """Cancel the batch: no item starts again, and the open turns of its running items
        are cancelled. A call already sent may still have reached the provider."""
        await self.starters_batch(batch_id, actor)
        now = self._context.now()
        cancelled = await self._write(
            batch_id,
            lambda current: self._storage.batches.transition(
                current, BatchEvent.CANCEL, now=now, changes={"finished_at": now}
            ),
        )
        for item in await self._storage.items.list_in_states(
            batch_id, _CANCELLABLE_ITEMS, limit=None
        ):
            await self._cancel_item(cancelled, item)
        # The annotations of items already done still reach review.
        await self._chunks.collect(cancelled, finishing=True)
        # A step that runs the batch ends with it (E4).
        await self._scheduler.follow_parent(batch_id)
        return cancelled

    async def retry_item(self, batch_id: BatchId, index: int, actor: UserId) -> BatchItemRecord:
        """Run a failed item again as a new attempt: a new child Thread, new calls."""
        batch = await self.starters_batch(batch_id, actor)
        if batch.state is BatchState.CANCELLED:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "A cancelled batch runs no item again.",
                details={"state_machine": "batch", "state": batch.state.value},
            )
        key = BatchItemKey(batch_id=batch_id, index=index)
        retried: BatchItemRecord | None = None
        for _attempt in range(WRITE_ATTEMPTS):
            item = await self._storage.items.find(key)
            if item is None:
                raise _not_found(_ITEM, key.record_id)
            retried = await self._storage.items.transition(
                item,
                BatchItemEvent.RETRY,
                now=self._context.now(),
                changes={**next_attempt_fields(item, item.problem), "automatic_requeues": 0},
            )
            if retried is not None:
                break
        if retried is None:
            message = "The item kept changing; try again."
            raise DmwError(ErrorCode.INTERNAL_ERROR, message)
        # The starter looked at the failures: the run of them starts again, and a finished
        # batch runs again.
        await self._write(batch_id, self._reopened)
        await self._scheduler.advance(batch_id)
        return retried

    async def _reopened(self, current: BatchRecord) -> BatchRecord | None:
        changes: dict[str, object] = {"consecutive_failures": 0}
        if current.state is BatchState.FAILED:
            return await self._storage.batches.transition(
                current,
                BatchEvent.RETRY,
                now=self._context.now(),
                changes={**changes, "finished_at": None},
            )
        return await self._storage.batches.update(current, changes, now=self._context.now())

    async def change_settings(
        self,
        batch_id: BatchId,
        actor: UserId,
        *,
        concurrency: int | None,
        human_steps: HumanStepHandling,
    ) -> BatchRecord:
        """Change how many items run at once and what happens at human steps. How the
        proposals are grouped is fixed when the batch is planned."""
        await self.starters_batch(batch_id, actor)

        async def write(current: BatchRecord) -> BatchRecord | None:
            if current.state in {BatchState.COMPLETED, BatchState.CANCELLED}:
                raise DmwError(
                    ErrorCode.ILLEGAL_STATE_TRANSITION,
                    "A finished batch keeps its settings.",
                    details={"state_machine": "batch", "state": current.state.value},
                )
            settings = current.settings.model_copy(
                update={"concurrency": concurrency, "human_steps": human_steps}
            )
            return await self._storage.batches.update(
                current, {"settings": settings.model_dump(mode="json")}, now=self._context.now()
            )

        changed = await self._write(batch_id, write)
        await self._scheduler.advance(batch_id)
        return changed

    async def starters_batch(self, batch_id: BatchId, actor: UserId) -> BatchRecord:
        batch = await self._storage.batches.find(batch_id)
        if batch is None:
            raise _not_found(_BATCH, str(batch_id))
        if batch.created_by != actor:
            raise DmwError(
                ErrorCode.PERMISSION_DENIED,
                "Only the batch's starter may do this: it runs on their connector.",
                details={"resource_kind": "batch", "rule": "starter_only"},
            )
        return batch

    async def _cancel_item(self, batch: BatchRecord, item: BatchItemRecord) -> None:
        current: BatchItemRecord | None = item
        for _attempt in range(WRITE_ATTEMPTS):
            if current is None or current.state.is_final:
                return
            moved = await self._storage.items.transition(
                current,
                BatchItemEvent.CANCEL,
                now=self._context.now(),
                changes={"finished_at": self._context.now()},
            )
            if moved is not None:
                break
            current = await self._storage.items.find(item.key)
        else:
            return
        if moved.thread_id is None:
            return
        loaded = await self._context.runner.load(moved.thread_id)
        open_turn = loaded.view.open_turn
        if open_turn is None:
            return
        try:
            await self._conversation.cancel_turn(
                moved.thread_id, TurnId.parse(open_turn.turn_id), batch.created_by
            )
        except DmwError as error:
            if error.code is not ErrorCode.ILLEGAL_STATE_TRANSITION:
                raise

    async def _write(
        self, batch_id: BatchId, write: Callable[[BatchRecord], Awaitable[BatchRecord | None]]
    ) -> BatchRecord:
        for _attempt in range(WRITE_ATTEMPTS):
            current = await self._storage.batches.find(batch_id)
            if current is None:
                raise _not_found(_BATCH, str(batch_id))
            written = await write(current)
            if written is not None:
                return written
        message = "The batch kept changing; try again."
        raise DmwError(ErrorCode.INTERNAL_ERROR, message)


def _not_found(kind: str, identifier: str) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        "No batch or item has this ID.",
        details={"resource_kind": kind, "id": identifier},
    )
