"""Tools: one script with its interface in a TOML header (processes.md P-2, ADR-0015).

    // /// dmw-tool
    // format = "dmw-tool/1"
    // item_id = "0192f0d2-…"
    // name = "expand_abbreviations"
    // …
    // ///
    import { readRequest, writeResult } from "./dmw-tool-sdk.mjs";

The header is the comment lines between `/// dmw-tool` and `///`, each with the line
comment prefix of the tool's runtime: `// ` for a Node module (`.mjs`), `# ` for a Python
script (`.py`); an empty TOML line is the bare prefix. The server parses it with `tomllib`
and validates it here; it never runs the code. The code after the header is stored byte
for byte. A Python tool's code starts with its PEP 723 `script` block, the pinned
environment it runs in (`tool_environments.py`). DMW writes the header in one canonical
form, so equal content gives equal bytes; any valid TOML header is read.
"""

from __future__ import annotations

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

from dmw.content.process.definition_values import DefinitionModel, ItemName, KeyName, is_unset
from dmw.content.process.lifecycle import LIFECYCLE_FIELD, OptionalLifecycle
from dmw.content.process.tool_environments import PythonEnvironment, python_environment_problems
from dmw.content.process.translations import ToolPart, ToolTranslations, translated_part
from dmw.content.process.value_kinds import ValueKind, tool_output_kinds
from dmw.content.process.vocabulary_types import KIND_OF_FIELD, KindOf
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from collections.abc import Mapping

TOOL_FORMAT: Final = "dmw-tool/1"
HEADER_START: Final = "/// dmw-tool"
HEADER_END: Final = "///"
MAXIMUM_TOOL_VALUES: Final = 20

ToolDescription = Annotated[
    str, StringConstraints(min_length=1, max_length=500, pattern=r"^[^\n]*$")
]
"""One sentence on one line."""


class ToolRuntime(StrEnum):
    NODE = "node"
    """A JavaScript module run by the connector's Node (`.mjs`)."""
    PYTHON = "python"
    """A Python script run in the environment its PEP 723 block pins (`.py`)."""

    @property
    def comment_prefix(self) -> str:
        """The line comment prefix the header lines carry."""
        return _COMMENT_PREFIXES[self]

    @property
    def file_suffix(self) -> str:
        return _FILE_SUFFIXES[self]


_COMMENT_PREFIXES: Final = MappingProxyType({ToolRuntime.NODE: "//", ToolRuntime.PYTHON: "#"})
_FILE_SUFFIXES: Final = MappingProxyType({ToolRuntime.NODE: ".mjs", ToolRuntime.PYTHON: ".py"})
TOOL_FILE_SUFFIXES: Final = tuple(_FILE_SUFFIXES.values())
"""Every suffix a tool file may have, one per runtime."""


class ModelUse(StrEnum):
    NONE = "none"
    EMBEDDING = "embedding"
    """Embeds text with the model its `[model]` table names (vector-search.md V-4)."""


class ModelLocation(StrEnum):
    LOCAL = "local"
    """The tool loads the model from the connector's model folder (`model_folder()`) and
    runs it on the host's PC: no route, no key, no payment, no provider contact."""
    API = "api"
    """An embedding API. Declared, but refused at preparation and admission until API
    embeddings go through GTA (ADR-0020)."""


ModelId = Annotated[
    str,
    StringConstraints(
        min_length=1, max_length=200, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]*(/[A-Za-z0-9_.-]+)?$"
    ),
]
"""A model's ID as its hub names it: `<owner>/<name>` or `<name>`."""
ModelRevision = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{40}$")]
"""The exact checkpoint: the model repository's full commit ID."""


class ToolModel(DefinitionModel):
    """The model an embedding tool uses (`[model]`): its identity is part of the reviewed
    tool version, of every run's frozen input and of its run digest."""

    location: ModelLocation
    id: ModelId
    revision: ModelRevision
    dimension: Annotated[int, Field(ge=1, le=65_536)]


class _Labelled(DefinitionModel):
    """The base of a tool's input, setting and output: `label` comes first and is left out
    when unset, so files written before it keep their bytes."""

    label: ItemName | None = Field(default=None, exclude_if=is_unset)
    """What a person reads in its name's place; its name where it has none."""


