"""Thread entries: one numbered, immutable fact each (threads.md T-1, T-2).

Every entry has its Thread, number, kind, server time, author and a payload of its kind.
Each kind names the versions it used where it used any; a message uses none. The models
here are the stored shape, the HTTP shape and the live-socket shape at once.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Final, Literal

from pydantic import Field, JsonValue, StringConstraints, model_validator

from dmw.content.public.project import CheckRunId
from dmw.content.public.reviews import (
    AcknowledgementRequest,
    ConflictCheckId,
    ReleaseNote,
    ReviewDecisionKind,
    VersionBump,
)
from dmw.content.public.versioning import ChangeSetEvent
from dmw.data import ResultKeyText
from dmw.kernel.ids import ItemId
from dmw.threads.domain.answering import DECIDE_RESULTS_RESPONSE, REVIEW_CHANGE_SET_RESPONSE
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.message_entries import MessagePayload
from dmw.threads.domain.settings import ThreadBindings, ThreadSettings
from dmw.threads.domain.tool_turn_entries import (
    ToolTurnFinishedPayload,
    ToolTurnRequestedPayload,
)
from dmw.threads.domain.turn_entries import (
    ChangeSetResult,
    InstanceDataSet,
    RecordedProblem,
    StepOutputPayload,
    StepPlacement,
    StructuredOutput,
    ToolCallPayload,
    TurnFinishedPayload,
    TurnRequestedPayload,
)
from dmw.threads.domain.values import (
    ConnectorIdText,
    EntryNumber,
    HostOfferIdText,
    KeyName,
    ProjectIdText,
    StepKey,
    ThreadEntryRefText,
    ThreadIdText,
    ThreadsModel,
    Title,
    TurnIdText,
    UserIdText,
    VersionRefText,
)
from dmw.threads.domain.workflow_event_entries import WorkflowEventPayload


class EntryKind(StrEnum):
    THREAD_STARTED = "thread_started"
    FORK_ORIGIN = "fork_origin"
    MESSAGE = "message"
    TURN_REQUESTED = "turn_requested"
    TOOL_CALL = "tool_call"
    STEP_OUTPUT = "step_output"
    TURN_FINISHED = "turn_finished"
    TOOL_TURN_REQUESTED = "tool_turn_requested"
    TOOL_TURN_FINISHED = "tool_turn_finished"
    HUMAN_STEP_REQUESTED = "human_step_requested"
    HUMAN_INPUT = "human_input"
    SETTINGS_CHANGED = "settings_changed"
    TITLE_CHANGED = "title_changed"
    WORKFLOW_EVENT = "workflow_event"
    HOST_CHANGED = "host_changed"
    HOSTING_CHANGED = "hosting_changed"
    FORK_OFFERED = "fork_offered"
    PROBLEM = "problem"
    OUTCOME_NOTICE = "outcome_notice"


# ---------------------------------------------------------------- authors


class UserAuthor(ThreadsModel):
    kind: Literal["user"]
    user_id: UserIdText


class AgentAuthor(ThreadsModel):
    kind: Literal["agent"]
    turn_id: TurnIdText


class SystemAuthor(ThreadsModel):
    kind: Literal["system"]


type Author = Annotated[UserAuthor | AgentAuthor | SystemAuthor, Field(discriminator="kind")]

SYSTEM_AUTHOR: Final = SystemAuthor(kind="system")


def user_author(user_id: object) -> UserAuthor:
    return UserAuthor(kind="user", user_id=str(user_id))


# ---------------------------------------------------------------- start and fork


class ThreadStartedPayload(ThreadsModel):
    """Always entry 1 of a Thread that is not a fork."""

    kind: Literal["thread_started"]
    project_id: ProjectIdText
    title: Title
    host: UserIdText
    bindings: ThreadBindings
    workflow: VersionRefText | None
    settings: ThreadSettings
    input_values: dict[str, JsonValue] = Field(
        default_factory=dict, max_length=60, exclude_if=lambda value: not value
    )
    """The values the start gave the Workflow's step inputs, by destination
    (`<flat step key>.<input>`), as module B resolved them (ADR-0032 D7; Johannes, 27 Oct,
    point 8; built provisionally, awaiting acceptance). Each step run of that Workflow takes
    its own as this run's values; left out when there are none."""


