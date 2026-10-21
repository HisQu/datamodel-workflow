"""What every MCP tool is: a name, the project action it needs, typed input and output, and
what its call records (mcp-endpoint.md, Tools and What is recorded).

A tool reads with the Thread's bindings unless its input names an exact version, and
every result names the exact versions it read (NFR-16). Result bodies are not recorded;
the recorded arguments, summary and references are enough to produce them again.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar, Final, override

from pydantic import BaseModel, ConfigDict, JsonValue

from dmw.threads import ToolCallLine

if TYPE_CHECKING:
    from dmw.accounts import Action, Principal
    from dmw.content import ContentModule
    from dmw.kernel.config import McpEndpointSettings
    from dmw.threads import ActiveTurn, LoadedThread, ThreadsModule


class ToolModel(BaseModel):
    """Base of every tool input and output: unknown input fields are errors."""

    model_config = ConfigDict(frozen=True, extra="forbid", use_attribute_docstrings=True)


@dataclass(frozen=True, slots=True)
class ToolContext:
    content: ContentModule
    threads: ThreadsModule
    loaded: LoadedThread
    active: ActiveTurn
    principal: Principal
    """The host: the agent acts with the host's rights (Q-42)."""
    settings: McpEndpointSettings


@dataclass(frozen=True, slots=True)
class ToolResult:
    output: ToolModel
    recorded_arguments: dict[str, JsonValue]
    result_summary: dict[str, JsonValue]
    references_read: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CallLine:
    """How a tool says in one line what a call did and what came back, in each UI language.
    `{field}` names a recorded argument or a field of the result summary."""

    en: str
    de: str


_MAXIMUM_VALUE: Final = 80
_MAXIMUM_LINE: Final = 300


def _shown(value: JsonValue) -> str:
    """A recorded value as the line shows it: lists joined, long text cut."""
    if isinstance(value, list):
        text = ", ".join(_shown(part) for part in value)
    elif value is None:
        text = "\N{EN DASH}"
    else:
        text = str(value)
    return text if len(text) <= _MAXIMUM_VALUE else f"{text[: _MAXIMUM_VALUE - 1]}…"


def fill_call_line(
    line: CallLine, arguments: dict[str, JsonValue], result_summary: dict[str, JsonValue]
) -> ToolCallLine | None:
    """The line with the call's values, or `None` when it names a field the call lacks."""
    values = {name: _shown(value) for name, value in {**arguments, **result_summary}.items()}
    try:
        en, de = line.en.format_map(values), line.de.format_map(values)
    except (KeyError, IndexError, ValueError):
        return None
    return ToolCallLine(en=en[:_MAXIMUM_LINE], de=de[:_MAXIMUM_LINE])


def found_call_line(
    line: CallLine, arguments: dict[str, JsonValue], result_summary: dict[str, JsonValue]
) -> ToolCallLine | None:
    """A lookup's line, where `{outcome}` says whether the result summary's `found` holds."""
    found = result_summary.get("found")
    if not isinstance(found, bool):
        return None
    outcome = CallLine(
        en="found" if found else "not found", de="gefunden" if found else "nicht gefunden"
    )
    return fill_call_line(
        CallLine(
            en=line.en.replace("{outcome}", outcome.en),
            de=line.de.replace("{outcome}", outcome.de),
        ),
        arguments,
        result_summary,
    )


class McpTool(ABC):
    """One tool of the endpoint, whatever its input type."""

    name: ClassVar[str]
    description: ClassVar[str]
    action: ClassVar[Action | None]
    """The project action the host needs, or `None` when the turn's step decides."""
    call_line: ClassVar[CallLine | None] = None
    """What the Thread view shows for a call that succeeded; `None`: a generic line."""

    @property
    @abstractmethod
    def input_model(self) -> type[ToolModel]: ...

    @property
    @abstractmethod
    def output_model(self) -> type[ToolModel]: ...

    def validate(self, arguments: object) -> None:
        """Raises pydantic's `ValidationError` when the arguments fail the input schema."""
        self.input_model.model_validate(arguments)

    @abstractmethod
    async def call(self, context: ToolContext, arguments: object) -> ToolResult: ...

    def summarize(
        self, arguments: dict[str, JsonValue], result_summary: dict[str, JsonValue]
    ) -> ToolCallLine | None:
        """The call in one line, from what it recorded; override when a template can't say it."""
        if self.call_line is None:
            return None
        return fill_call_line(self.call_line, arguments, result_summary)

    def descriptor(self) -> dict[str, JsonValue]:
        """The tool as `tools/list` shows it."""
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_model.model_json_schema(),
            "outputSchema": self.output_model.model_json_schema(),
        }


class TypedTool[InputT: ToolModel](McpTool):
    """A tool whose `run` receives its validated input."""

    @property
    @abstractmethod
    @override
    def input_model(self) -> type[InputT]: ...

    @override
    async def call(self, context: ToolContext, arguments: object) -> ToolResult:
        return await self.run(context, self.input_model.model_validate(arguments))

    @abstractmethod
    async def run(self, context: ToolContext, arguments: InputT) -> ToolResult: ...
