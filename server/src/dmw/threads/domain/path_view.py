"""The fold of a Thread's path into what the runner decides on (threads.md T-7).

`fold_path(entries, outline)` reads the path's entries in order, ancestors' first, and
returns a `PathView`: state and host, settings and bindings, the open turn, uncovered
messages, Workflow progress per step key and the latest output of every step part.
Workflow progress uses the step progress state machine; a log whose entries do not fit
it is a defect (`thread_log_invalid`), never ignored.

Only the Thread's own entries make a message pending or a step eligible to start by
itself: nothing runs at a fork (T-10), and `automatic` fires only on progress in this
Thread (FR-THREAD-2).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from types import MappingProxyType
from typing import TYPE_CHECKING

from dmw.content import FORK_POINT_STEP, OutputPartName, ValueKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads.connector_hub.protocol.turns import (
    ProviderContact,
    TurnKind,
    TurnOutcome,
)
from dmw.threads.domain.answering import UncoveredMessage
from dmw.threads.domain.entries import (
    ForkOriginPayload,
    HostChangedPayload,
    HostingChange,
    HostingChangedPayload,
    HumanInputPayload,
    HumanStepRequestedPayload,
    MessagePayload,
    ProblemPayload,
    SettingsChangedPayload,
    ThreadStartedPayload,
    UserAuthor,
    WorkflowEventKind,
    WorkflowEventPayload,
)
from dmw.threads.domain.lifecycles import (
    StepProgressEvent,
    StepProgressState,
    ThreadEvent,
    ThreadState,
)
from dmw.threads.domain.path_rules import (
    HOSTING_EVENTS,
    FoldHeader,
    apply_step,
    apply_thread,
    output_value_kind,
    session_was_gone,
)
from dmw.threads.domain.path_types import (
    OpenHumanStep,
    OpenTurn,
    PartOutput,
    PathView,
    StepProgress,
)
from dmw.threads.domain.tool_turn_entries import (
    ToolTurnFinishedPayload,
    ToolTurnRequestedPayload,
)
from dmw.threads.domain.turn_entries import (
    OutputKind,
    StepOutputPayload,
    StructuredOutput,
    TurnFinishedPayload,
    TurnRequestedPayload,
)

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.path_types import WorkflowOutline


@dataclass(slots=True)
class _Fold:
    outline: WorkflowOutline | None
    first_own_number: int
    header_or_none: FoldHeader | None = None
    progress: dict[str, StepProgress] = field(default_factory=dict)
    outputs: dict[tuple[str, str], PartOutput] = field(default_factory=dict)
    step_outputs: dict[str, dict[str, tuple[int, StructuredOutput]]] = field(default_factory=dict)
    """Turn ID -> part -> its latest `step_output` (entry number, output)."""
    required_outputs: dict[int, bool] = field(default_factory=dict)
    """Request entry → whether its turn must submit a structured output."""
    uncovered: dict[int, UncoveredMessage] = field(default_factory=dict)
    covers_of_open_turn: tuple[UncoveredMessage, ...] = ()
    blocked: set[str] = field(default_factory=set)
    results_by_entry: dict[int, PartOutput] = field(default_factory=dict)
    """Each structured result by its output entry and, for an agent turn, by the turn's
    result entry too: what a fork at that entry binds as `@fork_point` (W-11)."""

    @property
    def header(self) -> FoldHeader:
        if self.header_or_none is None:
            raise DmwError(
                ErrorCode.THREAD_LOG_INVALID, "The path does not start with thread_started."
            )
        return self.header_or_none

    def apply(self, entry: ThreadEntry) -> None:  # noqa: PLR0912 - one case per entry kind
        own = entry.number >= self.first_own_number
        payload = entry.payload
        match payload:
            case ThreadStartedPayload():
                self._start(entry, payload, own=own)
            case ForkOriginPayload():
                self._fork(entry, payload)
            case MessagePayload():
                if own and isinstance(entry.author, UserAuthor):
                    self.uncovered[entry.number] = UncoveredMessage(
                        number=entry.number,
                        author_user_id=entry.author.user_id,
                        text=payload.text,
                        addresses_agent=payload.addresses_agent,
                    )
            case TurnRequestedPayload():
                self._turn_opened(
                    entry.number,
                    payload.turn_id,
                    payload.turn_kind,
                    payload.step_key,
                    payload.covers,
                )
            case ToolTurnRequestedPayload():
                self._turn_opened(
                    entry.number, payload.turn_id, TurnKind.STEP, payload.step_key, ()
                )
            case StepOutputPayload():
                parts = self.step_outputs.setdefault(payload.turn_id, {})
                parts[payload.part] = (entry.number, payload.output)
            case TurnFinishedPayload():
                self._turn_finished(entry.number, payload, own=own)
            case ToolTurnFinishedPayload():
                self._tool_turn_finished(payload, own=own)
            case HumanStepRequestedPayload():
                self._human_step_requested(entry, payload)
            case HumanInputPayload():
                self._human_input(entry, payload, own=own)
            case SettingsChangedPayload():
                self.blocked.clear()
                self.header.settings = payload.settings
                self.header.bindings = payload.bindings
            case WorkflowEventPayload():
                self._workflow_event(payload, own=own)
            case HostChangedPayload():
                self.blocked.clear()
                header = self.header
                header.host = payload.to_user
                header.attached_connector = payload.connector_id
                header.state = apply_thread(header.state, ThreadEvent.HAND_OFF_ACCEPTED)
            case HostingChangedPayload():
                self._hosting_changed(payload)
            case ProblemPayload():
                if payload.concerns.candidate is not None:
                    self.blocked.add(payload.concerns.candidate)
            case _:
                pass
        self.header.last_number = entry.number

    # ------------------------------------------------------------ per kind

    def _start(self, entry: ThreadEntry, payload: ThreadStartedPayload, *, own: bool) -> None:
        self.header_or_none = FoldHeader(
            thread_id=entry.thread_id,
            project_id=payload.project_id,
            title=payload.title,
            state=ThreadState.SAVED,
            host=payload.host,
            attached_connector=None,
            settings=payload.settings,
            bindings=payload.bindings,
            workflow=payload.workflow,
            workflow_active=payload.workflow is not None,
        )
        self._reset_progress(payload.workflow)
        if self.progress and self.outline is not None:
            self._became_due(self.outline.steps[0].key, own=own)

    def _fork(self, entry: ThreadEntry, payload: ForkOriginPayload) -> None:
        header = self.header
        if header.open_turn is not None:
            raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A fork point lies inside an open turn.")
        same_workflow = payload.workflow == header.workflow
        fork_point = self.results_by_entry.get(ThreadEntryRef.parse(payload.parent).entry_number)
        if fork_point is not None:
            self.outputs[(FORK_POINT_STEP, OutputPartName.RESULT)] = fork_point
        else:
            self.outputs.pop((FORK_POINT_STEP, OutputPartName.RESULT), None)
        self.uncovered.clear()
        self.blocked.clear()
        header.thread_id = entry.thread_id
        header.title = payload.title
        header.host = payload.by
        header.attached_connector = None
        header.state = ThreadState.SAVED
        header.settings = payload.settings
        header.bindings = payload.bindings
        header.workflow = payload.workflow
        header.workflow_active = payload.workflow is not None
        header.workflow_completed = header.workflow_completed and same_workflow
        if same_workflow:
            # Keep a waiting human request answerable on this branch. Nothing new
            # runs at a fork: progress stays, but no step starts by itself.
            self.progress = {
                key: replace(progress, automatic_eligible=False)
                for key, progress in self.progress.items()
            }
            return
        header.open_human_step = None
        self._reset_progress(payload.workflow)
        if not self.progress or self.outline is None:
            return
        continue_with = payload.continue_with_step or next(
            (
                step.key
                for step in self.outline.steps
                if (step.key, OutputPartName.ANSWER) not in self.outputs
            ),
            None,
        )
        if continue_with is not None:
            self._became_due(continue_with, own=False)

    def _turn_opened(
        self,
        number: int,
        turn_id: str,
        turn_kind: TurnKind,
        step_key: str | None,
        covers: tuple[int, ...],
    ) -> None:
        header = self.header
        if header.open_turn is not None:
            raise DmwError(
                ErrorCode.THREAD_LOG_INVALID, "A turn was requested while another was open."
            )
        self.blocked.clear()
        self.covers_of_open_turn = tuple(
            self.uncovered.pop(message) for message in covers if message in self.uncovered
        )
        header.last_turn_outcome = None
        header.open_turn = OpenTurn(
            turn_id=turn_id,
            request_entry=number,
            turn_kind=turn_kind,
            step_key=step_key,
            covers=covers,
        )
        if step_key is not None:
            self._step_requested(step_key, StepProgressEvent.TURN_REQUESTED)

    def _turn_closed(
        self, turn_id: str, outcome: TurnOutcome, provider_contact: ProviderContact
    ) -> str | None:
        """Close the open turn; the step key it ran, if any."""
        header = self.header
        open_turn = header.open_turn
        if open_turn is None or open_turn.turn_id != turn_id:
            raise DmwError(
                ErrorCode.THREAD_LOG_INVALID, "A turn finished that was not the open turn."
            )
        if outcome is TurnOutcome.FAILED and provider_contact is ProviderContact.NONE:
            # Nothing was paid, so the covered messages are pending again (T-6).
            for message in self.covers_of_open_turn:
                self.uncovered[message.number] = message
        self.covers_of_open_turn = ()
        header.open_turn = None
        header.last_turn_outcome = outcome
        return open_turn.step_key

    def _turn_finished(self, number: int, payload: TurnFinishedPayload, *, own: bool) -> None:
        key = self._turn_closed(payload.turn_id, payload.outcome, payload.provider_contact)
        if key is None:
            return
        self._record_agent_outputs(key, number, payload)
        output_missing = payload.output_entry is None and self.required_outputs.get(
            payload.request_entry, False
        )
        self._step_finished(key, payload.outcome, own=own, output_missing=output_missing)
        if (
            own
            and payload.outcome is TurnOutcome.FAILED
            and session_was_gone(payload.provider_contact, payload.problem)
            and key in self.progress
        ):
            self.progress[key] = replace(self.progress[key], retry_fresh=True)

    def _tool_turn_finished(self, payload: ToolTurnFinishedPayload, *, own: bool) -> None:
        key = self._turn_closed(payload.turn_id, payload.outcome, payload.provider_contact)
        if key is None:
            raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A tool turn ran no step.")
        if payload.outcome is TurnOutcome.COMPLETED:
            for part, (number, structured) in self.step_outputs.get(payload.turn_id, {}).items():
                self.outputs[(key, part)] = PartOutput(
                    entry=number,
                    kind=output_value_kind(structured),
                    text=None,
                    structured=structured,
                )
        self._step_finished(
            key, payload.outcome, own=own, output_missing=not payload.output_entries
        )

    def _step_finished(
        self, key: str, outcome: TurnOutcome, *, own: bool, output_missing: bool
    ) -> None:
        progress = self.progress.get(key)
        if progress is None or progress.state is not StepProgressState.IN_PROGRESS:
            return
        match outcome:
            case TurnOutcome.COMPLETED if output_missing:
                self._step_event(key, StepProgressEvent.OUTPUT_MISSING)
            case TurnOutcome.COMPLETED:
                self._step_event(key, StepProgressEvent.OUTPUT_RECORDED)
                self._following_due(key, own=own)
            case TurnOutcome.FAILED:
                self._step_event(key, StepProgressEvent.TURN_FAILED)
            case TurnOutcome.CANCELLED:
                self._step_event(key, StepProgressEvent.TURN_CANCELLED)

    def _record_agent_outputs(self, key: str, number: int, payload: TurnFinishedPayload) -> None:
        if payload.outcome is not TurnOutcome.COMPLETED:
            return
        if payload.agent_messages:
            self.outputs[(key, OutputPartName.ANSWER)] = PartOutput(
                entry=number,
                kind=ValueKind.TEXT,
                text=payload.agent_messages[-1],
                structured=None,
            )
        submitted = self.step_outputs.get(payload.turn_id, {}).get(OutputPartName.RESULT)
        if submitted is not None:
            output_number, structured = submitted
            result = PartOutput(
                entry=output_number,
                kind=output_value_kind(structured),
                text=None,
                structured=structured,
            )
            self.outputs[(key, OutputPartName.RESULT)] = result
            self.results_by_entry[output_number] = result
            self.results_by_entry[number] = result

    def _human_step_requested(self, entry: ThreadEntry, payload: HumanStepRequestedPayload) -> None:
        self.blocked.clear()
        self.header.open_human_step = OpenHumanStep(
            request_entry=entry.number, step_key=payload.step_key
        )
        self._step_requested(payload.step_key, StepProgressEvent.HUMAN_STEP_REQUESTED)

    def _human_input(self, entry: ThreadEntry, payload: HumanInputPayload, *, own: bool) -> None:
        header = self.header
        open_step = header.open_human_step
        if open_step is None or open_step.request_entry != payload.answers_entry:
            raise DmwError(
                ErrorCode.THREAD_LOG_INVALID, "A human input answers no open human step."
            )
        key = open_step.step_key
        if payload.comment is not None:
            self.outputs[(key, OutputPartName.COMMENT)] = PartOutput(
                entry=entry.number, kind=ValueKind.TEXT, text=payload.comment, structured=None
            )
        if payload.choice is not None:
            self.outputs[(key, OutputPartName.CHOICE)] = PartOutput(
                entry=entry.number, kind=ValueKind.CHOICE, text=payload.choice, structured=None
            )
        if payload.result is not None:
            result = PartOutput(
                entry=entry.number,
                kind=output_value_kind(payload.result),
                text=None,
                structured=payload.result,
            )
            self.outputs[(key, OutputPartName.RESULT)] = result
            self.results_by_entry[entry.number] = result
        header.open_human_step = None
        if key in self.progress:
            self._step_event(key, StepProgressEvent.OUTPUT_RECORDED)
            self._following_due(key, own=own)

    def _workflow_event(self, payload: WorkflowEventPayload, *, own: bool) -> None:
        self.blocked.clear()
        header = self.header
        match payload.event:
            case WorkflowEventKind.SKIPPED if payload.step_key is not None:
                open_step = header.open_human_step
                if open_step is not None and open_step.step_key == payload.step_key:
                    # Skipping a waiting human step withdraws its request (FR-WF-4).
                    header.open_human_step = None
                if payload.step_key in self.progress:
                    self._step_event(payload.step_key, StepProgressEvent.SKIP)
                    self._following_due(payload.step_key, own=own)
            case WorkflowEventKind.LEFT:
                header.workflow_active = False
            case WorkflowEventKind.RESUMED:
                header.workflow_active = True
            case WorkflowEventKind.COMPLETED:
                header.workflow_completed = True
            case WorkflowEventKind.STARTED:
                header.workflow = payload.workflow
                header.workflow_active = True
                header.workflow_completed = False
                self._reset_progress(payload.workflow)
                if self.progress and self.outline is not None:
                    self._became_due(self.outline.steps[0].key, own=own)
            case _:
                raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A workflow event lacks its step key.")

    def _hosting_changed(self, payload: HostingChangedPayload) -> None:
        header = self.header
        event = HOSTING_EVENTS.get((payload.change, payload.reason))
        if event is None:
            raise DmwError(
                ErrorCode.THREAD_LOG_INVALID,
                "A hosting change names an unknown reason for its change.",
            )
        if payload.change is HostingChange.WENT_LIVE:
            self.blocked.clear()
            header.attached_connector = payload.connector_id
        elif event is ThreadEvent.DETACH:
            header.attached_connector = None
        header.state = apply_thread(header.state, event)

    # ------------------------------------------------------------ progress

    def _reset_progress(self, workflow: str | None) -> None:
        """Progress is tracked for the outline's Workflow only: the path's current one.
        Ancestors may have followed another; their outputs still count by step key."""
        self.progress = {}
        if self.outline is None or workflow != str(self.outline.workflow):
            return
        self.progress = {
            step.key: StepProgress(state=StepProgressState.NOT_DUE, automatic_eligible=False)
            for step in self.outline.steps
        }

    def _became_due(self, key: str, *, own: bool) -> None:
        progress = self.progress.get(key)
        if progress is None or progress.state is not StepProgressState.NOT_DUE:
            return
        self.progress[key] = StepProgress(
            state=apply_step(progress.state, StepProgressEvent.BECAME_DUE),
            automatic_eligible=own,
        )

    def _following_due(self, key: str, *, own: bool) -> None:
        if self.outline is None:
            return
        following = self.outline.following(key)
        if following is not None:
            self._became_due(following.key, own=own)

    def _step_requested(self, key: str, requested: StepProgressEvent) -> None:
        progress = self.progress.get(key)
        if progress is None or progress.state is StepProgressState.NOT_DUE:
            return  # an ad-hoc run of a step that is not due: no Workflow progress
        event = requested if progress.state is StepProgressState.DUE else StepProgressEvent.RERUN
        self._step_event(key, event)

    def _step_event(self, key: str, event: StepProgressEvent) -> None:
        progress = self.progress.get(key)
        if progress is None:
            raise DmwError(
                ErrorCode.THREAD_LOG_INVALID,
                f"The path names step key '{key}', which its Workflow lacks.",
            )
        self.progress[key] = StepProgress(
            state=apply_step(progress.state, event), automatic_eligible=False
        )

    def result(self) -> PathView:
        header = self.header
        return PathView(
            thread_id=header.thread_id,
            last_number=header.last_number,
            first_own_number=self.first_own_number,
            project_id=header.project_id,
            title=header.title,
            state=header.state,
            host=header.host,
            attached_connector=header.attached_connector,
            settings=header.settings,
            bindings=header.bindings,
            workflow=header.workflow,
            workflow_active=header.workflow_active,
            workflow_completed=header.workflow_completed,
            open_turn=header.open_turn,
            open_human_step=header.open_human_step,
            last_turn_outcome=header.last_turn_outcome,
            uncovered_messages=tuple(self.uncovered[number] for number in sorted(self.uncovered)),
            step_progress=MappingProxyType(dict(self.progress)),
            outputs=MappingProxyType(dict(self.outputs)),
            blocked_candidates=frozenset(self.blocked),
        )


def fold_path(
    entries: Iterable[ThreadEntry], outline: WorkflowOutline | None, *, first_own_number: int
) -> PathView:
    """The view of a path whose own entries start at `first_own_number`. `outline` is the
    path's current Workflow, or `None` for a free Thread."""
    fold = _Fold(outline=outline, first_own_number=first_own_number)
    for entry in entries:
        if isinstance(entry.payload, TurnRequestedPayload):
            fold.required_outputs[entry.number] = (
                entry.payload.expected_output.required
                and entry.payload.expected_output.kind is not OutputKind.TEXT
            )
        fold.apply(entry)
    return fold.result()