class CorrectionBase(ThreadsModel):
    """The exact published result and frozen output a correction reviews."""

    result_ref: ResultKeyText
    output: InstanceDataSet


class RetainedStep(ThreadsModel):
    """A step a fork keeps as it was at the fork point (T-10, D6)."""

    step_key: StepKey
    state: Literal[StepProgressState.DONE, StepProgressState.SKIPPED]


class KeptInputChange(ThreadsModel):
    """A step the fork keeps read an item that has another version at the fork's content
    version (`threads.fork_notes`): a quiet note, never a reason to run the step again."""

    step_key: StepKey
    input: KeyName
    """The placeholder or tool input that read it."""
    read: VersionRefText
    """The item version the step read."""
    now: VersionRefText
    """That item's version at the fork's content version."""


class ForkOriginPayload(ThreadsModel):
    """Always the first own entry of a fork; it continues numbering after `parent`."""

    kind: Literal["fork_origin"]
    project_id: ProjectIdText
    title: Title
    parent: ThreadEntryRefText
    by: UserIdText
    bindings: ThreadBindings
    workflow: VersionRefText | None
    settings: ThreadSettings
    continue_with_step: StepKey | None
    """The step that becomes due: with `retained_steps`, the first one not kept; in older
    logs, the step to go on with on another Workflow version."""
    retained_steps: tuple[RetainedStep, ...] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    """The fork's continuation (`threads.fork_continuation`): the steps it keeps, in order;
    the others start not due. Absent when the fork keeps the progress at the fork point as
    it is (same Workflow, same material, no step named), and in older logs."""
    kept_input_changes: tuple[KeptInputChange, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )
    """Kept steps that read an item which has another version at the fork's content
    version, found once at the fork; absent when there are none, and in older logs."""
    offer_entry: EntryNumber | None
    """The `fork_offered` entry this fork accepts, if any."""
    correction_base: CorrectionBase | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    """Explicit review base; absent in ordinary forks and older logs."""


# ---------------------------------------------------------------- conversation


class HumanStepInput(ThreadsModel):
    """One input a human step shows, frozen when it was requested."""

    slot: KeyName
    from_entry: EntryNumber | None
    part: KeyName | None
    text: str
    """The input as participants read it."""
    value: StructuredOutput | None
    """The structured input, for `review_output` responses."""
    label: str | None = Field(default=None, exclude_if=lambda value: value is None)
    """The label the step authored for it (`declared_inputs`), in its source language; absent
    where it authored none, as in requests recorded before."""


class AnsweredTalk(ThreadsModel):
    """The talk whose run made the output a review shows again (F105, TR-B1b-04)."""

    request: str
    """What the person asked the agent."""
    answer: str | None
    """The agent's last message in that run; `None` when it gave none."""


class RequestTranslation(ThreadsModel):
    """What a person step's request shows, in one more language, as its pinned definition
    gives it (processes.md P-21)."""

    instructions: str | None = None
    choice_labels: dict[str, str] | None = None
    input_labels: dict[str, str] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    """Its inputs' labels in this language, by slot; absent without any, as before."""


class HumanStepRequestedPayload(ThreadsModel):
    kind: Literal["human_step_requested"]
    step_key: StepKey
    step: VersionRefText
    instructions: str
    translations: dict[str, RequestTranslation] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    """By BCP 47 language, so the web app shows the person's without reading the item (W-22,
    T-1b); absent without any, as in requests recorded before."""
    inputs: tuple[HumanStepInput, ...]
    response: dict[str, JsonValue]
    """The step's response definition: text, choice or review_output."""
    answered_talk: AnsweredTalk | None = Field(default=None, exclude_if=lambda value: value is None)
    """A renewed review after a talk: the person's request and the agent's answer, shown
    with the review. Absent otherwise, so earlier requests keep their bytes."""
    placement: StepPlacement | None = Field(default=None, exclude_if=lambda value: value is None)
    """Where the step is placed in the Workflow; `None` in requests recorded before W-13."""

    def reviewed_input(self) -> HumanStepInput | None:
        """The input a `review_output` response names for confirming or editing."""
        slot = self.response.get("input")
        return next((item for item in self.inputs if item.slot == slot), None)

    def reviewed_change_set(self) -> str | None:
        """The change set a `review_change_set` request decides, as its input froze it; `None`
        for any other request."""
        if self.response.get("kind") != REVIEW_CHANGE_SET_RESPONSE:
            return None
        reviewed = self.reviewed_input()
        value = reviewed.value if reviewed is not None else None
        return value.change_set_id if isinstance(value, ChangeSetResult) else None