class ToolInput(_Labelled):
    accepts: tuple[ValueKind, ...] = Field(min_length=1)
    required: bool
    description: ToolDescription | None = None


class BooleanParameter(_Labelled):
    type: Literal["boolean"]
    default: StrictBool | None = None
    description: ToolDescription | None = None


class IntegerParameter(_Labelled):
    type: Literal["integer"]
    minimum: StrictInt | None = None
    maximum: StrictInt | None = None
    default: StrictInt | None = None
    description: ToolDescription | None = None


class NumberParameter(_Labelled):
    type: Literal["number"]
    minimum: StrictInt | StrictFloat | None = None
    maximum: StrictInt | StrictFloat | None = None
    default: StrictInt | StrictFloat | None = None
    description: ToolDescription | None = None


class StringParameter(_Labelled):
    type: Literal["string"]
    pattern: Annotated[str, StringConstraints(min_length=1, max_length=500)] | None = None
    default: StrictStr | None = None
    description: ToolDescription | None = None


class EnumParameter(_Labelled):
    type: Literal["enum"]
    values: tuple[KeyName, ...] = Field(min_length=1, max_length=100)
    default: KeyName | None = None
    description: ToolDescription | None = None


type ToolParameter = Annotated[
    BooleanParameter | IntegerParameter | NumberParameter | StringParameter | EnumParameter,
    Field(discriminator="type"),
]


class ToolOutput(_Labelled):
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
    translations: ToolTranslations = None
    runtime: ToolRuntime
    model_use: ModelUse
    model: ToolModel | None = None
    """Required for `model_use = "embedding"`, absent for `none`."""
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
    lifecycle: OptionalLifecycle = None
    """`None` is active (process-governance.md PG-6)."""
    kind_of: KindOf = None
    """The more general item this one is a kind of (processes.md P-19); `None` for none."""

    @model_validator(mode="after")
    def _interface_is_consistent(self) -> Self:
        if (self.model_use is ModelUse.EMBEDDING) != (self.model is not None):
            message = (
                "an embedding tool names its model in a [model] table; a tool with "
                "model_use 'none' has none"
            )
            raise ValueError(message)
        producible = tool_output_kinds()
        for name, output in self.outputs.items():
            if output.kind not in producible:
                message = f"output '{name}': a tool cannot produce a '{output.kind}' value"
                raise ValueError(message)
        for language, translation in (self.translations or {}).items():
            for part, names in self._declared().items():
                unknown = sorted(set().union(*translation.texts(part)) - set(names))
                if unknown:
                    message = f"translations.{language}: no {part} named {', '.join(unknown)}"
                    raise ValueError(message)
        for name, parameter in self.parameters.items():
            problem = _parameter_problem(parameter)
            if problem is not None:
                message = f"parameter '{name}': {problem}"
                raise ValueError(message)
        if self.runtime is ToolRuntime.PYTHON:
            _, problems = python_environment_problems(self.code)
            if problems:
                raise ValueError("; ".join(problems))
        return self

    def part_texts(
        self, language: str | None
    ) -> dict[ToolPart, dict[str, tuple[str | None, str | None]]]:
        """Each input's, setting's and output's label and description in `language`
        (`translated_part`), by name."""
        return {
            part: {
                name: translated_part(
                    part, name, (declared.label, declared.description), self.translations, language
                )
                for name, declared in parts.items()
            }
            for part, parts in self._declared().items()
        }

    def _declared(self) -> dict[ToolPart, Mapping[str, ToolInput | ToolParameter | ToolOutput]]:
        return {
            ToolPart.INPUT: self.inputs,
            ToolPart.SETTING: self.parameters,
            ToolPart.OUTPUT: self.outputs,
        }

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
            model=self.model,
        )

    @property
    def file_suffix(self) -> str:
        return self.runtime.file_suffix

    def python_environment(self) -> PythonEnvironment | None:
        """A Python tool's declared environment; `None` for a Node tool."""
        if self.runtime is not ToolRuntime.PYTHON:
            return None
        environment, _ = python_environment_problems(self.code)
        return environment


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
    model: ToolModel | None = None
    """The embedding model of a tool with `model_use = "embedding"`."""


@dataclass(frozen=True, slots=True)
class StoredTool:
    item_id: ItemId
    content: ToolContent


