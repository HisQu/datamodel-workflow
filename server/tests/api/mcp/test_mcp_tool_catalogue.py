"""The MCP endpoint implements exactly the tools module C lets steps name (workflows.md
W-12, mcp-endpoint.md, Tools), each with an input and an output schema."""

from __future__ import annotations

from dmw.api.mcp.tool_framework import ToolScope
from dmw.api.mcp.tools.registry import MCP_TOOLS
from dmw.threads import DMW_TOOLS


def test_the_endpoint_implements_exactly_the_declared_tools() -> None:
    assert set(MCP_TOOLS) == set(DMW_TOOLS)


def test_every_tool_declares_typed_input_and_output() -> None:
    for name, tool in MCP_TOOLS.items():
        descriptor = tool.descriptor(
            ToolScope(item_kinds=frozenset(), maximum_input_type_bytes=4800)
        )
        assert descriptor["name"] == name
        assert isinstance(descriptor["inputSchema"], dict)
        assert isinstance(descriptor["outputSchema"], dict)
        assert descriptor["inputSchema"].get("type") == "object"
