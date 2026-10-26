"""What every MCP tool is: a name, the project action it needs, typed input and output, and
what its call records (mcp-endpoint.md, Tools and What is recorded).

A tool reads with the Thread's bindings unless its input names an exact version, and
every result names the exact versions it read (NFR-16). Result bodies are not recorded;
the recorded arguments, summary and references are enough to produce them again.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar, override

from pydantic import BaseModel, ConfigDict, JsonValue

from dmw.threads import CallLine, fill_call_line, found_call_line

__all__ = ["CallLine", "fill_call_line", "found_call_line"]

if TYPE_CHECKING:
    from dmw.accounts import Action, Principal
    from dmw.api.routes.content.dependencies import AccessCheck
    from dmw.content import ContentModule
    from dmw.kernel.config import McpEndpointSettings
    from dmw.threads import ActiveTurn, LoadedThread, ThreadsModule, ToolCallLine


class McpToolSchema(BaseModel):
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
    access: AccessCheck
    """Module A's permission check, for admissions beyond the tool's project action."""
    settings: McpEndpointSettings


@dataclass(frozen=True, slots=True)
class ToolResult:
    output: McpToolSchema
    recorded_arguments: dict[str, JsonValue]
    result_summary: dict[str, JsonValue]
    references_read: tuple[str, ...]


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

    def descriptor(self) -> dict[str, JsonValue]:
        """The tool as `tools/list` shows it."""
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_model.model_json_schema(),
            "outputSchema": self.output_model.model_json_schema(),
        }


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
