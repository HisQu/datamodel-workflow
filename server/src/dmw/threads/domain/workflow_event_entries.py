"""Workflow event entries: a participant skips a step, leaves, resumes or runs the Workflow to
a step, starts a Workflow on the Thread, switching from the one it followed (F126), and the
runner records completion (threads.md T-7)."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import Field, JsonValue

from dmw.threads.domain.values import (
    EntryNumber,
    KeyName,
    StepKey,
    ThreadsModel,
    VersionRefText,
)


class WorkflowEventKind(StrEnum):
    STARTED = "started"
    SKIPPED = "skipped"
    LEFT = "left"
    RESUMED = "resumed"
    COMPLETED = "completed"
    RUN_TO = "run_to"
    """The host runs the Workflow up to `step_key` (F100): its steps that start on request
    start by themselves until that step settles; no `step_key` stops it."""


type StepAction = Literal[
    WorkflowEventKind.SKIPPED,
    WorkflowEventKind.LEFT,
    WorkflowEventKind.RESUMED,
    WorkflowEventKind.RUN_TO,
]
"""What a host does to the Workflow the Thread follows. Starting one is a switch (F126), and
the runner records completion."""


class RunValues(ThreadsModel):
    """The values typed for one step's inputs, by name, sent with a run to a step (PC-3)."""

    step_key: StepKey
    values: dict[KeyName, JsonValue]


class CarriedOutput(ThreadsModel):
    """An output a step of the Workflow the Thread left made, which a switch carries into an
    input of the Workflow it starts (F126; ADR-0040, built provisionally, awaiting
    acceptance)."""

    destination: Annotated[str, Field(min_length=3, max_length=700)]
    """`<flat step key>.<input>` of the Workflow started."""
    entry: EntryNumber
    """The entry of the output, which with `part` names it among the outputs made so far."""
    part: KeyName


class WorkflowEventPayload(ThreadsModel):
    kind: Literal["workflow_event"]
    event: WorkflowEventKind
    step_key: StepKey | None
    workflow: VersionRefText | None
    run_values: RunValues | None = Field(default=None, exclude_if=lambda value: value is None)
    """With `run_to`: the current step's typed values, which its run takes as Run's do (PC-3);
    absent without them, and in older logs."""
    from_workflow: VersionRefText | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    """With `started` on a Thread that followed a Workflow: that Workflow, which the Thread
    leaves for `workflow` (F126). Absent on a free Thread, and in older logs, where a
    Workflow was only ever attached to a free Thread."""
    after_step: StepKey | None = Field(default=None, exclude_if=lambda value: value is None)
    """With `from_workflow`: the step of it that settled last, as the switch was made."""
    carried: tuple[CarriedOutput, ...] = Field(default=(), exclude_if=lambda value: not value)
    """With `started`: the outputs made so far that fill inputs of the Workflow started; at
    most one for each of its step inputs, which the definition limits bound."""
    input_values: dict[str, JsonValue] = Field(
        default_factory=dict, max_length=60, exclude_if=lambda value: not value
    )
    """With `started`: the values given the Workflow's step inputs, by destination, as a
    start's `input_values`; each step run of that Workflow takes its own."""
    supersedes: EntryNumber | None = Field(default=None, exclude_if=lambda value: value is None)
    """With `started`: the waiting human step request the switch withdraws (RF-03)."""
