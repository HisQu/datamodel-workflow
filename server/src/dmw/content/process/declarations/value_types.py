"""Whether one value fits one type an input accepts, by the type's base
(`datatypes/base_types.py`; ADR-0032 D1): what `fitting.value_fits` asks of each type. Pure."""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from pydantic import ValidationError

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.datatypes.base_types import REPRESENTATIONS, BaseType, parameter_base
from dmw.content.process.datatypes.type_model import item_class
from dmw.content.process.graph.item_terms import version_classes
from dmw.content.process.steps import StepContent
from dmw.content.process.tool_parameters import (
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
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.process.datatypes.type_refs import TypeRef
    from dmw.content.process.declarations.model import InputDeclaration


def fits_type(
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
    """The classes of an item value, read from its content where its kind's content tells
    them and the value names the version the server read it from; its kind's class alone
    for an item with no version yet, or content that does not read as its kind's."""
    model = _TYPED_CONTENT.get(item.kind)
    if model is not None and item.ref is not None:
        try:
            return version_classes(model.model_validate(item.content))
        except ValidationError:
            pass
    return (item_class(item.kind),)


_TYPED_CONTENT: Final[
    Mapping[ProjectItemKind, type[StepContent | WorkflowContent | ArtifactContent]]
] = MappingProxyType(
    {
        ProjectItemKind.STEP: StepContent,
        ProjectItemKind.WORKFLOW: WorkflowContent,
        ProjectItemKind.ARTIFACT: ArtifactContent,
    }
)
"""The item kinds whose versions' classes their content tells: a step's kind and P-18
`types`, a Workflow's purpose and `types`, an artifact's schema (review R3-2)."""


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
