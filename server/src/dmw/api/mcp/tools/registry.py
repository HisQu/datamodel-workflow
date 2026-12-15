"""Every tool of the MCP endpoint, by name: exactly the tools module C declares to steps
(`DMW_TOOLS`); a test holds the two together."""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.api.mcp.tools.change_set_proposals import ProposeChangeSet
from dmw.api.mcp.tools.change_sets import ReadChangeSet, ResubmitChangeSet
from dmw.api.mcp.tools.corpus import DescribeCorpus, ReadSourceText, SearchCorpus
from dmw.api.mcp.tools.curation import ProposeTermCandidates
from dmw.api.mcp.tools.data_types import ReadDataType
from dmw.api.mcp.tools.dmw_vocabularies import ReadDmwTerm, SearchDmwVocabulary
from dmw.api.mcp.tools.item_tools import RunTool
from dmw.api.mcp.tools.memories import ReadMemories, SaveMemory, SearchMemories
from dmw.api.mcp.tools.model import (
    ReadCompetencyQuestions,
    ReadOntologySlice,
    SearchOntologyTerms,
    SelectOntologySlice,
)
from dmw.api.mcp.tools.outputs import (
    CheckInstanceData,
    RunChecks,
    SubmitAnnotations,
    SubmitInstanceData,
)
from dmw.api.mcp.tools.process_discovery import FindProcessItems, ItemUsages, ReadProcessGraph
from dmw.api.mcp.tools.process_items import (
    ListProcessItems,
    ListSkills,
    ReadProcessItem,
    ReadSkill,
    ReadSkillFile,
    ValidateDefinition,
)
from dmw.api.mcp.tools.reference_vocabularies import (
    ReadReferenceConcept,
    SearchReferenceVocabularies,
)
from dmw.api.mcp.tools.result_corrections import CorrectReviewedResult
from dmw.api.mcp.tools.result_parts import ReadResultPart
from dmw.api.mcp.tools.term_reads import FindTermUsage, ListOntologyModules, ReadTermCards
from dmw.api.mcp.tools.threads import ReadThreadEntries, SearchThreads

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.api.mcp.tool_framework import McpTool
    from dmw.threads import ToolCallLine

MCP_TOOLS: Final[Mapping[str, McpTool]] = MappingProxyType(
    {
        tool.name: tool
        for tool in (
            ReadSourceText(),
            SearchCorpus(),
            DescribeCorpus(),
            SearchOntologyTerms(),
            ReadOntologySlice(),
            SelectOntologySlice(),
            ReadTermCards(),
            FindTermUsage(),
            ListOntologyModules(),
            ReadCompetencyQuestions(),
            SearchReferenceVocabularies(),
            ReadReferenceConcept(),
            SearchDmwVocabulary(),
            ReadDmwTerm(),
            ReadDataType(),
            SearchThreads(),
            ReadThreadEntries(),
            SearchMemories(),
            ReadMemories(),
            SaveMemory(),
            ListSkills(),
            ReadSkill(),
            ReadSkillFile(),
            ListProcessItems(),
            FindProcessItems(),
            ItemUsages(),
            ReadProcessGraph(),
            ReadProcessItem(),
            ValidateDefinition(),
            RunTool(),
            ProposeChangeSet(),
            RunChecks(),
            ReadChangeSet(),
            ResubmitChangeSet(),
            SubmitAnnotations(),
            CheckInstanceData(),
            SubmitInstanceData(),
            CorrectReviewedResult(),
            ProposeTermCandidates(),
            ReadResultPart(),
        )
    }
)


def call_line(
    tool: str, arguments: dict[str, JsonValue], result_summary: dict[str, JsonValue]
) -> ToolCallLine | None:
    """A recorded call's line from its tool; `None` for a tool this server doesn't have."""
    found = MCP_TOOLS.get(tool)
    return None if found is None else found.summarize(arguments, result_summary)
