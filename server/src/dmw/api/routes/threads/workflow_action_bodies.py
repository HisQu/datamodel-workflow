"""The bodies of a Thread's workflow actions (threads.md T-7): skip a step, leave or resume
the Workflow, or run it to a step (F100) with the current step's typed values (PC-3); start a
Workflow on the Thread, switching from the one it follows, fed by the outputs made so far,
and the options for that switch (F126; ADR-0040, built provisionally, awaiting acceptance).

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from dmw.api.routes.content.project_content.declaration_bodies import Body
from dmw.api.routes.content.project_content.process_contracts import PreparedWorkflowBody
from dmw.api.routes.threads.bodies import VersionRefText
from dmw.content.public.process import ValueKind
from dmw.content.public.services import CarriedInput, PreparedWorkflow
from dmw.threads import (
    OutputChoice,
    ProjectedValue,
    SwitchOptions,
    SwitchRefusal,
    WorkflowEventKind,
)


class OutputChoiceBody(BaseModel):
    """An output made so far in the Thread, by its entry and part."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    entry: int = Field(ge=1)
    part: str = Field(min_length=1, max_length=63)

    def choice(self) -> OutputChoice:
        return OutputChoice(entry=self.entry, part=self.part)


class WorkflowActionBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    event: Literal[
        WorkflowEventKind.SKIPPED,
        WorkflowEventKind.LEFT,
        WorkflowEventKind.RESUMED,
        WorkflowEventKind.STARTED,
        WorkflowEventKind.RUN_TO,
    ]
    step_key: str | None = None
    workflow: VersionRefText | None = None
    input_values: dict[str, JsonValue] | None = None
    """With `run_to`: the values typed into the current step's inputs, by name, which its run
    takes as Run's do (PC-3). With `started`: the values given the Workflow's inputs, by
    name or destination, as a start's."""
    carried: dict[str, OutputChoiceBody] | None = Field(
        default=None,
        description="With `started`: the output made so far chosen for an input of the "
        "Workflow, by destination; an input it can fill that is not named takes the newest "
        "output that fits (F126).",
    )
    expected_last_entry_number: int

    def carried_choices(self) -> dict[str, OutputChoice]:
        return {key: value.choice() for key, value in (self.carried or {}).items()}


class WorkflowSwitchBody(BaseModel):
    """What the switch options are asked for: every compatible Workflow, or the one named
    with the person's choices so far."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    workflow: VersionRefText | None = None
    carried: dict[str, OutputChoiceBody] = Field(default_factory=dict)
    input_values: dict[str, JsonValue] = Field(default_factory=dict, max_length=60)

    def carried_choices(self) -> dict[str, OutputChoice]:
        return {key: value.choice() for key, value in self.carried.items()}


class MadeOutputBody(Body):
    """An output the Thread's steps made so far."""

    entry: int = Field(description="The entry that holds it.")
    part: str
    step_key: str = Field(description="The step that made it, in `workflow`.")
    step_name: str | None = Field(
        description="That step's name; `null` when its version no longer reads."
    )
    workflow: str = Field(description="The Workflow version the step ran under.")
    kind: ValueKind
    value: ProjectedValue = Field(
        description="What it gave, as a person reads it at a glance; its entry shows all of it."
    )


class CarriedInputBody(Body):
    destination: str = Field(description="`<flat step key>.<input>` the output fills.")
    output: int = Field(description="The index in `made` of the output that fills it.")
    candidates: list[int] = Field(
        description="Every output made so far the input takes, by index in `made`, newest first."
    )

    @classmethod
    def of(cls, carried: CarriedInput) -> Self:
        return cls(
            destination=carried.destination,
            output=carried.output,
            candidates=list(carried.candidates),
        )


class SwitchWorkflowBody(PreparedWorkflowBody):
    carried: list[CarriedInputBody] = Field(
        description="The inputs an output made so far fills, in step order."
    )

    @classmethod
    def of_switch(cls, prepared: PreparedWorkflow, language: str | None) -> Self:
        return cls(
            **PreparedWorkflowBody.of(prepared, language).model_dump(),
            carried=[CarriedInputBody.of(item) for item in prepared.carried],
        )


class WorkflowSwitchOptionsBody(Body):
    made: list[MadeOutputBody] = Field(description="What the steps made so far, oldest first.")
    refused: SwitchRefusal | None = Field(
        description="Why no Workflow can start on this Thread: `batch_item`, it runs one item "
        "of a batch, which follows its batch's Workflow; `null` when one can."
    )
    workflows: list[SwitchWorkflowBody] = Field(
        description="The Workflows compatible with what the Thread made, without the one it "
        "follows; or the one named."
    )

    @classmethod
    def of(cls, options: SwitchOptions, language: str | None) -> Self:
        """`language`: the Workflows' input labels in it, where they have them."""
        return cls(
            made=[
                MadeOutputBody(
                    entry=item.made.output.entry,
                    part=item.made.part,
                    step_key=item.made.step_key,
                    step_name=item.step_name,
                    workflow=item.made.workflow,
                    kind=item.made.output.kind,
                    value=item.value,
                )
                for item in options.made
            ],
            refused=options.refused,
            workflows=[
                SwitchWorkflowBody.of_switch(item, language)
                for item in options.preparation.workflows
            ],
        )
