"""Tools: one script with its interface in a TOML header (processes.md P-2, ADR-0015).

    // /// dmw-tool
    // format = "dmw-tool/1"
    // item_id = "0192f0d2-…"
    // name = "expand_abbreviations"
    // …
    // ///
    import { readRequest, writeResult } from "./dmw-tool-sdk.mjs";

The header is the comment lines between `/// dmw-tool` and `///`, each with the line
comment prefix `// ` (an empty TOML line is `//`). The server parses it with `tomllib`
and validates it here; it never runs the code. The code after the header is stored byte
for byte. DMW writes the header in one canonical form, so equal content gives equal
bytes; any valid TOML header is read.
"""

from __future__ import annotations

import json
import re
import tomllib
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Annotated, Final, Literal, Self

from pydantic import (
    Field,
    JsonValue,
    StrictBool,
    StrictFloat,
    StrictInt,
    StrictStr,
    StringConstraints,
    ValidationError,
    model_validator,
)

from dmw.content.process.definition_values import DefinitionModel, KeyName
from dmw.content.process.values import ValueKind, tool_value_kinds
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId

if TYPE_CHECKING:
    from collections.abc import Mapping

TOOL_FORMAT: Final = "dmw-tool/1"
NODE_COMMENT_PREFIX: Final = "//"
HEADER_START: Final = "/// dmw-tool"
HEADER_END: Final = "///"
TOOL_FILE_START: Final = f"{NODE_COMMENT_PREFIX} {HEADER_START}\n".encode()
MAXIMUM_TOOL_VALUES: Final = 20

ToolDescription = Annotated[
    str, StringConstraints(min_length=1, max_length=500, pattern=r"^[^\n]*$")
]
"""One sentence on one line."""


class ToolRuntime(StrEnum):
    NODE = "node"
    """A JavaScript module run by the connector's Node (`.mjs`). Python comes later."""


class ModelUse(StrEnum):
    NONE = "none"
    EMBEDDING = "embedding"
    """Calls an embedding model through the connector's loopback endpoint (wave 2)."""


class ToolInput(DefinitionModel):
    accepts: tuple[ValueKind, ...] = Field(min_length=1)
    required: bool
    description: ToolDescription | None = None


class BooleanParameter(DefinitionModel):
    type: Literal["boolean"]
    default: StrictBool | None = None
    description: ToolDescription | None = None


class IntegerParameter(DefinitionModel):
    type: Literal["integer"]
    minimum: StrictInt | None = None
    maximum: StrictInt | None = None
    default: StrictInt | None = None
    description: ToolDescription | None = None


class NumberParameter(DefinitionModel):
    type: Literal["number"]
    minimum: StrictInt | StrictFloat | None = None
    maximum: StrictInt | StrictFloat | None = None
    default: StrictInt | StrictFloat | None = None
    description: ToolDescription | None = None


class StringParameter(DefinitionModel):
    type: Literal["string"]
    pattern: Annotated[str, StringConstraints(min_length=1, max_length=500)] | None = None
    default: StrictStr | None = None
    description: ToolDescription | None = None


class EnumParameter(DefinitionModel):
    type: Literal["enum"]
    values: tuple[KeyName, ...] = Field(min_length=1, max_length=100)
    default: KeyName | None = None
    description: ToolDescription | None = None


type ToolParameter = Annotated[
    BooleanParameter | IntegerParameter | NumberParameter | StringParameter | EnumParameter,
    Field(discriminator="type"),
]


class ToolOutput(DefinitionModel):
    kind: ValueKind
    description: ToolDescription | None = None


class ToolLimits(DefinitionModel):
    timeout_seconds: Annotated[int, Field(ge=1, le=86_400)]
    memory_megabytes: Annotated[int, Field(ge=16, le=65_536)]
    output_megabytes: Annotated[int, Field(ge=1, le=4096)]


class ToolContent(DefinitionModel):
    """A tool item: its declared interface and its code."""

    kind: Literal["tool"]
    name: KeyName
    """Unique among the project's tools at a version."""
    description: ToolDescription
    runtime: ToolRuntime
    model_use: ModelUse
    inputs: dict[KeyName, ToolInput] = Field(default_factory=dict, max_length=MAXIMUM_TOOL_VALUES)
    """Empty when the header has no `[inputs.*]` table."""
    parameters: dict[KeyName, ToolParameter] = Field(
        default_factory=dict, max_length=MAXIMUM_TOOL_VALUES
    )
    """Empty when the header has no `[parameters.*]` table."""
    outputs: dict[KeyName, ToolOutput] = Field(min_length=1, max_length=MAXIMUM_TOOL_VALUES)
    limits: ToolLimits
    code: str
    """The script after the header, stored byte for byte."""

    @model_validator(mode="after")
    def _interface_is_consistent(self) -> Self:
        producible = tool_value_kinds()
        for name, output in self.outputs.items():
            if output.kind not in producible:
                message = f"output '{name}': a tool cannot produce a '{output.kind}' value"
                raise ValueError(message)
        for name, parameter in self.parameters.items():
            problem = _parameter_problem(parameter)
            if problem is not None:
                message = f"parameter '{name}': {problem}"
                raise ValueError(message)
        return self

    @property
    def item_kind(self) -> ProjectItemKind:
        return ProjectItemKind.TOOL

    def interface(self) -> ToolInterface:
        return ToolInterface(
            inputs=MappingProxyType(self.inputs),
            parameters=MappingProxyType(self.parameters),
            outputs=MappingProxyType({name: output.kind for name, output in self.outputs.items()}),
            model_use=self.model_use,
            limits=self.limits,
        )

    @property
    def file_suffix(self) -> str:
        return ".mjs"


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


