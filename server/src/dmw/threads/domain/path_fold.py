"""The state behind `path_view.fold_path`: one handler per entry kind and the step progress
they drive (threads.md T-7)."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING

from dmw.content.public.process import OutputPartName, ValueKind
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
)
from dmw.threads.domain.lifecycles import (
    StepProgressEvent,
    ThreadEvent,
    ThreadState,
)
from dmw.threads.domain.message_entries import MessagePayload
from dmw.threads.domain.path_outputs import PathOutputs
from dmw.threads.domain.path_progress import WorkflowProgress
from dmw.threads.domain.path_rules import (
    FoldHeader,
    apply_hosting,
    apply_thread,
    session_was_gone,
)
from dmw.threads.domain.path_tool_calls import PathToolCalls
from dmw.threads.domain.path_types import (
    Departure,
    NoticedOutcome,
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
    TurnFinishedPayload,
    TurnRequestedPayload,
)
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind, WorkflowEventPayload
from dmw.threads.protocol.turns import (
    ProviderContact,
    TurnKind,
    TurnOutcome,
)

if TYPE_CHECKING:
    from dmw.threads.domain.entries import CarriesSettings, KeptInputChange, ThreadEntry
    from dmw.threads.domain.path_types import WorkflowOutline
    from dmw.threads.domain.settings import ThreadBindings, ThreadSettings


@dataclass(slots=True)
class _Fold:
    outline: WorkflowOutline | None
    first_own_number: int
    header_or_none: FoldHeader | None = None
    progress: WorkflowProgress = field(init=False)
    made: PathOutputs = field(default_factory=PathOutputs)
    required_outputs: dict[int, bool] = field(default_factory=dict)
    """Request entry → whether its turn must submit a structured output."""
    talks: set[int] = field(default_factory=set)
    """Request entries of talks (F105)."""
    uncovered: dict[int, UncoveredMessage] = field(default_factory=dict)
    covers_of_open_turn: tuple[UncoveredMessage, ...] = ()
    blocked: set[str] = field(default_factory=set)
    superseded: set[int] = field(default_factory=set)
    kept_notes: dict[str, tuple[KeptInputChange, ...]] = field(default_factory=dict)
    """Step key → the notes the path's latest fork recorded for it, until the step runs
    again (`fork_notes`)."""
    """Human step requests a rerun withdrew (`supersedes`)."""
    outcomes: dict[str, NoticedOutcome] = field(default_factory=dict)
    """Change set ID → its latest outcome notice (ADR-0026-D4)."""
    sent_back: dict[str, UncoveredMessage] = field(default_factory=dict)
    """Step key → the curator's comment of the latest send-back to it, until it runs again."""
    calls: PathToolCalls = field(default_factory=PathToolCalls)
    """The agents' `run_tool` runs, open and finished (W2-6, WD-4 L-2a)."""
    departures: list[Departure] = field(default_factory=list)
    """Each switch away from a Workflow, as recorded (F126)."""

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
                self.calls.requested(entry.number, payload, self.header.open_turn)
            case TurnRequestedPayload() | ToolTurnRequestedPayload():
                self._turn_opened(entry, payload)
            case StepOutputPayload():
                self.made.output_submitted(
                    payload.turn_id, payload.part, entry.number, payload.output
                )
            case TurnFinishedPayload():
                self._turn_finished(entry.number, payload, own=own)
            case ToolTurnFinishedPayload():
                self._tool_turn_finished(entry.number, payload, own=own)
            case HumanStepRequestedPayload():
                self._human_step_requested(entry, payload)
            case HumanInputPayload():
                self._human_input(entry, payload, own=own)
            case TitleChangedPayload():
                self.header.title = payload.title
            case SettingsChangedPayload():
                self._settings_changed(payload.settings, payload.bindings)
            case WorkflowEventPayload():
                self._workflow_event(entry.number, payload, own=own)
            case HostChangedPayload():
                self.blocked.clear()
                header = self.header
                header.host = payload.to_user
                header.attached_connector = payload.connector_id
                header.state = apply_thread(header.state, ThreadEvent.HAND_OFF_ACCEPTED)
                self._carried_settings(payload)
            case HostingChangedPayload():
                if apply_hosting(self.header, payload):
                    self.blocked.clear()
                self._carried_settings(payload)
            case ProblemPayload():
                if payload.concerns.candidate is not None:
                    self.blocked.add(payload.concerns.candidate)
            case OutcomeNoticePayload():
                self.outcomes[payload.change_set_id] = NoticedOutcome(entry.number, payload)
            case _:
                pass
        self._entry_applied(entry.number)

    # ------------------------------------------------------------ per kind

    def _settings_changed(self, settings: ThreadSettings, bindings: ThreadBindings) -> None:
        self.blocked.clear()
        self.header.settings = settings
        self.header.bindings = bindings

    def _carried_settings(self, payload: CarriesSettings) -> None:
        """A host change's own settings (format 2) take effect with it, in the same step."""
        if payload.settings is not None:
            self._settings_changed(payload.settings.settings, payload.settings.bindings)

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
        self.made.forked_at(
            ThreadEntryRef.parse(payload.parent).entry_number,
            None
            if payload.correction_base is None
            else PartOutput(
                entry=entry.number,
                kind=ValueKind.INSTANCE_DATA,
                text=None,
                structured=payload.correction_base.output,
            ),
        )
        self.uncovered.clear()
        self.calls.forked()  # the parent's runs finish on the parent's path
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
        header.end_run_to()  # a branch starts nothing by itself
        if not same_workflow:
            # What the start gave fits its Workflow version: the values and the outputs a
            # switch carried in (F126) stay with it; the other version asks for its own.
            header.start_values = MappingProxyType({})
            self.made.carried.clear()
        if payload.retained_steps is not None or not same_workflow:
            # Only on the same Workflow without a recorded continuation does a waiting human
            # request stay answerable on this branch.
            header.open_human_step = None
        self.made.forked(payload, same_workflow=same_workflow)
        self.progress.forked(
            payload,
            same_workflow=same_workflow,
            answered=lambda key: (key, OutputPartName.ANSWER) in self.made.latest,
        )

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
        self.made.requested(turn_id, payload.step, key=step_key, entry=entry.number)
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
            runs_on_server=isinstance(payload, ToolTurnRequestedPayload) and payload.runs_on_server,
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
        self.made.agent_finished(key, number, payload)
        if key is None:
            return
        output_missing = payload.output_entry is None and self.required_outputs.get(
            payload.request_entry, False
        )
        self._step_finished(key, payload.outcome, own=own, output_missing=output_missing)
        if (
            own
            and payload.outcome is TurnOutcome.FAILED
            and session_was_gone(payload.provider_contact, payload.problem)
        ):
            talk = payload.request_entry if payload.request_entry in self.talks else None
            self.progress.retry_fresh(key, talk=talk)

    def _tool_turn_finished(
        self, number: int, payload: ToolTurnFinishedPayload, *, own: bool
    ) -> None:
        if self.calls.finished(number, payload):
            return  # an agent's `run_tool` run: its turn stays open, no step moves
        key = self._turn_closed(payload.turn_id, payload.outcome, payload.provider_contact)
        self.made.tool_finished(
            key, payload.turn_id, completed=payload.outcome is TurnOutcome.COMPLETED
        )
        if key is None:
            return  # a participant's run of a tool: its outputs are its entries, no step's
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

    def _human_step_requested(self, entry: ThreadEntry, payload: HumanStepRequestedPayload) -> None:
        self.blocked.clear()
        self.header.open_human_step = OpenHumanStep(
            request_entry=entry.number,
            step_key=payload.step_key,
            response_kind=str(payload.response.get("kind")),
            change_set_id=payload.reviewed_change_set(),
        )
        self.made.requested(entry.number, payload.step, key=payload.step_key, entry=entry.number)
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
        self.made.answered(key, entry.number, payload, open_step.request_entry)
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

    def _workflow_event(self, number: int, payload: WorkflowEventPayload, *, own: bool) -> None:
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
                header.end_run_to()
            case WorkflowEventKind.RUN_TO:
                header.start_run_to(payload.step_key, payload.run_values)
            case WorkflowEventKind.RESUMED:
                header.workflow_active = True
            case WorkflowEventKind.COMPLETED:
                self.progress.completed_entry = number
            case WorkflowEventKind.STARTED:
                self._switched(payload)
                header.workflow = payload.workflow
                header.workflow_active = True
                header.start_values = MappingProxyType(dict(payload.input_values))
                header.end_run_to()
                self.progress.reset(payload.workflow)
                # A switch starts nothing by itself, as a branch doesn't (F126); a Workflow
                # attached to a free Thread starts as it always did.
                self.progress.start(own=own and payload.from_workflow is None)
            case _:
                raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A workflow event lacks its step key.")

    def _switched(self, payload: WorkflowEventPayload) -> None:
        """A Workflow starts on a Thread that may have followed another (F126). What the left
        one's steps made moves aside, so the new one's steps never read it under their own
        keys; the outputs the switch names are carried into its inputs; a waiting human
        request is withdrawn (RF-03). On a free Thread, as before F126, nothing moves."""
        header = self.header
        if payload.from_workflow != header.workflow:
            raise DmwError(
                ErrorCode.THREAD_LOG_INVALID,
                "A Workflow started that names another Workflow left than the one followed.",
            )
        if payload.supersedes is not None:
            self._superseded(payload.supersedes)
        if header.workflow is not None:
            self.departures.append(Departure(header.workflow, payload.after_step))
        self.made.switched(header.workflow, payload.carried)
        self.kept_notes = {}
        self.sent_back.clear()
        self.blocked.clear()

    def _entry_applied(self, number: int) -> None:
        self.header.last_number = number
        if self.header.spend_run_to(self.progress.steps):  # stops there, as a notebook (F100)
            self.progress.nothing_starts_by_itself()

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
        latest = max(self.outcomes.values(), key=lambda noticed: noticed.entry, default=None)
        progress, outputs = self.progress.view(), MappingProxyType(dict(self.made.latest))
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
            completed_entry=self.progress.completed_entry,
            open_turn=header.open_turn,
            open_human_step=header.open_human_step,
            last_turn_outcome=header.last_turn_outcome,
            uncovered_messages=tuple(self.uncovered[number] for number in sorted(self.uncovered)),
            step_progress=progress,
            outputs=outputs,
            blocked_candidates=frozenset(self.blocked),
            earlier_outputs=tuple(self.made.earlier),
            carried=MappingProxyType(dict(self.made.carried)),
            departures=tuple(self.departures),
            superseded_requests=frozenset(self.superseded),
            kept_input_changes=tuple(
                change for changes in self.kept_notes.values() for change in changes
            ),
            latest_outcome=latest.notice if latest is not None else None,
            sent_back_comments=MappingProxyType(dict(self.sent_back)),
            open_called_runs=MappingProxyType(dict(self.calls.open)),
            tool_calls=tuple(self.calls.history.values()),
            step_requests=MappingProxyType(dict(self.made.step_requests)),
            change_set_outcomes=MappingProxyType(dict(self.outcomes)),
            run_to=header.run_to,
            run_values=header.run_values,
            handed_on=MappingProxyType({})
            if self.outline is None
            else self.outline.handed_on(progress, outputs),
        )
