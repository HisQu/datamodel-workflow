"""A Workflow version's exposed inputs and its outputs: declared, or derived on read
(ADR-0032 D3).

A Workflow that stores `declared_inputs` exposes them as stored. Its outputs are always its
exports, each with the kind of the step output it names.

A Workflow without them, every version written before ADR-0032, gets its inputs derived
conservatively from its flattened steps, never from unconnected graph ports (R-2a):

- **Bindings.** What a step reads of the Thread's bindings: its subject, corpus or source
  version. Bindings are fixed when a Thread starts, so a binding any step requires is
  required from the start; its destination is the first step that reads it. Where steps
  read the subject differently, the Workflow takes the types all of them take, many
  only where all take many, and the first segment type one of them names.
- **Sub-workflows' inputs.** The stored inputs of each nested Workflow, their
  destinations read below its flat key, without their defaults.
- **Required inputs nothing fills.** A required slot no binding wires, and a required tool
  parameter with no value or default. A valid Workflow binds every required slot (W-7,
  invariant 4), so these show only where that does not hold.

Optional slots and parameters with defaults are not exposed: the step's own default
applies. Pure.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.process.declarations.form_schema import parameter_constraints
from dmw.content.process.declarations.model import (
    DESTINATION_SEPARATOR,
    OutputDeclaration,
    WorkflowInputDeclaration,
)
from dmw.content.process.declarations.step_declarations import (
    InputTarget,
    binding_of,
    input_target,
)
from dmw.content.process.workflows import WorkflowContent

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue

    from dmw.content.process.datatypes.type_refs import TypeRef
    from dmw.content.process.declarations.input_sources import StepPlan
    from dmw.content.process.declarations.model import InputDeclaration
    from dmw.content.process.declarations.step_declarations import StepDeclarations
    from dmw.content.process.flattening import DefinitionReader, FlatStep, FlatWorkflow
    from dmw.content.process.tool_parameters import ToolParameter

_MAXIMUM_NAME_LENGTH: Final = 63


@dataclass(frozen=True, slots=True)
class WorkflowDeclarations:
    inputs: tuple[WorkflowInputDeclaration, ...]
    outputs: tuple[OutputDeclaration, ...]
    inputs_derived: bool
    """`True` when the Workflow stores no `declared_inputs`."""
    resolved: bool
    """`False` when its pinned steps do not resolve: then nothing is derived."""

    def required_inputs(self) -> tuple[WorkflowInputDeclaration, ...]:
        return tuple(declaration for declaration in self.inputs if declaration.required)


def workflow_declarations(
    workflow: WorkflowContent,
    flat: FlatWorkflow | None,
    steps: Mapping[str, StepDeclarations],
    read: DefinitionReader | None = None,
) -> WorkflowDeclarations:
    """The Workflow's inputs and outputs. `flat`, its flattened steps, or `None` when its
    pins do not resolve; `steps`, the declarations of each flat step by flat key; `read`,
    the reader that resolved them, for the stored inputs of its sub-workflows."""
    stored = workflow.declared_inputs
    if flat is None:
        return WorkflowDeclarations(
            inputs=stored or (), outputs=(), inputs_derived=stored is None, resolved=False
        )
    exposed = stored if stored is not None else derived_workflow_inputs(flat, steps, read)
    return WorkflowDeclarations(
        inputs=tuple(_effective(item, steps) for item in exposed),
        outputs=_exports(flat, steps),
        inputs_derived=stored is None,
        resolved=True,
    )


def _effective(
    exposed: WorkflowInputDeclaration, steps: Mapping[str, StepDeclarations]
) -> WorkflowInputDeclaration:
    """An exposed input as it fills its destination, stored by this Workflow or by one it
    nests: one that fills a tool parameter takes the parameter's contract (P-2) as the
    pinned step declares it now, its type, cardinality and bounds or values, whatever was
    stored when it was saved, so the start offers and admits what the tool's run will
    (#230 review P2-02, R2-02). Any other keeps its types: a Workflow may expose a slot as
    another type that fills it, such as a recorded result picked for its annotations (A8)."""
    declarations = steps.get(exposed.destination_step)
    destination = next(
        (
            item
            for item in (() if declarations is None else declarations.inputs)
            if item.name == exposed.destination_input
        ),
        None,
    )
    if destination is None or destination.parameter is None:
        return exposed
    contract = _contract(destination.parameter)
    if exposed.accepts == destination.accepts and (
        exposed.parameter is not None and _contract(exposed.parameter) == contract
    ):
        return exposed
    # The Workflow's own words for the parameter stay; its contract is the step's.
    worded = (
        destination.parameter
        if exposed.parameter is None
        else destination.parameter.model_copy(
            update={
                "label": exposed.parameter.label,
                "description": exposed.parameter.description,
            }
        )
    )
    return exposed.model_copy(update={"accepts": destination.accepts, "parameter": worded})


def _contract(parameter: ToolParameter) -> tuple[str, Mapping[str, JsonValue]]:
    """What a tool parameter admits: its type and its bounds, pattern or values."""
    return parameter.type, parameter_constraints(parameter)


def derived_workflow_inputs(
    flat: FlatWorkflow, steps: Mapping[str, StepDeclarations], read: DefinitionReader | None
) -> tuple[WorkflowInputDeclaration, ...]:
    bindings: dict[str, WorkflowInputDeclaration] = {}
    unfilled: list[WorkflowInputDeclaration] = []
    for step in flat.steps:
        declarations = steps.get(step.key)
        if declarations is None:
            continue
        for declaration in declarations.inputs:
            target = input_target(step.definition, declaration)
            if target is InputTarget.BINDING:
                binding = binding_of(declaration)
                earlier = bindings.get(binding)
                bindings[binding] = (
                    _exposed(binding, declaration, step.key)
                    if earlier is None
                    else _merged(earlier, declaration)
                )
            elif _unfilled(step, declaration, target):
                unfilled.append(_exposed(declaration.name, declaration, step.key))
    unfilled.extend(() if read is None else _sub_workflow_inputs(flat, read))
    exposed = list(bindings.values())
    names = set(bindings)
    exposed.extend(_named_apart(declaration, names) for declaration in unfilled)
    return tuple(exposed)


def draft_declared_inputs(
    workflow: WorkflowContent,
    flat: FlatWorkflow,
    steps: Mapping[str, StepDeclarations],
    read: DefinitionReader | None,
) -> tuple[WorkflowInputDeclaration, ...]:
    """The inputs a Workflow draft stores once an editor gives one of them a default
    (WD-1+3 S4-G1): each stored entry whose destination the draft still has, as stored,
    its default and label kept; then each input the draft would expose that none of them
    fills, as derived. An editor writes this list and changes only an entry's default, so
    storing a first default exposes what reading the draft would have derived."""
    derived = derived_workflow_inputs(flat, steps, read)
    present = {declaration.destination for declaration in derived} | {
        f"{step.key}{DESTINATION_SEPARATOR}{declaration.name}"
        for step in flat.steps
        for declaration in (steps[step.key].inputs if step.key in steps else ())
    }
    kept = [
        declaration
        for declaration in workflow.declared_inputs or ()
        if declaration.destination in present
    ]
    filled = {declaration.destination for declaration in kept}
    names = {declaration.name for declaration in kept}
    added = [
        _named_apart(declaration, names)
        for declaration in derived
        if declaration.destination not in filled
    ]
    return (*kept, *added)


def with_kept_defaults(
    inputs: Sequence[WorkflowInputDeclaration],
    plans: Sequence[StepPlan],
    kept: Mapping[str, JsonValue],
) -> tuple[WorkflowInputDeclaration, ...]:
    """A draft's `inputs` with each value of `kept`, by destination, as the default there. An
    input the list leaves to its step, optional or with a default, joins it as declared."""
    listed = {item.destination for item in inputs}
    names = {item.name for item in inputs}
    added = [
        _named_apart(item, names)
        for plan in plans
        for planned in plan.inputs
        if (item := _exposed(planned.declaration.name, planned.declaration, plan.key)).destination
        in kept.keys() - listed
    ]
    return tuple(
        item.model_copy(update={"default": kept[item.destination]})
        if item.destination in kept
        else item
        for item in (*inputs, *added)
    )


def _named_apart(
    declaration: WorkflowInputDeclaration, names: set[str]
) -> WorkflowInputDeclaration:
    """`declaration` under a name none in `names` has: its own, else its step's key before
    it, else that with the first free number after it, each within the name's length; the
    name it gets joins `names`. Stored names are any the author chose, so a prefixed name
    may be taken too (WD-1+3 S4-G1, Sol r1)."""
    prefixed = (
        f"{declaration.destination_step.replace(DESTINATION_SEPARATOR, '_')}_{declaration.name}"
    )
    candidates = itertools.chain(
        (declaration.name, prefixed[:_MAXIMUM_NAME_LENGTH]),
        (
            f"{prefixed[: _MAXIMUM_NAME_LENGTH - len(suffix)]}{suffix}"
            for suffix in (f"_{number}" for number in itertools.count(2))
        ),
    )
    name = next(candidate for candidate in candidates if candidate not in names)
    names.add(name)
    return declaration.model_copy(update={"name": name})


def _sub_workflow_inputs(
    flat: FlatWorkflow, read: DefinitionReader
) -> list[WorkflowInputDeclaration]:
    """The stored inputs of each sub-workflow, with destinations below its flat key, so a
    Workflow that nests one takes what it declares. For one destination, the outermost
    sub-workflow's input is kept. One a Workflow around it wires is not exposed, so a Run
    asks for it once (ADR-0043 D3). Defaults are left out: which one applies is
    `fitting.workflow_defaults_at`'s answer, for `prepare` and a run alike."""
    wired = {
        f"{step.key}{DESTINATION_SEPARATOR}{name}"
        for step in flat.steps
        for name in step.input_bindings
    }
    found: dict[str, WorkflowInputDeclaration] = {}
    for key, reference in sorted(flat.sub_workflows.items(), key=lambda item: item[0].count(".")):
        workflow = read(reference)
        if not isinstance(workflow, WorkflowContent):
            continue
        for declaration in workflow.declared_inputs or ():
            destination = f"{key}{DESTINATION_SEPARATOR}{declaration.destination}"
            if destination in wired:
                continue
            exposed = {"destination": destination, "default": None}
            found.setdefault(destination, declaration.model_copy(update=exposed))
    return list(found.values())


def _unfilled(step: FlatStep, declaration: InputDeclaration, target: InputTarget) -> bool:
    if not declaration.required or declaration.default is not None:
        return False
    return target is InputTarget.PARAMETER or declaration.name not in step.input_bindings


def _exposed(name: str, declaration: InputDeclaration, key: str) -> WorkflowInputDeclaration:
    return WorkflowInputDeclaration(
        **{**declaration.model_dump(), "name": name, "default": None},
        destination=f"{key}{DESTINATION_SEPARATOR}{declaration.name}",
    )


def _merged(
    earlier: WorkflowInputDeclaration, declaration: InputDeclaration
) -> WorkflowInputDeclaration:
    later = {reference.type: reference for reference in declaration.accepts}
    shared = tuple(
        _narrowed(reference, later[reference.type])
        for reference in earlier.accepts
        if reference.type in later
    )
    return earlier.model_copy(
        update={
            "accepts": shared or earlier.accepts,
            "required": earlier.required or declaration.required,
        }
    )


def _narrowed(earlier: TypeRef, later: TypeRef) -> TypeRef:
    return earlier.model_copy(
        update={
            "many": earlier.many and later.many,
            "segment_type": earlier.segment_type or later.segment_type,
        }
    )


def _exports(
    flat: FlatWorkflow, steps: Mapping[str, StepDeclarations]
) -> tuple[OutputDeclaration, ...]:
    outputs: list[OutputDeclaration] = []
    for name, (step_key, part) in flat.exports.items():
        declarations = steps.get(step_key)
        output = (
            None
            if declarations is None
            else next((item for item in declarations.outputs if item.name == part), None)
        )
        if output is not None:
            outputs.append(output.model_copy(update={"name": name}))
    return tuple(outputs)
