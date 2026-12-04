"""A tool written by hand as the file it is stored as (processes.md P-2; IM-WORKFLOW-LISTS
"A tool is a script one can read and edit as code"): the header and the code in one text,
read into the tool's content with the stored format's own parser, and the file a new tool
starts from. Pure: nothing is stored or run here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.process.tools import (
    ModelUse,
    ToolContent,
    ToolInput,
    ToolLimits,
    ToolOutput,
    ToolRuntime,
    parse_tool,
    serialise_tool,
)
from dmw.content.process.value_kinds import ValueKind
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from dmw.kernel.ids import ItemId


@dataclass(frozen=True, slots=True)
class ToolFileReading:
    """What a tool file's text says: its content, or every problem that keeps it from being
    one (both never)."""

    content: ToolContent | None
    problems: tuple[str, ...]


def read_tool_file_text(text: str) -> ToolFileReading:
    """The tool a file's text holds, as the stored format reads it (`tools.parse_tool`). The
    header's `item_id` is checked as any stored file's is; the item it is saved as is the
    caller's, since a copy or a new tool takes its own."""
    try:
        stored = parse_tool(text.encode())
    except DmwError as error:
        if error.code is not ErrorCode.STORED_CONTENT_INVALID:
            raise
        problems = error.details.get("problems")
        listed = tuple(str(problem) for problem in problems) if isinstance(problems, list) else ()
        return ToolFileReading(content=None, problems=listed or (error.message,))
    return ToolFileReading(content=stored.content, problems=())


_STARTER_CODE: Final = """\
# /// script
# requires-python = ">=3.12"
# dependencies = []
#
# [tool.uv]
# exclude-newer = "2026-11-01T00:00:00Z"
# ///
from dmw_tool_sdk import read_request, write_result

request = read_request()
text = request["inputs"]["text"]
write_result({"result": text})
"""

STARTER_TOOL: Final = ToolContent(
    kind="tool",
    name="new_tool",
    description="Say in one sentence what this tool does.",
    runtime=ToolRuntime.PYTHON,
    model_use=ModelUse.NONE,
    inputs={"text": ToolInput(accepts=(ValueKind.TEXT,), required=True)},
    outputs={"result": ToolOutput(kind=ValueKind.TEXT)},
    limits=ToolLimits(timeout_seconds=60, memory_megabytes=512, output_megabytes=16),
    code=_STARTER_CODE,
)
"""What a new tool starts from: one text in, one text out, the smallest valid Python tool,
which a person renames, declares and rewrites (provisional, the E3 coder's starter)."""


def starter_tool_file(item_id: ItemId) -> str:
    """The starter tool as the file a new tool with ID `item_id` is stored as."""
    return serialise_tool(item_id, STARTER_TOOL).decode()
