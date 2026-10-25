"""Rules across items, checked on every commit that writes a definition and by
`validate_definition` (W-12, processes.md P-2, P-5, P-8, P-12, P-13).

- An agent step's placeholders match its prompt's exactly (invariant 2); its skills pin
  skills, its item tools pin tools, its requirements name known capabilities.
- A tool step's tool resolves (an item tool version or a built-in); its inputs are the
  tool's, each fed by a selector that renders an accepted value or a slot whose kinds the
  input accepts; its parameters fit their declarations; what it proposes is an output the
  tool has, and content annotations are always proposed (Q-43).
- Pinned `VersionRef`s resolve in the same repository to an item of the right kind,
  including items written by the same commit.
- Selector kinds and versions, compaction methods and tool names exist (the catalogue),
  and a structured output has a listed tool that submits it.
- A Workflow's steps and sub-workflows resolve; every bound slot exists and accepts the
  bound part's kind; every required slot is bound (invariant 4); exports name existing
  parts; nesting stays within `maximum_workflow_depth`.
- A skill's bundled tools pin tools and its bundled artifacts resolve to artifacts.

All problems are collected and reported together as `definition_invalid`, each with its
path in the edited content and a message. Pure but for the item lookups it is given.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.bindings import project_bindings_of
from dmw.content.process.capability_overrides import (
    CapabilityOverridesContent,
    override_problems,
)
from dmw.content.process.definition_context import (
    DefinitionContext,
    DefinitionProblem,
    ResolvedItem,
    pinned,
    requirement_path_problems,
)
from dmw.content.process.definition_files import lifecycle_field
from dmw.content.process.definition_values import FloatingItemSelector, PinnedItemSelector
from dmw.content.process.flattening import flatten_workflow, step_part_kinds
from dmw.content.process.lifecycle import lifecycle_of, lifecycle_transition_problem
from dmw.content.process.prompts import PromptContent
from dmw.content.process.selectors import (
    FewShotExamplesSelector,
    ItemValueSelector,
    LabelListSelector,
    OntologyTermsSelector,
    PinnedExamples,
    RankedExamples,
    SelectorKind,
    SourceScopeSelector,
)
from dmw.content.process.skills import BundledTool, SkillContent
from dmw.content.process.step_inputs import SelectorSource
from dmw.content.process.steps import (
    AgentStepDefinition,
    AnnotationsOutput,
    ChangeSetOutput,
    InstanceDataOutput,
    StepContent,
)
from dmw.content.process.tool_step_checks import tool_step_problems
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.process.value_kinds import ValueKind
from dmw.content.process.vocabulary_type_checks import vocabulary_problems
from dmw.content.process.workflows import (
    FORK_POINT_STEP,
    StepUse,
    SubWorkflowUse,
    WorkflowContent,
)
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.content.process.catalogue import StepCatalogue
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.definition_values import ItemSelector
    from dmw.content.process.selectors import Selector

__all__ = [
    "DefinitionContext",
    "DefinitionProblem",
    "EditedDefinition",
    "ResolvedItem",
    "definition_problems",
    "invalid_definitions",
    "require_valid_definitions",
]


@dataclass(frozen=True, slots=True)
class EditedDefinition:
    """A definition as written by one edit; `edit_index` places it in the request."""

    edit_index: int
    item_id: ItemId
    content: ProcessContent
    previous: ProcessContent | None = None
    """The version the edit replaces; `None` for a new item. Its lifecycle is the one the
    edit's must follow from (PG-6)."""


def require_valid_definitions(
    definitions: Sequence[EditedDefinition], context: DefinitionContext
) -> None:
    """Return if every definition is valid; otherwise `DEFINITION_INVALID` listing all."""
    problems = [
        problem
        for edited in definitions
        for problem in (
            *definition_problems(
                edited.content,
                f"edits.{edited.edit_index}.content",
                context,
                item_id=edited.item_id,
            ),
            *_lifecycle_problems(edited),
        )
    ]
    if problems:
        raise invalid_definitions(problems)


def _lifecycle_problems(edited: EditedDefinition) -> list[DefinitionProblem]:
    """A lifecycle edit is a transition of the state machine (PG-6); refused at commit."""
    previous = None if edited.previous is None else lifecycle_of(lifecycle_field(edited.previous))
    message = lifecycle_transition_problem(previous, lifecycle_field(edited.content))
    path = f"edits.{edited.edit_index}.content"
    if isinstance(edited.content, StepContent):
        path = f"{path}.definition"
    return [] if message is None else [DefinitionProblem(f"{path}.lifecycle", message)]