# ---------------------------------------------------------------- file format


def is_tool_file(content: bytes) -> bool:
    return _runtime_of_first_line(content) is not None


def _runtime_of_first_line(content: bytes) -> ToolRuntime | None:
    """The runtime whose comment prefix opens the header on the first line."""
    for runtime in ToolRuntime:
        if content.startswith(f"{runtime.comment_prefix} {HEADER_START}\n".encode()):
            return runtime
    return None


def parse_tool(content: bytes) -> StoredTool:
    """A tool file; `STORED_CONTENT_INVALID` with every problem if it is not one."""
    try:
        text = content.decode()
    except UnicodeDecodeError as error:
        raise _stored_invalid(["The file is not UTF-8."], cause=error) from error
    file_runtime = _runtime_of_first_line(content)
    if file_runtime is None:
        raise _stored_invalid([f"The file does not start with '// {HEADER_START}' or '# …'."])
    header, code = _split_header(text, file_runtime.comment_prefix)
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
    if fields.get("runtime", file_runtime.value) != file_runtime.value:
        problems.append(
            f"The header is written with '{file_runtime.comment_prefix}' comments, so its "
            f"runtime must be '{file_runtime.value}'."
        )
    if fields.get("model_use") == "completion":
        problems.append(
            "model_use 'completion' is reserved: a tool that writes text with an LLM is an "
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
        *(() if tool.kind_of is None else (f"{KIND_OF_FIELD} = {_toml_value(tool.kind_of)}",)),
    ]
    tables: list[tuple[str, dict[str, JsonValue]]] = [
        *(
            (f"translations.{compact_json_text(language)}", _fields(value))
            for language, value in sorted((tool.translations or {}).items())
        ),
        *((f"inputs.{name}", _fields(value)) for name, value in sorted(tool.inputs.items())),
        *(
            (f"parameters.{name}", _fields(value))
            for name, value in sorted(tool.parameters.items())
        ),
        *((f"outputs.{name}", _fields(value)) for name, value in sorted(tool.outputs.items())),
        *(() if tool.model is None else (("model", _fields(tool.model)),)),
        ("limits", _fields(tool.limits)),
        *(() if tool.lifecycle is None else ((LIFECYCLE_FIELD, _fields(tool.lifecycle)),)),
    ]
    for table, values in tables:
        lines.extend(["", f"[{table}]"])
        lines.extend(f"{key} = {_toml_value(value)}" for key, value in values.items())
    lines.append(HEADER_END)
    prefix = tool.runtime.comment_prefix
    header = "".join(f"{prefix} {line}\n" if line else f"{prefix}\n" for line in lines)
    return (header + tool.code).encode()


def _fields(model: DefinitionModel) -> dict[str, JsonValue]:
    dumped: dict[str, JsonValue] = model.model_dump(mode="json", exclude_none=True)
    return dumped


def _toml_value(value: JsonValue) -> str:
    """A TOML value for the header's restricted shapes: strings, booleans, numbers and
    arrays or maps of them. JSON's string escapes are valid TOML basic-string escapes."""
    if isinstance(value, list):
        return "[" + ", ".join(_toml_value(item) for item in value) + "]"
    if isinstance(value, dict):
        entries = (
            f"{compact_json_text(key)} = {_toml_value(item)}" for key, item in sorted(value.items())
        )
        return "{" + ", ".join(entries) + "}"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return compact_json_text(value)
    if isinstance(value, int | float):
        return repr(value)
    message = "a tool header holds only strings, booleans, numbers, arrays and maps"
    raise TypeError(message)


def _split_header(text: str, prefix: str) -> tuple[str, str]:
    """The header's TOML and the code after it; the first line is the opening line."""
    lines = text.split("\n")
    header: list[str] = []
    for index, line in enumerate(lines[1:], start=1):
        if line == f"{prefix} {HEADER_END}":
            return "\n".join(header), "\n".join(lines[index + 1 :])
        if line == prefix:
            header.append("")
        elif line.startswith(f"{prefix} "):
            header.append(line[len(prefix) + 1 :])
        elif line or index < len(lines) - 1:
            raise _stored_invalid([f"Header line {index + 1} is not a '{prefix} ' comment."])
    raise _stored_invalid([f"The header has no closing '{prefix} {HEADER_END}' line."])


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
