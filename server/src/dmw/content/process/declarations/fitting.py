"""What fits: which steps and Workflows the kinds at hand can feed, and whether a Workflow's
inputs have their values (ADR-0032 D3, D4, D7; built provisionally, awaiting acceptance).
The one place these rules are written; the process service applies them (`prepare`) and
Thread preparation checks and resolves a step run's input values with `step_values`. Pure.

- **Context inputs** take only what a Thread is bound to: a subject, a corpus, a source
  version or a model route. They are filled by the kinds at hand, never typed into a form.
- **Eligibility.** A Workflow can start from a context when the kinds at hand fill every
  required context input. Started from something (`available` not empty), it must also
  take at least one of those kinds: starting from a document offers the Workflows that take
  one (F28). With a wanted output, one of its outputs must give it.
- **Value sources (D4, without presets):** this run's value, else the context, else the
  Workflow's default, else the step's default. An input with none is missing.
- **Reasons** are codes with the input and kinds they concern; the web app words them.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.corpus.source_scopes import SegmentType
from dmw.content.process.declarations.model import DESTINATION_SEPARATOR
from dmw.content.process.declarations.step_declarations import (
    InputTarget,
    input_target,
    value_inputs,
)
from dmw.content.process.definition_values import DefinitionModel
from dmw.content.process.flattening import KEY_SEPARATOR
from dmw.content.process.tools import (
    BooleanParameter,
    IntegerParameter,
    NumberParameter,
    StringParameter,
    ToolParameter,
    parameter_value_problem,
)
from dmw.content.process.value_kinds import (
    DataKind,
    RouteDataKind,
    ScalarDataKind,
    SubjectDataKind,
    ValueKind,
    tool_value_kinds,
    value_problems,
)
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from pydantic import JsonValue

    from dmw.content.process.declarations.model import (
        InputDeclaration,
        OutputDeclaration,
        WorkflowInputDeclaration,
    )
    from dmw.content.process.flattening import DefinitionReader, FlatWorkflow
    from dmw.content.process.steps import StepDefinition

CONTEXT_KINDS: Final[frozenset[DataKind]] = frozenset(
    {*SubjectDataKind, *RouteDataKind, ValueKind.SOURCE_VERSION}
)


class AvailableKind(DefinitionModel):
    """A kind at hand: what a Thread starts from, or a value an earlier step gave."""

    kind: DataKind
    segment_type: SegmentType | None = None
    item_kind: ProjectItemKind | None = None


class WantedOutput(DefinitionModel):
    kind: DataKind
    item_kind: ProjectItemKind | None = None


class ValueSource(StrEnum):
    RUN_VALUE = "run_value"
    CONTEXT = "context"
    WORKFLOW_DEFAULT = "workflow_default"
    STEP_DEFAULT = "step_default"
    MISSING = "missing"


class DisabledCode(StrEnum):
    """Why Run is disabled."""

    MISSING_CONTEXT = "missing_context"
    """A required context input the kinds at hand do not fill: "Needs a document"."""
    MISSING_INPUT = "missing_input"
    """A required input with no value from any source."""
    INVALID_VALUE = "invalid_value"
    """This run's value does not fit the input's kinds."""
    UNKNOWN_INPUT = "unknown_input"
    """A value names no input of the Workflow."""
    DOES_NOT_RESOLVE = "does_not_resolve"
    """The Workflow's pinned steps do not resolve, so its inputs are unknown."""
    NOT_A_VALUE_INPUT = "not_a_value_input"
    """A step run's value names an input no value fills: a Thread binding, or a slot only
    a ranking reads."""


@dataclass(frozen=True, slots=True)
class DisabledReason:
    code: DisabledCode
    input: str | None
    kinds: tuple[DataKind, ...]
    source: ValueSource | None = None
    """For `invalid_value`: where the value that does not fit came from."""


@dataclass(frozen=True, slots=True)
class PreparedInput:
    declaration: WorkflowInputDeclaration
    source: ValueSource
    value: JsonValue
    """The value it takes from its source; `None` from the context or when missing."""
    default: JsonValue
    """The default that applies without a run value: the Workflow's, else the step's."""


