"""The cross-item rules of `types`, of derivation sources and of `kind_of`
(processes.md P-18, P-16, P-19): each type extends the item's DMW class in the project's
model; each source of a Workflow or a step is another item's exact version of the same
kind; the general item of `kind_of` is an exact version of another item of the same kind (a
step of the same step kind). The hierarchy of items is the graph's, from each item's current
version, so that a kind keeps the general item's inputs and outputs and that no two items are
kinds of each other is PS-14's, on the process graph."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.process.definition_context import DefinitionProblem, pinned
from dmw.content.process.definition_files import kind_of_field
from dmw.content.process.graph.item_classes import STEP_KIND_CLASSES
from dmw.content.process.graph.vocabulary import PROCESS_NAMESPACE
from dmw.content.process.steps import StepContent
from dmw.content.process.vocabulary_types import STEP_CLASS, WORKFLOW_CLASS, type_problem
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from dmw.content.process.definition_context import DefinitionContext
    from dmw.content.process.definition_files import ProcessContent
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
            accepted = {STEP_CLASS, STEP_KIND_CLASSES[definition.kind].value}
            problems.extend(
                _type_problems(definition.types, f"{path}.definition", accepted, context)
            )
            problems.extend(
                _source_problems(
                    definition.derived_from or (),
                    f"{path}.definition.derived_from",
                    ProjectItemKind.STEP,
                    context,
                    item_id,
                )
            )
        case _:
            pass
    problems.extend(_kind_of_problems(content, path, context, item_id))
    return problems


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
        own = STEP_KIND_CLASSES[content.definition.kind]
        other = STEP_KIND_CLASSES[resolved.definition.definition.kind]
        if own != other:
            own_name = own.value.removeprefix(PROCESS_NAMESPACE)
            other_name = other.value.removeprefix(PROCESS_NAMESPACE)
            problems.append(
                DefinitionProblem(
                    general_path,
                    f"The general step is a dmwp:{other_name}; a kind of it is one too, not a "
                    f"dmwp:{own_name}.",
                )
            )
    return problems


def _derivation_problems(
    workflow: WorkflowContent, path: str, context: DefinitionContext, item_id: ItemId | None
) -> list[DefinitionProblem]:
    if isinstance(workflow.derived_from, str) or workflow.derived_from is None:
        return []
    return _source_problems(
        workflow.derived_from, f"{path}.derived_from", ProjectItemKind.WORKFLOW, context, item_id
    )


def _source_problems(
    sources: tuple[str, ...],
    path: str,
    kind: ProjectItemKind,
    context: DefinitionContext,
    item_id: ItemId | None,
) -> list[DefinitionProblem]:
    """Each exact source another item's version of the same kind (P-16); Thread entries a
    Workflow lists are checked where they are read."""
    problems: list[DefinitionProblem] = []
    for index, source in enumerate(sources):
        if "@" not in source:
            continue
        source_path = f"{path}.{index}"
        if item_id is not None and source.startswith(f"{item_id}@"):
            named = "A Workflow" if kind is ProjectItemKind.WORKFLOW else "A step"
            problems.append(DefinitionProblem(source_path, f"{named} is not derived from itself."))
            continue
        pinned(source, source_path, kind, context, problems)
    return problems
