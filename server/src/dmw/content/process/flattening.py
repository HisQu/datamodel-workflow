"""Flattening a Workflow version into one sequence of steps (processes.md P-13). Pure but
for the definition reads it is given.

Sub-workflows are replaced by their steps in place; inner keys become
`<outer key>.<inner key>`, recursively. A binding to a sub-workflow's export becomes a
binding to the inner step and part it exports. A step's effective role is `input` when it
or any sub-workflow around it is an input. The plan is a function of the pinned versions
only, so it is the same every time (invariant 6) and nothing new is stored.

Also here: a step's output parts and their kinds (W-6), which need the pinned tool for a
tool step.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Annotated, Final

from pydantic import StringConstraints

from dmw.content.process.steps import StepContent
from dmw.content.process.tool_steps import BuiltinToolRef, ToolStepDefinition
from dmw.content.process.tools import ToolContent
from dmw.content.process.workflows import (
    FORK_POINT_STEP,
    StepUse,
    SubWorkflowUse,
    WorkflowContent,
    WorkflowRole,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from pydantic import JsonValue

    from dmw.content.process.catalogue import StepCatalogue
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.steps import StepDefinition
    from dmw.content.process.tools import ToolInterface
    from dmw.content.process.value_kinds import ValueKind
    from dmw.content.process.workflow_outcomes import OutcomeCondition
    from dmw.content.process.workflows import StepStart

KEY_SEPARATOR: Final = "."
FLAT_STEP_KEY_PATTERN: Final = r"^[a-z][a-z0-9_]{0,62}(\.[a-z][a-z0-9_]{0,62}){0,7}$"
FlatStepKey = Annotated[str, StringConstraints(pattern=FLAT_STEP_KEY_PATTERN)]
"""A step's key in the flattened Workflow, `<outer key>.<inner key>` inside sub-workflows, as
every module that records a step's run names it."""

type DefinitionReader = Callable[[VersionRef], ProcessContent | None]
"""The definition a pinned reference names, or `None` if there is none."""
type PartKinds = Mapping[str, frozenset[ValueKind]]
"""A step's output parts, each with the value kinds it may hold (W-6)."""


@dataclass(frozen=True, slots=True)
class FlatStep:
    key: str
    """`<outer key>.<inner key>` inside sub-workflows."""
    step: VersionRef
    definition: StepDefinition
    role: WorkflowRole
    start: StepStart
    input_bindings: Mapping[str, tuple[str, str]]
    """Input slot → (flat key of an earlier step, its part)."""
    enclosing: tuple[str, ...]
    """The flat keys of the sub-workflow uses around it, outermost first."""


@dataclass(frozen=True, slots=True)
class FlatWorkflow:
    workflow: VersionRef
    steps: tuple[FlatStep, ...]
    exports: Mapping[str, tuple[str, str]]
    """Export name → (flat key, part)."""
    sub_workflows: Mapping[str, VersionRef]
    """Flat key of each sub-workflow use → the Workflow version it runs."""
    outcome_conditions: tuple[OutcomeCondition, ...] | None
    """What a run must show (W-22); each names a top-level step, whose flat key is its own.
    `None`: the Workflow declares none."""

    def step(self, key: str) -> FlatStep | None:
        return next((step for step in self.steps if step.key == key), None)

    def placement(self, step: FlatStep) -> tuple[VersionRef, str]:
        """The Workflow version that places `step` itself, and its key there: this Workflow
        for a top-level step, else the innermost sub-workflow around it (`dmwp:WorkflowStep`)."""
        if not step.enclosing:
            return self.workflow, step.key
        around = step.enclosing[-1]
        return self.sub_workflows[around], step.key.removeprefix(f"{around}{KEY_SEPARATOR}")


def flatten_workflow(
    reference: VersionRef, read: DefinitionReader, *, maximum_depth: int
) -> FlatWorkflow:
    """The pinned tree as one sequence; `DEFINITION_INVALID` if a pin does not resolve, a
    binding names no export, or the tree is deeper than `maximum_depth`."""
    steps: list[FlatStep] = []
    sub_workflows: dict[str, VersionRef] = {}
    workflow = _read_workflow(reference, read)
    exports = _flatten_into(
        workflow,
        read,
        prefix="",
        role=WorkflowRole.MAIN,
        enclosing=(),
        depth=0,
        maximum_depth=maximum_depth,
        steps=steps,
        sub_workflows=sub_workflows,
    )
    return FlatWorkflow(
        workflow=reference,
        steps=tuple(steps),
        exports=MappingProxyType(exports),
        sub_workflows=MappingProxyType(sub_workflows),
        outcome_conditions=workflow.outcome_conditions,
    )


def _read_workflow(reference: VersionRef, read: DefinitionReader) -> WorkflowContent:
    workflow = read(reference)
    if not isinstance(workflow, WorkflowContent):
        msg = f"'{reference}' is no Workflow version."
        raise _invalid(msg)
    return workflow


