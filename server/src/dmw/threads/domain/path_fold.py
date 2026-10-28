"""The state behind `path_view.fold_path`: one handler per entry kind and the step progress
they drive (threads.md T-7)."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING

from dmw.content.public.process import FORK_POINT_STEP, OutputPartName, ValueKind
from dmw.content.public.reviews import ReviewDecisionKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads.domain.answering import UncoveredMessage
from dmw.threads.domain.entries import (
    ForkOriginPayload,
    HostChangedPayload,
    HostingChangedPayload,
    HumanInputPayload,
    HumanStepRequestedPayload,
    OutcomeNoticePayload,
    ProblemPayload,
    SettingsChangedPayload,
    ThreadStartedPayload,
    TitleChangedPayload,
    UserAuthor,
    WorkflowEventKind,
    WorkflowEventPayload,
)
from dmw.threads.domain.human_answers import answer_outputs
from dmw.threads.domain.lifecycles import (
    StepProgressEvent,
    StepProgressState,
    ThreadEvent,
    ThreadState,
)
from dmw.threads.domain.message_entries import MessagePayload
from dmw.threads.domain.path_progress import WorkflowProgress
from dmw.threads.domain.path_rules import (
    FoldHeader,
    apply_hosting,
    apply_thread,
    output_value_kind,
    session_was_gone,
)
from dmw.threads.domain.path_types import (
    OpenHumanStep,
    OpenTurn,
    PartOutput,
    PathView,
    TurnExecutor,
)
from dmw.threads.domain.tool_turn_entries import (
    ToolTurnFinishedPayload,
    ToolTurnRequestedPayload,
)
from dmw.threads.domain.turn_entries import (
    StepOutputPayload,
    StructuredOutput,
    TurnFinishedPayload,
    TurnRequestedPayload,
)
from dmw.threads.protocol.turns import (
    ProviderContact,
    TurnKind,
    TurnOutcome,
)

if TYPE_CHECKING:
    from dmw.threads.domain.entries import KeptInputChange, ThreadEntry
    from dmw.threads.domain.path_types import WorkflowOutline


_RUN_TO_SPENT = frozenset({StepProgressState.DONE, StepProgressState.SKIPPED})


@dataclass(slots=True)
class _Fold:
    outline: WorkflowOutline | None
    first_own_number: int
    header_or_none: FoldHeader | None = None
    progress: WorkflowProgress = field(init=False)
    outputs: dict[tuple[str, str], PartOutput] = field(default_factory=dict)
    step_outputs: dict[str, dict[str, tuple[int, StructuredOutput]]] = field(default_factory=dict)
    """Turn ID -> part -> its latest `step_output` (entry number, output)."""
    required_outputs: dict[int, bool] = field(default_factory=dict)
    """Request entry → whether its turn must submit a structured output."""
    uncovered: dict[int, UncoveredMessage] = field(default_factory=dict)
    covers_of_open_turn: tuple[UncoveredMessage, ...] = ()
    blocked: set[str] = field(default_factory=set)
    superseded: set[int] = field(default_factory=set)
    kept_notes: dict[str, tuple[KeptInputChange, ...]] = field(default_factory=dict)
    """Step key → the notes the path's latest fork recorded for it, until the step runs
    again (`fork_notes`)."""
    """Human step requests a rerun withdrew (`supersedes`)."""
    latest_outcome: OutcomeNoticePayload | None = None
    sent_back: dict[str, UncoveredMessage] = field(default_factory=dict)
    """Step key → the curator's comment of the latest send-back to it, until it runs again."""
    results_by_entry: dict[int, PartOutput] = field(default_factory=dict)
    """Each structured result by its output entry and, for an agent turn, by the turn's
    result entry too: what a fork at that entry binds as `@fork_point` (W-11)."""
    called_runs: dict[str, int] = field(default_factory=dict)
    """Turn ID → request entry of each agent `run_tool` run not finished yet (W2-6)."""

    def __post_init__(self) -> None:
        self.progress = WorkflowProgress(outline=self.outline)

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
                if own and isinstance(entry.author, UserAuthor) and payload.asks_the_agent:
                    self.uncovered[entry.number] = UncoveredMessage(
                        number=entry.number,
                        author_user_id=entry.author.user_id,
                        text=payload.text,
                    )
            case ToolTurnRequestedPayload(called_in=str()):
                # Runs inside its agent turn: it opens no turn and moves no step.
                self.called_runs[payload.turn_id] = entry.number
            case TurnRequestedPayload() | ToolTurnRequestedPayload():
                self._turn_opened(entry, payload)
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
            case TitleChangedPayload():
                self.header.title = payload.title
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
                if apply_hosting(self.header, payload):
                    self.blocked.clear()
            case ProblemPayload():
                if payload.concerns.candidate is not None:
                    self.blocked.add(payload.concerns.candidate)
            case OutcomeNoticePayload():
                self.latest_outcome = payload
            case _:
                pass
        self._entry_applied(entry.number)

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
            start_values=MappingProxyType(dict(payload.input_values)),
        )
        self.progress.reset(payload.workflow)
        self.progress.start(own=own)

    def _fork(self, entry: ThreadEntry, payload: ForkOriginPayload) -> None:
        header = self.header
        if header.open_turn is not None:
            raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A fork point lies inside an open turn.")
        same_workflow = payload.workflow == header.workflow
        fork_point = self.results_by_entry.get(ThreadEntryRef.parse(payload.parent).entry_number)
        if payload.correction_base is not None:
            fork_point = PartOutput(
                entry=entry.number,
                kind=ValueKind.INSTANCE_DATA,
                text=None,
                structured=payload.correction_base.output,
            )
        if fork_point is not None:
            self.outputs[(FORK_POINT_STEP, OutputPartName.RESULT)] = fork_point
        else:
            self.outputs.pop((FORK_POINT_STEP, OutputPartName.RESULT), None)
        self.uncovered.clear()
        self.called_runs.clear()  # the parent's runs finish on the parent's path
        self.kept_notes = {}
        for change in payload.kept_input_changes:
            self.kept_notes[change.step_key] = (*self.kept_notes.get(change.step_key, ()), change)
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
        header.run_to = None  # a branch starts nothing by itself
        if not same_workflow:
            header.start_values = MappingProxyType({})
        if payload.retained_steps is not None:
            # The recorded continuation; the fork's completion is its own (T-10).
            header.open_human_step = None
            self.progress.reset(payload.workflow)
            self.progress.retain(payload.retained_steps, payload.continue_with_step)
            return
        if same_workflow:
            # Keep a waiting human request answerable on this branch.
            self.progress.nothing_starts_by_itself()
            return
        # A fork recorded before continuations: everything starts over, from the step named
        # or the first without an answer.
        header.open_human_step = None
        self.progress.reset(payload.workflow)
        if not self.progress.steps or self.outline is None:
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
            self.progress.became_due(continue_with, own=False)

    def _turn_opened(
        self, entry: ThreadEntry, payload: TurnRequestedPayload | ToolTurnRequestedPayload
    ) -> None:
        header = self.header
        if header.open_turn is not None:
            raise DmwError(
                ErrorCode.THREAD_LOG_INVALID, "A turn was requested while another was open."
            )
        if payload.supersedes is not None:
            self._superseded(payload.supersedes)
        turn_id, step_key = payload.turn_id, payload.step_key
        if step_key is not None:
            self.kept_notes.pop(step_key, None)  # its kept result is being replaced
            self.sent_back.pop(step_key, None)  # this turn's input carries it
        turn_kind, executor, covers = (
            (payload.turn_kind, TurnExecutor.AGENT, payload.covers)
            if isinstance(payload, TurnRequestedPayload)
            else (TurnKind.STEP, TurnExecutor.TOOL, ())
        )
        self.blocked.clear()
        self.covers_of_open_turn = tuple(
            self.uncovered.pop(message) for message in covers if message in self.uncovered
        )
        header.last_turn_outcome = None
        header.open_turn = OpenTurn(
            turn_id=turn_id,
            request_entry=entry.number,
            requested_at=entry.at,
            turn_kind=turn_kind,
            executor=executor,
            step_key=step_key,
            covers=covers,
        )
        if step_key is not None:
            self.progress.requested(step_key, StepProgressEvent.TURN_REQUESTED)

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
        ):
            self.progress.retry_fresh(key)

    def _tool_turn_finished(self, payload: ToolTurnFinishedPayload, *, own: bool) -> None:
        if self.called_runs.pop(payload.turn_id, None) is not None:
            return  # an agent's `run_tool` run: its turn stays open, no step moves
        key = self._turn_closed(payload.turn_id, payload.outcome, payload.provider_contact)
        if key is None:
            return  # a participant's run of a tool: its outputs are its entries, no step's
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
        match outcome:
            case TurnOutcome.COMPLETED if output_missing:
                event = StepProgressEvent.OUTPUT_MISSING
            case TurnOutcome.COMPLETED:
                event = StepProgressEvent.OUTPUT_RECORDED
            case TurnOutcome.FAILED:
                event = StepProgressEvent.TURN_FAILED
            case TurnOutcome.CANCELLED:
                event = StepProgressEvent.TURN_CANCELLED
        self.progress.finished(key, event, own=own)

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
        self.progress.requested(payload.step_key, StepProgressEvent.HUMAN_STEP_REQUESTED)
        self.kept_notes.pop(payload.step_key, None)

    def _human_input(self, entry: ThreadEntry, payload: HumanInputPayload, *, own: bool) -> None:
        if payload.answers_entry in self.superseded:
            return  # history only: it answers an older output (RF-03)
        header = self.header
        open_step = header.open_human_step
        if open_step is None or open_step.request_entry != payload.answers_entry:
            raise DmwError(
                ErrorCode.THREAD_LOG_INVALID, "A human input answers no open human step."
            )
        key = open_step.step_key
        review = payload.review
        if review is not None and not review.settles_step:
            return  # one curator's approval: the step waits for the others (ADR-0026-D2)
        answered = answer_outputs(entry.number, payload)
        self.outputs.update({(key, part): output for part, output in answered.items()})
        if (result := answered.get(OutputPartName.RESULT)) is not None:
            self.results_by_entry[entry.number] = result
        header.open_human_step = None
        if payload.ends_workflow:
            self.progress.completes_here(key)
            return
        match review.decision if review is not None else None:
            case ReviewDecisionKind.REQUEST_CHANGES:
                target = review.send_back_to if review else None
                self.progress.sent_back(key, target)
                if target is not None and payload.comment and isinstance(entry.author, UserAuthor):
                    self.sent_back[target] = UncoveredMessage(
                        number=entry.number,
                        author_user_id=entry.author.user_id,
                        text=payload.comment,
                    )
            case ReviewDecisionKind.SCRAP:
                self.progress.ended_here(key)
            case _:
                self.progress.settled(key, StepProgressEvent.OUTPUT_RECORDED, own=own)

    def _workflow_event(self, payload: WorkflowEventPayload, *, own: bool) -> None:
        self.blocked.clear()
        header = self.header
        match payload.event:
            case WorkflowEventKind.SKIPPED if payload.step_key is not None:
                open_step = header.open_human_step
                if open_step is not None and open_step.step_key == payload.step_key:
                    # Skipping a waiting human step withdraws its request (FR-WF-4).
                    header.open_human_step = None
                self.progress.settled(payload.step_key, StepProgressEvent.SKIP, own=own)
            case WorkflowEventKind.LEFT:
                header.workflow_active = False
                header.run_to = None
            case WorkflowEventKind.RUN_TO:
                header.run_to = payload.step_key
            case WorkflowEventKind.RESUMED:
                header.workflow_active = True
            case WorkflowEventKind.COMPLETED:
                self.progress.completed = True
            case WorkflowEventKind.STARTED:
                header.workflow = payload.workflow
                header.workflow_active = True
                header.start_values = MappingProxyType({})
                header.run_to = None
                self.progress.reset(payload.workflow)
                self.progress.start(own=own)
            case _:
                raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A workflow event lacks its step key.")

    def _entry_applied(self, number: int) -> None:
        """The entry is the last one read. A run to a step ends once that step is done or
        skipped (F100): a later rerun of an earlier step reopens it, but doesn't start the
        run again."""
        header = self.header
        header.last_number = number
        target = self.progress.steps.get(header.run_to) if header.run_to is not None else None
        if target is not None and target.state in _RUN_TO_SPENT:
            header.run_to = None

    def _superseded(self, request_entry: int) -> None:
        """The rerun withdraws the waiting request: the step is not due until the rerun
        finishes, and an answer to the request changes nothing (RF-03)."""
        header = self.header
        open_step = header.open_human_step
        if open_step is None or open_step.request_entry != request_entry:
            raise DmwError(
                ErrorCode.THREAD_LOG_INVALID, "A supersession names no waiting human step."
            )
        header.open_human_step = None
        self.superseded.add(open_step.request_entry)
        if self.progress.tracks(open_step.step_key):
            self.progress.event(open_step.step_key, StepProgressEvent.SUPERSEDED)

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
            start_values=header.start_values,
            workflow_completed=self.progress.completed,
            open_turn=header.open_turn,
            open_human_step=header.open_human_step,
            last_turn_outcome=header.last_turn_outcome,
            uncovered_messages=tuple(self.uncovered[number] for number in sorted(self.uncovered)),
            step_progress=self.progress.view(),
            outputs=MappingProxyType(dict(self.outputs)),
            blocked_candidates=frozenset(self.blocked),
            superseded_requests=frozenset(self.superseded),
            kept_input_changes=tuple(
                change for changes in self.kept_notes.values() for change in changes
            ),
            latest_outcome=self.latest_outcome,
            sent_back_comments=MappingProxyType(dict(self.sent_back)),
            open_called_runs=MappingProxyType(dict(self.called_runs)),
            run_to=header.run_to,
        )