class MergeAcknowledgementAnswer(ThreadsModel):
    """What the curator asking to merge saw and accepts as open (reviews.md R-3)."""

    check_run_id: str | None
    conflict_check_id: str | None
    note: Annotated[str, StringConstraints(min_length=1)]

    def request(self) -> AcknowledgementRequest:
        """As module B takes it."""
        return AcknowledgementRequest(
            check_run_id=CheckRunId.parse(self.check_run_id) if self.check_run_id else None,
            conflict_check_id=(
                ConflictCheckId.parse(self.conflict_check_id) if self.conflict_check_id else None
            ),
            note=self.note,
        )


class ReleaseAnswer(ThreadsModel):
    """The changelog line and the size of the change a merge records (v1's publish dialog)."""

    note: str
    version_bump: VersionBump | None
    item_bumps: dict[str, VersionBump] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )
    """By item ID, the bump the curator confirmed for a modified item (ADR-0033 D3)."""

    @classmethod
    def of(cls, release: ReleaseNote) -> ReleaseAnswer:
        """As module B gave it."""
        return cls(
            note=release.note,
            version_bump=release.version_bump,
            item_bumps={str(item_id): bump for item_id, bump in release.item_bumps.items()},
        )

    def release_note(self) -> ReleaseNote:
        """As module B takes it."""
        return ReleaseNote(
            note=self.note.strip(),
            version_bump=self.version_bump,
            item_bumps={ItemId.parse(item_id): bump for item_id, bump in self.item_bumps.items()},
        )


class ChangeSetReviewAnswer(ThreadsModel):
    """A curator's answer to a `review_change_set` step (ADR-0026-D2), recorded after
    module B recorded the decision. The answer's `result` is the change set at the head it
    was made on. An approval leaves the step waiting for the other curators; a merge, a
    send-back or a scrap settles it."""

    decision: ReviewDecisionKind
    send_back_to: StepKey | None = Field(default=None, exclude_if=lambda value: value is None)
    """For a send-back: the step whose output was reviewed; it becomes due again, on request."""
    acknowledgement: MergeAcknowledgementAnswer | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    """For a merge: what the curator acknowledged; the merge step passes it to module B."""
    release: ReleaseAnswer | None = Field(default=None, exclude_if=lambda value: value is None)
    """For a merge: its release note, if the curator wrote one."""

    @property
    def settles_step(self) -> bool:
        return self.decision is not ReviewDecisionKind.APPROVE


class HumanInputPayload(ThreadsModel):
    kind: Literal["human_input"]
    answers_entry: EntryNumber
    comment: str | None
    choice: KeyName | None
    result: StructuredOutput | None
    """For `review_output`: the confirmed or edited result. For `review_change_set`: the
    change set at the reviewed head."""
    review: ChangeSetReviewAnswer | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    """For `review_change_set`: the curator's decision; absent for every other response."""
    ends_workflow: bool = Field(default=False, exclude_if=lambda value: not value)
    """The answer finished the run: every later step is skipped and the Workflow completes.
    A memory kept at once needs no review (ADR-0031 D5, built provisionally)."""

    @property
    def chosen(self) -> str | None:
        """The option chosen, or a curator's decision."""
        return self.review.decision.value if self.review is not None else self.choice


# ---------------------------------------------------------------- host and settings


class SettingsChangedPayload(ThreadsModel):
    """The complete new settings and bindings, by the host."""

    kind: Literal["settings_changed"]
    settings: ThreadSettings
    bindings: ThreadBindings
    previous_entry: EntryNumber


class TitleChangedPayload(ThreadsModel):
    """The host renamed the Thread, for everyone in it (F68), as an issue tracker records a
    changed title in its timeline."""

    kind: Literal["title_changed"]
    title: Title
    previous_entry: EntryNumber


class CarriedSettings(ThreadsModel):
    """The new host's complete settings and bindings, stored in the host change itself."""

    settings: ThreadSettings
    bindings: ThreadBindings


