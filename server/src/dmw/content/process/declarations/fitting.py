"""What fits: which steps and Workflows the types at hand can feed, and whether a Workflow's
inputs have their values (ADR-0032 D3, D4, D7; built provisionally, awaiting acceptance).
The one place these rules are written; the process service applies them (`prepare`).
Each step input's own source, wiring included, is `input_sources.py`'s. Pure.

- **Types (D1, D7).** Something at hand fills an input when one of its classes is a
  subclass of a type the input accepts in the closure's type model, a single value or
  many only where the input takes many, of the segment type and holding only the item
  classes the input names. An output gives a wanted type directly, or as a change set that
  may hold it (a proposal).
- **Context inputs** take only Thread bindings: a corpus entry, a corpus, a source version
  or a model route. They are filled by what is at hand, never typed into a form.
- **Eligibility.** A Workflow can start from a context when what is at hand fills every
  required context input. Begun with something (all that is at hand, the part a start
  names, or what a Thread's steps made so far), its first step must also take at least one
  of those: starting from a document offers the Workflows whose first step takes one, not
  those that take it later or take only its corpus (F28, F123); switching to another
  Workflow in a Thread offers those whose first step takes an output made so far (F126).
  With a wanted output, one of its outputs must give it.
- **Offered things.** Something offered may be any one of several types: a document is
  one, a step's output any of the types its declaration produces. An input takes it only
  when it takes each of them (D7).
- **Value sources (D4, without presets):** this run's value, else an output carried from
  an earlier Workflow of the Thread (F126), else the context, else the Workflow's default,
  else the step's default. An input with none is missing.
- **Reasons** are codes with the input and types they concern; the web app words them.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from pydantic import ValidationError

from dmw.content.process.datatypes.base_types import (
    REPRESENTATIONS,
    BaseType,
    parameter_base,
)
from dmw.content.process.datatypes.type_model import item_class
from dmw.content.process.datatypes.type_refs import GivenType, TypeRef
from dmw.content.process.declarations.input_types import lineages_of
from dmw.content.process.declarations.model import DESTINATION_SEPARATOR
from dmw.content.process.declarations.step_declarations import (
    ThreadBinding,
    binding_of,
    takes_only_bindings,
)
from dmw.content.process.flattening import KEY_SEPARATOR
from dmw.content.process.graph.item_triples import version_classes
from dmw.content.process.steps import StepContent
from dmw.content.process.tools import (
    BooleanParameter,
    IntegerParameter,
    NumberParameter,
    StringParameter,
    ToolParameter,
    parameter_value_problem,
)
from dmw.content.process.value_kinds import ItemValue, ValueKind, given_value_problems
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from pydantic import JsonValue

    from dmw.content.process.datatypes.type_model import TypeLineage, TypeModel
    from dmw.content.process.declarations.model import (
        InputDeclaration,
        OutputDeclaration,
        WorkflowInputDeclaration,
    )
    from dmw.content.process.flattening import DefinitionReader, FlatWorkflow


class ValueSource(StrEnum):
    RUN_VALUE = "run_value"
    WIRED_OUTPUT = "wired_output"
    """The output of the earlier step the input is wired to."""
    CARRIED_OUTPUT = "carried_output"
    """An output a step of an earlier Workflow of the Thread made, carried into this one when
    the Thread switched to it (F126)."""
    CONTEXT = "context"
    WORKFLOW_DEFAULT = "workflow_default"
    STEP_DEFAULT = "step_default"
    WIRED_PENDING = "wired_pending"
    """The earlier step the input is wired to has not run: it fills the input when it does
    (Johannes, 27 Oct, point 8)."""
    MISSING = "missing"


class DisabledCode(StrEnum):
    """Why Run is disabled."""

    MISSING_CONTEXT = "missing_context"
    """A required context input nothing at hand fills: "Needs a document"."""
    MISSING_INPUT = "missing_input"
    """A required input with no value from any source."""
    INVALID_VALUE = "invalid_value"
    """A value does not fit the input's types."""
    UNKNOWN_INPUT = "unknown_input"
    """A value names no input of the Workflow."""
    DOES_NOT_RESOLVE = "does_not_resolve"
    """The Workflow's pinned steps do not resolve, so its inputs are unknown."""
    NOT_A_VALUE_INPUT = "not_a_value_input"
    """A step run's value names an input no value fills: a Thread binding, or a slot only
    a ranking reads."""
    ABSTRACT_WORKFLOW = "abstract_workflow"
    """The Workflow leaves a required step abstract: only a Workflow that nests it and binds
    that step runs (ADR-0043 D1)."""