def invalid_definitions(problems: Sequence[DefinitionProblem]) -> DmwError:
    details: list[JsonValue] = [
        {"path": problem.path, "message": problem.message} for problem in problems
    ]
    return DmwError(
        ErrorCode.DEFINITION_INVALID,
        f"The definitions have {len(problems)} problem(s); see details.problems.",
        details={"problems": details},
    )


def definition_problems(
    content: ProcessContent,
    path: str,
    context: DefinitionContext,
    *,
    item_id: ItemId | None = None,
) -> list[DefinitionProblem]:
    """Every cross-item problem of one definition at `path`; `item_id` is the item's own,
    where it is known (a Workflow is not derived from itself)."""
    return [
        *_kind_problems(content, path, context),
        *vocabulary_problems(content, path, context, item_id),
    ]


def _kind_problems(
    content: ProcessContent, path: str, context: DefinitionContext
) -> list[DefinitionProblem]:
    match content:
        case StepContent(definition=AgentStepDefinition() as agent):
            return _agent_step_problems(agent, f"{path}.definition", context)
        case StepContent(definition=ToolStepDefinition() as tool):
            return tool_step_problems(
                tool,
                f"{path}.definition",
                context,
                lambda selector, selector_path: _selector_problems(
                    selector, selector_path, context
                ),
            )
        case WorkflowContent():
            return _workflow_problems(content, path, context)
        case SkillContent():
            return _skill_problems(content, path, context)
        case CapabilityOverridesContent():
            return [
                DefinitionProblem(f"{path}.entries[{index}]", message)
                for index, message in override_problems(content, context.vocabulary)
            ]
        case _:
            return _bindings_problems(content, path, context)


def _agent_step_problems(
    step: AgentStepDefinition, path: str, context: DefinitionContext
) -> list[DefinitionProblem]:
    problems: list[DefinitionProblem] = []
    prompt = pinned(step.prompt, f"{path}.prompt", ProjectItemKind.PROMPT, context, problems)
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
            selector_path = f"{path}.placeholders.{name}.selector"
            if isinstance(source.selector, SourceScopeSelector):
                problems.append(
                    DefinitionProblem(
                        selector_path,
                        "A source scope is a tool input, not an agent prompt placeholder.",
                    )
                )
            problems.extend(_selector_problems(source.selector, selector_path, context))
            problems.extend(_ranking_problems(source.selector, selector_path, step))
    for index, use in enumerate(step.skills):
        pinned(use.skill, f"{path}.skills.{index}.skill", ProjectItemKind.SKILL, context, problems)
    for index, tool in enumerate(step.tools.item_tools):
        pinned(tool, f"{path}.tools.item_tools.{index}", ProjectItemKind.TOOL, context, problems)
    problems.extend(_dmw_tool_problems(step, path, context.catalogue))
    problems.extend(requirement_path_problems(step.requirements, f"{path}.requirements", context))
    compaction = step.context_compaction
    compaction_problems = context.catalogue.compaction_parameter_problems(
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
    selector: Selector, path: str, context: DefinitionContext
) -> list[DefinitionProblem]:
    problems: list[DefinitionProblem] = []
    if selector.version not in context.catalogue.selector_versions(SelectorKind(selector.kind)):
        problems.append(
            DefinitionProblem(
                f"{path}.version", f"No selector '{selector.kind}' version {selector.version}."
            )
        )
    named: list[tuple[str, ItemSelector, ProjectItemKind | None]] = []
    if isinstance(selector, LabelListSelector):
        named.append((f"{path}.label_list", selector.label_list, ProjectItemKind.LABEL_LIST))
    elif isinstance(selector, ItemValueSelector):
        named.append((f"{path}.item", selector.item, None))
    elif isinstance(selector, OntologyTermsSelector):
        named.extend(
            (f"{path}.modules.{index}", module, ProjectItemKind.ONTOLOGY_MODULE)
            for index, module in enumerate(selector.modules)
        )
        if selector.annotation_properties_from is not None:
            named.append(
                (
                    f"{path}.annotation_properties_from",
                    selector.annotation_properties_from,
                    ProjectItemKind.ARTIFACT,
                )
            )
    elif isinstance(selector, FewShotExamplesSelector) and isinstance(
        selector.examples, PinnedExamples
    ):
        named.extend(
            (f"{path}.examples.items.{index}", item, ProjectItemKind.FEW_SHOT_EXAMPLE)
            for index, item in enumerate(selector.examples.items)
        )
    for item_path, item_selector, kind in named:
        if isinstance(item_selector, PinnedItemSelector):
            resolved = context.resolve(item_selector.reference)
            if resolved is None:
                problems.append(
                    DefinitionProblem(
                        item_path, "No item version in this repository has this reference."
                    )
                )
            elif kind is not None and resolved.kind is not kind:
                problems.append(
                    DefinitionProblem(
                        item_path,
                        f"The reference names a {resolved.kind.value}, not a {kind.value}.",
                    )
                )
    return problems


