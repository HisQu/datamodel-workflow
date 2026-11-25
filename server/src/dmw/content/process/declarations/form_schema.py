"""A Workflow's start form as JSON Schema (ADR-0032 D7; built provisionally, awaiting
acceptance): an export for rendering, never the stored contract (option C). Each input is
a property with its description and default; its title, the label in the reader's language,
is the body's, through `titled_form_schema` (the product lead, 31 Oct: one resolver gives
a label).
DMW's data types, which JSON Schema has no words for, are the annotation `x-dmw-types`: the
type references it accepts (D1). A scalar's JSON type comes from its base, a type that takes
many is an array of them, and a context input is a reference text the context fills. Pure.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.process.datatypes.base_types import REPRESENTATIONS, BaseType
from dmw.content.process.declarations.fitting import (
    is_context_input,
)
from dmw.content.process.declarations.value_sources import ValueSource
from dmw.content.process.tool_parameters import (
    EnumParameter,
    IntegerParameter,
    NumberParameter,
    StringParameter,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.process.declarations.fitting import PreparedInput
    from dmw.content.process.declarations.input_sources import AskedInput
    from dmw.content.process.declarations.model import InputDeclaration
    from dmw.content.process.tool_parameters import ToolParameter

JSON_SCHEMA_DIALECT: Final = "https://json-schema.org/draft/2020-12/schema"


def form_schema(
    inputs: tuple[PreparedInput, ...], types: TypeModel, asked: tuple[AskedInput, ...] = ()
) -> dict[str, JsonValue]:
    """An object schema with one property per input, and one per step input the start
    asks for, by destination, with the step it goes to as `x-dmw-step`. `required` lists
    the required ones that still need a value; `types`, the closure's type model."""
    properties: dict[str, JsonValue] = {
        prepared.declaration.name: _property(prepared.declaration, prepared.value, types)
        for prepared in inputs
    }
    for item in asked:
        properties[item.destination] = {
            **_property(item.input.declaration, item.input.value, types),
            "x-dmw-step": item.step_key,
        }
    return {
        "$schema": JSON_SCHEMA_DIALECT,
        "type": "object",
        "additionalProperties": False,
        "properties": properties,
        "required": [
            *(
                prepared.declaration.name
                for prepared in inputs
                if prepared.declaration.required and prepared.source is ValueSource.MISSING
            ),
            *(item.destination for item in asked if item.input.source is ValueSource.MISSING),
        ],
    }


def titled_form_schema(
    schema: Mapping[str, JsonValue], titles: Mapping[str, str]
) -> dict[str, JsonValue]:
    """`schema` with each property titled by `titles`, by property key: the labels in the
    reader's language, as `translated_label` gives them."""
    properties = schema.get("properties")
    if not isinstance(properties, dict):
        return dict(schema)
    return {
        **schema,
        "properties": {
            key: {"title": titles[key], **value}
            if key in titles and isinstance(value, dict)
            else value
            for key, value in properties.items()
        },
    }


def _property(
    declaration: InputDeclaration, value: JsonValue, types: TypeModel
) -> dict[str, JsonValue]:
    schema: dict[str, JsonValue] = {
        "x-dmw-types": [reference.model_dump(mode="json") for reference in declaration.accepts],
    }
    if declaration.description:
        schema["description"] = declaration.description
    if is_context_input(declaration, types):
        schema["type"] = "string"
    else:
        schema.update(_json_type(declaration, types))
    if value is not None:
        schema["default"] = value
    return schema


def _json_type(declaration: InputDeclaration, types: TypeModel) -> dict[str, JsonValue]:
    """The JSON type when every type the input accepts is a scalar of one JSON type, with
    the tool parameter's constraints; an array of them when each takes many."""
    json_types = {
        _scalar_json_type(types.base_of(reference.type)) for reference in declaration.accepts
    }
    if len(json_types) != 1 or None in json_types:
        return {}
    scalar: dict[str, JsonValue] = {
        "type": json_types.pop(),
        **parameter_constraints(declaration.parameter),
    }
    if all(reference.many for reference in declaration.accepts):
        return {"type": "array", "items": scalar}
    return scalar


def _scalar_json_type(base: BaseType | None) -> str | None:
    if base is None:
        return None
    return REPRESENTATIONS[base].parameter_type


def parameter_constraints(parameter: ToolParameter | None) -> dict[str, JsonValue]:
    """The tool parameter's bounds, pattern or values as JSON Schema keywords (P-2): what
    the start form and each planned input's field offer, so a person picks a declared value
    rather than typing one the server refuses."""
    match parameter:
        case IntegerParameter() | NumberParameter():
            bounds: dict[str, JsonValue] = {}
            if parameter.minimum is not None:
                bounds["minimum"] = parameter.minimum
            if parameter.maximum is not None:
                bounds["maximum"] = parameter.maximum
            return bounds
        case StringParameter(pattern=pattern) if pattern is not None:
            # JSON Schema matches a pattern anywhere; a tool parameter matches it whole.
            return {"pattern": f"^(?:{pattern})$"}
        case EnumParameter(values=values):
            return {"enum": list(values)}
        case _:
            return {}
