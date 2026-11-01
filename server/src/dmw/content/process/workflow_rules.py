"""Rules of a Workflow definition, checked with the other cross-item rules
(`definition_rules.py`; W-12, workflows.md invariant 4): its steps and sub-workflows resolve,
every bound slot exists and accepts the bound part's kind, every required slot is bound or
asked of a person, exports name existing parts, nesting stays within
`maximum_workflow_depth`, the reviews of an annotation result proposed to content form
one chain (threads.md, As built: fork continuation and reruns), and each outcome condition
reads a part of the kind it tests (W-22).

A required slot nothing binds is given by a person when the Workflow declares an input for it
(`declared_inputs`, destination `<step key>.<slot>`): its step asks for it when it is due, and
a step waiting for it asks too. An undeclared one is refused (W-7 as amended, option B,
accepted by Johannes, 27 Oct)."""

from __future__ import annotations

from enum import StrEnum
from typing import Final

from dmw.content.process.declarations.fitting import ValueSource, default_of
from dmw.content.process.declarations.model import DESTINATION_SEPARATOR
from dmw.content.process.declarations.step_declarations import value_inputs
from dmw.content.process.definition_context import DefinitionContext, DefinitionProblem, pinned
from dmw.content.process.flattening import flatten_workflow, step_part_kinds
from dmw.content.process.step_responses import ChoiceResponse, ReviewOutputResponse
from dmw.content.process.steps import (
    AgentStepDefinition,
    AnnotationDestination,
    AnnotationsOutput,
    HumanStepDefinition,
    OutputPartName,
    StepContent,
    StepDefinition,
)
from dmw.content.process.talk_steps import TalkStepDefinition
from dmw.content.process.value_kinds import ValueKind
from dmw.content.process.workflow_outcomes import ChoiceMade
from dmw.content.process.workflows import FORK_POINT_STEP, StepUse, SubWorkflowUse, WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import VersionRef


def workflow_problems(
    workflow: WorkflowContent, path: str, context: DefinitionContext
) -> list[DefinitionProblem]:
    problems: list[DefinitionProblem] = []
    parts_by_key: dict[str, dict[str, frozenset[ValueKind]]] = {}
    definitions: list[tuple[StepUse, str, StepDefinition]] = []
    exposed = frozenset(declaration.destination for declaration in workflow.declared_inputs or ())
    for index, use in enumerate(workflow.steps):
        use_path = f"{path}.steps.{index}"
        if isinstance(use, SubWorkflowUse):
            parts = _sub_workflow_parts(use, f"{use_path}.workflow", context, problems)
            if parts is not None:
                parts_by_key[use.key] = parts
            continue
        resolved = _step_use_problems(use, use_path, parts_by_key, context, problems)
        if resolved is None:
            continue
        definition, parts = resolved
        problems.extend(
            DefinitionProblem(
                f"{use_path}.input_bindings", f"Required input '{slot}' is not bound."
            )
            for slot in _unfilled_required_slots(use, definition, exposed)
        )
        definitions.append((use, use_path, definition))
        if parts is not None:
            parts_by_key[use.key] = parts
    for name, export in workflow.exports.items():
        exported = parts_by_key.get(export.from_step)
        if exported is not None and export.part not in exported:
            problems.append(
                DefinitionProblem(
                    f"{path}.exports.{name}.part",
                    f"Step '{export.from_step}' has no part '{export.part}'.",
                )
            )
    problems.extend(_review_branch_problems(definitions))
    problems.extend(_outcome_problems(workflow, path, parts_by_key, definitions))
    return problems


_CONDITION_KINDS: Final = {
    "check_passes": ValueKind.CHECK_REPORT,
    "change_set_merged": ValueKind.CHANGE_SET,
}


