"""`run_tool` (W2-6, processes.md P-5, P-10; ADR-0016): the agent runs a reviewed tool
version its turn may run, on the Thread's connector, and gets the tool's outputs back.

Module C decides which versions the turn may run, prepares and records the run, and waits
for its result (`AgentToolRuns`); the run itself is a tool turn on the host's PC, with the
tool's own limits and the PC owner's consent. The call records the tool and the digests
of the values it was given, not the values: the run's `tool_turn_requested` entry holds
them.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar, override

from pydantic import Field, JsonValue

from dmw.api.mcp.tool_framework import CallLine, McpToolSchema, ToolResult, ToolTitle, TypedTool
from dmw.kernel.reference_texts import VersionRefText
from dmw.kernel.refs import ThreadEntryRef, VersionRef
from dmw.threads import RUN_TOOL, tool_value_digest

if TYPE_CHECKING:
    from dmw.accounts import Action
    from dmw.api.mcp.tool_framework import ToolContext


class RunToolInput(McpToolSchema):
    tool: VersionRefText
    """The tool version, exactly as the turn note or the skill's Tools section names it."""
    parameters: dict[str, JsonValue] = Field(default_factory=dict)
    """The tool's parameters by name; a missing one takes its default."""
    inputs: dict[str, JsonValue] = Field(default_factory=dict)
    """The tool's inputs by name, each a value of a kind the input accepts."""


class ToolOutputValue(McpToolSchema):
    kind: str
    value: JsonValue


class RunToolOutput(McpToolSchema):
    tool: str
    run: str
    """The Thread entry that recorded the run's result (`<thread id>#<number>`)."""
    outputs: dict[str, ToolOutputValue]


class RunTool(TypedTool[RunToolInput]):
    name: ClassVar[str] = RUN_TOOL
    title: ClassVar[ToolTitle] = ToolTitle("Run a tool", "Werkzeug ausführen")
    description: ClassVar[str] = (
        "Run a reviewed DMW tool version this turn may run, on the host's PC, and get its "
        "outputs; never run a DMW tool in a shell."
    )
    action: ClassVar[Action | None] = None
    """The turn decides: only the tools its step, skills and messages give it."""
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Ran the tool {tool_name} → {outputs:output|outputs}",
        de="Werkzeug {tool_name} ausgeführt → {outputs:Ausgabe|Ausgaben}",
    )

    @property
    @override
    def input_model(self) -> type[RunToolInput]:
        return RunToolInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return RunToolOutput

    @override
    async def run(self, context: ToolContext, arguments: RunToolInput) -> ToolResult:
        tool = VersionRef.parse(arguments.tool)
        answer = await context.threads.tool_runs.run(
            context.active, tool=tool, parameters=arguments.parameters, inputs=arguments.inputs
        )
        run = ThreadEntryRef(
            thread_id=context.active.turn.thread_id, entry_number=answer.finished_entry
        )
        return ToolResult(
            output=RunToolOutput(
                tool=str(tool),
                run=str(run),
                outputs={
                    name: ToolOutputValue(kind=output.value_kind.value, value=output.value)
                    for name, output in sorted(answer.outputs.items())
                },
            ),
            recorded_arguments={
                "tool": str(tool),
                "parameters": dict(arguments.parameters),
                "inputs": {
                    name: tool_value_digest(value) for name, value in arguments.inputs.items()
                },
            },
            result_summary={
                "tool_name": answer.tool_name,
                "turn_id": str(answer.turn_id),
                "request_entry": answer.request_entry,
                "finished_entry": answer.finished_entry,
                "outputs": len(answer.outputs),
            },
            references_read=(str(tool), str(run)),
        )
