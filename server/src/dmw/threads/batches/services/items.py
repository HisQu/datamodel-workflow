"""Starting an item's child Thread and keeping the item in line with it.

Starting is an effect with a durable identity (audit RC-1): the item first moves to
`running` by a conditional write, then its child Thread is started with the attempt's
creation key, then attached to the starter's connector. A crash anywhere in between is
repaired by doing the same again: the same key finds the same Thread, an attached Thread
is left as it is. Syncing reads the child's log and moves the item by its state machine.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, replace
from datetime import timedelta
from typing import TYPE_CHECKING, Final, final

from dmw.content.public.project import fitted_name
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef
from dmw.kernel.structured_logging import log_fields
from dmw.threads.batches.domain.observation import (
    INTERRUPTIONS,
    WITHDRAWN,
    ChildStatus,
    ItemProblem,
    observe_child,
)
from dmw.threads.batches.domain.progress import item_events
from dmw.threads.batches.domain.settings import defers_waiting_step
from dmw.threads.batches.domain.states import (
    BatchEvent,
    BatchItemEvent,
    BatchItemState,
    BatchState,
    PauseReason,
)
from dmw.threads.batches.persistence.items import (
    NO_USAGE,
    StoredAttempt,
    StoredUsage,
    stored_turns,
)
from dmw.threads.capabilities.route_status import ROUTE_BLOCKING_PROBLEMS
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.protocol.turns import AgentSetupKind
from dmw.threads.services.turns.turn_access import ProjectHeldError

if TYPE_CHECKING:
    from dmw.kernel.background_tasks import BackgroundTasks
    from dmw.kernel.config import BatchRunSettings
    from dmw.kernel.ids import ThreadId
    from dmw.threads.batches.domain.observation import ChildObservation
    from dmw.threads.batches.persistence.batches import BatchRecord
    from dmw.threads.batches.persistence.items import BatchItemRecord
    from dmw.threads.batches.persistence.storage import BatchStorage
    from dmw.threads.batches.services.plan_execution import PlanExecution
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_actions.thread_control import Hosting
    from dmw.threads.services.thread_actions.thread_starts import ThreadStarts

_logger: Final = logging.getLogger(__name__)
_RECOVERABLE_START_ERRORS: Final = frozenset({ErrorCode.CONNECTOR_OFFLINE})
"""A start that fails for these waits for the next round; any other failure fails the item."""
MAXIMUM_SYNCS: Final = 8
"""Passes one `sync` makes for entries that land while it runs; the clock round does the
rest."""


@dataclass(frozen=True, slots=True)
class SyncOutcome:
    item: BatchItemRecord
    freed_slot: bool
    """The item no longer holds a connector slot: another may start."""


@final
class BatchItems:
    __slots__ = (
        "_again",
        "_background",
        "_context",
        "_execution",
        "_hosting",
        "_policy",
        "_starts",
        "_storage",
        "_syncing",
    )

    def __init__(  # noqa: PLR0913 - the parts an item needs
        self,
        context: ServiceContext,
        starts: ThreadStarts,
        hosting: Hosting,
        storage: BatchStorage,
        policy: BatchRunSettings,
        *,
        execution: PlanExecution,
        background: BackgroundTasks,
    ) -> None:
        self._context = context
        self._starts = starts
        self._execution = execution
        self._hosting = hosting
        self._storage = storage
        self._policy = policy
        self._syncing: set[str] = set()
        self._again: set[str] = set()
        """Items whose running sync syncs once more: an entry landed meanwhile."""
        self._background = background

    async def start(self, batch: BatchRecord, item: BatchItemRecord) -> None:
        """Move a pending item to `running` and start its attempt's child Thread."""
        started = await self._storage.items.transition(
            item,
            BatchItemEvent.START,
            now=self._context.now(),
            changes={"started_at": self._context.now(), "finished_at": None, "problem": None},
        )
        if started is not None:
            await self.ensure_running(batch, started)

    async def ensure_running(self, batch: BatchRecord, item: BatchItemRecord) -> None:
        """The running item's child Thread exists, is linked and is live on the starter's
        connector. Safe to call again at any time."""
        try:
            thread_id = item.thread_id or await self._start_thread(batch, item)
            if item.thread_id is None:
                linked = await self._storage.items.update(
                    item, {"thread_id": thread_id.value}, now=self._context.now()
                )
                if linked is None:
                    return
            await self._attach(batch, thread_id)
        except ProjectHeldError:
            return  # deleted since the round began: the item goes on after a restore (F121)
        except DmwError as error:
            if error.code in _RECOVERABLE_START_ERRORS:
                return
            await self._fail_to_start(item, error)

    async def sync(self, batch: BatchRecord, item: BatchItemRecord) -> SyncOutcome:
        """Bring the item in line with its child Thread's log. A call for an item whose
        sync runs returns the item as it is, and that sync reads the log once more before
        it ends, as rounds do: every entry is synced after it lands."""
        record_id = item.key.record_id
        if item.thread_id is None or item.state.is_final:
            return SyncOutcome(item=item, freed_slot=False)
        if record_id in self._syncing:
            self._again.add(record_id)
            return SyncOutcome(item=item, freed_slot=False)
        self._syncing.add(record_id)
        try:
            current = await self._sync(batch, item, item.thread_id)
            for _pass in range(MAXIMUM_SYNCS):
                if record_id not in self._again:
                    break
                self._again.discard(record_id)
                found = await self._storage.items.find(item.key)
                if found is None or found.thread_id is None or found.state.is_final:
                    current = found or current
                    break
                current = await self._sync(batch, found, found.thread_id)
            else:
                if record_id in self._again:
                    _logger.warning(
                        "A batch item kept moving while it was synced; the next round syncs it",
                        extra=log_fields(batch_id=str(item.key.batch_id), item=item.key.index),
                    )
        finally:
            self._syncing.discard(record_id)
            self._again.discard(record_id)
        freed = item.state is BatchItemState.RUNNING and current.state is not BatchItemState.RUNNING
        return SyncOutcome(item=current, freed_slot=freed)

    async def _sync(
        self, batch: BatchRecord, item: BatchItemRecord, thread_id: ThreadId
    ) -> BatchItemRecord:
        loaded = await self._context.runner.load(thread_id)
        observed = observe_child(
            loaded.view,
            loaded.outline,
            loaded.person_inputs,
            loaded.path,
            handed_on=loaded.handed_on,
        )
        waiting = next(
            (
                step
                for step in (loaded.outline.steps if loaded.outline is not None else ())
                if step.key == observed.waiting_step
            ),
            None,
        )
        if (
            observed.waiting_step is not None
            and loaded.view.open_turn is None
            and defers_waiting_step(
                batch.settings.human_steps,
                item.plan_unit,
                vita_review_follows=batch.parent is not None,
                reviews_a_result=waiting is not None
                and waiting.kind == "human"
                and waiting.reviews is not None,
                decides_results=waiting is not None and waiting.decides_results,
                needed_later=observed.waiting_step in loaded.needed_steps,
                handed_on=observed.waiting_step in loaded.handed_on,
            )
        ):
            # This may run inside the child's own append, while its runner holds the
            # Thread's lock: the deferral runs once that append has returned. It follows
            # from the log: an entry that lands first is synced and decides it again, and a
            # round after a stop does it again if it was lost.
            self._background.start(
                self._defer_waiting_step(
                    batch, thread_id, observed.waiting_step, loaded.view.last_number
                )
            )
            observed = replace(observed, status=ChildStatus.RUNNING)
        current = item
        events = item_events(
            item.state,
            observed.status,
            may_requeue=item.automatic_requeues + 1 < self._policy.maximum_automatic_attempts,
        )
        for event in events:
            moved = await self._storage.items.transition(
                current,
                event,
                now=self._context.now(),
                changes=self._changes(event, current, observed),
            )
            if moved is None:
                return current
            current = moved
            code = observed.problem.code if observed.problem is not None else None
            uncounted = code in INTERRUPTIONS or code == WITHDRAWN
            if event is BatchItemEvent.FINISH or (event is BatchItemEvent.FAIL and not uncounted):
                await self._storage.batches.note_item_finished(
                    batch.batch_id, failed=event is BatchItemEvent.FAIL, now=self._context.now()
                )
            if event is BatchItemEvent.FAIL and code == WITHDRAWN:
                await self._pause_for_withdrawal(batch)
            if event is BatchItemEvent.REQUEUE and observed.problem is not None:
                await self._slow_down(batch, observed.problem)
        if not events:
            refreshed = await self._storage.items.update(
                current, self._observed_fields(observed), now=self._context.now()
            )
            current = refreshed or current
        return current

    def _changes(
        self, event: BatchItemEvent, item: BatchItemRecord, observed: ChildObservation
    ) -> dict[str, object]:
        now = self._context.now()
        match event:
            case BatchItemEvent.FINISH | BatchItemEvent.FAIL:
                return {**self._observed_fields(observed), "finished_at": now}
            case BatchItemEvent.REQUEUE:
                return {
                    **next_attempt_fields(item, observed.problem),
                    "automatic_requeues": item.automatic_requeues + 1,
                }
            case _:
                return self._observed_fields(observed)

    def _observed_fields(self, observed: ChildObservation) -> dict[str, object]:
        return {
            "problem": (
                observed.problem.model_dump(mode="python") if observed.problem is not None else None
            ),
            "turns": stored_turns(observed.turns),
            "usage": StoredUsage.of(observed.usage).model_dump(mode="python"),
        }

    async def _pause_for_withdrawal(self, batch: BatchRecord) -> None:
        """A withdrawn item stops every further item too: no new item starts until the
        starter looks (PG-6)."""
        current = await self._storage.batches.find(batch.batch_id)
        if current is not None and current.state is BatchState.RUNNING:
            await self._storage.batches.transition(
                current,
                BatchEvent.PAUSE,
                now=self._context.now(),
                changes={"pause_reason": PauseReason.ITEM_WITHDRAWN.value},
            )

    async def _slow_down(self, batch: BatchRecord, problem: ItemProblem) -> None:
        """A refused call holds the batch's starts for the backoff; a refused key or
        credit pauses it until the starter resumes."""
        now = self._context.now()
        current = await self._storage.batches.find(batch.batch_id)
        if current is None:
            return
        if problem.code in ROUTE_BLOCKING_PROBLEMS and current.state is BatchState.RUNNING:
            await self._storage.batches.transition(
                current,
                BatchEvent.PAUSE,
                now=now,
                changes={"pause_reason": PauseReason.ROUTE_BLOCKED.value},
            )
            return
        await self._storage.batches.update(
            current,
            {"held_until": now + timedelta(seconds=self._policy.rate_limit_backoff_seconds)},
            now=now,
        )

    async def _defer_waiting_step(
        self, batch: BatchRecord, thread_id: ThreadId, step_key: str, last_number: int
    ) -> None:
        try:
            await self._hosting.defer_step(
                thread_id,
                step_key=step_key,
                expected_last_entry=last_number,
                actor=batch.created_by,
            )
        except DmwError as error:
            if error.code is ErrorCode.THREAD_LOG_CONFLICT:
                _logger.info(
                    "A batch's step deferral met a newer entry; that entry's sync decides again",
                    extra=log_fields(
                        thread_id=str(thread_id), step_key=step_key, read_entry=last_number
                    ),
                )
                return
            _logger.warning(
                "A batch could not defer a waiting step; the next round tries again",
                extra=log_fields(thread_id=str(thread_id), error_code=error.code.identifier),
            )

    async def _start_thread(self, batch: BatchRecord, item: BatchItemRecord) -> ThreadId:
        key = item.attempt_key.thread_creation_key
        # The start owner answers for a Thread made before: complete, or completed as its
        # start was meant if it was cut off before its first entry (BA15D-01).
        resumed = await self._starts.resume(batch.created_by, key)
        if resumed is not None:
            return resumed.thread.thread_id
        bindings = await self._execution.bindings(batch, item)
        if bindings is None:
            raise DmwError(ErrorCode.INVALID_VALUE, "The plan unit cannot start.")
        loaded = await self._starts.start(
            project_id=batch.project_id,
            title=child_title(batch, item),
            workflow=VersionRef.parse(batch.workflow),
            bindings=bindings,
            # Batch runs must compare and cache across people and PCs, so every item runs
            # with DMW only, never the host's own agent setup (agent-profiles.md AP-6).
            settings=batch.thread_settings.model_copy(
                update={"agent_setup": AgentSetupKind.DMW_ONLY}
            ),
            actor=batch.created_by,
            client_key=key,
            continuing_job=True,
            input_values=batch.child_inputs or None,
        )
        return loaded.thread.thread_id

    async def _attach(self, batch: BatchRecord, thread_id: ThreadId) -> None:
        loaded = await self._context.runner.load(thread_id)
        if loaded.view.state is not ThreadState.SAVED:
            return
        if not self._context.presence.is_online(batch.connector_id):
            return
        await self._hosting.attach(thread_id, batch.connector_id, batch.created_by)

    async def _fail_to_start(self, item: BatchItemRecord, error: DmwError) -> None:
        current = await self._storage.items.find(item.key)
        if current is None or current.state is not BatchItemState.RUNNING:
            return
        problem = ItemProblem.of(error)
        failed = await self._storage.items.transition(
            current,
            BatchItemEvent.FAIL,
            now=self._context.now(),
            changes={
                "problem": problem.model_dump(mode="python"),
                "finished_at": self._context.now(),
            },
        )
        if failed is None:
            return
        if error.code is ErrorCode.ITEM_WITHDRAWN:
            batch = await self._storage.batches.find(item.key.batch_id)
            if batch is not None:
                await self._pause_for_withdrawal(batch)
            return
        await self._storage.batches.note_item_finished(
            item.key.batch_id, failed=True, now=self._context.now()
        )


def next_attempt_fields(item: BatchItemRecord, problem: ItemProblem | None) -> dict[str, object]:
    """The current attempt becomes an earlier one; the next starts with no Thread."""
    earlier = StoredAttempt(
        attempt=item.attempt,
        thread_id=item.thread_id.value if item.thread_id is not None else None,
        state=item.state,
        problem=problem,
    )
    return {
        "attempt": item.attempt + 1,
        "thread_id": None,
        "earlier_attempts": [
            *(attempt.model_dump(mode="python") for attempt in item.earlier_attempts),
            earlier.model_dump(mode="python"),
        ],
        "earlier_usage": StoredUsage.of(item.total_usage).model_dump(mode="python"),
        "usage": NO_USAGE.model_dump(mode="python"),
        "turns": [],
        "problem": None,
        "started_at": None,
        "finished_at": None,
    }


def child_title(batch: BatchRecord, item: BatchItemRecord) -> str:
    where = item.document_key + (f" · {item.segment_path}" if item.segment_path else "")
    return fitted_name(f"{batch.title} · {where}")
