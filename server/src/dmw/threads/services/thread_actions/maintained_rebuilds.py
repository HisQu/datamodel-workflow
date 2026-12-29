"""Maintained items rebuild by themselves (ADR-0044, package 2; Johannes, 3 Nov 09:42: "it
should ofc run byitself its no agent eunning and just tooling").

Module B says which open change sets wait for which rebuilds (`rebuilds_due`): at their
head, the first level of their stale items. Each sweep here:

1. makes one record per change set and head (`threads_maintained_rebuilds`), hosted by
   the change set's last record's host, else by its opener;
2. starts its free Thread (no Workflow), bound to that head and keyed by change set, head
   and attempt, so a repeated sweep or a restart starts nothing twice; the Thread goes live
   on one of the host's online connectors, or the record waits for one;
3. requests one turn per item, one at a time: the item's declared step with its declared
   parameters, keyed by the item, so a turn is never requested twice for one head;
4. when every item's turn gave its declared output, has module B commit them at exactly
   that head (`commit_rebuilt`), keyed by change set and head; a turn that failed, or gave
   no artifact, fails the record with its reason;
5. ends a record whose change set no longer waits for it at its head (moved, rebuilt,
   merged, scrapped): committed if B holds its keyed commit (one made before a stop),
   otherwise superseded, its open turn cancelled; a late result is never committed, and
   B's verdict at the new head decides what runs next.
"""

from __future__ import annotations

import contextlib
import logging
from dataclasses import replace
from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import ArtifactContent
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import TurnId
from dmw.kernel.refs import VersionRef
from dmw.kernel.state_machine import IllegalStateTransitionError
from dmw.kernel.structured_logging import log_fields
from dmw.threads.domain.lifecycles import ThreadState, TurnState
from dmw.threads.domain.maintained_rebuilds import (
    ItemRebuildEvent,
    ItemRebuildState,
    MaintainedRebuild,
    RebuildEvent,
    RebuildItem,
    RebuildState,
)
from dmw.threads.domain.settings import ThreadBindings
from dmw.threads.domain.tool_turn_entries import ToolTurnFinishedPayload, ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import RecordedProblem, StepOutputPayload, ToolValueOutput
from dmw.threads.protocol.turns import TurnKind, TurnOutcome
from dmw.threads.services.thread_actions.conversation import TURN_REQUEST_KEY_PREFIX
from dmw.threads.services.tool_turns.item_outputs import item_output_content
from dmw.threads.services.turns.turn_results import turn_finished_key

if TYPE_CHECKING:
    from collections.abc import Awaitable, Mapping

    from dmw.content.public.services import MaintainedVerdict, RebuildDue
    from dmw.kernel.ids import ChangeSetId, ItemId, ProjectId, ThreadId, UserId
    from dmw.kernel.refs import GitObjectId
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_actions.conversation import Conversation
    from dmw.threads.services.thread_actions.thread_control import Hosting
    from dmw.threads.services.thread_actions.thread_starts import ThreadStarts
    from dmw.threads.services.turns.runner_parts import LoadedThread

_logger: Final = logging.getLogger(__name__)
_LISTED: Final = 200
"""Change sets, and records, one sweep looks at."""


def turn_key(item: RebuildItem) -> str:
    """The item's turn request key in its record's Thread, which is bound to one head."""
    return f"maintained:{item.item_id}"