@dataclass(frozen=True, slots=True)
class Readiness:
    inputs: tuple[PreparedInput, ...]
    reasons: tuple[DisabledReason, ...]

    @property
    def ready(self) -> bool:
        return not self.reasons


def is_context_input(declaration: InputDeclaration) -> bool:
    return all(kind in CONTEXT_KINDS for kind in declaration.kinds)


def fills(available: AvailableKind, declaration: InputDeclaration) -> bool:
    """Whether a kind at hand fills the input; a segment must be of the type it names, an
    item of the item kind it names."""
    if available.kind not in declaration.kinds:
        return False
    if available.kind is SubjectDataKind.SEGMENT and declaration.segment_type is not None:
        return available.segment_type == declaration.segment_type
    if available.kind is ValueKind.ITEM and declaration.item_kind is not None:
        return available.item_kind == declaration.item_kind
    return True


def filled(available: Iterable[AvailableKind], declaration: InputDeclaration) -> bool:
    return any(fills(kind, declaration) for kind in available)


def gives(outputs: Iterable[OutputDeclaration], wanted: WantedOutput) -> bool:
    """Whether an output gives the wanted kind. An item of a kind is also given by a change
    set that may hold such items (a proposal)."""
    for output in outputs:
        if output.kind == wanted.kind and (
            wanted.item_kind is None or wanted.item_kind in output.item_kinds
        ):
            return True
        if (
            wanted.kind is ValueKind.ITEM
            and wanted.item_kind is not None
            and output.kind is ValueKind.CHANGE_SET
            and wanted.item_kind in output.item_kinds
        ):
            return True
    return False


def step_fits(
    inputs: Iterable[InputDeclaration],
    outputs: Iterable[OutputDeclaration],
    available: tuple[AvailableKind, ...],
    wanted: WantedOutput | None,
) -> bool:
    """Whether the kinds at hand fill every required input of a step that has no default,
    and the step gives the wanted output (F33, F37)."""
    needed = [item for item in inputs if item.required and item.default is None]
    return all(filled(available, item) for item in needed) and (
        wanted is None or gives(outputs, wanted)
    )


def workflow_eligible(
    inputs: tuple[WorkflowInputDeclaration, ...],
    outputs: Iterable[OutputDeclaration],
    available: tuple[AvailableKind, ...],
    wanted: WantedOutput | None,
) -> bool:
    """Whether a Workflow can start from the kinds at hand (D3, F28)."""
    context = [item for item in inputs if is_context_input(item)]
    if any(item.required and not filled(available, item) for item in context):
        return False
    if available and not any(filled(available, item) for item in inputs):
        return False
    return wanted is None or gives(outputs, wanted)


def readiness(
    inputs: tuple[WorkflowInputDeclaration, ...],
    available: tuple[AvailableKind, ...],
    values: Mapping[str, JsonValue],
    step_defaults: Mapping[str, JsonValue],
    workflow_defaults: Mapping[str, JsonValue],
) -> Readiness:
    """Each input's value and its source, and why Run is disabled. `step_defaults` and
    `workflow_defaults`: the step's and the Workflows' default of each destination
    (`<flat step key>.<input>`) that has one, the latter from `workflow_defaults_by_destination`."""
    prepared: list[PreparedInput] = []
    reasons = [
        DisabledReason(code=DisabledCode.UNKNOWN_INPUT, input=name, kinds=())
        for name in values
        if name not in {item.name for item in inputs}
    ]
    for declaration in inputs:
        source, value = _value_of(declaration, available, values, step_defaults, workflow_defaults)
        _, default = _default_of(
            workflow_defaults.get(declaration.destination),
            step_defaults.get(declaration.destination),
        )
        prepared.append(
            PreparedInput(declaration=declaration, source=source, value=value, default=default)
        )
        if source in _GIVEN_SOURCES and not value_fits(declaration, value):
            reasons.append(_reason(DisabledCode.INVALID_VALUE, declaration, source))
        elif source is ValueSource.MISSING and declaration.required:
            code = (
                DisabledCode.MISSING_CONTEXT
                if is_context_input(declaration)
                else DisabledCode.MISSING_INPUT
            )
            reasons.append(_reason(code, declaration))
    return Readiness(inputs=tuple(prepared), reasons=tuple(reasons))