def _outcome_problems(
    workflow: WorkflowContent,
    path: str,
    parts_by_key: dict[str, dict[str, frozenset[ValueKind]]],
    definitions: list[tuple[StepUse, str, StepDefinition]],
) -> list[DefinitionProblem]:
    """Each outcome condition reads a part of the kind it tests (W-22): a check report, a
    change set, or a person step's choice among its options."""
    problems: list[DefinitionProblem] = []
    by_key = {use.key: definition for use, _path, definition in definitions}
    for index, condition in enumerate(workflow.outcome_conditions or ()):
        parts = parts_by_key.get(condition.step)
        if parts is None:
            continue  # its own problem is reported where that step is pinned
        condition_path = f"{path}.outcome_conditions.{index}"
        if isinstance(condition, ChoiceMade):
            # Only a choice response lists its options; the fixed ones of a decision are
            # its owner's (module D's accept or reject, module B's review decisions).
            definition = by_key.get(condition.step)
            response = definition.response if isinstance(definition, HumanStepDefinition) else None
            options = (
                {option.key for option in response.options}
                if isinstance(response, ChoiceResponse)
                else set()
            )
            if ValueKind.CHOICE not in parts.get(OutputPartName.CHOICE, frozenset()):
                problems.append(
                    DefinitionProblem(condition_path, f"Step '{condition.step}' asks no choice.")
                )
            elif options and condition.choice not in options:
                problems.append(
                    DefinitionProblem(
                        f"{condition_path}.choice",
                        f"Step '{condition.step}' offers no choice '{condition.choice}'.",
                    )
                )
            continue
        if _CONDITION_KINDS[condition.kind] not in parts.get(condition.part, frozenset()):
            problems.append(
                DefinitionProblem(
                    f"{condition_path}.part",
                    f"Step '{condition.step}' has no {_CONDITION_KINDS[condition.kind].value} "
                    f"part '{condition.part}'.",
                )
            )
    return problems


def _review_branch_problems(
    definitions: list[tuple[StepUse, str, StepDefinition]],
) -> list[DefinitionProblem]:
    """An agent step's annotations proposed to content are proposed by the last review of
    the chain over its `result`: each review bound to the one before's `result`. Two
    reviews of the same result branch the chain, and no rule says which branch proposes,
    so the definition is refused until one is agreed (Sol review, design limit 2; built
    provisionally, awaiting acceptance)."""
    reviewers: dict[tuple[str, str], list[tuple[str, str]]] = {}
    proposing: list[str] = []
    for use, use_path, definition in definitions:
        if (
            isinstance(definition, AgentStepDefinition)
            and isinstance(definition.output, AnnotationsOutput)
            and definition.output.destination is AnnotationDestination.CONTENT_CHANGE_SET
        ):
            proposing.append(use.key)
        if isinstance(definition, HumanStepDefinition) and isinstance(
            definition.response, ReviewOutputResponse
        ):
            bound = use.input_bindings.get(definition.response.input)
            if bound is not None:
                reviewers.setdefault((bound.from_step, bound.part), []).append(
                    (use.key, f"{use_path}.input_bindings.{definition.response.input}")
                )
    problems: list[DefinitionProblem] = []
    for agent in proposing:
        reviewed = agent
        # A binding names an earlier step only, so the walk ends.
        while chain := reviewers.get((reviewed, "result")):
            if len(chain) > 1:
                first, (second, second_path) = chain[0][0], chain[1]
                problems.append(
                    DefinitionProblem(
                        second_path,
                        f"Steps '{first}' and '{second}' both review the result of "
                        f"'{reviewed}', whose annotations are proposed to project content. "
                        "Its reviews must form one chain, each reviewing the one before.",
                    )
                )
                break
            reviewed = chain[0][0]
    return problems


def _step_use_problems(
    use: StepUse,
    use_path: str,
    parts_by_key: dict[str, dict[str, frozenset[ValueKind]]],
    context: DefinitionContext,
    problems: list[DefinitionProblem],
) -> tuple[StepDefinition, dict[str, frozenset[ValueKind]] | None] | None:
    """The step's definition and the kinds of its parts, once its pin resolves."""
    resolved = pinned(use.step, f"{use_path}.step", ProjectItemKind.STEP, context, problems)
    if resolved is None or not isinstance(resolved.definition, StepContent):
        return None
    definition = resolved.definition.definition
    if isinstance(definition, TalkStepDefinition):
        problems.append(
            DefinitionProblem(
                f"{use_path}.step",
                "A talk step is offered by a review step (its response's 'talk'), not placed "
                "in a Workflow.",
            )
        )
        return None
    slots = definition.slots()
    for slot, binding in use.input_bindings.items():
        slot_path = f"{use_path}.input_bindings.{slot}"
        input_slot = slots.get(slot)
        if input_slot is None:
            problems.append(DefinitionProblem(slot_path, "The step has no such input."))
            continue
        if binding.from_step == FORK_POINT_STEP:
            continue  # what the fork point holds is known only when a Thread is forked
        source_parts = parts_by_key.get(binding.from_step)
        if source_parts is None:
            continue  # its own problem is reported where that step is pinned
        part_kinds = source_parts.get(binding.part)
        if part_kinds is None:
            problems.append(
                DefinitionProblem(
                    f"{slot_path}.part",
                    f"Step '{binding.from_step}' has no output part '{binding.part}'.",
                )
            )
        elif part_kinds.isdisjoint(input_slot.accepts):
            problems.append(
                DefinitionProblem(
                    f"{slot_path}.part",
                    f"The input accepts none of the kinds of part '{binding.part}'.",
                )
            )
    parts = step_part_kinds(definition, context.read, context.catalogue)
    return definition, (dict(parts) if parts is not None else None)


