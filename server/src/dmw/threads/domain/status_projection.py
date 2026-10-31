"""The status projection of a Thread (W-22), the same on its list line, its overview and its
live state, and what the overview and the live state both say of it now (`ThreadFacts`).

`thread_status` decides each value; these models carry it to the web app, which presents and
translates it. `revision` orders whole messages: of two about the same Thread, the one with
the higher revision is newer, and of two with the same revision the one that arrived later
(`persistence/threads.py`). Exported with the live messages and in the OpenAPI document.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from pydantic import Field

from dmw.threads.domain.answering import RequestAudience, request_audience
from dmw.threads.domain.entries import KeptInputChange, OutcomeNoticePayload
from dmw.threads.domain.lifecycles import StepProgressState, ThreadState, TurnState
from dmw.threads.domain.path_types import TurnExecutor
from dmw.threads.domain.settings import ThreadBindings, ThreadSettings
from dmw.threads.domain.thread_status import (
    StepDisplayState,
    ThreadDisplayStatus,
    WaitKind,
    display_status,
    step_display_state,
)
from dmw.threads.domain.values import ThreadsModel
from dmw.threads.domain.workflow_outcome import NOT_DECLARED, WorkflowOutcome
from dmw.threads.protocol.tool_approval_messages import PendingToolApproval
from dmw.threads.protocol.turns import TurnKind

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.threads.domain.thread_status import FoldedStatus, FoldedStep, TurnWait


class WaitingTool(ThreadsModel):
    reference: str
    """`<item>@<version>`, as the host's PC approves it."""
    name: str


class ProjectedWait(ThreadsModel):
    """An open turn that waits: the open turn, or a tool run its agent asked for."""

    kind: WaitKind
    turn_id: str
    request_entry: int
    step_key: str | None
    """The step it belongs to: the open turn's, or the agent turn's that asked for the run."""
    since: datetime | None = None
    """When it started waiting for a free slot (X-2)."""
    approval: PendingToolApproval | None = None
    """The request the host may answer in the Thread (connector.md TA-6); `None` from a
    connector that can't be answered from there."""
    tool: WaitingTool | None = None
    """The tool version it runs, from its request entry; `None` on a list line, which reads no
    entries."""


class ProjectedHumanStep(ThreadsModel):
    """The person step waiting for its answer. It stays open when the Thread leaves its
    Workflow (W22-D2, provisional); a rerun or a switch withdraws it (`superseded_requests`)."""

    request_entry: int
    step_key: str
    response_kind: str
    audience: RequestAudience
    """Who may answer it (W-22 slice 1)."""
    workflow_left: bool = False
    """The Run left its Workflow while it waits; the request stays open."""


class ProjectedWorkflow(ThreadsModel):
    reference: str
    """The Workflow version the Thread follows."""
    active: bool
    """`False` once the Thread left it."""
    completed: bool
    """Every step is done or skipped, and none ran again since."""
    completed_entry: int | None = None
    """The entry that recorded it completed: its evidence."""
    outcome: WorkflowOutcome = NOT_DECLARED
    """Whether the run did what the Workflow promises, apart from its completion (W-22)."""


class ProjectedStep(ThreadsModel):
    step_key: str
    progress: StepProgressState
    display_state: StepDisplayState
    missing_inputs: list[str] = Field(default_factory=list)
    """The inputs a person gives first, while it needs input."""


class ThreadProjection(ThreadsModel):
    """A Thread's status, as its list line, overview and live state all carry it."""

    revision: int
    """The server's order of what is said about the Thread (see the module)."""
    through_entry: int
    """The entry the folded facts reflect; the newest entry may be later."""
    display_status: ThreadDisplayStatus
    waits: list[ProjectedWait] = Field(default_factory=list)
    open_human_step: ProjectedHumanStep | None = None
    workflow: ProjectedWorkflow | None = None
    current_step: ProjectedStep | None = None
    """The step the Thread is at, while its Workflow is active and not completed."""


class ProjectedTurn(ThreadsModel):
    turn_id: str
    turn_kind: TurnKind
    executor: TurnExecutor
    """Who runs it: the agent, or a tool (no agent works on a tool step)."""
    step_key: str | None
    request_entry: int
    requested_at: datetime
    """When it was requested: what the step's elapsed time counts from."""
    state: TurnState | None
    """`None` while its record is being written."""


