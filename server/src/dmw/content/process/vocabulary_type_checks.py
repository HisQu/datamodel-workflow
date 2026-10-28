"""The cross-item rules of `types` and of a Workflow's derivation sources (processes.md
P-18, P-16): each type extends the item's DMW class in the project's model, and each
Workflow source is another Workflow's exact version."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.process.definition_context import DefinitionProblem, pinned
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.steps import (
    AgentStepDefinition,
    HumanStepDefinition,
    StepContent,
)
from dmw.content.process.vocabulary_types import STEP_CLASS, WORKFLOW_CLASS, type_problem
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind

if TYPE_CHECKING:
    from dmw.content.process.definition_context import DefinitionContext
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.steps import StepDefinition
    from dmw.kernel.ids import ItemId


def vocabulary_problems(
    content: ProcessContent, path: str, context: DefinitionContext, item_id: ItemId | None
) -> list[DefinitionProblem]:
    problems: list[DefinitionProblem] = []
    match content:
        case WorkflowContent():
            problems.extend(_type_problems(content.types, path, {WORKFLOW_CLASS}, context))
            problems.extend(_derivation_problems(content, path, context, item_id))
        case StepContent(definition=definition):
            accepted = {STEP_CLASS, DMWP.term(_kind_class(definition)).value}
            problems.extend(
                _type_problems(definition.types, f"{path}.definition", accepted, context)
            )
        case _:
            pass
    return problems


def _kind_class(definition: StepDefinition) -> str:
    if isinstance(definition, AgentStepDefinition):
        return "AgentStepDefinition"
    if isinstance(definition, HumanStepDefinition):
        return "HumanStepDefinition"
    return "ToolStepDefinition"


def _type_problems(
    types: tuple[str, ...] | None, path: str, accepted: set[str], context: DefinitionContext
) -> list[DefinitionProblem]:
    if not types:
        return []
    classes = context.model_classes()
    return [
        DefinitionProblem(f"{path}.types.{index}", message)
        for index, iri in enumerate(types)
        if (message := type_problem(iri, frozenset(accepted), classes)) is not None
    ]


def _derivation_problems(
    workflow: WorkflowContent, path: str, context: DefinitionContext, item_id: ItemId | None
) -> list[DefinitionProblem]:
    problems: list[DefinitionProblem] = []
    if isinstance(workflow.derived_from, str) or workflow.derived_from is None:
        return problems
    for index, source in enumerate(workflow.derived_from):
        if "@" not in source:
            continue
        source_path = f"{path}.derived_from.{index}"
        if item_id is not None and source.startswith(f"{item_id}@"):
            problems.append(
                DefinitionProblem(source_path, "A Workflow is not derived from itself.")
            )
            continue
        pinned(source, source_path, ProjectItemKind.WORKFLOW, context, problems)
    return problems