def _parameter_problem(parameter: ToolParameter) -> str | None:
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


@dataclass(frozen=True, slots=True)
class ToolInterface:
    """What a step needs to know of a tool, item or built-in: its declared inputs,
    parameters and outputs, and whether it calls a model."""

    inputs: Mapping[str, ToolInput]
    parameters: Mapping[str, ToolParameter]
    outputs: Mapping[str, ValueKind]
    model_use: ModelUse
    limits: ToolLimits | None
    """An item tool's own limits; `None` for a built-in tool."""


@dataclass(frozen=True, slots=True)
class StoredTool:
    item_id: ItemId
    content: ToolContent


# ---------------------------------------------------------------- file format


def is_tool_file(content: bytes) -> bool:
    return content.startswith(TOOL_FILE_START)


def parse_tool(content: bytes) -> StoredTool:
    """A tool file; `STORED_CONTENT_INVALID` with every problem if it is not one."""
    try:
        text = content.decode()
    except UnicodeDecodeError as error:
        raise _stored_invalid(["The file is not UTF-8."], cause=error) from error
    header, code = _split_header(text)
    try:
        fields = tomllib.loads(header)
    except tomllib.TOMLDecodeError as error:
        raise _stored_invalid([f"The header is not TOML: {error}"], cause=error) from error
    problems: list[str] = []
    if fields.pop("format", None) != TOOL_FORMAT:
        problems.append(f"The header's format is not '{TOOL_FORMAT}'.")
    item_id_text = fields.pop("item_id", None)
    item_id: ItemId | None = None
    try:
        item_id = ItemId.parse(str(item_id_text))
    except DmwError:
        problems.append("The header's item_id is not an item ID.")
    if fields.get("model_use") == "completion":
        problems.append(
            "model_use 'completion' is reserved: a tool that writes text with a model is an "
            "agent step."
        )
    try:
        tool = ToolContent.model_validate({**fields, "kind": "tool", "code": code})
    except ValidationError as error:
        problems.extend(_validation_messages(error))
        tool = None
    if problems or tool is None or item_id is None:
        raise _stored_invalid(problems)
    return StoredTool(item_id=item_id, content=tool)


def serialise_tool(item_id: ItemId, tool: ToolContent) -> bytes:
    """The canonical tool file: DMW's header form, then the code byte for byte."""
    lines = [
        HEADER_START,
        f"format = {_toml_value(TOOL_FORMAT)}",
        f"item_id = {_toml_value(str(item_id))}",
        f"name = {_toml_value(tool.name)}",
        f"description = {_toml_value(tool.description)}",
        f"runtime = {_toml_value(tool.runtime.value)}",
        f"model_use = {_toml_value(tool.model_use.value)}",
    ]
    tables: list[tuple[str, dict[str, JsonValue]]] = [
        *((f"inputs.{name}", _fields(value)) for name, value in sorted(tool.inputs.items())),
        *(
            (f"parameters.{name}", _fields(value))
            for name, value in sorted(tool.parameters.items())
        ),
        *((f"outputs.{name}", _fields(value)) for name, value in sorted(tool.outputs.items())),
        ("limits", _fields(tool.limits)),
    ]
    for table, values in tables:
        lines.extend(["", f"[{table}]"])
        lines.extend(f"{key} = {_toml_value(value)}" for key, value in values.items())
    lines.append(HEADER_END)
    header = "".join(
        f"{NODE_COMMENT_PREFIX} {line}\n" if line else f"{NODE_COMMENT_PREFIX}\n" for line in lines
    )
    return (header + tool.code).encode()


def _fields(model: DefinitionModel) -> dict[str, JsonValue]:
    dumped: dict[str, JsonValue] = model.model_dump(mode="json", exclude_none=True)
    return dumped


def _toml_value(value: JsonValue) -> str:
    """A TOML value for the header's restricted shapes: strings, booleans, numbers and
    arrays of them. JSON's string escapes are valid TOML basic-string escapes."""
    if isinstance(value, list):
        return "[" + ", ".join(_toml_value(item) for item in value) + "]"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, int | float):
        return repr(value)
    message = "a tool header holds only strings, booleans, numbers and arrays"
    raise TypeError(message)


def _split_header(text: str) -> tuple[str, str]:
    lines = text.split("\n")
    if not lines or lines[0] != f"{NODE_COMMENT_PREFIX} {HEADER_START}":
        raise _stored_invalid([f"The file does not start with '// {HEADER_START}'."])
    header: list[str] = []
    for index, line in enumerate(lines[1:], start=1):
        if line == f"{NODE_COMMENT_PREFIX} {HEADER_END}":
            return "\n".join(header), "\n".join(lines[index + 1 :])
        if line == NODE_COMMENT_PREFIX:
            header.append("")
        elif line.startswith(f"{NODE_COMMENT_PREFIX} "):
            header.append(line[len(NODE_COMMENT_PREFIX) + 1 :])
        elif line or index < len(lines) - 1:
            raise _stored_invalid([f"Header line {index + 1} is not a '// ' comment."])
    raise _stored_invalid([f"The header has no closing '// {HEADER_END}' line."])


def _validation_messages(error: ValidationError) -> list[str]:
    return [
        f"{'.'.join(str(part) for part in problem['loc']) or 'header'}: {problem['msg']}"
        for problem in error.errors(include_url=False, include_input=False)
    ]


def _stored_invalid(problems: list[str], *, cause: BaseException | None = None) -> DmwError:
    return DmwError(
        ErrorCode.STORED_CONTENT_INVALID,
        f"A stored file does not match the format {TOOL_FORMAT}.",
        details={"format": TOOL_FORMAT, "problems": list(problems)},
        cause=cause,
    )
