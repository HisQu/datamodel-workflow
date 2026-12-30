"""Synthetic Thread logs for the pure tests of the fold and the runner's decision.
Fictional IDs and texts only."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.public.process import (
    AnnotationDestination,
    EqualsRequirement,
    OutputPartName,
    StepStart,
    WorkflowRole,
)
from dmw.content.public.reviews import ReviewDecisionKind
from dmw.kernel.ids import CollectionId, ConnectorId, ItemId, ThreadId, TurnId, UserId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from dmw.threads import (
    AgentRoute,
    ThreadBindings,
    ThreadSettings,
    TurnKind,
    TurnTools,
)
from dmw.threads.domain.entries import (
    SYSTEM_AUTHOR,
    ChangeSetReviewAnswer,
    ForkOriginPayload,
    HostingChange,
    HostingChangedPayload,
    HostingReason,
    HumanInputPayload,
    HumanStepInput,
    HumanStepRequestedPayload,
    KeptInputChange,
    ProblemConcern,
    ProblemPayload,
    RetainedStep,
    SettingsChangedPayload,
    ThreadEntry,
    ThreadStartedPayload,
    user_author,
)
from dmw.threads.domain.message_entries import MessagePayload
from dmw.threads.domain.path_types import OutlineStep, WorkflowOutline
from dmw.threads.domain.turn_entries import (
    ChangeSetResult,
    ExpectedOutput,
    OutputKind,
    RecordedProblem,
    StepOutputPayload,
    TurnFinishedPayload,
    TurnRequestedPayload,
    VersionsUsed,
)
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind, WorkflowEventPayload
from dmw.threads.protocol.codec import turn_input_digest
from dmw.threads.protocol.turns import (
    AgentSessionMode,
    AgentSessionRequest,
    InputBlock,
    InputPurpose,
    ProviderContact,
    TurnLimits,
    TurnOutcome,
    TurnUsage,
    UsageTotals,
)

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.threads.domain.entries import Author, EntryPayload
    from dmw.threads.domain.turn_entries import StructuredOutput

HOST: Final = UserId.generate()
OTHER: Final = UserId.generate()
CONNECTOR: Final = ConnectorId.generate()
_BLOB: Final = "3b18e512dba79e4c8300dd08aeb37f8e728b8dad"
WORKFLOW: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId(_BLOB))
CONTENT_VERSION: Final = CollectionVersionRef(
    collection_id=CollectionId.generate(), commit=GitObjectId(_BLOB)
)


def _step(key: str, start: StepStart, kind: str) -> OutlineStep:
    return OutlineStep(
        key=key,
        step=VersionRef(item_id=ItemId.generate(), version=GitObjectId(_BLOB)),
        start=start,
        kind="agent" if kind == "agent" else "human",
        role=WorkflowRole.MAIN,
        runs_on_server=False,
        input_bindings=MappingProxyType(
            {"annotations": ("annotate", OutputPartName.RESULT)} if key == "review" else {}
        ),
        requirements=(
            (
                EqualsRequirement(capability="text", equals=True),
                EqualsRequirement(capability="tools", equals=True),
            )
            if kind == "agent"
            else None
        ),
    )


OUTLINE: Final = WorkflowOutline(
    workflow=WORKFLOW,
    steps=(
        _step("annotate", StepStart.AUTOMATIC, "agent"),
        _step("review", StepStart.AUTOMATIC, "human"),
        _step("propose", StepStart.ON_REQUEST, "agent"),
    ),
)


def settings() -> ThreadSettings:
    return ThreadSettings(
        route=AgentRoute(kind="agent", agent_id="fake", model_id=None),
        step_routes={},
        permission_profile="dmw_tools_only",
        reply_tools=TurnTools(dmw=[], skill_servers=[], agent_skills=[]),
        reply_item_kinds=(),
        agent_instructions=None,
        history_preamble="full_history@1",
    )


BINDINGS: Final = ThreadBindings(
    content_version=str(CONTENT_VERSION), corpus_version=None, subject=None
)


@dataclass
class LogBuilder:
    """Appends synthetic entries in order; numbers start at `first`."""

    thread_id: ThreadId = field(default_factory=ThreadId.generate)
    entries: list[ThreadEntry] = field(default_factory=list)
    first: int = 1

    def _add(self, payload: EntryPayload, author: Author | None = None) -> int:
        number = self.first + len(self.entries)
        self.entries.append(
            ThreadEntry(
                thread_id=str(self.thread_id),
                number=number,
                at=datetime(2026, 10, 19, tzinfo=UTC) + timedelta(seconds=number),
                author=author if author is not None else user_author(HOST),
                payload=payload,
            )
        )
        return number

    def appended(self, payload: EntryPayload, *, by_system: bool = False) -> int:
        """Any other entry, built by the test: a tool turn's request, a changed title."""
        return self._add(payload, SYSTEM_AUTHOR if by_system else None)

    def started(
        self,
        *,
        workflow: bool,
        input_values: dict[str, JsonValue] | None = None,
        thread_settings: ThreadSettings | None = None,
        project_id: str | None = None,
        bindings: ThreadBindings = BINDINGS,
    ) -> LogBuilder:
        self._add(
            ThreadStartedPayload(
                kind="thread_started",
                project_id=project_id or str(ThreadId.generate()),
                title="A fictional Thread",
                host=str(HOST),
                bindings=bindings,
                workflow=str(WORKFLOW) if workflow else None,
                settings=settings() if thread_settings is None else thread_settings,
                input_values=input_values or {},
            )
        )
        return self

    def forked(
        self,
        parent: str,
        *,
        by: UserId = HOST,
        workflow: VersionRef = WORKFLOW,
        bindings: ThreadBindings = BINDINGS,
        retained: tuple[RetainedStep, ...] | None = None,
        continue_with: str | None = None,
        kept_input_changes: tuple[KeptInputChange, ...] = (),
    ) -> LogBuilder:
        self._add(
            ForkOriginPayload(
                kind="fork_origin",
                project_id=str(ThreadId.generate()),
                title="A fictional fork",
                parent=parent,
                by=str(by),
                bindings=bindings,
                workflow=str(workflow),
                settings=settings(),
                continue_with_step=continue_with,
                retained_steps=retained,
                kept_input_changes=kept_input_changes,
                offer_entry=None,
            ),
            user_author(by),
        )
        return self

    def attached(self) -> LogBuilder:
        self._hosting(HostingChange.WENT_LIVE, HostingReason.ATTACHED)
        return self

    def closed(self) -> LogBuilder:
        self._hosting(HostingChange.CLOSED, HostingReason.CLOSED_BY_PARTICIPANT)
        return self

    def went_offline(self) -> LogBuilder:
        """The host's connector went offline: the Run is saved."""
        self._hosting(HostingChange.SAVED, HostingReason.CONNECTOR_OFFLINE)
        return self

    def _hosting(self, change: HostingChange, reason: HostingReason) -> None:
        self._add(
            HostingChangedPayload(
                kind="hosting_changed", change=change, connector_id=str(CONNECTOR), reason=reason
            )
        )

    def message(self, text: str, *, by: UserId = HOST) -> int:
        return self._add(MessagePayload(kind="message", text=text, mentions=()), user_author(by))

    def requested(
        self,
        turn_id: TurnId,
        *,
        step_key: str | None,
        covers: tuple[int, ...] = (),
        required: bool = False,
        destination: AnnotationDestination | None = None,
        supersedes: int | None = None,
        input_values: dict[str, JsonValue] | None = None,
        step: str | None = None,
        session: AgentSessionMode = AgentSessionMode.FRESH,
    ) -> int:
        """With `supersedes`, a rerun that withdraws that waiting human step request;
        `input_values`, the values the turn ran with; `step`, a step version run ad hoc;
        `session`, the session mode it asked for (`continue` goes on in a live one)."""
        blocks = (InputBlock(purpose=InputPurpose.TURN_NOTE, text="A fictional note."),)
        return self._add(
            TurnRequestedPayload(
                kind="turn_requested",
                turn_id=str(turn_id),
                turn_kind=TurnKind.STEP if step_key else TurnKind.REPLY,
                step_key=step_key,
                step=step,
                covers=covers,
                based_on_entry=self.first + len(self.entries) - 1,
                input=blocks,
                input_digest=turn_input_digest(blocks),
                versions_used=VersionsUsed(
                    workflow=None,
                    step=None,
                    prompt=None,
                    content_version=str(CONTENT_VERSION),
                    corpus_version=None,
                    subject=None,
                    placeholders=(),
                    input_entries=(),
                    agent_instructions=None,
                    history_preamble=None,
                    compaction=None,
                    server_version="0.1.0-test",
                ),
                route=AgentRoute(kind="agent", agent_id="fake", model_id=None),
                permission_profile="dmw_tools_only",
                tools=TurnTools(dmw=[], skill_servers=[], agent_skills=[]),
                session=AgentSessionRequest(mode=session, key=str(TurnId.generate())),
                limits=TurnLimits(timeout_seconds=60, maximum_tool_rounds=5),
                expected_output=ExpectedOutput(
                    kind=OutputKind.ANNOTATIONS if required else OutputKind.TEXT,
                    required=required,
                    label_list=None,
                    document=None,
                    allowed_item_kinds=(),
                    destination=destination,
                ),
                requested_by=None,
                supersedes=supersedes,
                input_values=input_values or {},
            ),
            SYSTEM_AUTHOR,
        )

    def finished(
        self,
        turn_id: TurnId,
        request_entry: int,
        *,
        outcome: TurnOutcome = TurnOutcome.COMPLETED,
        contact: ProviderContact = ProviderContact.CONFIRMED,
        problem_code: str = "agent_failed",
        output_entry: int | None = None,
    ) -> int:
        return self._add(
            TurnFinishedPayload(
                kind="turn_finished",
                turn_id=str(turn_id),
                request_entry=request_entry,
                outcome=outcome,
                stop_reason=None,
                agent_messages=("A fictional answer.",) if outcome is TurnOutcome.COMPLETED else (),
                local_tool_calls=(),
                output_entry=output_entry,
                usage=TurnUsage(
                    records=[],
                    total=UsageTotals(
                        input_tokens=None,
                        output_tokens=None,
                        cached_input_tokens=None,
                        reasoning_tokens=None,
                        cost=None,
                    ),
                ),
                agent=None,
                session_use=None,
                agent_compacted_context=False,
                provider_contact=contact,
                problem=(
                    RecordedProblem(
                        code=problem_code, title="x", status=502, detail="x", details={}
                    )
                    if outcome is TurnOutcome.FAILED
                    else None
                ),
                connector_id=str(CONNECTOR),
                permission_profile="dmw_tools_only",
                started_at=None,
                finished_at=None,
                redacted_patterns=(),
                reported_by="connector",
            ),
            SYSTEM_AUTHOR,
        )

    def step_output(self, turn_id: TurnId, output: StructuredOutput) -> int:
        return self._add(
            StepOutputPayload(
                kind="step_output", turn_id=str(turn_id), part=OutputPartName.RESULT, output=output
            ),
            SYSTEM_AUTHOR,
        )

    def human_step(
        self, step_key: str, *, reviews: StepOutputPayload | HumanInputPayload | None = None
    ) -> int:
        """A request; with `reviews`, a `review_output` request whose input `annotations`
        is the latest entry holding that agent output or answer."""
        reviewed = next(
            (entry.number for entry in reversed(self.entries) if entry.payload == reviews), None
        )
        if reviews is not None and reviewed is None:
            message = "The reviewed output or answer is not in this log."
            raise ValueError(message)
        shown = (reviews.output if isinstance(reviews, StepOutputPayload) else None) or (
            reviews.result if isinstance(reviews, HumanInputPayload) else None
        )
        return self._add(
            HumanStepRequestedPayload(
                kind="human_step_requested",
                step_key=step_key,
                step=str(OUTLINE.steps[1].step),
                instructions="Check the fictional annotations.",
                inputs=(
                    ()
                    if reviews is None
                    else (
                        HumanStepInput(
                            slot="annotations",
                            from_entry=reviewed,
                            part=OutputPartName.RESULT,
                            text="",
                            value=shown,
                        ),
                    )
                ),
                response=(
                    {"kind": "text"}
                    if reviews is None
                    else {"kind": "review_output", "input": "annotations", "comment": "optional"}
                ),
            ),
            SYSTEM_AUTHOR,
        )

    def change_set_review(self, step_key: str, change_set: ChangeSetResult) -> int:
        """A `review_change_set` request whose input `change_set` shows `change_set`."""
        return self._add(
            HumanStepRequestedPayload(
                kind="human_step_requested",
                step_key=step_key,
                step=str(OUTLINE.steps[1].step),
                instructions="Review the fictional change set.",
                inputs=(
                    HumanStepInput(
                        slot="change_set",
                        from_entry=None,
                        part=OutputPartName.RESULT,
                        text="",
                        value=change_set,
                    ),
                ),
                response={"kind": "review_change_set", "input": "change_set"},
            ),
            SYSTEM_AUTHOR,
        )

    def curator_answered(
        self,
        request_entry: int,
        decision: ReviewDecisionKind,
        change_set: ChangeSetResult,
        *,
        by: UserId = OTHER,
        send_back_to: str | None = None,
    ) -> int:
        return self._add(
            HumanInputPayload(
                kind="human_input",
                answers_entry=request_entry,
                comment=None if decision is ReviewDecisionKind.APPROVE else "Fictional reason.",
                choice=None,
                result=change_set,
                review=ChangeSetReviewAnswer(decision=decision, send_back_to=send_back_to),
            ),
            user_author(by),
        )

    def answered(self, request_entry: int, result: StructuredOutput | None = None) -> int:
        return self._add(
            HumanInputPayload(
                kind="human_input",
                answers_entry=request_entry,
                comment="Looks right.",
                choice=None,
                result=result,
            )
        )

    def problem(self, candidate: str) -> int:
        return self._add(
            ProblemPayload(
                kind="problem",
                problem=RecordedProblem(
                    code="capability_mismatch", title="x", status=422, detail="x", details={}
                ),
                concerns=ProblemConcern(candidate=candidate, step_key=None, thread_id=None),
            ),
            SYSTEM_AUTHOR,
        )

    def settings_changed(self) -> int:
        """The host's settings change, with the same settings."""
        return self._add(
            SettingsChangedPayload(
                kind="settings_changed",
                settings=settings(),
                bindings=BINDINGS,
                previous_entry=self.first + len(self.entries) - 1,
            )
        )

    def completed(self) -> int:
        """The runner's record that every step is done or skipped."""
        return self._add(
            WorkflowEventPayload(
                kind="workflow_event",
                event=WorkflowEventKind.COMPLETED,
                step_key=None,
                workflow=None,
            ),
            SYSTEM_AUTHOR,
        )

    def skipped(self, step_key: str) -> int:
        return self._add(
            WorkflowEventPayload(
                kind="workflow_event",
                event=WorkflowEventKind.SKIPPED,
                step_key=step_key,
                workflow=None,
            )
        )