def _flatten_into(  # noqa: PLR0913 - the recursion's state, passed explicitly
    workflow: WorkflowContent,
    read: DefinitionReader,
    *,
    prefix: str,
    role: WorkflowRole,
    enclosing: tuple[str, ...],
    depth: int,
    maximum_depth: int,
    steps: list[FlatStep],
    sub_workflows: dict[str, VersionRef],
) -> dict[str, tuple[str, str]]:
    produced: dict[str, dict[str, tuple[str, str]] | None] = {}
    """Key at this level → its exports (a sub-workflow) or `None` (a step)."""
    for use in workflow.steps:
        flat_key = f"{prefix}{use.key}"
        use_role = WorkflowRole.INPUT if WorkflowRole.INPUT in {role, use.role} else use.role
        if isinstance(use, SubWorkflowUse):
            if depth + 1 > maximum_depth:
                msg = f"Sub-workflow '{flat_key}' is deeper than {maximum_depth} levels."
                raise _invalid(
                    msg,
                    setting="content.maximum_workflow_depth",
                )
            inner = VersionRef.parse(use.workflow)
            sub_workflows[flat_key] = inner
            produced[use.key] = _flatten_into(
                _read_workflow(inner, read),
                read,
                prefix=f"{flat_key}{KEY_SEPARATOR}",
                role=use_role,
                enclosing=(*enclosing, flat_key),
                depth=depth + 1,
                maximum_depth=maximum_depth,
                steps=steps,
                sub_workflows=sub_workflows,
            )
            continue
        steps.append(
            _flat_step(
                use,
                flat_key=flat_key,
                role=use_role,
                enclosing=enclosing,
                read=read,
                prefix=prefix,
                produced=produced,
            )
        )
        produced[use.key] = None
    return {
        name: _bound(prefix, export.from_step, export.part, produced)
        for name, export in workflow.exports.items()
    }


def _flat_step(  # noqa: PLR0913 - one use and where it sits
    use: StepUse,
    *,
    flat_key: str,
    role: WorkflowRole,
    enclosing: tuple[str, ...],
    read: DefinitionReader,
    prefix: str,
    produced: Mapping[str, dict[str, tuple[str, str]] | None],
) -> FlatStep:
    step_reference = VersionRef.parse(use.step)
    content = read(step_reference)
    if not isinstance(content, StepContent):
        msg = f"'{use.step}' of step '{flat_key}' is no step version."
        raise _invalid(msg)
    return FlatStep(
        key=flat_key,
        step=step_reference,
        definition=content.definition,
        role=role,
        start=use.start,
        input_bindings=MappingProxyType(
            {
                slot: _bound(prefix, binding.from_step, binding.part, produced)
                for slot, binding in use.input_bindings.items()
            }
        ),
        enclosing=enclosing,
    )


def _bound(
    prefix: str,
    from_step: str,
    part: str,
    produced: Mapping[str, dict[str, tuple[str, str]] | None],
) -> tuple[str, str]:
    if from_step == FORK_POINT_STEP:
        return (FORK_POINT_STEP, part)  # one fork point per Thread, inside sub-workflows too
    if from_step not in produced:
        msg = f"'{prefix}{from_step}' is not an earlier step."
        raise _invalid(msg)
    exports = produced[from_step]
    if exports is None:
        return (f"{prefix}{from_step}", part)
    if part not in exports:
        msg = f"Sub-workflow '{prefix}{from_step}' exports no '{part}'."
        raise _invalid(msg)
    return exports[part]


def step_part_kinds(
    definition: StepDefinition, read: DefinitionReader, catalogue: StepCatalogue
) -> PartKinds | None:
    """A step's output parts and the kinds each may hold; `None` if its tool does not
    resolve."""
    if not isinstance(definition, ToolStepDefinition):
        return definition.output_part_kinds()
    interface = tool_interface(definition, read, catalogue)
    if interface is None:
        return None
    return definition.output_part_kinds_for(interface.outputs)


def tool_interface(
    step: ToolStepDefinition, read: DefinitionReader, catalogue: StepCatalogue
) -> ToolInterface | None:
    """The interface of a tool step's tool: a built-in from the catalogue, an item tool
    from its pinned version; `None` if it does not resolve."""
    reference = step.tool_reference
    if isinstance(reference, BuiltinToolRef):
        return catalogue.builtin_tool(reference)
    content = read(reference)
    return content.interface() if isinstance(content, ToolContent) else None


def _invalid(message: str, *, setting: str | None = None) -> DmwError:
    details: dict[str, JsonValue] = {"problems": [{"path": "workflow", "message": message}]}
    if setting is not None:
        details["setting"] = setting
    return DmwError(ErrorCode.DEFINITION_INVALID, message, details=details)