class CarriesSettings(ThreadsModel):
    """A host change that may carry the settings it goes with: one stored event, so no
    crash between two writes can leave a Run on its new host with stale settings, and no
    paid turn can start between them (Johannes, 26 Nov 10:50, "One stored event").

    `format` 1 is the host change alone: every entry stored before, read as written, with
    no migration. `format` 2 carries `settings`, which take effect with the host change."""

    format: Literal[1, 2] = Field(default=1, exclude_if=lambda value: value == 1)
    settings: CarriedSettings | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def _settings_match_format(self) -> CarriesSettings:
        if (self.settings is None) != (self.format == 1):
            msg = "A host change carries settings exactly in format 2."
            raise ValueError(msg)
        return self


class HostChangedPayload(CarriesSettings):
    kind: Literal["host_changed"]
    from_user: UserIdText
    to_user: UserIdText
    connector_id: ConnectorIdText
    offer_id: HostOfferIdText


class HostingChange(StrEnum):
    WENT_LIVE = "went_live"
    SAVED = "saved"
    CLOSED = "closed"
    REOPENED = "reopened"


class HostingReason(StrEnum):
    ATTACHED = "attached"
    DETACHED = "detached"
    CONNECTOR_OFFLINE = "connector_offline"
    CONNECTOR_RETURNED = "connector_returned"
    CONNECTOR_REVOKED = "connector_revoked"
    HAND_OFF = "hand_off"
    CLOSED_BY_PARTICIPANT = "closed_by_participant"
    REOPENED_BY_HOST = "reopened_by_host"


class HostingChangedPayload(CarriesSettings):
    """Live, saved, closed or reopened (T-8); a host's go-live may carry their settings."""

    kind: Literal["hosting_changed"]
    change: HostingChange
    connector_id: ConnectorIdText | None
    reason: HostingReason


class ForkOfferedPayload(ThreadsModel):
    kind: Literal["fork_offered"]
    to_user: UserIdText
    at_entry: EntryNumber


class ProblemConcern(ThreadsModel):
    """What a problem entry is about, so the runner does not try the same again."""

    candidate: str | None
    """The runner's candidate (`step:<key>` or `reply:<last message>`), if it blocked one."""
    step_key: StepKey | None
    thread_id: ThreadIdText | None


class ProblemPayload(ThreadsModel):
    """Something failed outside a turn (NFR-5)."""

    kind: Literal["problem"]
    problem: RecordedProblem
    concerns: ProblemConcern


class OutcomeNoticePayload(ThreadsModel):
    """What became of a change set this Thread proposed or reviews (ADR-0026-D4): sent
    back, scrapped or merged, by whom and why, as module B recorded it. Written once per
    outcome; the Thread's header shows the latest."""

    kind: Literal["outcome_notice"]
    change_set_id: str
    outcome: ChangeSetEvent
    by: UserIdText
    reason: str
    merged_head: str | None = Field(default=None, exclude_if=lambda value: value is None)
    """For a merge: the change set head that was merged."""


type EntryPayload = Annotated[
    ThreadStartedPayload
    | ForkOriginPayload
    | MessagePayload
    | TurnRequestedPayload
    | ToolCallPayload
    | StepOutputPayload
    | TurnFinishedPayload
    | ToolTurnRequestedPayload
    | ToolTurnFinishedPayload
    | HumanStepRequestedPayload
    | HumanInputPayload
    | SettingsChangedPayload
    | TitleChangedPayload
    | WorkflowEventPayload
    | HostChangedPayload
    | HostingChangedPayload
    | ForkOfferedPayload
    | ProblemPayload
    | OutcomeNoticePayload,
    Field(discriminator="kind"),
]


class ThreadEntry(ThreadsModel):
    """One entry of a Thread's log."""

    thread_id: ThreadIdText
    number: EntryNumber
    at: datetime
    author: Author
    payload: EntryPayload

    @property
    def kind(self) -> EntryKind:
        return EntryKind(self.payload.kind)


def decides_results(request: ThreadEntry | None) -> bool:
    """Whether the entry asks curators to accept or reject a result (`decide_results`)."""
    return (
        request is not None
        and isinstance(request.payload, HumanStepRequestedPayload)
        and request.payload.response.get("kind") == DECIDE_RESULTS_RESPONSE
    )
