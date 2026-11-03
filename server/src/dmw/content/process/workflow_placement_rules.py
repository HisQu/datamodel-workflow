"""The structural rules of each placement of a Workflow, abstract or not (ADR-0043 D4, B-1
to B-3): a step use's pin is a step, never a talk
step, and its own wires name inputs it has; a sub-workflow use's pin is a Workflow within the
nesting limit, and it binds only abstract steps the nested version places and every required
one, each with a version of an accepted class that is no talk step and leaves nothing
abstract itself; an abstract step accepts only classes of step or Workflow definitions."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.process.declarations.fitting import definition_fits
from dmw.content.process.definition_context import (
    DefinitionProblem,
    ResolvedItem,
    pinned,
    unresolved_message,
)
from dmw.content.process.steps import StepContent
from dmw.content.process.talk_steps import TalkStepDefinition
from dmw.content.process.vocabulary_types import STEP_CLASS, WORKFLOW_CLASS
from dmw.content.process.workflows import (
    AbstractStepUse,
    StepUse,
    SubWorkflowUse,
    WorkflowContent,
)
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.process.definition_context import DefinitionContext
    from dmw.content.process.workflows import DefinitionBinding


def placements_resolve(
    workflow: WorkflowContent,
    path: str,
    context: DefinitionContext,
    problems: list[DefinitionProblem],
) -> bool:
    """The structural rules of each placement; whether every pin resolves to its kind. The
    type model is read only by a placement that needs it, as the context reads it when first
    needed: a Workflow of step uses reports an unreadable library at each reference."""
    resolved = True
    for index, use in enumerate(workflow.steps):
        use_path = f"{path}.steps.{index}"
        match use:
            case StepUse():
                resolved &= _step_use_problems(use, use_path, context, problems)
            case SubWorkflowUse():
                resolved &= _sub_workflow_use_problems(
                    use, use_path, context, context.types(), problems
                )
            case AbstractStepUse():
                types = context.types()
                problems.extend(
                    DefinitionProblem(
                        f"{use_path}.accepts.{position}",
                        f"'{accepted}' is no class of step or Workflow definitions.",
                    )
                    for position, accepted in enumerate(use.accepts)
                    if not (
                        types.is_a(accepted, STEP_CLASS) or types.is_a(accepted, WORKFLOW_CLASS)
                    )
                )
    return resolved


def _step_use_problems(
    use: StepUse, use_path: str, context: DefinitionContext, problems: list[DefinitionProblem]
) -> bool:
    resolved = pinned(use.step, f"{use_path}.step", ProjectItemKind.STEP, context, problems)
    if resolved is None or not isinstance(resolved.definition, StepContent):
        return False
    definition = resolved.definition.definition
    if isinstance(definition, TalkStepDefinition):
        problems.append(DefinitionProblem(f"{use_path}.step", _TALK_PLACED))
        return True
    slots = definition.slots()
    problems.extend(
        DefinitionProblem(f"{use_path}.input_bindings.{slot}", "The step has no such input.")
        for slot in use.input_bindings
        if slot not in slots
    )
    return True


_TALK_PLACED: Final = (
    "A talk step is offered by a review step (its response's 'talk'), not placed in a Workflow."
)


def _sub_workflow_use_problems(
    use: SubWorkflowUse,
    use_path: str,
    context: DefinitionContext,
    types: TypeModel,
    problems: list[DefinitionProblem],
) -> bool:
    """The nested version resolves, and its abstract steps are bound as B-1 to B-3 say."""
    resolved = pinned(
        use.workflow, f"{use_path}.workflow", ProjectItemKind.WORKFLOW, context, problems
    )
    if resolved is None or not isinstance(resolved.definition, WorkflowContent):
        return False
    if context.maximum_workflow_depth < 1:
        problems.append(
            DefinitionProblem(
                f"{use_path}.workflow",
                "Sub-workflows nest deeper than content.maximum_workflow_depth allows.",
            )
        )
        return False
    child = resolved.definition
    abstract = {step.key: step for step in child.steps if isinstance(step, AbstractStepUse)}
    bound = use.definitions or {}
    all_resolve = True
    for key, binding in bound.items():
        placed = abstract.get(key)
        if placed is None:
            problems.append(
                DefinitionProblem(
                    f"{use_path}.definitions.{key}",
                    f"'{child.name}' places no abstract step '{key}'.",
                )
            )
            continue
        all_resolve &= _binding_problems(
            binding,
            placed,
            f"{use_path}.definitions.{key}",
            context,
            types=types,
            problems=problems,
        )
    problems.extend(
        DefinitionProblem(
            f"{use_path}.definitions", f"Abstract step '{key}' of '{child.name}' is not bound."
        )
        for key, step in abstract.items()
        if step.required and key not in bound
    )
    return all_resolve


def _binding_problems(  # noqa: PLR0913 - one binding and what it is checked against
    binding: DefinitionBinding,
    placed: AbstractStepUse,
    binding_path: str,
    context: DefinitionContext,
    *,
    types: TypeModel,
    problems: list[DefinitionProblem],
) -> bool:
    """B-2 and B-3: the bound version resolves to a step or a Workflow of an accepted class,
    is no talk step, and leaves nothing abstract."""
    at = f"{binding_path}.definition"
    found = context.resolve(VersionRef.parse(binding.definition))
    if not isinstance(found, ResolvedItem):
        problems.append(DefinitionProblem(at, unresolved_message(found)))
        return False
    content = found.definition
    if not isinstance(content, StepContent | WorkflowContent):
        problems.append(
            DefinitionProblem(
                at, f"The reference names a {found.kind.value}, not a step or Workflow."
            )
        )
        return False
    if isinstance(content, StepContent) and isinstance(content.definition, TalkStepDefinition):
        problems.append(DefinitionProblem(at, _TALK_PLACED))
    elif isinstance(content, WorkflowContent) and content.is_abstract:
        problems.append(
            DefinitionProblem(at, f"'{content.name}' leaves a required step abstract itself.")
        )
    elif not definition_fits(content, placed.accepts, types):
        accepted = ", ".join(placed.accepts)
        problems.append(
            DefinitionProblem(at, f"'{placed.key}' accepts only definitions of: {accepted}.")
        )
    return True
