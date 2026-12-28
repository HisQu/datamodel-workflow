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


def test_every_tool_has_its_own_name_for_people_in_each_language_unseen_by_agents() -> None:
    """Spec: DMW's product rule that what a person reads comes in all its languages (T-16);
    the name an agent calls stays the only one it is sent."""
    scope = ToolScope(item_kinds=frozenset(), maximum_input_type_bytes=4800)
    for language in ("en", "de"):
        titles = [tool.title.shown(language) for tool in MCP_TOOLS.values()]
        assert all(title.strip() and "_" not in title for title in titles)
        assert len(set(titles)) == len(MCP_TOOLS)
    for tool in MCP_TOOLS.values():
        assert tool.title.en != tool.title.de
        assert "title" not in tool.descriptor(scope)
