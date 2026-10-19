"""Every tool of the MCP endpoint, by name: exactly the tools module C declares to steps
(`DMW_TOOLS`); a test holds the two together."""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.api.mcp.tools.corpus import ReadSourceText, SearchCorpus
from dmw.api.mcp.tools.model import (
    ReadCompetencyQuestions,
    ReadOntologySlice,
    SearchOntologyTerms,
)
from dmw.api.mcp.tools.outputs import ProposeChangeSet, RunChecks, SubmitAnnotations
from dmw.api.mcp.tools.threads import ReadThreadEntries, SearchThreads

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.api.mcp.tool_framework import McpTool

MCP_TOOLS: Final[Mapping[str, McpTool]] = MappingProxyType(
    {
        tool.name: tool
        for tool in (
            ReadSourceText(),
            SearchCorpus(),
            SearchOntologyTerms(),
            ReadOntologySlice(),
            ReadCompetencyQuestions(),
            SearchThreads(),
            ReadThreadEntries(),
            ProposeChangeSet(),
            RunChecks(),
            SubmitAnnotations(),
        )
    }
)
