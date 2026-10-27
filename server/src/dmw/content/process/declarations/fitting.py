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
  required context input. Started from something (`available` not empty), it must also
  take at least one of those: starting from a document offers the Workflows that take one
  (F28). With a wanted output, one of its outputs must give it.
- **Value sources (D4, without presets):** this run's value, else the context, else the
  Workflow's default, else the step's default. An input with none is missing.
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
from dmw.content.process.declarations.model import DESTINATION_SEPARATOR
from dmw.content.process.declarations.step_declarations import (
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
from dmw.content.process.value_kinds import ItemValue, ValueKind, value_problems
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import VersionRef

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
    """Each accepted type's lineage (`lineages_of`)."""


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


def workflow_eligible(
    inputs: tuple[WorkflowInputDeclaration, ...],
    outputs: Iterable[OutputDeclaration],
    available: tuple[GivenType, ...],
    wanted: TypeRef | None,
    types: TypeModel,
) -> bool:
    """Whether a Workflow can start from what is at hand (D3, F28)."""
    context = [item for item in inputs if is_context_input(item, types)]
    if any(item.required and not filled(available, item, types) for item in context):
        return False
    if available and not any(filled(available, item, types) for item in inputs):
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
) -> Readiness:
    """Each input's value and its source, and why Run is disabled. `step_defaults` and
    `workflow_defaults`: the step's and the Workflows' default of each destination
    (`<flat step key>.<input>`) that has one, the latter from `workflow_defaults_by_destination`."""
    prepared: list[PreparedInput] = []
    reasons = [
        DisabledReason(code=DisabledCode.UNKNOWN_INPUT, input=name, accepts=())
        for name in values
        if name not in {item.name for item in inputs}
    ]
    for declaration in inputs:
        source, value = _value_of(
            declaration, available, values, step_defaults, workflow_defaults, types=types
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


def lineages_of(declaration: InputDeclaration, types: TypeModel) -> tuple[TypeLineage, ...]:
    """Each type the input accepts with every data type it extends, in the closure the
    input is fitted in (D8): the web app picks a view by these and fits nothing by them."""
    return tuple(types.lineage(reference.type) for reference in declaration.accepts)


def unresolved() -> DisabledReason:
    return DisabledReason(code=DisabledCode.DOES_NOT_RESOLVE, input=None, accepts=())


def _value_of(  # noqa: PLR0913 - the type model by keyword
    declaration: WorkflowInputDeclaration,
    available: tuple[GivenType, ...],
    values: Mapping[str, JsonValue],
    step_defaults: Mapping[str, JsonValue],
    workflow_defaults: Mapping[str, JsonValue],
    *,
    types: TypeModel,
) -> tuple[ValueSource, JsonValue]:
    if declaration.name in values:
        return ValueSource.RUN_VALUE, values[declaration.name]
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


def picked_reference(
    declaration: InputDeclaration, value: JsonValue, types: TypeModel
) -> VersionRef | None:
    """The version reference a person picked for an input of an item type, where the value
    does not fit as given, or the version an item value names: the server reads the item
    it names before the step runs, and refuses one it cannot find (F38), so the classes
    checked are the version's, not the ones a value claims. A plan counts it as given;
    `None` for any other value."""
    if not takes_one_item(declaration, types):
        return None
    if isinstance(value, dict) and not value_problems(ValueKind.ITEM, value):
        named = ItemValue.model_validate(value).ref
        return None if named is None else VersionRef.parse(named)
    if not isinstance(value, str):
        return None
    if value_fits(declaration, value, types):
        return None
    try:
        return VersionRef.parse(value)
    except DmwError:
        return None


def takes_one_item(declaration: InputDeclaration, types: TypeModel) -> bool:
    """Whether the input takes one item version: one of its types has the item base
    (`ItemVersion`, or a class that extends it, such as a Workflow)."""
    return any(
        not reference.many
        and (base := types.base_of(reference.type)) is not None
        and REPRESENTATIONS[base].value_kind is ValueKind.ITEM
        for reference in declaration.accepts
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
        return not value_problems(held.value_kind, [value] if held.listed else value)
    # A binding, or a change set DMW makes itself: a reference text.
    return isinstance(value, str) and bool(value)


def _fits_item(reference: TypeRef, value: JsonValue, types: TypeModel) -> bool:
    """An item value one of whose classes is the type or extends it: its kind's class, a
    step's kind class and its P-18 `types`. A value that names a version is the version
    the server read (`picked_reference`), so its classes are the version's own."""
    if value_problems(ValueKind.ITEM, value):
        return False
    return any(
        types.is_a(iri, reference.type) for iri in _item_classes(ItemValue.model_validate(value))
    )


def _item_classes(item: ItemValue) -> tuple[str, ...]:
    """The classes of an item value, read from its content where its kind can carry
    `types`; its kind's class alone where the content does not read as that kind's."""
    model = _TYPED_CONTENT.get(item.kind)
    if model is not None:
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
        BaseType.NUMBER: NumberParameter(type="number"),
        BaseType.TEXT: StringParameter(type="string"),
    }
)
