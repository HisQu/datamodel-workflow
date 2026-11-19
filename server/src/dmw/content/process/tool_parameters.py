"""A tool's settings (processes.md P-2, ADR-0015): the five kinds a step may give it, each with
its range, pattern or choices and its default, and whether a value fits one. `DeclaredPart` is
the base of every part a tool declares, its inputs and outputs too. Pure."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Annotated, Literal

from pydantic import Field, StrictBool, StrictFloat, StrictInt, StrictStr, StringConstraints

from dmw.content.process.definition_values import DefinitionModel, ItemName, KeyName, is_unset

if TYPE_CHECKING:
    from pydantic import JsonValue

ToolDescription = Annotated[
    str, StringConstraints(min_length=1, max_length=500, pattern=r"^[^\n]*$")
]
"""One sentence on one line."""


class DeclaredPart(DefinitionModel):
    """The base of a tool's input, setting and output: `label` comes first and is left out
    when unset, so files written before it keep their bytes."""

    label: ItemName | None = Field(default=None, exclude_if=is_unset)
    """What a person reads in its name's place; its name where it has none."""


class BooleanParameter(DeclaredPart):
    type: Literal["boolean"]
    default: StrictBool | None = None
    description: ToolDescription | None = None


class IntegerParameter(DeclaredPart):
    type: Literal["integer"]
    minimum: StrictInt | None = None
    maximum: StrictInt | None = None
    default: StrictInt | None = None
    description: ToolDescription | None = None


class NumberParameter(DeclaredPart):
    type: Literal["number"]
    minimum: StrictInt | StrictFloat | None = None
    maximum: StrictInt | StrictFloat | None = None
    default: StrictInt | StrictFloat | None = None
    description: ToolDescription | None = None


class StringParameter(DeclaredPart):
    type: Literal["string"]
    pattern: Annotated[str, StringConstraints(min_length=1, max_length=500)] | None = None
    default: StrictStr | None = None
    description: ToolDescription | None = None


class EnumParameter(DeclaredPart):
    type: Literal["enum"]
    values: tuple[KeyName, ...] = Field(min_length=1, max_length=100)
    default: KeyName | None = None
    description: ToolDescription | None = None


type ToolParameter = Annotated[
    BooleanParameter | IntegerParameter | NumberParameter | StringParameter | EnumParameter,
    Field(discriminator="type"),
]


def parameter_value_problem(parameter: ToolParameter, value: JsonValue) -> str | None:
    """Why `value` does not fit the declared parameter; `None` if it fits."""
    match parameter:
        case BooleanParameter():
            fits = isinstance(value, bool)
        case IntegerParameter(minimum=minimum, maximum=maximum):
            fits = isinstance(value, int) and not isinstance(value, bool)
            fits = fits and _within(value, minimum, maximum)
        case NumberParameter(minimum=minimum, maximum=maximum):
            fits = isinstance(value, int | float) and not isinstance(value, bool)
            fits = fits and _within(value, minimum, maximum)
        case StringParameter(pattern=pattern):
            fits = isinstance(value, str) and (pattern is None or _matches(pattern, value))
        case EnumParameter(values=values):
            fits = value in values
    return None if fits else f"the value does not fit the declared {parameter.type} parameter"


def _within(value: object, minimum: float | None, maximum: float | None) -> bool:
    if not isinstance(value, int | float):
        return False
    return (minimum is None or value >= minimum) and (maximum is None or value <= maximum)


def _matches(pattern: str, value: str) -> bool:
    try:
        return re.fullmatch(pattern, value) is not None
    except re.error:
        return False


def parameter_problem(parameter: ToolParameter) -> str | None:
    if isinstance(parameter, StringParameter) and parameter.pattern is not None:
        try:
            re.compile(parameter.pattern)
        except re.error:
            return "the pattern is not a valid regular expression"
    if (
        isinstance(parameter, IntegerParameter | NumberParameter)
        and parameter.minimum is not None
        and parameter.maximum is not None
        and parameter.minimum > parameter.maximum
    ):
        return "minimum is above maximum"
    if parameter.default is not None:
        return parameter_value_problem(parameter, parameter.default)
    return None