@final
class MaintainedRebuilds:
    __slots__ = ("_context", "_conversation", "_hosting", "_starts")

    def __init__(
        self,
        context: ServiceContext,
        *,
        starts: ThreadStarts,
        hosting: Hosting,
        conversation: Conversation,
    ) -> None:
        self._context = context
        self._starts = starts
        self._hosting = hosting
        self._conversation = conversation

    async def sweep(self) -> None:
        """One round; a failure of one change set is logged and tried again next round."""
        due = {
            (found.change_set_id, found.head.commit): found
            for found in await self._context.content.maintained_items.rebuilds_due(_LISTED)
        }
        for found in due.values():
            await self._guarded(found.change_set_id, self._run(found))
        for record in await self._context.storage.maintained_rebuilds.open(_LISTED):
            if (record.change_set_id, record.head) not in due:
                await self._guarded(record.change_set_id, self._settle(record))

    async def at_head(
        self, change_set_id: ChangeSetId, head: GitObjectId
    ) -> MaintainedRebuild | None:
        """The rebuild at the change set's head, if one was recorded: what its review shows."""
        return await self._context.storage.maintained_rebuilds.find(change_set_id, head)

    async def project_of(self, change_set_id: ChangeSetId) -> ProjectId:
        """The project whose content the change set changes, for the caller's permission."""
        _, collection = await self._context.content.project_change_sets.project_change_set(
            change_set_id
        )
        return collection.project_id

    async def update_from_main(
        self, change_set_id: ChangeSetId, *, expected_head: GitObjectId, actor: UserId
    ) -> tuple[GitObjectId, MaintainedRebuild | None]:
        """ "Update from main" (ADR-0044): module B
        merges `main` into the change set, item by item, as `actor`, whom the caller found may
        commit to it; then the rebuild at its new head, hosted as the last one was, which the
        sweep runs and the old head's ends. The new head, and its rebuild; `None` when nothing
        there waits for one."""
        view = await self._context.content.project_change_sets.update_from_main(
            change_set_id, expected_head=expected_head, actor=actor
        )
        due = await self._context.content.maintained_items.rebuild_due(change_set_id)
        return view.diff.head, await self._ensure(due) if due is not None else None

    async def keep_up_to_date(
        self,
        change_set_id: ChangeSetId,
        item_id: ItemId,
        *,
        expected_head: GitObjectId,
        actor: UserId,
    ) -> tuple[GitObjectId, MaintainedRebuild | None]:
        """ "Keep it up to date" (ADR-0044; Johannes, 3 Nov 09:42): module B declares the step
        the review offers for the item in the change set's bindings, as `actor`, whom the
        caller found may commit to it; then its rebuild at the new head, as "update from main"
        starts one. The new head, and its rebuild."""
        view = await self._context.content.maintain_offers.keep_up_to_date(
            change_set_id, item_id, expected_head=expected_head, actor=actor
        )
        due = await self._context.content.maintained_items.rebuild_due(change_set_id)
        return view.diff.head, await self._ensure(due) if due is not None else None

    async def rebuild_here(self, change_set_id: ChangeSetId, *, actor: UserId) -> MaintainedRebuild:
        """ "Rebuild on my PC" (R-INV-5): `actor`,
        whom the caller found may commit to the change set, hosts its rebuild at its current
        head from now on; the next sweep starts it in a Thread of theirs. A turn the old host's
        PC was never sent is cancelled first; one it was sent may have run, so it is not moved
        (`THREAD_BUSY` until it ends). Of two at once the first wins; the other gets the
        record with the winner as its host (RA-6)."""
        due = await self._context.content.maintained_items.rebuild_due(change_set_id)
        if due is None:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "Nothing this change set keeps up to date waits for a rebuild.",
                details={"change_set_id": str(change_set_id)},
            )
        record = await self._ensure(due)
        if record.host == actor and record.state is not RebuildState.FAILED:
            return record
        moved = record.hosted_by(actor)  # refuses a committed or superseded record
        for item in record.items:
            turn = await self._turn_of(record, item)
            if record.thread_id is not None and turn is not None:
                await self._cancel_unsent(record, record.thread_id, turn)
        saved = await self._save(moved)
        if saved is None:
            found = await self._context.storage.maintained_rebuilds.find(change_set_id, record.head)
            return found or record
        if record.thread_id is not None:
            with contextlib.suppress(DmwError):
                await self._hosting.close(
                    record.thread_id, record.host, actor_administers_project=False
                )
        return saved

    async def _cancel_unsent(
        self, record: MaintainedRebuild, thread_id: ThreadId, turn_id: TurnId
    ) -> None:
        """Cancel an open turn the host's PC was never sent; `THREAD_BUSY` for one it was, and
        for one the record's host may no longer cancel, as its Run has another host now."""
        turn = await self._context.storage.turns.find(turn_id)
        if turn is not None and turn.is_open and turn.state is TurnState.QUEUED:
            try:
                turn = await self._conversation.cancel_turn(thread_id, turn_id, record.host)
            except IllegalStateTransitionError:
                pass  # decided meanwhile
            except DmwError as error:
                if error.code is not ErrorCode.THREAD_NOT_LIVE:
                    raise
        if turn is not None and turn.is_open:
            raise DmwError(
                ErrorCode.THREAD_BUSY,
                "Another PC may be running this rebuild: wait until it ends, "
                "or cancel it, then rebuild it on your PC.",
                details={"reason": "rebuild_running", "thread_id": str(thread_id)},
            )

    async def _settle(self, record: MaintainedRebuild) -> None:
        """A record the listing did not name: run it if its change set still waits for it
        at its head (one listed past the sweep's limit), otherwise end it."""
        due = await self._context.content.maintained_items.rebuild_due(record.change_set_id)
        if due is not None and due.head.commit == record.head:
            await self._run(due)
        else:
            await self._end(record)

    async def _run(self, due: RebuildDue) -> None:
        if await self._context.project_removed(due.project_id):
            return  # a deleted project's rebuild waits for a restore (F121)
        record: MaintainedRebuild | None = await self._ensure(due)
        if record is None or record.state.is_final:
            return
        loaded = await self._thread(record, due)
        if record.thread_id != loaded.thread.thread_id:
            record = await self._save(replace(record, thread_id=loaded.thread.thread_id))
        if record is None:
            return
        thread_id = loaded.thread.thread_id
        match loaded.view.state:
            case ThreadState.CLOSED:
                await self._end_as(
                    record,
                    RebuildEvent.FAILED,
                    RecordedProblem.of(
                        DmwError(
                            ErrorCode.THREAD_NOT_LIVE,
                            "Its Run was closed.",
                            details={"reason": "run_closed"},
                        )
                    ),
                )
                return
            case ThreadState.SAVED:
                online = self._context.presence.online_of(record.host)
                if not online:
                    if record.state is RebuildState.RUNNING:
                        await self._save(record.moved(RebuildEvent.HOST_OFFLINE))
                    return
                await self._hosting.attach(thread_id, online[0].connector_id, record.host)
            case ThreadState.LIVE:
                pass
        if record.state is RebuildState.WAITING_FOR_HOST:
            record = await self._save(record.moved(RebuildEvent.HOST_ONLINE))
        if record is not None:
            await self._advance(record, thread_id, {v.item_id: v for v in due.items})

    async def _ensure(self, due: RebuildDue) -> MaintainedRebuild:
        rebuilds = self._context.storage.maintained_rebuilds
        found = await rebuilds.find(due.change_set_id, due.head.commit)
        if found is not None:
            return found
        last = await rebuilds.latest_of(due.change_set_id)
        return await rebuilds.insert(
            MaintainedRebuild(
                change_set_id=due.change_set_id,
                head=due.head.commit,
                project_id=due.project_id,
                collection_id=due.head.collection_id,
                host=last.host if last is not None else due.opened_by,
                attempt=1,
                items=tuple(
                    RebuildItem(
                        role=v.role,
                        item_id=v.item_id,
                        step=v.declaration.step,
                        output=v.declaration.output,
                    )
                    for v in due.items
                ),
                state=RebuildState.WAITING_FOR_HOST,
                thread_id=None,
                problem=None,
                created_at=self._context.now(),
                revision=1,
            )
        )

    async def _thread(self, record: MaintainedRebuild, due: RebuildDue) -> LoadedThread:
        if record.thread_id is not None:
            return await self._context.runner.load(record.thread_id)
        resumed = await self._starts.resume(record.host, record.thread_key)
        if resumed is not None:
            return resumed
        return await self._starts.start(
            project_id=record.project_id,
            title=f"Rebuild kept items at {str(record.head)[:12]}",
            workflow=None,
            bindings=ThreadBindings(
                content_version=str(due.head), corpus_version=None, subject=None
            ),
            settings=None,
            actor=record.host,
            client_key=record.thread_key,
        )

    async def _advance(
        self,
        record: MaintainedRebuild,
        thread_id: ThreadId,
        declared: Mapping[ItemId, MaintainedVerdict],
    ) -> None:
        """Request the next item's turn, or wait for the open one, or commit them all. An
        item B no longer names at this head before its turn is requested is left out."""
        built: dict[ItemId, ArtifactContent] = {}
        for item in record.items:
            if item.state is ItemRebuildState.PENDING:
                verdict = declared.get(item.item_id)
                if verdict is None:
                    continue
                await self._request(record, thread_id, item, verdict)
                return
            found = await self._built(thread_id, item)
            if found is None:
                return
            if isinstance(found, RecordedProblem):
                await self._end_as(record, RebuildEvent.FAILED, found)
                return
            built[item.item_id] = found
            if item.state is ItemRebuildState.REQUESTED:
                saved = await self._save(record.with_item(item.moved(ItemRebuildEvent.BUILT)))
                if saved is None:
                    return
                record = saved
        try:
            await self._context.content.maintained_items.commit_rebuilt(
                record.change_set_id,
                expected_head=record.head,
                built=built,
                actor=record.host,
                client_key=record.commit_key,
            )
        except DmwError as error:
            if error.code is ErrorCode.CONTENT_VERSION_CONFLICT:
                return  # the head moved: the next sweep ends the record
            await self._end_as(record, RebuildEvent.FAILED, RecordedProblem.of(error))
            return
        await self._end_as(record, RebuildEvent.COMMITTED)

    async def _request(
        self,
        record: MaintainedRebuild,
        thread_id: ThreadId,
        item: RebuildItem,
        verdict: MaintainedVerdict,
    ) -> None:
        declaration = verdict.declaration
        entry = await self._conversation.request_turn(
            thread_id,
            turn_kind=TurnKind.STEP,
            # The role: a key name, one per item; the free Run has no Workflow step to meet.
            step_key=item.role,
            step=VersionRef.parse(declaration.step),
            input_entries={},
            client_key=turn_key(item),
            actor=record.host,
            input_values=declaration.parameters,
            propose=False,  # B commits what it built, at this head (`commit_rebuilt`)
        )
        payload = entry.payload
        if not isinstance(payload, ToolTurnRequestedPayload):
            raise DmwError(
                ErrorCode.DEFINITION_INVALID,
                "A maintained item's step requested no tool turn.",
                details={"step": declaration.step},
            )
        turn = TurnId.parse(payload.turn_id)
        if await self._save(record.with_item(item.moved(ItemRebuildEvent.REQUESTED, turn))) is None:
            # The record moved meanwhile ("Rebuild on my PC"): this turn is no one's to run.
            with contextlib.suppress(IllegalStateTransitionError):
                await self._conversation.cancel_turn(thread_id, turn, record.host)

    async def _built(
        self, thread_id: ThreadId, item: RebuildItem
    ) -> ArtifactContent | RecordedProblem | None:
        """What the item's turn built; why not, if it failed or gave no artifact; `None`
        while it runs."""
        assert item.turn_id is not None  # noqa: S101 - a requested item has its turn
        output = item.output
        entries = self._context.storage.entries
        stored = await entries.find_by_key(thread_id, turn_finished_key(item.turn_id))
        if stored is None:
            return None
        finished = stored.entry().payload
        if not isinstance(finished, ToolTurnFinishedPayload):
            return None
        if finished.outcome is not TurnOutcome.COMPLETED:
            return finished.problem or RecordedProblem.of(
                DmwError(ErrorCode.TOOL_FAILED, f"The rebuild's turn was {finished.outcome.value}.")
            )
        for number in finished.output_entries:
            found = await entries.find(thread_id, number)
            payload = found.entry().payload if found is not None else None
            if (
                isinstance(payload, StepOutputPayload)
                and payload.part == output
                and isinstance(payload.output, ToolValueOutput)
            ):
                return _artifact(output, payload.output)
        return RecordedProblem.of(
            DmwError(ErrorCode.OUTPUT_MISSING, f"The rebuild's turn gave no output '{output}'.")
        )

    async def _end(self, record: MaintainedRebuild) -> None:
        """End a record its change set no longer waits for at its head."""
        change_sets = self._context.content.project_change_sets
        change_set, _ = await change_sets.project_change_set(record.change_set_id)
        keyed = change_set.last_keyed_commit
        if keyed is not None and keyed.client_key == record.commit_key:
            await self._end_as(record, RebuildEvent.COMMITTED)  # made before a stop
            return
        for item in record.items:
            turn_id = await self._turn_of(record, item)
            if record.thread_id is None or turn_id is None:
                continue
            turn = await self._context.storage.turns.find(turn_id)
            if turn is not None and turn.is_open:
                with contextlib.suppress(IllegalStateTransitionError):  # decided meanwhile
                    await self._conversation.cancel_turn(
                        record.thread_id, turn.turn_id, record.host
                    )
        await self._end_as(record, RebuildEvent.SUPERSEDED)

    async def _turn_of(self, record: MaintainedRebuild, item: RebuildItem) -> TurnId | None:
        """The item's turn: as the record holds it, or as the Thread's log holds its keyed
        request, where a stop or a host move came between the request and the record."""
        if item.turn_id is not None or record.thread_id is None:
            return item.turn_id
        stored = await self._context.storage.entries.find_by_key(
            record.thread_id, f"{TURN_REQUEST_KEY_PREFIX}{turn_key(item)}"
        )
        payload = stored.entry().payload if stored is not None else None
        if isinstance(payload, ToolTurnRequestedPayload):
            return TurnId.parse(payload.turn_id)
        return None

    async def _end_as(
        self,
        record: MaintainedRebuild,
        event: RebuildEvent,
        problem: RecordedProblem | None = None,
    ) -> None:
        """Store the record's end, then close its Thread where no turn is open any more: a
        turn still being cancelled leaves it open, which nothing reads as running work."""
        ended = await self._save(record.moved(event, problem))
        if ended is None or ended.thread_id is None:
            return
        with contextlib.suppress(DmwError):
            await self._hosting.close(ended.thread_id, ended.host, actor_administers_project=False)

    async def _save(self, record: MaintainedRebuild) -> MaintainedRebuild | None:
        """`record` stored over the version it was read as; `None` if another write came
        first, which the next sweep reads."""
        updated = replace(record, revision=record.revision + 1)
        stored = await self._context.storage.maintained_rebuilds.replace(updated)
        return updated if stored else None

    async def _guarded(self, change_set_id: ChangeSetId, work: Awaitable[None]) -> None:
        try:
            await work
        except DmwError as error:
            _logger.warning(
                "A rebuild of maintained items could not go on; the next sweep tries again",
                extra=log_fields(
                    change_set_id=str(change_set_id), error_code=error.code.identifier
                ),
            )


def _artifact(output: str, value: ToolValueOutput) -> ArtifactContent | RecordedProblem:
    """The artifact an `item` output holds (the validation a proposal uses); why not."""
    try:
        content = item_output_content(output, value.value)
    except DmwError as error:
        return RecordedProblem.of(error)
    if not isinstance(content, ArtifactContent):
        return RecordedProblem.of(
            DmwError(
                ErrorCode.OUTPUT_INVALID,
                f"The output '{output}' holds a {content.item_kind.value}, not an artifact.",
            )
        )
    return content
