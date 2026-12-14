"""Host, live and saved; settings; Workflow actions (threads.md T-3, T-7, T-8).

Every change here is a conditional append, because its meaning depends on what came before
(ADR-0004): a settings change or a Workflow action on the log the actor saw; a host change, for
which the host names no revision, on the log as written, decided again if it moved on (T-1).
Leaving `live` closes the Thread's agent sessions and revokes their tokens.
"""

from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING, final

from dmw.content.public.process import as_destinations
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.capabilities.permission_modes import require_offered_permission_mode
from dmw.threads.capabilities.reasoning_levels import require_offered_efforts
from dmw.threads.domain.entries import (
    SYSTEM_AUTHOR,
    HostingChange,
    HostingChangedPayload,
    HostingReason,
    SettingsChangedPayload,
    TitleChangedPayload,
    user_author,
)
from dmw.threads.domain.host_change_format import CarriedSettings
from dmw.threads.domain.lifecycles import (
    THREAD_STATE_MACHINE,
    StepProgressState,
    ThreadEvent,
    ThreadState,
)
from dmw.threads.domain.workflow_event_entries import (
    RunValues,
    WorkflowEventKind,
    WorkflowEventPayload,
)
from dmw.threads.preparation.preamble import check_preamble_method
from dmw.threads.preparation.wiring_facts import available_types
from dmw.threads.protocol.server_messages import AgentSessionCloseReason
from dmw.threads.services.thread_actions.hosting_rules import (
    hosting_change,
    live_on,
    require_attachable,
)
from dmw.threads.services.thread_log.guards import (
    require_deferrable,
    require_host,
    require_no_open_turn,
    require_run_target,
    require_skippable,
    require_writer,
)
from dmw.threads.services.thread_log.log import DecidedEntry, EntryDraft, log_conflict
from dmw.threads.services.turns.sessions import offered_on

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping

    from pydantic import JsonValue

    from dmw.kernel.ids import ConnectorId, ThreadId, UserId
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.path_types import PathView
    from dmw.threads.domain.settings import ThreadBindings, ThreadSettings
    from dmw.threads.domain.workflow_event_entries import StepAction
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
        conditional on `expected_last_entry`; without a route, the automatic choice on that
        connector (`AutomaticHosting`), as the host's own settings change (F55). A move first
        checks no turn is open on the PC it leaves, before anything is written. Settings go
        live in the go-live entry itself (format 2, "One stored event", 26 Nov), so no crash
        or woken turn comes between them; then the Thread's sessions close."""
        loaded = await self._context.runner.load(thread_id)
        require_host(loaded.view, actor)
        leaves = live_on(loaded.view)
        if leaves == connector_id and settings is None:
            return loaded
        online = self._context.presence.online(connector_id)
        if online is None or online.user_id != actor:
            raise DmwError(
                ErrorCode.CONNECTOR_OFFLINE,
                "Attach one of your connectors while it is online.",
                details={"connector_id": str(connector_id)},
            )
        expected = loaded.view.last_number if expected_last_entry is None else expected_last_entry
        report = await offered_on(self._context.storage, str(connector_id))
        if settings is not None:
            require_offered_efforts(loaded.view.settings, settings, report)
            if leaves == connector_id:  # live there already: the settings alone, held so no
                # woken advance continues a session before they retire it (Sol on cf7213c86)
                require_offered_permission_mode(loaded.view.settings, settings, report)
                async with self._context.runner.locks.held(thread_id):
                    await self.change_settings(
                        thread_id,
                        expected_last_entry=expected,
                        settings=settings,
                        bindings=loaded.view.bindings,
                        actor=actor,
                        advance=False,
                        offers_checked=True,
                    )
                return await self._after(thread_id)
        # Checked before anything is written (W's finding on 6b1e86b78).
        require_attachable(loaded.view, leaves)
        chosen = (
            settings
            if settings is not None
            else await self._automatic_settings(thread_id, connector_id, actor)
            if loaded.view.settings.route is None
            else None
        )
        # On another PC nothing is kept: the mode is judged by what its agent offers there.
        require_offered_permission_mode(None, chosen or loaded.view.settings, report)
        bindings = loaded.view.bindings
        carried = None if chosen is None else CarriedSettings(settings=chosen, bindings=bindings)
        if carried is not None:
            await self._check_settings(loaded, carried.settings, carried.bindings, actor)

        # With settings, one decision on the log they were chosen on (Sol S3); without, on
        # the log the host saw when they named it (Sol r1 on e4e54e4ba, R6).
        conditional = carried is not None or expected_last_entry is not None

        def goes_live(view: PathView) -> HostingChangedPayload | None:
            if conditional and view.last_number != expected:
                raise log_conflict(view.last_number)
            require_host(view, actor)
            if live_on(view) == connector_id:
                return None
            require_attachable(view, live_on(view))
            return hosting_change(
                HostingChange.WENT_LIVE, HostingReason.ATTACHED, connector_id, carried
            )

        # With settings, held, so no woken advance decides before their sessions close.
        locks = self._context.runner.locks
        async with locks.held(thread_id) if carried is not None else contextlib.nullcontext():
            decided_on = await self._hosting_entry(thread_id, actor, goes_live)
            if decided_on is not None and carried is not None:
                # Written settings retire every session of the Thread (T-5), the left PC's too.
                await self._context.require_hub().close_thread_sessions(
                    thread_id, AgentSessionCloseReason.SETTINGS_CHANGED
                )
        left = live_on(decided_on) if decided_on is not None and carried is None else None
        if left is not None:
            # For the PC it leaves, the Thread is saved; sessions on its new PC stay.
            await self._context.require_hub().close_thread_sessions(
                thread_id, AgentSessionCloseReason.THREAD_SAVED, on=left
            )
        return await self._after(thread_id)

    async def detach(self, thread_id: ThreadId, actor: UserId) -> LoadedThread:
        def saves(view: PathView) -> HostingChangedPayload:
            require_host(view, actor)
            THREAD_STATE_MACHINE.apply(view.state, ThreadEvent.DETACH)
            return hosting_change(HostingChange.SAVED, HostingReason.DETACHED)

        await self._hosting_entry(thread_id, actor, saves)
        await self._context.require_hub().close_thread_sessions(
            thread_id, AgentSessionCloseReason.THREAD_SAVED
        )
        return await self._after(thread_id)

    async def close(
        self,
        thread_id: ThreadId,
        actor: UserId,
        *,
        actor_administers_project: bool,
        expected_last_entry: int | None = None,
    ) -> LoadedThread:
        """Host or administrator, no turn open; only after `expected_last_entry` if given."""

        def closes(view: PathView) -> HostingChangedPayload:
            if expected_last_entry is not None and view.last_number != expected_last_entry:
                raise log_conflict(view.last_number)
            if not actor_administers_project:
                require_host(view, actor)
            require_no_open_turn(view)
            THREAD_STATE_MACHINE.apply(view.state, ThreadEvent.CLOSE)
            return hosting_change(HostingChange.CLOSED, HostingReason.CLOSED_BY_PARTICIPANT)

        await self._hosting_entry(thread_id, actor, closes)
        await self._context.require_hub().close_thread_sessions(
            thread_id, AgentSessionCloseReason.THREAD_CLOSED
        )
        return await self._after(thread_id)

    async def reopen(self, thread_id: ThreadId, actor: UserId) -> LoadedThread:
        """The host reopens; under the Thread's lock, as an imported Run's retirement decides."""

        def reopens(view: PathView) -> HostingChangedPayload:
            require_host(view, actor)
            THREAD_STATE_MACHINE.apply(view.state, ThreadEvent.REOPEN)
            return hosting_change(HostingChange.REOPENED, HostingReason.REOPENED_BY_HOST)

        async with self._context.runner.locks.held(thread_id):  # released before `_after`
            await self._hosting_entry(thread_id, actor, reopens)
        return await self._after(thread_id)

    async def change_settings(  # noqa: PLR0913 - keyword-only facts of one change
        self,
        thread_id: ThreadId,
        *,
        expected_last_entry: int,
        settings: ThreadSettings,
        bindings: ThreadBindings,
        actor: UserId,
        advance: bool = True,
        offers_checked: bool = False,
    ) -> ThreadEntry:
        """The host replaces settings and bindings; open agent sessions close (T-5). With
        `advance=False` the caller holds the Thread and advances it once it lets go (F162);
        `offers_checked`: the caller checked what the PC offers before its own first write."""
        loaded = await self._context.runner.load(thread_id)
        require_host(loaded.view, actor)
        if not offers_checked:
            report = await offered_on(self._context.storage, loaded.view.attached_connector)
            require_offered_efforts(loaded.view.settings, settings, report)
            require_offered_permission_mode(loaded.view.settings, settings, report)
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
        if advance:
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
        await self._check_settings(loaded, settings, bindings, actor)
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

    async def _check_settings(
        self, loaded: LoadedThread, settings: ThreadSettings, bindings: ThreadBindings, host: UserId
    ) -> None:
        """What a host's settings and bindings must pass before they are stored."""
        if loaded.view.state is ThreadState.CLOSED:
            raise DmwError(ErrorCode.THREAD_NOT_LIVE, "The Thread is closed.")
        check_preamble_method(settings.history_preamble)
        await self._starts.check_references(loaded.thread.project_id, settings=settings)
        if bindings != loaded.view.bindings:
            await self._starts.check_bindings(loaded.thread.project_id, bindings, reader=host)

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
        event: StepAction,
        step_key: str | None,
        expected_last_entry: int,
        actor: UserId,
        input_values: Mapping[str, JsonValue] | None = None,
    ) -> ThreadEntry:
        """Skip a step, leave or resume the Workflow, or run it to a step with the current
        step's typed values (PC-3); another Workflow starts through `WorkflowSwitches` (F126)."""
        loaded = await self._context.runner.load(thread_id)
        require_host(loaded.view, actor)
        require_writer(loaded.view, actor)  # a closed Run is read-only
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
                require_skippable(view, step_key or "", loaded.needed_steps)
            case WorkflowEventKind.LEFT | WorkflowEventKind.RESUMED:
                if view.workflow is None:
                    raise DmwError(ErrorCode.INVALID_VALUE, "The Thread follows no Workflow.")
            case WorkflowEventKind.RUN_TO:
                require_run_target(view, step_key)
                run_values = await self._run_values(view, input_values)
        keyed = event in {WorkflowEventKind.SKIPPED, WorkflowEventKind.RUN_TO}
        return await self._workflow_event(
            loaded,
            _event(event, step_key if keyed else None, run_values),
            expected_last_entry=expected_last_entry,
            actor=actor,
        )

    async def defer_step(
        self, thread_id: ThreadId, *, step_key: str, expected_last_entry: int, actor: UserId
    ) -> ThreadEntry:
        """A batch's review at the end defers a waiting step (ADR-0047,
        D3, built provisionally, awaiting acceptance): the review is taken up where the
        result is accepted. Written as today's skip, by a person's skip rules, what later
        steps require included, until a deferral of its own is stored."""
        loaded = await self._context.runner.load(thread_id)
        require_host(loaded.view, actor)
        require_writer(loaded.view, actor)
        require_deferrable(loaded.view, loaded.outline, step_key, loaded.needed_steps)
        return await self._workflow_event(
            loaded,
            _event(WorkflowEventKind.SKIPPED, step_key, None),
            expected_last_entry=expected_last_entry,
            actor=actor,
        )

    async def _workflow_event(
        self,
        loaded: LoadedThread,
        payload: WorkflowEventPayload,
        *,
        expected_last_entry: int,
        actor: UserId,
    ) -> ThreadEntry:
        appended = await self._context.log.append(
            loaded.thread,
            EntryDraft(author=user_author(actor), payload=payload),
            expected_last=expected_last_entry,
        )
        self._context.wakes.wake(loaded.thread.thread_id)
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
        if live_on(loaded.view) != connector_id:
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
        thread_id: ThreadId,
        actor: UserId,
        decide: Callable[[PathView], HostingChangedPayload | None],
    ) -> PathView | None:
        """Write the host's change `decide` makes on the Thread as it is now, decided again if
        another writer appends meanwhile; the view it was decided on (`None`: nothing written)."""
        decided_on: PathView | None = None

        async def decided() -> DecidedEntry | None:
            nonlocal decided_on
            loaded = await self._context.runner.load(thread_id)
            payload = decide(loaded.view)
            if payload is None:
                return None
            decided_on = loaded.view
            draft = EntryDraft(author=user_author(actor), payload=payload)
            return DecidedEntry(thread=loaded.thread, draft=draft, based_on=loaded.view.last_number)

        return decided_on if await self._context.log.append_decided(decided) is not None else None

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
                    author=SYSTEM_AUTHOR, payload=hosting_change(change, reason, connector_id)
                ),
                expected_last=loaded.view.last_number,
            )
        except DmwError as error:
            if error.code is not ErrorCode.THREAD_LOG_CONFLICT:  # else the next sweep looks again
                raise
        await self._context.runner.refresh(loaded.thread.thread_id)  # the list's record (W-22)

    async def _after(self, thread_id: ThreadId) -> LoadedThread:
        await self._context.runner.advance(thread_id)
        return await self._context.runner.load(thread_id)


def _event(
    event: StepAction, step_key: str | None, run_values: RunValues | None
) -> WorkflowEventPayload:
    return WorkflowEventPayload(
        kind="workflow_event", event=event, step_key=step_key, workflow=None, run_values=run_values
    )