class OpenRun(ThreadsModel):
    """A tool run the agent asked for (`run_tool`) that has not finished (W2-6)."""

    turn_id: str
    request_entry: int


class ThreadDetail(ThreadsModel):
    """The step and turn detail of the same projection: on the overview and the live state."""

    open_turn: ProjectedTurn | None = None
    open_runs: list[OpenRun] = Field(default_factory=list)
    steps: list[ProjectedStep] = Field(default_factory=list)
    """Every step of the Workflow the Thread follows, in its order."""
    run_to: str | None = None
    """The step the host runs the Workflow to (F100), until it is done or skipped."""
    run_skips: dict[str, list[str]] = Field(default_factory=dict)
    """For each step, the steps on request a run to it skips (PC-4)."""
    superseded_requests: list[int] = Field(default_factory=list)
    """Person step requests a rerun or a switch withdrew (RF-03): history, not to be answered."""


class Departure(ThreadsModel):
    """A switch away from a Workflow (F126), as its entry recorded it."""

    workflow: str
    """The Workflow version left."""
    after_step: str | None
    """Its furthest step that was done or skipped; `None` when none was."""


class ThreadFacts(ThreadsModel):
    """What a Thread's overview and its live state both say of it now. The newer of the two
    by `projection.revision` is current, so nothing is read again for an entry."""

    state: ThreadState
    host: str
    attached_connector: str | None
    connector_online: bool
    title: str
    settings: ThreadSettings
    bindings: ThreadBindings
    departures: list[Departure] = Field(default_factory=list)
    """Each switch away from a Workflow, in order (F126)."""
    serves_participants: bool
    """The attached connector also runs other participants' turns (a server host,
    ADR-0023); a PC's runs only its host's (R2)."""
    waiting_for_sender: list[int] = Field(default_factory=list)
    """Messages, by entry number, that wait until their sender holds the Thread (T-6, R2)."""
    kept_input_changes: list[KeptInputChange] = Field(default_factory=list)
    """Steps kept at the fork that read an item with a newer version now, until they run
    again: a quiet note on the kept result."""
    latest_outcome: OutcomeNoticePayload | None = None
    """What became of the latest change set the Thread proposed or reviews (ADR-0026-D4)."""
    projection: ThreadProjection
    detail: ThreadDetail


def thread_projection(
    folded: FoldedStatus,
    *,
    revision: int,
    open_turn_state: TurnState | None,
    waits: Sequence[TurnWait],
    tools: Mapping[int, WaitingTool] | None = None,
) -> ThreadProjection:
    """`open_turn_state`: the open turn's record's state, `None` while it is written; `waits`:
    the Thread's waiting turns; `tools`: each waiting turn's tool by its request entry, where
    the entries were read."""
    current = folded.current_step
    human = folded.open_human_step
    workflow = folded.workflow
    return ThreadProjection(
        revision=revision,
        through_entry=folded.through_entry,
        display_status=display_status(folded, open_turn_state=open_turn_state, waits=waits),
        waits=[
            ProjectedWait(
                kind=wait.kind,
                turn_id=wait.turn_id,
                request_entry=wait.request_entry,
                step_key=folded.step_of(wait.turn_id),
                since=wait.since,
                approval=wait.approval,
                tool=(tools or {}).get(wait.request_entry),
            )
            for wait in waits
        ],
        open_human_step=(
            ProjectedHumanStep(
                request_entry=human.request_entry,
                step_key=human.step_key,
                response_kind=human.response_kind,
                audience=request_audience(human.response_kind, folded.state),
                workflow_left=workflow is not None and not workflow.active,
            )
            if human is not None
            else None
        ),
        workflow=(
            ProjectedWorkflow(
                reference=workflow.reference,
                active=workflow.active,
                completed=workflow.completed,
                completed_entry=workflow.completed_entry,
                outcome=workflow.outcome,
            )
            if workflow is not None
            else None
        ),
        current_step=(
            projected_step(current, folded, open_turn_state=open_turn_state, waits=waits)
            if current is not None
            else None
        ),
    )


def projected_step(
    step: FoldedStep,
    folded: FoldedStatus,
    *,
    open_turn_state: TurnState | None,
    waits: Sequence[TurnWait],
) -> ProjectedStep:
    return ProjectedStep(
        step_key=step.step_key,
        progress=step.progress,
        missing_inputs=list(step.missing_inputs),
        display_state=step_display_state(
            step, folded, open_turn_state=open_turn_state, waits=waits
        ),
    )
