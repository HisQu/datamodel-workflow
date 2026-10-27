"""A Workflow's start form as JSON Schema (ADR-0032 D7; built provisionally, awaiting
acceptance): an export for rendering, never the stored contract (option C). Each input is
a property with its label, description and default; DMW's kinds, which JSON Schema has no
words for, are the annotations `x-dmw-kinds`, `x-dmw-segment-type` and `x-dmw-item-kind`.
A context input is a reference text the context fills. Pure.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.process.declarations.fitting import ValueSource, is_context_input
from dmw.content.process.tools import (
    EnumParameter,
    IntegerParameter,
    NumberParameter,
    StringParameter,
)
from dmw.content.process.value_kinds import ScalarDataKind, ValueKind

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.process.declarations.fitting import PreparedInput
    from dmw.content.process.declarations.input_sources import AskedInput
    from dmw.content.process.declarations.model import InputDeclaration
    from dmw.content.process.tools import ToolParameter
    from dmw.content.process.value_kinds import DataKind

JSON_SCHEMA_DIALECT: Final = "https://json-schema.org/draft/2020-12/schema"
_SCALAR_TYPES: Final[dict[DataKind, str]] = {
    ScalarDataKind.STRING: "string",
    ScalarDataKind.INTEGER: "integer",
    ScalarDataKind.NUMBER: "number",
    ScalarDataKind.BOOLEAN: "boolean",
    ScalarDataKind.ENUM: "string",
    ValueKind.TEXT: "string",
    ValueKind.CHOICE: "string",
}


def form_schema(
    inputs: tuple[PreparedInput, ...], asked: tuple[AskedInput, ...] = ()
) -> dict[str, JsonValue]:
    """An object schema with one property per input, and one per step input the start
    asks for, by destination, with the step it goes to as `x-dmw-step`. `required` lists
    the required ones that still need a value."""
    properties: dict[str, JsonValue] = {
        prepared.declaration.name: _property(prepared.declaration, prepared.value)
        for prepared in inputs
    }
    for item in asked:
        properties[item.destination] = {
            **_property(item.input.declaration, item.input.value),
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


def _property(declaration: InputDeclaration, value: JsonValue) -> dict[str, JsonValue]:
    schema: dict[str, JsonValue] = {
        "title": declaration.label,
        "x-dmw-kinds": [kind.value for kind in declaration.kinds],
    }
    if declaration.description:
        schema["description"] = declaration.description
    types = {_SCALAR_TYPES.get(kind) for kind in declaration.kinds}
    if is_context_input(declaration):
        schema["type"] = "string"
    elif len(types) == 1 and None not in types:
        schema["type"] = types.pop()
    schema.update(_constraints(declaration.parameter))
    if value is not None:
        schema["default"] = value
    if declaration.segment_type is not None:
        schema["x-dmw-segment-type"] = declaration.segment_type
    if declaration.item_kind is not None:
        schema["x-dmw-item-kind"] = declaration.item_kind.value
    return schema


def _constraints(parameter: ToolParameter | None) -> dict[str, JsonValue]:
    """The tool parameter's bounds, pattern or values as JSON Schema keywords (P-2)."""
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