@dataclass(frozen=True, slots=True)
class DisabledReason:
    code: DisabledCode
    input: str | None
    accepts: tuple[TypeRef, ...]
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
    lineages: tuple[TypeLineage, ...] = ()
    """Each accepted type's lineage (`input_types.lineages_of`)."""
    binding: ThreadBinding | None = None
    """A context input's Thread binding (`binding_of`): what the start binds to fill it;
    `None` for an input a value fills."""


@dataclass(frozen=True, slots=True)
class Readiness:
    inputs: tuple[PreparedInput, ...]
    reasons: tuple[DisabledReason, ...]

    @property
    def ready(self) -> bool:
        return not self.reasons


def is_context_input(declaration: InputDeclaration, types: TypeModel) -> bool:
    return takes_only_bindings(declaration, types)


def fills(given: GivenType, wanted: TypeRef, types: TypeModel) -> bool:
    """Whether something at hand fills a type reference (D7): one of its classes is a data
    type that extends the wanted one, many only where many is taken, of the segment type the
    reference names, and, of a change set, holding only item classes the reference names. A
    class with no single base, or none, fills nothing and is filled by nothing."""
    if types.base_of(wanted.type) is None or not any(
        types.base_of(iri) is not None and types.is_a(iri, wanted.type) for iri in given.types
    ):
        return False
    if given.many and not wanted.many:
        return False
    if wanted.segment_type is not None and given.segment_type != wanted.segment_type:
        return False
    if wanted.holds and given.holds:
        return all(any(types.is_a(held, kind) for kind in wanted.holds) for held in given.holds)
    return True


def filled(available: Iterable[GivenType], declaration: InputDeclaration, types: TypeModel) -> bool:
    return any(
        fills(given, reference, types) for given in available for reference in declaration.accepts
    )


type Offered = tuple[GivenType, ...]
"""Something offered to an input, which may be any one of these types: a document is one
type, a step's output any of the types its declaration produces."""


def offered_each(given: Iterable[GivenType]) -> tuple[Offered, ...]:
    """Each thing at hand offered as what it is."""
    return tuple((item,) for item in given)


def offered_output(produces: Iterable[TypeRef]) -> Offered:
    """A step output offered as any of the types it may give (D7)."""
    return tuple(GivenType.of(reference) for reference in produces)


def takes(offered: Offered, declaration: InputDeclaration, types: TypeModel) -> bool:
    """Whether the input takes what is offered, whichever of its types it turns out to be:
    an input an output feeds must take each type it may give (D7)."""
    return bool(offered) and all(filled((given,), declaration, types) for given in offered)


def gives(outputs: Iterable[OutputDeclaration], wanted: TypeRef, types: TypeModel) -> bool:
    """Whether an output may give the wanted type: directly, or as a change set that may
    hold an item of it (a proposal), which also answers for a subclass or a superclass of
    what it may hold: a change set of Workflows may propose a review Workflow."""
    wants_item = types.is_a(wanted.type, BaseType.ITEM_VERSION.value)
    for output in outputs:
        for produced in output.produces:
            if fills(GivenType.of(produced), wanted, types):
                return True
            if (
                wants_item
                and types.base_of(produced.type) is BaseType.CHANGE_SET
                and any(
                    types.is_a(held, wanted.type) or types.is_a(wanted.type, held)
                    for held in produced.holds
                )
            ):
                return True
    return False


def definition_fits(
    content: StepContent | WorkflowContent, accepts: Iterable[str], types: TypeModel
) -> bool:
    """Whether a step or Workflow version may fill an abstract step that accepts these
    classes (ADR-0043 B-2): one of its classes, its kind's or its P-18 types, is one of them
    or extends it (D7's item fit)."""
    wanted = tuple(accepts)
    return any(
        types.is_a(given, accepted) for given in version_classes(content) for accepted in wanted
    )


