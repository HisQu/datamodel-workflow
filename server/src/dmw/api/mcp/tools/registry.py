"""Every tool of the MCP endpoint, by name: exactly the tools module C declares to steps
(`DMW_TOOLS`); a test holds the two together."""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.api.mcp.tools.change_sets import ReadChangeSet, ResubmitChangeSet
from dmw.api.mcp.tools.corpus import ReadSourceText, SearchCorpus
from dmw.api.mcp.tools.curation import ProposeTermCandidates
from dmw.api.mcp.tools.dmw_vocabularies import ReadDmwTerm, SearchDmwVocabulary
from dmw.api.mcp.tools.memories import ReadMemories, SaveMemory, SearchMemories
from dmw.api.mcp.tools.model import (
    ReadCompetencyQuestions,
    ReadOntologySlice,
    SearchOntologyTerms,
)
from dmw.api.mcp.tools.outputs import (
    ProposeChangeSet,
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
from dmw.api.mcp.tools.term_reads import FindTermUsage, ReadTermCards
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
            ReadTermCards(),
            FindTermUsage(),
            ReadCompetencyQuestions(),
            SearchReferenceVocabularies(),
            ReadReferenceConcept(),
            SearchDmwVocabulary(),
            ReadDmwTerm(),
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
            ProposeChangeSet(),
            RunChecks(),
            ReadChangeSet(),
            ResubmitChangeSet(),
            SubmitAnnotations(),
            SubmitInstanceData(),
            ProposeTermCandidates(),
        )
    }
)
