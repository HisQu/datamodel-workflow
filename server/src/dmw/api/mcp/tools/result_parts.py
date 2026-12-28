"""A result larger than one answer gives, read in parts (mcp-endpoint.md, Results in parts).

Any tool's result over `maximum_inline_result_characters` is cut, as the compact JSON text an
answer would carry whole, into parts that each fit an answer; the settings keep their number
within half the turn's calls. The call gets the first part, and `read_result_part` gives the
others to the same turn. So an agent reads a large result with the tools it has, and its client
never spills it into a file outside the Run's box."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar, Final, override

from pydantic import Field

from dmw.api.mcp.tool_framework import (
    CallLine,
    McpToolSchema,
    ResultPart,
    ToolResult,
    ToolTitle,
    TypedTool,
)
from dmw.api.mcp.tools.thread_entry_values import fitting_text
from dmw.kernel.config import RESULT_PART_ENVELOPE_CHARACTERS

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.accounts import Action
    from dmw.api.mcp.tool_framework import ToolContext
    from dmw.kernel.ids import TurnId
    from dmw.threads import HeldResult, ResultParts

READ_RESULT_PART: Final = "read_result_part"


def first_part(
    held_results: ResultParts, turn_id: TurnId, tool: str, whole: str, *, limit: int
) -> ResultPart:
    """Holds the result's JSON text `whole` for the turn in parts that each fit an answer of
    `limit` characters, and gives the first."""
    return _part(held_results.hold(turn_id, tool, _parts(whole, limit)), 1)


def part_answer(part: ResultPart) -> dict[str, JsonValue]:
    """The MCP result: the sentence that says how to go on, then the part as it is."""
    after = (
        f'Call {READ_RESULT_PART} with result "{part.result}" and part {part.part + 1} next.'
        if part.part < part.parts
        else "This is the last part."
    )
    sentence = (
        f"Part {part.part} of {part.parts} of {part.tool}'s result, too large for one answer. "
        f"Join all parts in order: together they are one JSON text, a part alone is not. {after}"
    )
    return {
        "content": [{"type": "text", "text": f"{sentence}\n\n{part.text}"}],
        "structuredContent": part.model_dump(mode="json"),
        "isError": False,
    }


def _parts(whole: str, limit: int) -> list[str]:
    """Each part as long as its escaped form in an answer allows: at least half its room."""
    room = limit - RESULT_PART_ENVELOPE_CHARACTERS
    parts: list[str] = []
    offset = 0
    while offset < len(whole):
        parts.append(fitting_text(whole, offset, room))
        offset += len(parts[-1])
    return parts


def _part(held: HeldResult, number: int) -> ResultPart:
    return ResultPart(
        result=held.result_id,
        tool=held.tool,
        part=number,
        parts=len(held.parts),
        text=held.parts[number - 1],
    )


class ReadResultPartInput(McpToolSchema):
    result: str = Field(min_length=1, max_length=64)
    """As the first part names it."""
    part: int = Field(ge=1)


class ReadResultPart(TypedTool[ReadResultPartInput]):
    name: ClassVar[str] = READ_RESULT_PART
    title: ClassVar[ToolTitle] = ToolTitle(
        "Read on in a long result", "In einem langen Ergebnis weiterlesen"
    )
    description: ClassVar[str] = (
        "Read another part of a tool result too large for one answer. That answer names the "
        "result and its number of parts; join the parts in order into one JSON text."
    )
    action: ClassVar[Action | None] = None
    """No right of its own: the call that made the result was admitted, and only its turn
    reads the parts."""
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Read on in {tool}'s result → part {part} of {parts}",
        de="Im Ergebnis von {tool} weitergelesen → Teil {part} von {parts}",
    )

    @property
    @override
    def input_model(self) -> type[ReadResultPartInput]:
        return ReadResultPartInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return ResultPart

    @override
    async def run(self, context: ToolContext, arguments: ReadResultPartInput) -> ToolResult:
        held = context.threads.tool_support.result_parts.held(
            context.active.turn.turn_id, arguments.result, arguments.part
        )
        return ToolResult(
            output=_part(held, arguments.part),
            recorded_arguments={"result": arguments.result, "part": arguments.part},
            result_summary={"tool": held.tool, "part": arguments.part, "parts": len(held.parts)},
            references_read=(),
        )
