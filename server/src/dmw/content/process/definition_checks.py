"""Rules across items, checked on every commit that writes a definition (W-12).

- An agent step's placeholders match its prompt's exactly (invariant 2).
- Pinned `VersionRef`s resolve in the same repository to an item of the right kind,
  including items written by the same commit.
- Selector kinds and versions, compaction methods and tool names exist (the catalogue),
  and a structured output has a listed tool that submits it.
- A Workflow's steps resolve to steps; every bound slot exists and accepts the bound
  part's kind; every required slot is bound (invariant 4).

All problems are collected and reported together as `definition_invalid`, each with its
path in the edited content and a message. Pure but for the item lookup it is given.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.process.definition_values import PinnedItemSelector
from dmw.content.process.prompts import PromptContent
from dmw.content.process.selectors import (
    LabelListSelector,
    OntologyTermsSelector,
    SelectorKind,
)
from dmw.content.process.steps import (
    AgentStepDefinition,
    AnnotationsOutput,
    ChangeSetOutput,
    PartKind,
    SelectorSource,
    StepContent,
)
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from pydantic import JsonValue

    from dmw.content.process.catalogue import StepCatalogue
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.selectors import Selector
    from dmw.kernel.ids import ItemId


@dataclass(frozen=True, slots=True)
class DefinitionProblem:
    path: str
    message: str


@dataclass(frozen=True, slots=True)
class ResolvedItem:
    """What a pinned reference resolved to: its kind, and its content if it is a
    definition (`None` for other kinds)."""

    kind: ProjectItemKind
    definition: ProcessContent | None


type ItemResolver = Callable[[VersionRef], ResolvedItem | None]
"""Finds an item version in the repository, or among the files of the commit being made."""


@dataclass(frozen=True, slots=True)
class EditedDefinition:
    """A definition as written by one edit; `edit_index` places it in the request."""

    edit_index: int
    item_id: ItemId
    content: ProcessContent


def require_valid_definitions(
    definitions: Sequence[EditedDefinition], *, resolve: ItemResolver, catalogue: StepCatalogue
) -> None:
    """Return if every definition is valid; otherwise `DEFINITION_INVALID` listing all."""
    problems: list[DefinitionProblem] = []
    for edited in definitions:
        path = f"edits.{edited.edit_index}.content"
        content = edited.content
        if isinstance(content, StepContent) and isinstance(content.definition, AgentStepDefinition):
            problems.extend(
                _agent_step_problems(content.definition, f"{path}.definition", resolve, catalogue)
            )
        elif isinstance(content, WorkflowContent):
            problems.extend(_workflow_problems(content, path, resolve))
    if problems:
        details: list[JsonValue] = [
            {"path": problem.path, "message": problem.message} for problem in problems
        ]
        raise DmwError(
            ErrorCode.DEFINITION_INVALID,
            f"The definitions have {len(problems)} problem(s); see details.problems.",
            details={"problems": details},
        )


def _agent_step_problems(
    step: AgentStepDefinition, path: str, resolve: ItemResolver, catalogue: StepCatalogue
) -> list[DefinitionProblem]:
    problems: list[DefinitionProblem] = []
    prompt = _pinned(step.prompt, f"{path}.prompt", ProjectItemKind.PROMPT, resolve, problems)
    if prompt is not None and isinstance(prompt.definition, PromptContent):
        in_prompt = prompt.definition.template().placeholder_names
        declared = frozenset(step.placeholders)
        problems.extend(
            DefinitionProblem(f"{path}.placeholders", f"The prompt's '{{{name}}}' has no source.")
            for name in sorted(in_prompt - declared)
        )
        problems.extend(
            DefinitionProblem(f"{path}.placeholders.{name}", "The prompt has no such placeholder.")
            for name in sorted(declared - in_prompt)
        )
    for name, source in step.placeholders.items():
        if isinstance(source, SelectorSource):
            problems.extend(
                _selector_problems(
                    source.selector, f"{path}.placeholders.{name}.selector", resolve, catalogue
                )
            )
    problems.extend(_tool_problems(step, path, catalogue))
    compaction = step.context_compaction
    compaction_problems = catalogue.compaction_parameter_problems(
        compaction.method, compaction.version, compaction.parameters, frozenset(step.placeholders)
    )
    if compaction_problems is None:
        problems.append(
            DefinitionProblem(
                f"{path}.context_compaction",
                f"No compaction method '{compaction.method}' version {compaction.version}.",
            )
        )
    else:
        problems.extend(
            DefinitionProblem(f"{path}.context_compaction.parameters", message)
            for message in compaction_problems
        )
    return problems


def _selector_problems(
    selector: Selector, path: str, resolve: ItemResolver, catalogue: StepCatalogue
) -> list[DefinitionProblem]:
    problems: list[DefinitionProblem] = []
    if selector.version not in catalogue.selector_versions(SelectorKind(selector.kind)):
        problems.append(
            DefinitionProblem(
                f"{path}.version", f"No selector '{selector.kind}' version {selector.version}."
            )
        )
    pinned: list[tuple[str, PinnedItemSelector, ProjectItemKind]] = []
    if isinstance(selector, LabelListSelector) and isinstance(
        selector.label_list, PinnedItemSelector
    ):
        pinned.append((f"{path}.label_list", selector.label_list, ProjectItemKind.LABEL_LIST))
    if isinstance(selector, OntologyTermsSelector):
        pinned.extend(
            (f"{path}.modules.{index}", module, ProjectItemKind.ONTOLOGY_MODULE)
            for index, module in enumerate(selector.modules)
            if isinstance(module, PinnedItemSelector)
        )
    for item_path, item_selector, kind in pinned:
        _pinned(item_selector.version, item_path, kind, resolve, problems)
    return problems


def _tool_problems(
    step: AgentStepDefinition, path: str, catalogue: StepCatalogue
) -> list[DefinitionProblem]:
    problems: list[DefinitionProblem] = []
    submitted: set[PartKind] = set()
    for index, name in enumerate(step.tools.dmw):
        tool = catalogue.tool(name)
        if tool is None:
            problems.append(
                DefinitionProblem(f"{path}.tools.dmw.{index}", f"No DMW tool '{name}'.")
            )
        elif tool.submits is not None:
            submitted.add(tool.submits)
    output = step.output
    needed = (
        PartKind.ANNOTATIONS
        if isinstance(output, AnnotationsOutput)
        else PartKind.CHANGE_SET
        if isinstance(output, ChangeSetOutput)
        else None
    )
    if needed is not None and needed not in submitted:
        problems.append(
            DefinitionProblem(
                f"{path}.output", f"No listed DMW tool submits the declared '{needed}' output."
            )
        )
    return problems


def _workflow_problems(
    workflow: WorkflowContent, path: str, resolve: ItemResolver
) -> list[DefinitionProblem]:
    problems: list[DefinitionProblem] = []
    steps_by_key: dict[str, StepContent] = {}
    for index, workflow_step in enumerate(workflow.steps):
        step_path = f"{path}.steps.{index}"
        resolved = _pinned(
            workflow_step.step, f"{step_path}.step", ProjectItemKind.STEP, resolve, problems
        )
        if resolved is None or not isinstance(resolved.definition, StepContent):
            continue
        definition = resolved.definition.definition
        for slot, binding in workflow_step.input_bindings.items():
            slot_path = f"{step_path}.input_bindings.{slot}"
            input_slot = definition.inputs.get(slot)
            if input_slot is None:
                problems.append(DefinitionProblem(slot_path, "The step has no such input."))
                continue
            source = steps_by_key.get(binding.from_step)
            if source is None:
                continue  # its own problem is reported where that step is pinned
            part_kinds = source.definition.output_part_kinds().get(binding.part)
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
            DefinitionProblem(
                f"{step_path}.input_bindings", f"Required input '{slot}' is not bound."
            )
            for slot, input_slot in sorted(definition.inputs.items())
            if input_slot.required and slot not in workflow_step.input_bindings
        )
        steps_by_key[workflow_step.key] = resolved.definition
    return problems


def _pinned(
    reference_text: str,
    path: str,
    expected_kind: ProjectItemKind,
    resolve: ItemResolver,
    problems: list[DefinitionProblem],
) -> ResolvedItem | None:
    resolved = resolve(VersionRef.parse(reference_text))
    if resolved is None:
        problems.append(
            DefinitionProblem(path, "No item version in this repository has this reference.")
        )
        return None
    if resolved.kind is not expected_kind:
        problems.append(
            DefinitionProblem(
                path, f"The reference names a {resolved.kind.value}, not a {expected_kind.value}."
            )
        )
        return None
    return resolved
