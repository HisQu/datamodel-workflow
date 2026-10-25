"""The runner: folds the path, decides, prepares and records the decision (threads.md T-7).

`advance(thread)` runs after every append that can change what is due, and for every
open Thread at startup. Each round loads the path, writes the projection, makes sure the
open turn has its record, and calls the pure `decide`. A decision is written as a
conditional append on the folded path's last number: if another writer got there first,
the round starts again from the new log. Preparation failures become `problem` entries
that name the candidate, so the same thing is not tried again until something changes.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Protocol, final

from dmw.content import HumanStepDefinition, ToolStepDefinition
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import AgentSessionKey, ThreadId, TurnId, UserId
from dmw.kernel.structured_logging import log_fields
from dmw.threads.domain.entries import (
    SYSTEM_AUTHOR,
    HumanStepInput,
    HumanStepRequestedPayload,
    ProblemConcern,
    ProblemPayload,
    UserAuthor,
    WorkflowEventKind,
    WorkflowEventPayload,
    user_author,
)
from dmw.threads.domain.lifecycles import TurnState
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.runner import (
    CompleteWorkflow,
    NoDecision,
    RequestAgentTurn,
    RequestHumanStep,
    RequestToolTurn,
    decide,
)
from dmw.threads.domain.tool_turn_entries import BuiltinToolRoute, ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import RecordedProblem, TurnRequestedPayload
from dmw.threads.events import ThreadListingChanged
from dmw.threads.persistence.turns import StoredTurn
from dmw.threads.preparation.rendering import structured_output_text
from dmw.threads.preparation.turn_builder import TurnPlan
from dmw.threads.protocol.turns import (
    AgentSessionMode,
    AgentSessionRequest,
    AgentSetupKind,
    TurnKind,
)
from dmw.threads.services.thread_log.locks import KeyedLocks
from dmw.threads.services.thread_log.log import EntryDraft
from dmw.threads.services.turns.outlines import current_workflow
from dmw.threads.services.turns.sessions import (
    SessionPolicy,
    choose_session,
    ensure_capable,
    stored_report,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping
    from datetime import datetime

    from dmw.content import ContentModule
    from dmw.kernel.events import EventBus
    from dmw.kernel.refs import VersionRef
    from dmw.threads.capabilities.route_check import CapabilityChecker
    from dmw.threads.domain.answering import UncoveredMessage
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.path_types import PathView, WorkflowOutline
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.persistence.threads import ThreadRecord
    from dmw.threads.persistence.turns import TurnRecord
    from dmw.threads.ports import ParticipantDirectory
    from dmw.threads.preparation.tool_turns import ToolTurnBuilder
    from dmw.threads.preparation.turn_builder import TurnBuilder
    from dmw.threads.protocol.turns import TurnRoute
    from dmw.threads.services.thread_log.log import ThreadLog
    from dmw.threads.services.turns.outlines import OutlineReader

_logger: Final = logging.getLogger(__name__)
MAXIMUM_ROUNDS: Final = 8
"""Decisions one `advance` makes before it stops; each normally needs one or two."""


class ServerToolRunner(Protocol):
    """Runs built-in tool turns on the server (processes.md P-3)."""

    async def run_queued(self, thread_id: ThreadId) -> bool:
        """Run the Thread's queued built-in tool turn, if any; whether one ran."""
        ...


class TurnDispatcher(Protocol):
    """The connector hub, as the runner sees it."""

    async def dispatch_thread(self, thread_id: ThreadId) -> None:
        """Send the Thread's queued turn if its host's connector is online."""
        ...

    async def cancel_turn(self, turn: TurnRecord) -> None: ...


@dataclass(frozen=True, slots=True)
class LoadedThread:
    thread: ThreadRecord
    path: tuple[ThreadEntry, ...]
    outline: WorkflowOutline | None
    view: PathView


@dataclass(frozen=True, slots=True, kw_only=True)
class RunnerParts:
    storage: ThreadsStorage
    log: ThreadLog
    outlines: OutlineReader
    builder: TurnBuilder
    tool_builder: ToolTurnBuilder
    content: ContentModule
    capabilities: CapabilityChecker
    participants: ParticipantDirectory
    session_policy: SessionPolicy
    events: EventBus
    now: Callable[[], datetime]