def unresolved() -> DisabledReason:
    return DisabledReason(code=DisabledCode.DOES_NOT_RESOLVE, input=None, kinds=())


def _value_of(
    declaration: WorkflowInputDeclaration,
    available: tuple[AvailableKind, ...],
    values: Mapping[str, JsonValue],
    step_defaults: Mapping[str, JsonValue],
    workflow_defaults: Mapping[str, JsonValue],
) -> tuple[ValueSource, JsonValue]:
    if declaration.name in values:
        return ValueSource.RUN_VALUE, values[declaration.name]
    if filled(available, declaration):
        return ValueSource.CONTEXT, None
    destination = declaration.destination
    return _default_of(workflow_defaults.get(destination), step_defaults.get(destination))


def _default_of(
    workflow_default: JsonValue, step_default: JsonValue
) -> tuple[ValueSource, JsonValue]:
    """The default that applies without a run value: the Workflow's, else the step's."""
    if workflow_default is not None:
        return ValueSource.WORKFLOW_DEFAULT, workflow_default
    if step_default is not None:
        return ValueSource.STEP_DEFAULT, step_default
    return ValueSource.MISSING, None


def _reason(
    code: DisabledCode, declaration: InputDeclaration, source: ValueSource | None = None
) -> DisabledReason:
    return DisabledReason(code=code, input=declaration.name, kinds=declaration.kinds, source=source)


_GIVEN_SOURCES: Final = frozenset(
    {ValueSource.RUN_VALUE, ValueSource.WORKFLOW_DEFAULT, ValueSource.STEP_DEFAULT}
)
"""The sources that give a value, which must fit the input's kinds."""


@dataclass(frozen=True, slots=True)
class StepValues:
    """A step run's input values, checked and resolved (D4, without presets)."""

    values: Mapping[str, JsonValue]
    """Each slot a value fills: this run's value, else the Workflow's default, else the
    step's default; a slot an entry or the wiring fills, or with none of these, is left
    out."""
    sources: Mapping[str, ValueSource]
    """Where each of `values` came from."""
    problems: tuple[DisabledReason, ...]


def step_values(
    definition: StepDefinition,
    inputs: tuple[InputDeclaration, ...],
    values: Mapping[str, JsonValue],
    *,
    filled_otherwise: frozenset[str],
    workflow_defaults: Mapping[str, JsonValue],
) -> StepValues:
    """A step run's values against the step's declared inputs. Problems: a value for no
    input or for one no value fills, a value that does not fit, whether this run's or a
    default (`source` names which), and a required slot that
    neither a value, `filled_otherwise` (the slots an entry or the Workflow's wiring
    fills) nor a default fills. `workflow_defaults`: the Workflow's default of each of
    this step's inputs (`workflow_defaults_at`)."""
    declared = {item.name: item for item in inputs}
    takes_values = value_inputs(definition)
    problems: list[DisabledReason] = []
    for name in values:
        declaration = declared.get(name)
        if declaration is None:
            problems.append(DisabledReason(code=DisabledCode.UNKNOWN_INPUT, input=name, kinds=()))
        elif name not in takes_values:
            problems.append(_reason(DisabledCode.NOT_A_VALUE_INPUT, declaration))
    resolved: dict[str, JsonValue] = {}
    sources: dict[str, ValueSource] = {}
    for declaration in inputs:
        name = declaration.name
        if input_target(definition, declaration) is not InputTarget.SLOT:
            continue
        if name in values:
            source, value = ValueSource.RUN_VALUE, values[name]
        elif name in filled_otherwise:
            continue
        else:
            source, value = _default_of(workflow_defaults.get(name), declaration.default)
        if source is not ValueSource.MISSING and name in takes_values:
            if not value_fits(declaration, value):
                problems.append(_reason(DisabledCode.INVALID_VALUE, declaration, source))
            resolved[name] = value
            sources[name] = source
        elif source is ValueSource.MISSING and declaration.required:
            problems.append(_reason(DisabledCode.MISSING_INPUT, declaration))
    return StepValues(
        values=MappingProxyType(resolved),
        sources=MappingProxyType(sources),
        problems=tuple(problems),
    )