def step_fits(
    inputs: Iterable[InputDeclaration],
    outputs: Iterable[OutputDeclaration],
    available: tuple[GivenType, ...],
    wanted: TypeRef | None,
    types: TypeModel,
) -> bool:
    """Whether what is at hand fills every required input of a step that has no default,
    and the step gives the wanted output (F33, F37)."""
    needed = [item for item in inputs if item.required and item.default is None]
    return all(filled(available, item, types) for item in needed) and (
        wanted is None or gives(outputs, wanted, types)
    )


def workflow_eligible(  # noqa: PLR0913 - what it starts from by keyword
    inputs: tuple[WorkflowInputDeclaration, ...],
    outputs: Iterable[OutputDeclaration],
    available: tuple[GivenType, ...],
    wanted: TypeRef | None,
    types: TypeModel,
    *,
    first_step_inputs: tuple[InputDeclaration, ...],
    begins_with: tuple[Offered, ...] | None = None,
) -> bool:
    """Whether a Workflow can start from what is at hand (D3, F28). `first_step_inputs`:
    what the step it runs first declares it takes, whatever the Workflow exposes.
    `begins_with`: what the Workflow begins with, which its first step must take one of:
    a start's documents without the corpus that holds them (F123), or the outputs a Thread's
    steps made so far when it switches Workflow (F126); `None`: all of `available`."""
    context = [item for item in inputs if is_context_input(item, types)]
    if any(item.required and not filled(available, item, types) for item in context):
        return False
    begun = offered_each(available) if begins_with is None else begins_with
    if begun and not any(
        takes(offered, item, types) for offered in begun for item in first_step_inputs
    ):
        return False
    return wanted is None or gives(outputs, wanted, types)


def readiness(  # noqa: PLR0913 - the type model by keyword
    inputs: tuple[WorkflowInputDeclaration, ...],
    available: tuple[GivenType, ...],
    values: Mapping[str, JsonValue],
    step_defaults: Mapping[str, JsonValue],
    workflow_defaults: Mapping[str, JsonValue],
    *,
    types: TypeModel,
    carried: Mapping[str, JsonValue] | None = None,
) -> Readiness:
    """Each input's value and its source, and why Run is disabled. `step_defaults` and
    `workflow_defaults`: the step's and the Workflows' default of each destination
    (`<flat step key>.<input>`) that has one, the latter from `workflow_defaults_by_destination`.
    `carried`: what an output of an earlier Workflow of the Thread gives an input, by
    destination, as far as the caller shows it (F126)."""
    prepared: list[PreparedInput] = []
    reasons = [
        DisabledReason(code=DisabledCode.UNKNOWN_INPUT, input=name, accepts=())
        for name in values
        if name not in {item.name for item in inputs}
    ]
    for declaration in inputs:
        source, value = _value_of(
            declaration,
            available,
            values,
            step_defaults,
            workflow_defaults,
            carried=carried or {},
            types=types,
        )
        _, default = default_of(
            workflow_defaults.get(declaration.destination),
            step_defaults.get(declaration.destination),
        )
        prepared.append(
            PreparedInput(
                declaration=declaration,
                source=source,
                value=value,
                default=default,
                lineages=lineages_of(declaration, types),
                binding=(
                    binding_of(declaration, types) if is_context_input(declaration, types) else None
                ),
            )
        )
        if source in GIVEN_SOURCES and not value_fits(declaration, value, types):
            reasons.append(_reason(DisabledCode.INVALID_VALUE, declaration, source))
        elif source is ValueSource.MISSING and declaration.required:
            code = (
                DisabledCode.MISSING_CONTEXT
                if is_context_input(declaration, types)
                else DisabledCode.MISSING_INPUT
            )
            reasons.append(_reason(code, declaration))
    return Readiness(inputs=tuple(prepared), reasons=tuple(reasons))


def unresolved() -> DisabledReason:
    return DisabledReason(code=DisabledCode.DOES_NOT_RESOLVE, input=None, accepts=())


def _value_of(  # noqa: PLR0913 - the type model by keyword
    declaration: WorkflowInputDeclaration,
    available: tuple[GivenType, ...],
    values: Mapping[str, JsonValue],
    step_defaults: Mapping[str, JsonValue],
    workflow_defaults: Mapping[str, JsonValue],
    *,
    carried: Mapping[str, JsonValue],
    types: TypeModel,
) -> tuple[ValueSource, JsonValue]:
    if declaration.name in values:
        return ValueSource.RUN_VALUE, values[declaration.name]
    if declaration.destination in carried:
        return ValueSource.CARRIED_OUTPUT, carried[declaration.destination]
    if filled(available, declaration, types):
        return ValueSource.CONTEXT, None
    destination = declaration.destination
    return default_of(workflow_defaults.get(destination), step_defaults.get(destination))


