"""The status part of a Thread's record: the folded facts the Thread list shows without
folding (Q-61, W-22), as `domain/thread_status.folded_status` gives them.

`PROJECTION_VERSION` names the stored shape. A record written under an older one is written
again once its log is folded, also when no entry came since (`ThreadRepository.project`), and
`recover` folds every such record once at startup (`ThreadsModule.recover`). Until then it
reads with the newer fields' defaults.
"""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Final

from pydantic import BaseModel, ConfigDict

from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.path_types import OpenHumanStep
from dmw.threads.domain.thread_status import FoldedStatus, FoldedStep, FoldedWorkflow
from dmw.threads.domain.workflow_outcome import NOT_DECLARED, WorkflowOutcome

if TYPE_CHECKING:
    from dmw.threads.domain.path_types import PathView
    from dmw.threads.persistence.thread_records import ThreadRecord

PROJECTION_VERSION: Final = 7
"""0: before W-22 (no Workflow flags, step keys or current step); 1: W-22's folded status;
2: with the Workflow's completion entry and outcome; 3: with the open request's response kind
and the current step's missing inputs; 4: those missing inputs from module B's plan with what
has run (WD-1+3 S1b), so a Run whose missing inputs changed with it is written again; 5: with
the change set an open review request decides (P3, batch 73); 6: a step a person cancelled
is no failed step (`workflow_step_failed`, `StepProgress.cancelled`), so a Run stored with
one is written again; 7: a review asked for a change set already scrapped ends at once
(`CHANGE_SET_SCRAPPED`), so a Run stored as waiting on one is written again. No field is
added: an older server reads a version-7 record as it is."""


class StoredStep(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    step_key: str
    progress: StepProgressState
    lacks_input: bool
    """Written for records of version 2 and older; `missing_inputs` decides from version 3."""
    missing_inputs: tuple[str, ...] = ()

    def folded(self) -> FoldedStep:
        return FoldedStep(
            step_key=self.step_key, progress=self.progress, missing_inputs=self.missing_inputs
        )


class StoredWorkflowResult(BaseModel):
    """What the run of the Workflow followed shows: its completion's entry and its outcome."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    completed_entry: int | None
    outcome: WorkflowOutcome


def record_status(record: ThreadRecord) -> FoldedStatus:
    """The status a record's projection holds. A person step's request reads as waiting only
    with its step key and response kind, which older records lack until `recover` writes them
    again."""
    human, result = record.open_human_step_entry, record.workflow_result
    return FoldedStatus(
        through_entry=record.projected_through,
        state=record.state,
        open_turn_id=str(record.open_turn_id) if record.open_turn_id is not None else None,
        open_turn_step=record.open_turn_step_key,
        open_runs=record.open_run_steps,
        open_human_step=(
            OpenHumanStep(
                request_entry=human,
                step_key=record.open_human_step_key,
                response_kind=record.open_human_step_response_kind,
                change_set_id=record.open_human_step_change_set,
            )
            if human is not None
            and record.open_human_step_key is not None
            and record.open_human_step_response_kind is not None
            else None
        ),
        last_turn_failed=record.last_turn_failed,
        step_failed=record.workflow_step_failed,
        workflow=(
            FoldedWorkflow(
                reference=record.workflow,
                active=record.workflow_active,
                completed=record.workflow_completed,
                completed_entry=result.completed_entry if result is not None else None,
                outcome=result.outcome if result is not None else NOT_DECLARED,
            )
            if record.workflow is not None
            else None
        ),
        current_step=record.current_step,
    )


def projection_fields(view: PathView, folded: FoldedStatus) -> dict[str, object]:
    """The fields a projection write sets."""
    workflow = folded.workflow
    current = folded.current_step
    human = folded.open_human_step
    return {
        "projection_version": PROJECTION_VERSION,
        "projected_through": folded.through_entry,
        "title": view.title,
        "state": folded.state.value,
        "host": uuid.UUID(view.host),
        "attached_connector": (
            uuid.UUID(view.attached_connector) if view.attached_connector is not None else None
        ),
        "workflow": workflow.reference if workflow is not None else None,
        "workflow_active": workflow is not None and workflow.active,
        "workflow_completed": workflow is not None and workflow.completed,
        "workflow_result": (
            StoredWorkflowResult(
                completed_entry=workflow.completed_entry, outcome=workflow.outcome
            ).model_dump(mode="json")
            if workflow is not None
            else None
        ),
        "subject": view.bindings.subject,
        "open_turn_id": uuid.UUID(folded.open_turn_id) if folded.open_turn_id else None,
        "open_turn_step_key": folded.open_turn_step,
        "open_run_steps": dict(folded.open_runs),
        "open_human_step_entry": human.request_entry if human is not None else None,
        "open_human_step_key": human.step_key if human is not None else None,
        "open_human_step_response_kind": human.response_kind if human is not None else None,
        "open_human_step_change_set": human.change_set_id if human is not None else None,
        "last_turn_failed": folded.last_turn_failed,
        "workflow_step_failed": folded.step_failed,
        "current_step": (
            StoredStep(
                step_key=current.step_key,
                progress=current.progress,
                lacks_input=current.lacks_input,
                missing_inputs=current.missing_inputs,
            ).model_dump(mode="json")
            if current is not None
            else None
        ),
    }