@final
class Runner:
    __slots__ = ("_dispatcher", "_locks", "_parts", "_server_tools")

    def __init__(self, parts: RunnerParts) -> None:
        self._parts = parts
        self._locks = KeyedLocks()
        self._dispatcher: TurnDispatcher | None = None
        self._server_tools: ServerToolRunner | None = None

    def connect_dispatcher(self, dispatcher: TurnDispatcher) -> None:
        self._dispatcher = dispatcher

    def connect_server_tools(self, server_tools: ServerToolRunner) -> None:
        self._server_tools = server_tools

    @property
    def locks(self) -> KeyedLocks:
        """Held while a Thread's log is read and a decision about it is written."""
        return self._locks

    async def load(self, thread_id: ThreadId) -> LoadedThread:
        thread = await self._parts.storage.threads.find(thread_id)
        if thread is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No Thread has this ID.",
                details={"resource_kind": "thread", "thread_id": str(thread_id)},
            )
        path = tuple(await self._parts.log.read_path(thread))
        if not path:
            # The record exists, its first entry not yet: the start is still going on.
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No Thread has this ID yet.",
                details={"resource_kind": "thread", "thread_id": str(thread_id)},
            )
        outline = await self._parts.outlines.outline(current_workflow(path))
        view = fold_path(path, outline, first_own_number=thread.first_own_number)
        return LoadedThread(thread=thread, path=path, outline=outline, view=view)

    async def advance(self, thread_id: ThreadId) -> None:
        """Decide and record what is due, run a due built-in tool, then dispatch. Never
        raises for a decision that could not be made: that is a `problem` entry or a log
        line."""
        for _run in range(MAXIMUM_ROUNDS):
            try:
                async with self._locks.held(thread_id):
                    await self._advance_locked(thread_id)
            except DmwError as error:
                _logger.warning(
                    "The runner could not advance a Thread",
                    extra=log_fields(thread_id=str(thread_id), error_code=error.code.identifier),
                )
            if self._server_tools is None or not await self._server_tools.run_queued(thread_id):
                break
        if self._dispatcher is not None:
            await self._dispatcher.dispatch_thread(thread_id)

    async def refresh(self, thread_id: ThreadId) -> LoadedThread:
        """Load, write the projection and make sure the open turn has its record."""
        loaded = await self.load(thread_id)
        projected = await self._parts.storage.threads.project(
            loaded.view, last_entry_at=loaded.path[-1].at
        )
        await self._ensure_turn_record(loaded)
        if projected:
            await self._parts.events.publish(
                ThreadListingChanged(thread_id=thread_id, project_id=loaded.thread.project_id)
            )
        return loaded

    async def _advance_locked(self, thread_id: ThreadId) -> None:
        for _round in range(MAXIMUM_ROUNDS):
            loaded = await self.refresh(thread_id)
            decision = decide(loaded.view, loaded.outline)
            match decision:
                case NoDecision():
                    return
                case CompleteWorkflow():
                    draft = EntryDraft(
                        author=SYSTEM_AUTHOR,
                        payload=WorkflowEventPayload(
                            kind="workflow_event",
                            event=WorkflowEventKind.COMPLETED,
                            step_key=None,
                            workflow=loaded.view.workflow,
                        ),
                    )
                case RequestHumanStep():
                    draft = await self._or_problem(
                        self.human_step_draft(loaded, decision.step_key),
                        decision.candidate,
                        decision.step_key,
                    )
                case RequestAgentTurn():
                    plan = self.plan(
                        loaded,
                        turn_kind=decision.turn_kind,
                        step_key=decision.step_key,
                        covers=decision.covers,
                        requested_by=None,
                    )
                    draft = await self._or_problem(
                        self.turn_draft(loaded, plan), decision.candidate, decision.step_key
                    )
                case RequestToolTurn():
                    plan = self.plan(
                        loaded,
                        turn_kind=TurnKind.STEP,
                        step_key=decision.step_key,
                        covers=(),
                        requested_by=None,
                    )
                    draft = await self._or_problem(
                        self.turn_draft(loaded, plan), decision.candidate, decision.step_key
                    )
            try:
                await self.record(loaded, draft)
            except DmwError as error:
                if error.code is not ErrorCode.THREAD_LOG_CONFLICT:
                    raise
        _logger.warning(
            "The runner stopped after its round limit", extra=log_fields(thread_id=str(thread_id))
        )

    async def record(self, loaded: LoadedThread, draft: EntryDraft) -> ThreadEntry:
        """Append a decision on the loaded path; create the turn record of a request."""
        appended = await self._parts.log.append(
            loaded.thread, draft, expected_last=loaded.view.last_number
        )
        payload = appended.entry.payload
        if isinstance(payload, TurnRequestedPayload | ToolTurnRequestedPayload):
            await self._create_turn_record(loaded, appended.entry.number, payload)
        return appended.entry

    def plan(  # noqa: PLR0913 - keyword-only parts of one plan
        self,
        loaded: LoadedThread,
        *,
        turn_kind: TurnKind,
        step_key: str | None,
        covers: tuple[UncoveredMessage, ...],
        requested_by: UserId | None,
        step: VersionRef | None = None,
        input_entries: Mapping[str, int] | None = None,
        agent_setup: AgentSetupKind = AgentSetupKind.EXTEND,
    ) -> TurnPlan:
        async def chooser(
            isolated: bool,  # noqa: FBT001 - the chooser's signature is positional
            route: TurnRoute,
            skill_servers: tuple[str, ...],
            agent_setup: AgentSetupKind,
        ) -> AgentSessionRequest:
            return await choose_session(
                self._parts.storage,
                loaded.view,
                self._parts.session_policy,
                isolated=isolated,
                route=route,
                skill_servers=skill_servers,
                agent_setup=agent_setup,
                now=self._parts.now(),
            )

        return TurnPlan(
            turn_id=str(TurnId.generate()),
            turn_kind=turn_kind,
            step_key=step_key,
            step=step,
            covers=covers,
            input_entries=input_entries or {},
            requested_by=str(requested_by) if requested_by is not None else None,
            choose_session=chooser,
            agent_setup=agent_setup,
        )

    async def turn_draft(self, loaded: LoadedThread, plan: TurnPlan) -> EntryDraft:
        """Prepare a turn: a tool turn for a tool step (processes.md P-6), otherwise an
        agent turn the attached connector is checked to be able to run. A step whose
        step, prompt, skills, tools or Workflow is withdrawn does not run (PG-6)."""
        reference = self._step_reference(loaded, plan)
        if reference is not None:
            await self._require_runnable(loaded, reference)
        tool_draft = await self._tool_turn_draft(loaded, plan)
        if tool_draft is not None:
            return tool_draft
        names = await self._names(loaded)
        stored = await stored_report(self._parts.storage, loaded.view)
        prepared = await self._parts.builder.build(
            loaded.view,
            loaded.outline,
            loaded.path,
            plan,
            names,
            report=stored.report if stored is not None else None,
        )
        basis = await ensure_capable(
            stored,
            loaded.view,
            prepared.payload,
            prepared.requirements,
            self._parts.capabilities,
        )
        return EntryDraft(
            author=(
                user_author(plan.requested_by) if plan.requested_by is not None else SYSTEM_AUTHOR
            ),
            payload=prepared.payload.model_copy(update={"capabilities": basis}),
            turn_id=TurnId.parse(plan.turn_id),
        )

    async def _tool_turn_draft(self, loaded: LoadedThread, plan: TurnPlan) -> EntryDraft | None:
        """The draft of a tool turn, or `None` if the plan's step is no tool step."""
        reference = self._step_reference(loaded, plan)
        if reference is None:
            return None
        definition = (await self._parts.content.process_items.open_step(reference)).definition
        if not isinstance(definition, ToolStepDefinition):
            return None
        payload = await self._parts.tool_builder.build(
            loaded.view,
            outline=loaded.outline,
            path=loaded.path,
            plan=plan,
            step_reference=reference,
            step=definition,
        )
        return EntryDraft(
            author=(
                user_author(plan.requested_by) if plan.requested_by is not None else SYSTEM_AUTHOR
            ),
            payload=payload,
            turn_id=TurnId.parse(plan.turn_id),
        )

    @staticmethod
    def _step_reference(loaded: LoadedThread, plan: TurnPlan) -> VersionRef | None:
        """The step version a step turn runs; `None` for other turns."""
        if plan.turn_kind is not TurnKind.STEP:
            return None
        outline_step = (
            loaded.outline.step(plan.step_key)
            if loaded.outline is not None and plan.step_key is not None
            else None
        )
        return plan.step or (outline_step.step if outline_step is not None else None)

    async def _require_runnable(self, loaded: LoadedThread, reference: VersionRef) -> None:
        """`item_withdrawn` if the step or anything it runs is withdrawn at `main` now, so a
        running Thread stops before its next turn; a retired item lets it finish (Q-99,
        decided (c))."""
        content = self._parts.content
        await content.process_lifecycles.require_step_runnable(
            reference,
            (await content.process_items.open_step(reference)).definition,
            workflow=loaded.outline.workflow if loaded.outline is not None else None,
        )

    async def human_step_draft(self, loaded: LoadedThread, step_key: str) -> EntryDraft:
        """Request a human step of the Workflow: its instructions, inputs and response."""
        outline_step = loaded.outline.step(step_key) if loaded.outline is not None else None
        if outline_step is None:
            raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A due step is not in the Workflow.")
        await self._require_runnable(loaded, outline_step.step)
        definition = (
            await self._parts.content.process_items.open_step(outline_step.step)
        ).definition
        if not isinstance(definition, HumanStepDefinition):
            raise DmwError(
                ErrorCode.THREAD_LOG_INVALID, "A human step decision names an agent step."
            )
        inputs: list[HumanStepInput] = []
        for slot in definition.inputs:
            binding = outline_step.input_bindings.get(slot)
            output = loaded.view.outputs.get(binding) if binding is not None else None
            structured = output.structured if output is not None else None
            inputs.append(
                HumanStepInput(
                    slot=slot,
                    from_entry=output.entry if output is not None else None,
                    part=binding[1] if binding is not None else None,
                    text=(
                        structured_output_text(structured)
                        if structured is not None
                        else (output.text or "" if output is not None else "")
                    ),
                    value=structured,
                )
            )
        return EntryDraft(
            author=SYSTEM_AUTHOR,
            payload=HumanStepRequestedPayload(
                kind="human_step_requested",
                step_key=step_key,
                step=str(outline_step.step),
                instructions=definition.instructions,
                inputs=tuple(inputs),
                response=definition.response.model_dump(mode="json"),
            ),
        )

    async def _or_problem(
        self, preparing: Awaitable[EntryDraft], candidate: str, step_key: str | None
    ) -> EntryDraft:
        try:
            return await preparing
        except DmwError as error:
            if error.code in {ErrorCode.INTERNAL_ERROR, ErrorCode.DEPENDENCY_UNAVAILABLE}:
                raise
            return EntryDraft(
                author=SYSTEM_AUTHOR,
                payload=ProblemPayload(
                    kind="problem",
                    problem=RecordedProblem.of(error),
                    concerns=ProblemConcern(candidate=candidate, step_key=step_key, thread_id=None),
                ),
            )

    async def _names(self, loaded: LoadedThread) -> Mapping[str, str]:
        authors = {
            UserId.parse(entry.author.user_id)
            for entry in loaded.path
            if isinstance(entry.author, UserAuthor)
        }
        return await self._parts.participants.display_names(authors)

    async def _create_turn_record(
        self,
        loaded: LoadedThread,
        number: int,
        payload: TurnRequestedPayload | ToolTurnRequestedPayload,
    ) -> TurnRecord:
        """A tool turn has no agent session; a built-in one is never sent to a connector."""
        now = self._parts.now()
        session = payload.session if isinstance(payload, TurnRequestedPayload) else None
        return await self._parts.storage.turns.insert(
            StoredTurn(
                turn_id=uuid.UUID(payload.turn_id),
                thread_id=loaded.thread.thread_id.value,
                project_id=loaded.thread.project_id.value,
                request_entry=number,
                host=uuid.UUID(loaded.view.host),
                state=TurnState.QUEUED,
                attempt=1,
                connector_id=None,
                session_key=(
                    AgentSessionKey.parse(session.key).value if session is not None else None
                ),
                session_mode=AgentSessionMode(session.mode) if session is not None else None,
                runs_on_server=isinstance(payload, ToolTurnRequestedPayload)
                and isinstance(payload.route, BuiltinToolRoute),
                created_at=now,
                dispatched_at=None,
                accepted_at=None,
                finished_entry=None,
                cancel_reason=None,
                updated_at=now,
            )
        )

    async def _ensure_turn_record(self, loaded: LoadedThread) -> None:
        """A turn whose request entry exists has a record, even if the server stopped
        between the two writes (T-11)."""
        open_turn = loaded.view.open_turn
        if open_turn is None:
            return
        if await self._parts.storage.turns.find(TurnId.parse(open_turn.turn_id)) is not None:
            return
        request = next(
            (entry for entry in loaded.path if entry.number == open_turn.request_entry), None
        )
        if request is not None and isinstance(
            request.payload, TurnRequestedPayload | ToolTurnRequestedPayload
        ):
            await self._create_turn_record(loaded, request.number, request.payload)