class InputFill(StrEnum):
    """What fills a step use's input slot in its Workflow, before anything runs: what the
    editor's ports say (F102 CP-04)."""

    STEP_OUTPUT = "step_output"
    FORK_POINT = "fork_point"
    WORKFLOW_INPUT = "workflow_input"
    DEFAULT = "default"
    MISSING = "missing"


def slot_fills(
    use: StepUse, definition: StepDefinition, exposed: frozenset[str]
) -> dict[str, InputFill]:
    """What fills each slot of a step use; `exposed` holds the Workflow inputs'
    destinations. A binding fills its slot, an earlier step's part or the fork point's; a
    declared input fills it as a binding does, and each run gives the value; a default fills
    a slot that takes a value, as the planner reads one (`default_of`, WD-1+3 D-7). A slot
    only a ranking reads takes an entry, so no default fills it."""
    takes_values = value_inputs(definition)
    defaulted = frozenset(
        declaration.name
        for declaration in definition.declared_inputs or ()
        if declaration.name in takes_values
        and default_of(None, declaration.default)[0] is not ValueSource.MISSING
    )

    def fill(slot: str) -> InputFill:
        binding = use.input_bindings.get(slot)
        if binding is not None:
            fork = binding.from_step == FORK_POINT_STEP
            return InputFill.FORK_POINT if fork else InputFill.STEP_OUTPUT
        if f"{use.key}{DESTINATION_SEPARATOR}{slot}" in exposed:
            return InputFill.WORKFLOW_INPUT
        return InputFill.DEFAULT if slot in defaulted else InputFill.MISSING

    return {slot: fill(slot) for slot in sorted(definition.slots())}


def _unfilled_required_slots(
    use: StepUse, definition: StepDefinition, exposed: frozenset[str]
) -> list[str]:
    """The required slots of a step use that nothing fills (`slot_fills`)."""
    slots = definition.slots()
    return [
        slot
        for slot, fill in slot_fills(use, definition, exposed).items()
        if fill is InputFill.MISSING and slots[slot].required
    ]


def _sub_workflow_parts(
    use: SubWorkflowUse, path: str, context: DefinitionContext, problems: list[DefinitionProblem]
) -> dict[str, frozenset[ValueKind]] | None:
    """The kinds of a sub-workflow's exports, by flattening it (one level less deep)."""
    resolved = pinned(use.workflow, path, ProjectItemKind.WORKFLOW, context, problems)
    if resolved is None:
        return None
    if context.maximum_workflow_depth < 1:
        problems.append(
            DefinitionProblem(
                path, "Sub-workflows nest deeper than content.maximum_workflow_depth allows."
            )
        )
        return None
    try:
        flat = flatten_workflow(
            VersionRef.parse(use.workflow),
            context.read,
            maximum_depth=context.maximum_workflow_depth - 1,
        )
    except DmwError as error:
        problems.append(DefinitionProblem(path, error.message))
        return None
    parts: dict[str, frozenset[ValueKind]] = {}
    for name, (flat_key, part) in flat.exports.items():
        step = flat.step(flat_key)
        step_parts = (
            step_part_kinds(step.definition, context.read, context.catalogue)
            if step is not None
            else None
        )
        if step_parts is not None and part in step_parts:
            parts[name] = step_parts[part]
    return parts