def _ranking_problems(
    selector: Selector, path: str, step: AgentStepDefinition
) -> list[DefinitionProblem]:
    """A ranked few-shot source names an input slot of the step that takes `item_refs`."""
    if not isinstance(selector, FewShotExamplesSelector) or not isinstance(
        selector.examples, RankedExamples
    ):
        return []
    slot = step.inputs.get(selector.examples.input)
    if slot is None:
        return [DefinitionProblem(f"{path}.examples.input", "The step has no such input.")]
    if tuple(slot.accepts) != (ValueKind.ITEM_REFS,):
        return [
            DefinitionProblem(
                f"{path}.examples.input", "The ranking's input must accept 'item_refs' only."
            )
        ]
    return []


def _dmw_tool_problems(
    step: AgentStepDefinition, path: str, catalogue: StepCatalogue
) -> list[DefinitionProblem]:
    problems: list[DefinitionProblem] = []
    submitted: set[ValueKind] = set()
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
        ValueKind.ANNOTATIONS
        if isinstance(output, AnnotationsOutput)
        else ValueKind.INSTANCE_DATA
        if isinstance(output, InstanceDataOutput)
        else ValueKind.CHANGE_SET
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
    use: SubWorkflowUse,
    path: str,
    context: DefinitionContext,
    problems: list[DefinitionProblem],
) -> dict[str, frozenset[ValueKind]] | None:
    """The kinds of a sub-workflow's exports, by flattening it (one level less deep)."""
    resolved = pinned(use.workflow, path, ProjectItemKind.WORKFLOW, context, problems)
    if resolved is None:
        return None
    if context.maximum_workflow_depth < 1:
        problems.append(
            DefinitionProblem(
                path,
                "Sub-workflows nest deeper than content.maximum_workflow_depth allows.",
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


def _bindings_problems(
    content: ProcessContent, path: str, context: DefinitionContext
) -> list[DefinitionProblem]:
    """A bindings artifact's roles each name an item of the project (PG-5); library pins
    are checked where other projects' content is read (`require_valid_pins`)."""
    bindings = project_bindings_of(content) if isinstance(content, ArtifactContent) else None
    if bindings is None:
        return []
    return [
        DefinitionProblem(f"{path}.content.roles.{role}", "No item of the project has this ID.")
        for role, target in sorted(bindings.roles.items())
        if not any(context.item_exists(kind, ItemId.parse(target)) for kind in ProjectItemKind)
    ]


def _skill_problems(
    skill: SkillContent, path: str, context: DefinitionContext
) -> list[DefinitionProblem]:
    problems: list[DefinitionProblem] = []
    for index, bundled in enumerate(skill.files):
        file_path = f"{path}.files.{index}"
        if isinstance(bundled, BundledTool):
            pinned(bundled.tool, f"{file_path}.tool", ProjectItemKind.TOOL, context, problems)
            continue
        artifact = bundled.artifact
        if isinstance(artifact, PinnedItemSelector):
            pinned(
                artifact.version,
                f"{file_path}.artifact.version",
                ProjectItemKind.ARTIFACT,
                context,
                problems,
            )
        elif isinstance(artifact, FloatingItemSelector) and context.floating_target_missing(
            ProjectItemKind.ARTIFACT, artifact.item_id
        ):
            problems.append(
                DefinitionProblem(f"{file_path}.artifact.item", "No artifact has this item ID.")
            )
    return problems
