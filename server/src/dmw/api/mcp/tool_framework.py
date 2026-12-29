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

from dmw.api.mcp.client_schemas import client_schema
from dmw.kernel.bounded_cache import BoundedCache
from dmw.threads import CallLine, fill_call_line, found_call_line

__all__ = ["CallLine", "fill_call_line", "found_call_line"]

if TYPE_CHECKING:
    from dmw.accounts import Action, Principal
    from dmw.api.merge_rules import MergeRules
    from dmw.api.routes.content.dependencies import LibraryPins
    from dmw.content import ContentModule
    from dmw.kernel.config import McpEndpointSettings
    from dmw.threads import ActiveTurn, LoadedThread, ThreadsModule, ToolCallLine


class McpToolSchema(BaseModel):
    """Base of every tool input and output: unknown input fields are errors."""

    model_config = ConfigDict(frozen=True, extra="forbid", use_attribute_docstrings=True)


class ResultPart(McpToolSchema):
    """Any tool's answer when its result is larger than one answer gives
    (`maximum_inline_result_characters`): one part of it (mcp-endpoint.md, Results in parts)."""

    result: str
    """Names the result to `read_result_part`."""
    tool: str
    """The tool whose result this is."""
    part: int
    parts: int
    text: str
    """This part of the result's JSON text. The parts joined in order are that one JSON text;
    a part alone is no JSON."""


@dataclass(frozen=True, slots=True)
class ToolContext:
    content: ContentModule
    threads: ThreadsModule
    loaded: LoadedThread
    active: ActiveTurn
    principal: Principal
    """The host: the agent acts with the host's rights (Q-42)."""
    pins: LibraryPins
    """Module A's admission of library pins, beyond the tool's project action (JD-2)."""
    merge_rules: MergeRules
    """Module A's self-merge fact for the project's reviews (ADR-0028-D1, D3)."""
    settings: McpEndpointSettings


@dataclass(frozen=True, slots=True)
class ToolScope:
    """What an agent session may do: a tool's published schema offers only that."""

    item_kinds: frozenset[str]
    """The item kinds its turns may propose changes to; empty when none names any."""
    maximum_input_type_bytes: int
    """The budget of the published input schema's type (`threads.mcp_endpoint`)."""


@dataclass(frozen=True, slots=True)
class ToolResult:
    output: McpToolSchema
    recorded_arguments: dict[str, JsonValue]
    result_summary: dict[str, JsonValue]
    references_read: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ToolTitle:
    """A tool's name as people read it, in each UI language."""

    en: str
    de: str

    def shown(self, language: str | None) -> str:
        """The name for a reader's language, such as `de-at`; English for any other."""
        return self.de if language is not None and language.split("-")[0] == "de" else self.en


class McpTool(ABC):
    """One tool of the endpoint, whatever its input type."""

    name: ClassVar[str]
    title: ClassVar[ToolTitle]
    """Shown where a person sees what a step may call; never sent to an agent."""
    description: ClassVar[str]
    action: ClassVar[Action | None]
    """The project action the host needs, or `None` when the turn's step decides."""
    call_line: ClassVar[CallLine | None] = None
    """What the Thread view shows for a call that succeeded; `None`: a generic line."""
    omitted_shape: ClassVar[str] = (
        "Its fields are left out to fit this schema; a wrong one is refused with its path."
    )
    """Where an agent finds the shape of a union branch the published schema leaves out."""

    @property
    @abstractmethod
    def input_model(self) -> type[McpToolSchema]: ...

    @property
    @abstractmethod
    def output_model(self) -> type[McpToolSchema]: ...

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

    def input_schema(self, scope: ToolScope) -> dict[str, JsonValue]:  # noqa: ARG002 - for overrides
        """The input model's schema for this session; override to name only what it may do."""
        return self.input_model.model_json_schema()

    def descriptor(self, scope: ToolScope) -> dict[str, JsonValue]:
        """The tool as `tools/list` shows it: the client projection of its models, built once
        per scope; read only."""
        return _DESCRIPTORS.get_or_build(
            (self.name, scope),
            lambda: {
                "name": self.name,
                "description": self.description,
                "inputSchema": client_schema(
                    self.input_schema(scope),
                    maximum_type_bytes=scope.maximum_input_type_bytes,
                    omitted_shape=self.omitted_shape,
                ),
                "outputSchema": _or_in_parts(client_schema(self.output_model.model_json_schema())),
            },
        )


def _or_in_parts(output: dict[str, JsonValue]) -> dict[str, JsonValue]:
    """A tool's output schema, or one part of its result: clients check an answer's
    structured content against the schema."""
    part = client_schema(ResultPart.model_json_schema())
    return output if output == part else {"type": "object", "anyOf": [output, part]}


_DESCRIPTORS: Final = BoundedCache[tuple[str, ToolScope], dict[str, JsonValue]](maximum=256)
"""Published descriptors by tool and scope: projecting the largest schema takes ~50 ms."""


class TypedTool[InputT: McpToolSchema](McpTool):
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
