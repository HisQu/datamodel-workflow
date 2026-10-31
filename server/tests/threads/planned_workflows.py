"""A fictional Workflow as a Thread follows it: the runner's outline and module B's planner
over the same flat steps, so C's tests fold a path, plan what a person still gives it
(`wiring_facts.person_inputs`) and decide on one Workflow. Fictional content only."""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final, cast

from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.process.declarations.input_sources import WorkflowPlanner
from dmw.content.process.declarations.model import InputDeclaration
from dmw.content.process.declarations.step_declarations import step_declarations
from dmw.content.process.flattening import FlatStep, FlatWorkflow
from dmw.content.process.value_kinds import ValueKind
from dmw.content.process.workflows import WorkflowRole
from dmw.kernel.ids import ItemId
from dmw.threads.domain.path_types import OutlineStep, WorkflowOutline
from dmw.threads.services.turns.outlines import PlannedOutline
from tests.content.fictional_definitions import proposal_step
from tests.threads.log_builder import WORKFLOW

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.process.steps import AgentStepDefinition, StepDefinition
    from dmw.content.process.workflows import StepStart
    from dmw.kernel.refs import VersionRef

PROMPT: Final = f"{ItemId.generate()}@{'b' * 40}"

type PlannedStep = tuple[str, StepDefinition, StepStart, Mapping[str, tuple[str, str]]]
"""Flat key, definition, start, and its input slots' wires (slot → earlier key, part)."""


def text_input(name: str) -> InputDeclaration:
    """A required text input with no default."""
    return InputDeclaration(
        name=name,
        accepts=(TypeRef.of_stored(ValueKind.TEXT),),
        required=True,
        label=name.capitalize(),
        description="",
    )


def agent_step(*inputs: InputDeclaration) -> AgentStepDefinition:
    """An agent step declaring `inputs`; its placeholders read `annotations` and `feedback`,
    so only an input of those names takes a value."""
    definition = cast("AgentStepDefinition", proposal_step(PROMPT).definition)
    return definition.model_copy(update={"declared_inputs": inputs})


def planned(*steps: PlannedStep, workflow: VersionRef = WORKFLOW) -> PlannedOutline:
    """`steps` in order, as `workflow` places them, with no Workflow defaults."""
    flat = FlatWorkflow(
        workflow=workflow,
        steps=tuple(
            FlatStep(
                key=key,
                step=workflow,
                definition=definition,
                role=WorkflowRole.MAIN,
                start=start,
                input_bindings=MappingProxyType(dict(wires)),
                enclosing=(),
            )
            for key, definition, start, wires in steps
        ),
        exports=MappingProxyType({}),
        sub_workflows=MappingProxyType({}),
        outcome_conditions=None,
    )
    return PlannedOutline(
        outline=WorkflowOutline(
            workflow=workflow,
            steps=tuple(
                OutlineStep(
                    key=step.key,
                    step=step.step,
                    start=step.start,
                    kind="human" if step.definition.kind == "human" else "agent",
                    role=step.role,
                    input_bindings=step.input_bindings,
                    requirements=None,
                    runs_on_server=False,
                )
                for step in flat.steps
            ),
        ),
        planner=WorkflowPlanner(
            flat,
            {step.key: step_declarations(step.definition, None) for step in flat.steps},
            MappingProxyType({}),
            core_types(),
        ),
    )