def default_of(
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
    return DisabledReason(
        code=code, input=declaration.name, accepts=declaration.accepts, source=source
    )


GIVEN_SOURCES: Final = frozenset(
    {ValueSource.RUN_VALUE, ValueSource.WORKFLOW_DEFAULT, ValueSource.STEP_DEFAULT}
)
"""The sources that give a value, which must fit the input's types."""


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


def value_fits(declaration: InputDeclaration, value: JsonValue, types: TypeModel) -> bool:
    """Whether a value given for the input fits one of its types, by the type's base
    (`datatypes/base_types.py`): a scalar that fits its tool parameter's contract
    (`tools.parameter_value_problem`, P-2), a value its value kind's adapter takes, an item
    of a kind of the type, or a reference text for a binding or a change set. A type that
    takes many takes a list, each value checked; the list is what the step receives."""
    return any(
        _fits_type(reference, declaration, value, types) for reference in declaration.accepts
    )


def _fits_type(
    reference: TypeRef, declaration: InputDeclaration, value: JsonValue, types: TypeModel
) -> bool:
    base = types.base_of(reference.type)
    if base is None:
        return False
    if reference.many:
        return isinstance(value, list) and all(
            _fits_base(base, reference, declaration, element, types) for element in value
        )
    return _fits_base(base, reference, declaration, value, types)


def _fits_base(
    base: BaseType,
    reference: TypeRef,
    declaration: InputDeclaration,
    value: JsonValue,
    types: TypeModel,
) -> bool:
    held = REPRESENTATIONS[base]
    parameter = scalar_parameter(declaration, base)
    if parameter is not None:
        return parameter_value_problem(parameter, value) is None
    if held.value_kind is ValueKind.ITEM:
        return _fits_item(reference, value, types)
    if held.value_kind is not None:
        return not given_value_problems(held.value_kind, [value] if held.listed else value)
    # A binding, or a change set DMW makes itself: a reference text.
    return isinstance(value, str) and bool(value)


def _fits_item(reference: TypeRef, value: JsonValue, types: TypeModel) -> bool:
    """An item value one of whose classes is the type or extends it: its kind's class, a
    step's kind class and its P-18 `types`. A value that names a version is the version
    the server read (`picked_reference`), so its classes are the version's own."""
    if given_value_problems(ValueKind.ITEM, value):
        return False
    return any(
        types.is_a(iri, reference.type) for iri in _item_classes(ItemValue.model_validate(value))
    )


def _item_classes(item: ItemValue) -> tuple[str, ...]:
    """The classes of an item value, read from its content where its kind can carry
    `types` and the value names the version the server read it from; its kind's class
    alone for an item with no version yet, or content that does not read as its kind's."""
    model = _TYPED_CONTENT.get(item.kind)
    if model is not None and item.ref is not None:
        try:
            return version_classes(model.model_validate(item.content))
        except ValidationError:
            pass
    return (item_class(item.kind),)


_TYPED_CONTENT: Final[Mapping[ProjectItemKind, type[StepContent | WorkflowContent]]] = (
    MappingProxyType({ProjectItemKind.STEP: StepContent, ProjectItemKind.WORKFLOW: WorkflowContent})
)
"""The item kinds whose versions may claim project classes (P-18 `types`)."""


def scalar_parameter(declaration: InputDeclaration, base: BaseType) -> ToolParameter | None:
    """The contract a scalar of `base` must fit: the input's tool parameter when its type
    has that base, else a plain parameter of the base; `None` for a base no parameter
    type has."""
    parameter = declaration.parameter
    if parameter is not None and parameter_base(parameter.type) is base:
        return parameter
    return _PLAIN_PARAMETERS.get(base)


_PLAIN_PARAMETERS: Final[Mapping[BaseType, ToolParameter]] = MappingProxyType(
    {
        BaseType.BOOLEAN: BooleanParameter(type="boolean"),
        BaseType.INTEGER: IntegerParameter(type="integer"),
        BaseType.DECIMAL: NumberParameter(type="number"),
        BaseType.STRING: StringParameter(type="string"),
    }
)
