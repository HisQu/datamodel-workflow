"""A fictional Workflow that declares an outcome condition of each kind (W-22) for the process
graph tests, each on a step that gives what it tests."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.step_responses import ChoiceResponse
from dmw.content.process.steps import (
    AgentStepDefinition,
    ChangeSetOutput,
    HumanStepDefinition,
    StepContent,
)
from dmw.content.process.tool_steps import BuiltinToolRef, ToolStepDefinition
from dmw.content.process.workflows import WorkflowContent
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable


def declared_outcome(
    seed: list[ProcessItemVersion], fictional: list[ProcessItemVersion]
) -> ProcessItemVersion:
    """A Workflow declaring an outcome condition of each kind (W-22), each on a step that gives
    what it tests: the seed's check step's report, a fictional agent step's proposed change set
    and a fictional person step's choice, as the definition checks require."""

    def step_where(versions: list[ProcessItemVersion], test: Callable[[object], bool]) -> str:
        return str(
            next(
                version.reference
                for version in versions
                if isinstance(version.content, StepContent) and test(version.content.definition)
            )
        )

    def checks(definition: object) -> bool:
        return isinstance(definition, ToolStepDefinition) and definition.tool_reference == (
            BuiltinToolRef(name="run_checks", version=1)
        )

    def proposes(definition: object) -> bool:
        return isinstance(definition, AgentStepDefinition) and isinstance(
            definition.output, ChangeSetOutput
        )

    def asks(definition: object) -> bool:
        return isinstance(definition, HumanStepDefinition) and isinstance(
            definition.response, ChoiceResponse
        )

    uses = (("check", step_where(seed, checks)), ("propose", step_where(fictional, proposes)))
    content = WorkflowContent.model_validate(
        {
            "kind": "workflow",
            "name": "Promise a fictional outcome",
            "description": "",
            "structure": {"kind": "sequence"},
            "steps": [
                {
                    "key": key,
                    "step": step,
                    "role": "main",
                    "start": "automatic",
                    "input_bindings": {},
                }
                for key, step in (*uses, ("ask", step_where(fictional, asks)))
            ],
            "exports": {"result": {"from_step": "propose", "part": "result"}},
            "outcome_conditions": [
                {"kind": "check_passes", "step": "check", "part": "report"},
                {"kind": "change_set_merged", "step": "propose", "part": "result"},
                {"kind": "choice_made", "step": "ask", "choice": "keep"},
            ],
            "derived_from": None,
        }
    )
    return ProcessItemVersion(
        reference=VersionRef(item_id=ItemId.generate(), version=GitObjectId("e" * 40)),
        content=content,
    )
