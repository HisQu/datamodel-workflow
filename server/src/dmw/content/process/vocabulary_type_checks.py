"""The cross-item rules of `types`, of a Workflow's derivation sources and of `kind_of`
(processes.md P-18, P-16, P-19): each type extends the item's DMW class in the project's
model; each Workflow source is another Workflow's exact version; the general item of
`kind_of` is an exact version of another item of the same kind (a step of the same step
kind), whose own chain of general items does not lead back. That a specific item keeps the
general's inputs and outputs is PS-14's, on the process graph."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.process.definition_context import DefinitionProblem, pinned
from dmw.content.process.definition_files import kind_of_field
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.steps import (
    AgentStepDefinition,
    HumanStepDefinition,
    StepContent,
)
from dmw.content.process.vocabulary_types import STEP_CLASS, WORKFLOW_CLASS, type_problem
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.refs import VersionRef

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
    problems.extend(_kind_of_problems(content, path, context, item_id))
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


def _kind_of_problems(
    content: ProcessContent, path: str, context: DefinitionContext, item_id: ItemId | None
) -> list[DefinitionProblem]:
    general = kind_of_field(content)
    if general is None:
        return []
    owner = f"{path}.definition" if isinstance(content, StepContent) else path
    general_path = f"{owner}.kind_of"
    reference = VersionRef.parse(general)
    if reference.item_id == item_id:
        return [DefinitionProblem(general_path, "An item is not a more specific kind of itself.")]
    problems: list[DefinitionProblem] = []
    resolved = pinned(general, general_path, content.item_kind, context, problems)
    if resolved is None or resolved.definition is None:
        return problems
    if isinstance(content, StepContent) and isinstance(resolved.definition, StepContent):
        own, other = _kind_class(content.definition), _kind_class(resolved.definition.definition)
        if own != other:
            problems.append(
                DefinitionProblem(
                    general_path,
                    f"The general step is a dmwp:{other}; a kind of it is one too, not a "
                    f"dmwp:{own}.",
                )
            )
    if item_id is not None and _leads_back(resolved.definition, item_id, context):
        problems.append(
            DefinitionProblem(
                general_path,
                "The general item is, through its own general items, a kind of this item.",
            )
        )
    return problems


def _leads_back(general: ProcessContent, item_id: ItemId, context: DefinitionContext) -> bool:
    """Whether the chain of general items above `general` reaches `item_id`. Each item is
    visited once, so a cycle elsewhere in the chain ends the walk."""
    seen: set[ItemId] = set()
    current: ProcessContent | None = general
    while current is not None and (text := kind_of_field(current)) is not None:
        reference = VersionRef.parse(text)
        if reference.item_id == item_id:
            return True
        if reference.item_id in seen:
            return False
        seen.add(reference.item_id)
        current = context.read(reference)
    return False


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
