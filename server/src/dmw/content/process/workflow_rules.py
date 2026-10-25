"""Rules of a Workflow definition, checked with the other cross-item rules
(`definition_rules.py`; W-12, workflows.md invariant 4): its steps and sub-workflows resolve,
every bound slot exists and accepts the bound part's kind, every required slot is bound,
exports name existing parts, and nesting stays within `maximum_workflow_depth`."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.process.definition_context import DefinitionContext, DefinitionProblem, pinned
from dmw.content.process.flattening import flatten_workflow, step_part_kinds
from dmw.content.process.steps import StepContent
from dmw.content.process.workflows import FORK_POINT_STEP, StepUse, SubWorkflowUse, WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from dmw.content.process.value_kinds import ValueKind


def workflow_problems(
    workflow: WorkflowContent, path: str, context: DefinitionContext
) -> list[DefinitionProblem]:
    problems: list[DefinitionProblem] = []
    parts_by_key: dict[str, dict[str, frozenset[ValueKind]]] = {}
    for index, use in enumerate(workflow.steps):
        use_path = f"{path}.steps.{index}"
        if isinstance(use, SubWorkflowUse):
            parts = _sub_workflow_parts(use, f"{use_path}.workflow", context, problems)
            if parts is not None:
                parts_by_key[use.key] = parts
            continue
        parts = _step_use_problems(use, use_path, parts_by_key, context, problems)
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
    return problems


def _step_use_problems(
    use: StepUse,
    use_path: str,
    parts_by_key: dict[str, dict[str, frozenset[ValueKind]]],
    context: DefinitionContext,
    problems: list[DefinitionProblem],
) -> dict[str, frozenset[ValueKind]] | None:
    resolved = pinned(use.step, f"{use_path}.step", ProjectItemKind.STEP, context, problems)
    if resolved is None or not isinstance(resolved.definition, StepContent):
        return None
    definition = resolved.definition.definition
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
    problems.extend(
        DefinitionProblem(f"{use_path}.input_bindings", f"Required input '{slot}' is not bound.")
        for slot, input_slot in sorted(slots.items())
        if input_slot.required and slot not in use.input_bindings
    )
    parts = step_part_kinds(definition, context.read, context.catalogue)
    return dict(parts) if parts is not None else None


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