def workflow_defaults_at(
    flat: FlatWorkflow, step_key: str, read: DefinitionReader
) -> Mapping[str, JsonValue]:
    """The defaults the stored inputs of the Workflow and of each sub-workflow around the
    flat step `step_key` give its inputs, by step input name. Each Workflow's destinations
    name its own steps, so a sub-workflow's are read below its flat key; an outer
    Workflow's default wins over the one it nests."""
    step = flat.step(step_key)
    if step is None:
        return MappingProxyType({})
    nesting = (
        ("", flat.workflow),
        *((f"{key}{KEY_SEPARATOR}", flat.sub_workflows[key]) for key in step.enclosing),
    )
    defaults: dict[str, JsonValue] = {}
    for prefix, reference in reversed(nesting):
        workflow = read(reference)
        if not isinstance(workflow, WorkflowContent):
            continue
        for declaration in workflow.declared_inputs or ():
            if (
                declaration.default is not None
                and f"{prefix}{declaration.destination_step}" == step_key
            ):
                defaults[declaration.destination_input] = declaration.default
    return MappingProxyType(defaults)


def workflow_defaults_by_destination(
    flat: FlatWorkflow, read: DefinitionReader
) -> Mapping[str, JsonValue]:
    """`workflow_defaults_at` for every flat step, by destination (`<flat key>.<input>`):
    what `prepare` takes as the Workflow default, as a run does."""
    return MappingProxyType(
        {
            f"{step.key}{DESTINATION_SEPARATOR}{name}": default
            for step in flat.steps
            for name, default in workflow_defaults_at(flat, step.key, read).items()
        }
    )


def value_fits(declaration: InputDeclaration, value: JsonValue) -> bool:
    """Whether a value given for the input fits one of its kinds: a scalar that fits its
    tool parameter's contract (`tools.parameter_value_problem`, P-2), a value of a value
    kind, or a reference text for a context kind."""
    return any(_fits_kind(kind, declaration, value) for kind in declaration.kinds)


def _fits_kind(kind: DataKind, declaration: InputDeclaration, value: JsonValue) -> bool:
    if isinstance(kind, ScalarDataKind):
        parameter = scalar_parameter(declaration, kind)
        return parameter is not None and parameter_value_problem(parameter, value) is None
    if isinstance(kind, ValueKind) and kind in tool_value_kinds():
        return not value_problems(kind, value)
    # A context kind, or a value DMW makes itself (`change_set`): a reference text.
    return isinstance(value, str) and bool(value)


def scalar_parameter(declaration: InputDeclaration, kind: ScalarDataKind) -> ToolParameter | None:
    """The contract a scalar of `kind` must fit: the input's tool parameter of that type,
    else a plain parameter of the type; `None` for an `enum` without one, which has no
    values."""
    parameter = declaration.parameter
    if parameter is not None and ScalarDataKind(parameter.type) is kind:
        return parameter
    return _PLAIN_PARAMETERS.get(kind)


_PLAIN_PARAMETERS: Final[Mapping[ScalarDataKind, ToolParameter]] = MappingProxyType(
    {
        ScalarDataKind.BOOLEAN: BooleanParameter(type="boolean"),
        ScalarDataKind.INTEGER: IntegerParameter(type="integer"),
        ScalarDataKind.NUMBER: NumberParameter(type="number"),
        ScalarDataKind.STRING: StringParameter(type="string"),
    }
)
