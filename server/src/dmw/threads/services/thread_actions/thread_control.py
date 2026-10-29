"""Host, live and saved; settings; Workflow actions (threads.md T-3, T-7, T-8).

Every change here is a conditional append on the log the actor saw, because its meaning
depends on what came before (ADR-0004): a host change, a settings change, a Workflow
action. Leaving `live` closes the Thread's agent sessions and revokes their tokens.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.content.public.process import as_destinations
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ConnectorId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.domain.entries import (
    SYSTEM_AUTHOR,
    HostingChange,
    HostingChangedPayload,
    HostingReason,
    RunValues,
    SettingsChangedPayload,
    TitleChangedPayload,
    WorkflowEventKind,
    WorkflowEventPayload,
    user_author,
)
from dmw.threads.domain.lifecycles import (
    STEP_PROGRESS_STATE_MACHINE,
    THREAD_STATE_MACHINE,
    StepProgressEvent,
    StepProgressState,
    ThreadEvent,
    ThreadState,
)
from dmw.threads.preparation.preamble import check_preamble_method
from dmw.threads.preparation.wiring_facts import available_types
from dmw.threads.protocol.server_messages import AgentSessionCloseReason
from dmw.threads.services.thread_log.guards import require_host, require_no_open_turn
from dmw.threads.services.thread_log.log import EntryDraft, log_conflict

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping

    from pydantic import JsonValue

    from dmw.kernel.ids import ThreadId, UserId
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.path_types import PathView
    from dmw.threads.domain.settings import ThreadBindings, ThreadSettings
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_actions.thread_starts import ThreadStarts
    from dmw.threads.services.turns.runner_parts import LoadedThread


@final
class Hosting:
    __slots__ = ("_automatic_settings", "_context", "_starts")

    def __init__(
        self,
        context: ServiceContext,
        starts: ThreadStarts,
        automatic_settings: Callable[
            [ThreadId, ConnectorId, UserId], Awaitable[ThreadSettings | None]
        ],
    ) -> None:
        self._context = context
        self._starts = starts
        self._automatic_settings = automatic_settings
        """`AutomaticHosting.settings_on`, handed in by the module (a sibling layer)."""

    async def attach(
        self,
        thread_id: ThreadId,
        connector_id: ConnectorId,
        actor: UserId,
        *,
        settings: ThreadSettings | None = None,
        expected_last_entry: int | None = None,
    ) -> LoadedThread:
        """Make the Thread live on one of the host's online connectors, or move it there from
        the one it is live on (TR-B1b-02), with `settings` when the host chose them, written
        conditional on `expected_last_entry`. A Thread without a route takes the automatic
        choice on that connector instead (`AutomaticHosting`), as the host's own settings
        change (F55). Hosting orders it all: a move first checks no turn is open on the PC it
        leaves, before anything is written; then the settings, which retire the Thread's
        sessions, the go-live conditional on them, and the closing of the sessions the PC it
        leaves opened meanwhile; nothing runs in between."""
        loaded = await self._context.runner.load(thread_id)
        require_host(loaded.view, actor)
        leaves = (
            ConnectorId.parse(loaded.view.attached_connector)
            if loaded.view.state is ThreadState.LIVE and loaded.view.attached_connector is not None
            else None
        )
        if leaves == connector_id and settings is None:
            return loaded
        online = self._context.presence.online(connector_id)
        if online is None or online.user_id != actor:
            raise DmwError(
                ErrorCode.CONNECTOR_OFFLINE,
                "Attach one of your connectors while it is online.",
                details={"connector_id": str(connector_id)},
            )
        moves = leaves is not None and leaves != connector_id
        if leaves != connector_id:
            THREAD_STATE_MACHINE.apply(loaded.view.state, ThreadEvent.ATTACH)
        if moves:
            # A turn running on the PC it leaves would answer for a Thread no longer there;
            # checked before anything is written (W's finding on 6b1e86b78).
            require_no_open_turn(loaded.view)
        chosen = (
            settings
            if settings is not None
            else await self._automatic_settings(thread_id, connector_id, actor)
            if loaded.view.settings.route is None
            else None
        )
        if chosen is not None:
            written = await self._append_settings(
                loaded,
                expected_last_entry=(
                    loaded.view.last_number if expected_last_entry is None else expected_last_entry
                ),
                settings=chosen,
                bindings=loaded.view.bindings,
                actor=actor,
            )
            # Written settings retire the sessions opened under the old ones (T-5), whether or
            # not the move that follows goes through (Sol R3 S4). Nothing runs yet: the runner
            # advances once, after the go-live.
            await self._context.require_hub().close_thread_sessions(
                thread_id, AgentSessionCloseReason.SETTINGS_CHANGED
            )
            loaded = await self._context.runner.load(thread_id)
            # One decision (Sol S3): anything another request appended after the settings,
            # such as a close, voids the go-live decided before it.
            if loaded.view.last_number != written.number:
                raise log_conflict(loaded.view.last_number)
        if leaves == connector_id:
            return await self._after(thread_id)
        await self._hosting_entry(
            loaded, actor, HostingChange.WENT_LIVE, HostingReason.ATTACHED, connector_id
        )
        if moves:
            # For the PC it leaves, the Thread is saved; sessions on its new PC stay.
            await self._context.require_hub().close_thread_sessions(
                thread_id, AgentSessionCloseReason.THREAD_SAVED, on=leaves
            )
        return await self._after(thread_id)

    async def detach(self, thread_id: ThreadId, actor: UserId) -> LoadedThread:
        loaded = await self._context.runner.load(thread_id)
        require_host(loaded.view, actor)
        THREAD_STATE_MACHINE.apply(loaded.view.state, ThreadEvent.DETACH)
        await self._hosting_entry(loaded, actor, HostingChange.SAVED, HostingReason.DETACHED, None)
        await self._context.require_hub().close_thread_sessions(
            thread_id, AgentSessionCloseReason.THREAD_SAVED
        )
        return await self._after(thread_id)

    async def close(
        self, thread_id: ThreadId, actor: UserId, *, actor_administers_project: bool
    ) -> LoadedThread:
        """The host or a project administrator closes; no turn may be open."""
        loaded = await self._context.runner.load(thread_id)
        if not actor_administers_project:
            require_host(loaded.view, actor)
        require_no_open_turn(loaded.view)
        THREAD_STATE_MACHINE.apply(loaded.view.state, ThreadEvent.CLOSE)
        await self._hosting_entry(
            loaded, actor, HostingChange.CLOSED, HostingReason.CLOSED_BY_PARTICIPANT, None
        )
        await self._context.require_hub().close_thread_sessions(
            thread_id, AgentSessionCloseReason.THREAD_CLOSED
        )
        return await self._after(thread_id)

    async def reopen(self, thread_id: ThreadId, actor: UserId) -> LoadedThread:
        loaded = await self._context.runner.load(thread_id)
        require_host(loaded.view, actor)
        THREAD_STATE_MACHINE.apply(loaded.view.state, ThreadEvent.REOPEN)
        await self._hosting_entry(
            loaded, actor, HostingChange.REOPENED, HostingReason.REOPENED_BY_HOST, None
        )
        return await self._after(thread_id)

    async def change_settings(
        self,
        thread_id: ThreadId,
        *,
        expected_last_entry: int,
        settings: ThreadSettings,
        bindings: ThreadBindings,
        actor: UserId,
    ) -> ThreadEntry:
        """The host replaces settings and bindings; open agent sessions close, because
        what they were started with may no longer hold (T-5)."""
        loaded = await self._context.runner.load(thread_id)
        require_host(loaded.view, actor)
        entry = await self._append_settings(
            loaded,
            expected_last_entry=expected_last_entry,
            settings=settings,
            bindings=bindings,
            actor=actor,
        )
        await self._context.require_hub().close_thread_sessions(
            thread_id, AgentSessionCloseReason.SETTINGS_CHANGED
        )
        await self._context.runner.advance(thread_id)
        return entry

    async def _append_settings(
        self,
        loaded: LoadedThread,
        *,
        expected_last_entry: int,
        settings: ThreadSettings,
        bindings: ThreadBindings,
        actor: UserId,
    ) -> ThreadEntry:
        """The checked `settings_changed` entry, nothing run after it."""
        if loaded.view.state is ThreadState.CLOSED:
            raise DmwError(ErrorCode.THREAD_NOT_LIVE, "The Thread is closed.")
        check_preamble_method(settings.history_preamble)
        await self._starts.check_references(loaded.thread.project_id, settings=settings)
        if bindings != loaded.view.bindings:
            await self._starts.check_bindings(loaded.thread.project_id, bindings)
        appended = await self._context.log.append(
            loaded.thread,
            EntryDraft(
                author=user_author(actor),
                payload=SettingsChangedPayload(
                    kind="settings_changed",
                    settings=settings,
                    bindings=bindings,
                    previous_entry=expected_last_entry,
                ),
            ),
            expected_last=expected_last_entry,
        )
        return appended.entry

    async def rename(
        self, thread_id: ThreadId, *, title: str, expected_last_entry: int, actor: UserId
    ) -> ThreadEntry:
        """The host gives the Thread a title that fits its work (F68; built provisionally,
        awaiting acceptance: who may rename is the host, as for its settings)."""
        loaded = await self._context.runner.load(thread_id)
        require_host(loaded.view, actor)
        if loaded.view.state is ThreadState.CLOSED:
            raise DmwError(ErrorCode.THREAD_NOT_LIVE, "The Thread is closed.")
        appended = await self._context.log.append(
            loaded.thread,
            EntryDraft(
                author=user_author(actor),
                payload=TitleChangedPayload(
                    kind="title_changed", title=title, previous_entry=expected_last_entry
                ),
            ),
            expected_last=expected_last_entry,
        )
        # Advancing writes the list's projection, so every list shows the new title.
        await self._context.runner.advance(thread_id)
        return appended.entry

    async def workflow_action(  # noqa: PLR0913 - keyword-only facts of one action
        self,
        thread_id: ThreadId,
        *,
        event: WorkflowEventKind,
        step_key: str | None,
        workflow: VersionRef | None,
        expected_last_entry: int,
        actor: UserId,
        input_values: Mapping[str, JsonValue] | None = None,
    ) -> ThreadEntry:
        """Skip a step, leave or resume the Workflow, attach one to a free Thread, or run it to
        a step with the current step's typed values (PC-3)."""
        loaded = await self._context.runner.load(thread_id)
        require_host(loaded.view, actor)
        view = loaded.view
        if input_values and event is not WorkflowEventKind.RUN_TO:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "Only a run to a step takes values.",
                details={"field": "input_values"},
            )
        run_values: RunValues | None = None
        match event:
            case WorkflowEventKind.SKIPPED:
                progress = view.step_progress.get(step_key or "")
                if progress is None:
                    raise DmwError(
                        ErrorCode.RESOURCE_NOT_FOUND,
                        "The Thread's Workflow has no step with this key.",
                        details={"resource_kind": "step", "step_key": step_key},
                    )
                STEP_PROGRESS_STATE_MACHINE.apply(progress.state, StepProgressEvent.SKIP)
                if progress.state is StepProgressState.IN_PROGRESS:
                    # Only a waiting human step is skipped while in progress (FR-WF-4); a
                    # running turn is cancelled first.
                    if view.open_turn is not None and view.open_turn.step_key == step_key:
                        require_no_open_turn(view)
                    waiting = view.open_human_step
                    if waiting is None or waiting.step_key != step_key:
                        raise DmwError(
                            ErrorCode.ILLEGAL_STATE_TRANSITION,
                            "Only a human step waiting for an answer is skipped while it is in "
                            "progress.",
                            details={"state_machine": "step_progress", "step_key": step_key},
                        )
            case WorkflowEventKind.LEFT | WorkflowEventKind.RESUMED:
                if view.workflow is None:
                    raise DmwError(ErrorCode.INVALID_VALUE, "The Thread follows no Workflow.")
            case WorkflowEventKind.RUN_TO:
                _require_run_target(view, step_key)
                run_values = await self._run_values(view, input_values)
            case WorkflowEventKind.STARTED:
                if view.workflow is not None or workflow is None:
                    raise DmwError(
                        ErrorCode.INVALID_VALUE,
                        "A Workflow can be attached only to a free Thread, by its version.",
                        details={"field": "workflow"},
                    )
                await self._starts.check_references(loaded.thread.project_id, workflow)
                await self._context.outlines.outline(str(workflow), view.bindings.content_version)
            case WorkflowEventKind.COMPLETED:
                raise DmwError(
                    ErrorCode.INVALID_VALUE,
                    "The runner records completion itself.",
                    details={"field": "event"},
                )
        appended = await self._context.log.append(
            loaded.thread,
            EntryDraft(
                author=user_author(actor),
                payload=WorkflowEventPayload(
                    kind="workflow_event",
                    event=event,
                    step_key=(
                        step_key
                        if event in {WorkflowEventKind.SKIPPED, WorkflowEventKind.RUN_TO}
                        else None
                    ),
                    workflow=(
                        str(workflow) if event is WorkflowEventKind.STARTED and workflow else None
                    ),
                    run_values=run_values,
                ),
            ),
            expected_last=expected_last_entry,
        )
        await self._context.runner.advance(thread_id)
        return appended.entry

    async def _run_values(
        self, view: PathView, values: Mapping[str, JsonValue] | None
    ) -> RunValues | None:
        """The values a run to a step sends for the step due now (PC-3), checked by module B as
        a start's values for that step are: one that names no input of it, that the Thread's
        bindings fill, or that doesn't fit is an error, and nothing is written."""
        if not values:
            return None
        due = StepProgressState.DUE
        step_key = next((k for k, p in view.step_progress.items() if p.state is due), None)
        if step_key is None or view.workflow is None:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "No step is due to take the values.",
                details={"field": "input_values"},
            )
        await self._context.content.process_contracts.start_values(
            CollectionVersionRef.parse(view.bindings.content_version),
            VersionRef.parse(view.workflow),
            available_types(view.bindings),
            as_destinations(step_key, values),
        )
        return RunValues(step_key=step_key, values=dict(values))

    async def save_after_offline(
        self, thread_id: ThreadId, reason: HostingReason, *, connector_id: ConnectorId
    ) -> None:
        """The host's connector stayed away past the grace, or was revoked: the Thread is
        saved (T-8). A Thread already saved or closed is left alone."""
        loaded = await self._context.runner.load(thread_id)
        if loaded.view.state is not ThreadState.LIVE or loaded.view.attached_connector != str(
            connector_id
        ):
            return
        await self._system_hosting_entry(loaded, HostingChange.SAVED, reason, connector_id)

    async def live_again(self, thread_id: ThreadId, connector_id: ConnectorId) -> None:
        """A connector back after the grace re-attaches Threads still saved with it."""
        loaded = await self._context.runner.load(thread_id)
        if loaded.view.state is not ThreadState.SAVED or loaded.view.attached_connector != str(
            connector_id
        ):
            return
        await self._system_hosting_entry(
            loaded, HostingChange.WENT_LIVE, HostingReason.CONNECTOR_RETURNED, connector_id
        )
        await self._context.runner.advance(thread_id)

    async def _hosting_entry(
        self,
        loaded: LoadedThread,
        actor: UserId,
        change: HostingChange,
        reason: HostingReason,
        connector_id: ConnectorId | None,
    ) -> None:
        await self._context.log.append(
            loaded.thread,
            EntryDraft(
                author=user_author(actor),
                payload=HostingChangedPayload(
                    kind="hosting_changed",
                    change=change,
                    connector_id=str(connector_id) if connector_id is not None else None,
                    reason=reason,
                ),
            ),
            expected_last=loaded.view.last_number,
        )

    async def _system_hosting_entry(
        self,
        loaded: LoadedThread,
        change: HostingChange,
        reason: HostingReason,
        connector_id: ConnectorId,
    ) -> None:
        try:
            await self._context.log.append(
                loaded.thread,
                EntryDraft(
                    author=SYSTEM_AUTHOR,
                    payload=HostingChangedPayload(
                        kind="hosting_changed",
                        change=change,
                        connector_id=str(connector_id),
                        reason=reason,
                    ),
                ),
                expected_last=loaded.view.last_number,
            )
        except DmwError as error:
            if error.code is not ErrorCode.THREAD_LOG_CONFLICT:
                raise
            # Someone wrote meanwhile; the next sweep or reconnect looks again.

    async def _after(self, thread_id: ThreadId) -> LoadedThread:
        await self._context.runner.advance(thread_id)
        return await self._context.runner.load(thread_id)


_RUN_TARGET_STATES = frozenset({StepProgressState.NOT_DUE, StepProgressState.DUE})


def _require_run_target(view: PathView, step_key: str | None) -> None:
    """A run to a step (F100) needs an active Workflow and a step of it that has not run yet;
    no step stops the run."""
    if view.workflow is None or not view.workflow_active:
        raise DmwError(ErrorCode.INVALID_VALUE, "The Thread follows no active Workflow.")
    if step_key is None:
        return
    progress = view.step_progress.get(step_key)
    if progress is None:
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "The Thread's Workflow has no step with this key.",
            details={"resource_kind": "step", "step_key": step_key},
        )
    if progress.state not in _RUN_TARGET_STATES:
        raise DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "The Workflow runs only to a step that has not run yet.",
            details={"state_machine": "step_progress", "step_key": step_key},
        )
