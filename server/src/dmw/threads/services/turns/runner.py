"""The runner: folds the path, decides, prepares and records the decision (threads.md T-7).

`advance(thread)` runs after every append that can change what is due, and for every
open Thread at startup. A request does not wait for it: it wakes the runner (`wake`), which
advances the Thread in the background, so preparing what became due, however long it takes,
holds up no answer (F162). Each round loads the path, writes the projection, makes sure the
open turn has its record, and calls the pure `decide`. A decision is written as a
conditional append on the folded path's last number: if another writer got there first,
the round starts again from the new log. Preparation failures become `problem` entries
that name the candidate, so the same thing is not tried again until something changes.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import replace
from types import MappingProxyType
from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import HumanStepDefinition, ToolStepDefinition, step_declarations
from dmw.content.public.project import ProjectItemKind
from dmw.content.public.services import RunScope
from dmw.kernel.background_tasks import BackgroundTasks
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ThreadId, TurnId, UserId
from dmw.kernel.keyed_locks import KeyedLocks
from dmw.kernel.structured_logging import log_fields
from dmw.threads.domain.entries import (
    SYSTEM_AUTHOR,
    AgentAuthor,
    ProblemConcern,
    ProblemPayload,
    UserAuthor,
    user_author,
)
from dmw.threads.domain.runner import (
    NoDecision,
    RecordWorkflowEvent,
    RequestAgentTurn,
    RequestHumanStep,
    RequestToolTurn,
    decide,
)
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import RecordedProblem, TurnRequestedPayload
from dmw.threads.events import ThreadListingChanged
from dmw.threads.preparation.talk_turns import TalkPlan, retried_talk, with_talk
from dmw.threads.preparation.turn_builder import TurnPlan
from dmw.threads.preparation.turn_inputs import fitted_values, human_step_request
from dmw.threads.protocol.turns import (
    AgentSessionRequest,
    AgentSetupKind,
    TurnKind,
)
from dmw.threads.services.thread_log.log import EntryDraft
from dmw.threads.services.turns.review_subjects import claim_review_subject
from dmw.threads.services.turns.route_sharing import RouteSharing
from dmw.threads.services.turns.runner_parts import LoadedThread
from dmw.threads.services.turns.sessions import (
    choose_session,
    ensure_capable,
    stored_report,
)
from dmw.threads.services.turns.turn_records import create_turn_record, ensure_turn_records

if TYPE_CHECKING:
    from collections.abc import Awaitable, Mapping

    from pydantic import JsonValue

    from dmw.kernel.refs import VersionRef
    from dmw.threads.domain.answering import UncoveredMessage
    from dmw.threads.domain.entries import Author, ThreadEntry
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.preparation.prompt_parts import PromptParts
    from dmw.threads.protocol.turns import TurnRoute
    from dmw.threads.services.turns.runner_parts import (
        RunnerParts,
        ServerToolRunner,
        TurnDispatcher,
    )

_logger: Final = logging.getLogger(__name__)
MAXIMUM_ROUNDS: Final = 8
"""Decisions one `advance` makes before it stops; each normally needs one or two."""
MAXIMUM_WOKEN_ADVANCES: Final = 8
"""Woken advances that run at once, for different Threads: startup recovery wakes every open
Thread, and a thousand at once would each hold a loaded path and wait on the same database."""


@final
class Runner:
    __slots__ = (
        "_dispatcher",
        "_locks",
        "_parts",
        "_server_tools",
        "_wakes",
        "_woken",
        "_woken_slots",
        "_woken_threads",
        "recoveries",
        "route_sharing",
    )

    def __init__(self, parts: RunnerParts) -> None:
        self._parts = parts
        self._locks = KeyedLocks()
        self._dispatcher: TurnDispatcher | None = None
        self._server_tools: ServerToolRunner | None = None
        self.route_sharing = RouteSharing()
        """Whose turns the attached connector may run (R2); server keys connect it."""
        self.recoveries = BackgroundTasks()
        """Built-in turns being taken over; shutdown and tests wait for them."""
        self._wakes = BackgroundTasks()
        self._woken = KeyedLocks()
        """One woken advance of a Thread at a time; the next waits behind it."""
        self._woken_threads: set[ThreadId] = set()
        """Threads with a woken advance that has not read the log yet."""
        self._woken_slots = asyncio.Semaphore(MAXIMUM_WOKEN_ADVANCES)

    def connect_dispatcher(self, dispatcher: TurnDispatcher) -> None:
        self._dispatcher = dispatcher

    def connect_server_tools(self, server_tools: ServerToolRunner) -> None:
        self._server_tools = server_tools

    @property
    def locks(self) -> KeyedLocks:
        """Held while a Thread's log is read and a decision about it is written, so two tasks
        in this process rarely race to decide. Correctness does not depend on it: the
        conditional append makes a decision happen at most once, across processes too (T-7)."""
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
        return LoadedThread.of(thread, path, await self._parts.outlines.path_planned(path))

    async def take_over_server_turns(self) -> None:
        """At startup and every sweep: take over each built-in turn whose lease ran out, in
        the background, so that a long recovery holds up no sweep."""
        if self._server_tools is None:
            return
        for turn in await self._server_tools.expired():
            if not await self._parts.project_removed(turn.project_id):
                self.recoveries.start(self._take_over(turn))

    async def _take_over(self, turn: TurnRecord) -> None:
        """Finish the turn from its recovery, then let its Thread go on."""
        try:
            if self._server_tools is not None and await self._server_tools.take_over(turn):
                await self.advance(turn.thread_id)
        except DmwError as error:
            _logger.warning(
                "Could not take over a built-in turn; the next sweep tries again",
                extra=log_fields(turn_id=str(turn.turn_id), error_code=error.code.identifier),
            )
        except Exception:
            _logger.exception(
                "Taking over a built-in turn failed unexpectedly; the next sweep tries again",
                extra=log_fields(turn_id=str(turn.turn_id)),
            )

    def wake(self, thread_id: ThreadId) -> None:
        """Advance the Thread soon, in the background, and return at once: a request is
        answered once its entry is written, and what became due is prepared after it, however
        long that takes (F162). A wake while the Thread's woken advance runs leaves one more
        behind it, which reads the log after that one; further wakes join it. Call from the
        event loop."""
        if thread_id in self._woken_threads:
            return
        self._woken_threads.add(thread_id)
        self._wakes.start(self._woken_advance(thread_id))

    async def settled(self, timeout_seconds: float | None = None) -> None:
        """Wait until no woken advance is left, those they woke included. After
        `timeout_seconds`, what is left is cancelled: the log keeps what is due, and the
        next start's recovery advances it again (T-11)."""
        await self._wakes.wait(timeout_seconds)

    async def _woken_advance(self, thread_id: ThreadId) -> None:
        read = False
        try:
            async with self._woken.held(thread_id), self._woken_slots:
                # Unmarked before the log is read, so a wake from now on runs again after.
                self._woken_threads.discard(thread_id)
                read = True
                await self.advance(thread_id)
        except Exception:
            _logger.exception(
                "A woken advance failed; the Thread's next wake or recovery tries again",
                extra=log_fields(thread_id=str(thread_id)),
            )
        finally:
            if not read:  # cancelled before its turn: the mark is this run's own
                self._woken_threads.discard(thread_id)

    async def advance(self, thread_id: ThreadId) -> None:
        """Decide and record what is due, run a due built-in tool, then dispatch; a batch of
        decisions that met its round limit, such as a run's skips, is followed by another.
        Never raises for a decision that could not be made: a `problem` entry or a log line.
        A deleted project's Thread stays as it is until a restore (F121)."""
        for _run in range(MAXIMUM_ROUNDS):
            more = False
            try:
                async with self._locks.held(thread_id):
                    more = await self._advance_locked(thread_id)
            except DmwError as error:
                _logger.warning(
                    "The runner could not advance a Thread",
                    extra=log_fields(thread_id=str(thread_id), error_code=error.code.identifier),
                )
            if await self._parts.thread_held(thread_id):
                return
            ran = self._server_tools is not None and await self._server_tools.run_queued(thread_id)
            if not (more or ran):
                break
        if self._dispatcher is not None:
            await self._dispatcher.dispatch_thread(thread_id)

    async def refresh(self, thread_id: ThreadId) -> LoadedThread:
        """Load, write the projection and make sure the open turn has its record."""
        loaded = await self.load(thread_id)
        projected = await self._parts.storage.threads.project(
            loaded.view, loaded.status, last_entry_at=loaded.path[-1].at
        )
        await ensure_turn_records(self._parts.storage, loaded, now=self._parts.now())
        if projected:
            await self._parts.events.publish(
                ThreadListingChanged(thread_id=thread_id, project_id=loaded.thread.project_id)
            )
        return loaded

    async def _advance_locked(self, thread_id: ThreadId) -> bool:
        """`True` when it stopped at its round limit, with more possibly due."""
        for _round in range(MAXIMUM_ROUNDS):
            if await self._parts.thread_held(thread_id):
                return False
            loaded = await self.refresh(thread_id)
            serves = await self.route_sharing.serves_participants(loaded.view)
            decision = decide(
                loaded.view, loaded.outline, loaded.person_inputs, serves_participants=serves
            )
            match decision:
                case NoDecision():
                    return False
                case RecordWorkflowEvent():
                    payload = decision.payload(loaded.view.workflow)
                    draft = EntryDraft(author=SYSTEM_AUTHOR, payload=payload)
                case RequestHumanStep():
                    plan = self.plan(
                        loaded,
                        turn_kind=TurnKind.STEP,
                        step_key=decision.step_key,
                        covers=(),
                        requested_by=None,
                    )
                    draft = await self._or_problem(
                        self.human_step_draft(loaded, plan),
                        decision.candidate,
                        decision.step_key,
                    )
                case RequestAgentTurn():
                    plan = self.plan(
                        loaded,
                        turn_kind=decision.turn_kind,
                        step_key=decision.step_key,
                        covers=decision.covers,
                        requested_by=decision.requested_by,
                    )
                    if decision.retry_talk is not None:
                        talk = retried_talk(loaded.path, decision.retry_talk)
                        plan = replace(plan, talk=talk)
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
        return True

    async def record(self, loaded: LoadedThread, draft: EntryDraft) -> ThreadEntry:
        """Append a decision on the loaded path; create the turn record of a request. A
        run an agent's `run_tool` call asks for is appended whatever came since: its agent
        turn goes on writing beside it, and it decides nothing about the path; the list line
        then names its step (W-22), so the projection is written after it."""
        called = isinstance(draft.payload, ToolTurnRequestedPayload) and (
            draft.payload.called_in is not None
        )
        appended = await self._parts.log.append(
            loaded.thread, draft, expected_last=None if called else loaded.view.last_number
        )
        payload = appended.entry.payload
        if isinstance(payload, TurnRequestedPayload | ToolTurnRequestedPayload):
            await create_turn_record(
                self._parts.storage, loaded, appended.entry.number, payload, now=self._parts.now()
            )
        if called:
            await self.refresh(loaded.thread.thread_id)
        return appended.entry

    async def tool_run_draft(
        self,
        loaded: LoadedThread,
        plan: TurnPlan,
        *,
        tool: VersionRef,
        parameters: Mapping[str, JsonValue],
        called_in: TurnId | None,
    ) -> EntryDraft:
        """Prepare a run of a tool version without a step (W2-6): a participant's, or the
        agent's `run_tool` call inside its turn `called_in`. A withdrawn tool does not run."""
        await self._parts.content.process_lifecycles.require_runnable(
            ((ProjectItemKind.TOOL, tool),), scope=RunScope.RUNNING_WORK
        )
        payload = await self._parts.tool_builder.build_tool_run(
            loaded.view,
            plan=plan,
            tool=tool,
            parameters=parameters,
            called_in=str(called_in) if called_in is not None else None,
        )
        author: Author = (
            AgentAuthor(kind="agent", turn_id=str(called_in))
            if called_in is not None
            else user_author(plan.requested_by)
            if plan.requested_by is not None
            else SYSTEM_AUTHOR
        )
        return EntryDraft(author=author, payload=payload, turn_id=TurnId.parse(plan.turn_id))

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
        input_values: Mapping[str, JsonValue] | None = None,
        talk: TalkPlan | None = None,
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
            input_values=MappingProxyType(
                dict(input_values or loaded.view.run_values_for(step_key))
            ),
            requested_by=str(requested_by) if requested_by is not None else None,
            choose_session=chooser,
            agent_setup=agent_setup,
            talk=talk,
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

    async def prompt_parts(self, loaded: LoadedThread, plan: TurnPlan) -> PromptParts:
        """What an agent step's turn would fill its prompt with now (F148); records nothing."""
        return await self._parts.builder.prompt_parts(
            loaded.view, loaded.outline, loaded.path, plan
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

    async def human_step_draft(self, loaded: LoadedThread, plan: TurnPlan) -> EntryDraft:
        """Request a human step of the Workflow: its instructions, inputs and response. The
        plan's input values fill its inputs, fitted like an agent step's (ADR-0032 D7)."""
        step_key = plan.step_key
        outline_step = (
            loaded.outline.step(step_key)
            if loaded.outline is not None and step_key is not None
            else None
        )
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
        values = await fitted_values(
            self._parts.content,
            definition,
            step_declarations(definition, None).inputs,
            plan,
            view=loaded.view,
            outline=loaded.outline,
        )
        payload = human_step_request(definition, outline_step, loaded.view, values)
        if "talk" in payload.response:
            payload = with_talk(loaded.path, payload)
        thread = loaded.thread
        await claim_review_subject(
            self._parts.content, thread.thread_id, thread.project_id, payload
        )
        return EntryDraft(author=SYSTEM_AUTHOR, payload=payload)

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
