"""The step catalogue: what steps may name, declared where it is implemented (W-12).

Module B checks definitions against this through its `StepCatalogue` port and never
imports module C. Selector versions come from the renderers in `rendering.py`, compaction
methods from `compaction.py`, and the DMW tools from `DMW_TOOLS`, which the MCP endpoint
implements one by one (a test holds the two lists together).
"""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final, final

from dmw.content import CatalogueTool, PartKind, SelectorKind
from dmw.threads.preparation.compaction import compaction_parameter_problems

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue

DMW_TOOLS: Final[Mapping[str, CatalogueTool]] = MappingProxyType(
    {
        tool.name: tool
        for tool in (
            CatalogueTool("read_source_text", submits=None),
            CatalogueTool("search_corpus", submits=None),
            CatalogueTool("search_ontology_terms", submits=None),
            CatalogueTool("read_ontology_slice", submits=None),
            CatalogueTool("read_competency_questions", submits=None),
            CatalogueTool("search_threads", submits=None),
            CatalogueTool("read_thread_entries", submits=None),
            CatalogueTool("propose_change_set", submits=PartKind.CHANGE_SET),
            CatalogueTool("run_checks", submits=None),
            CatalogueTool("submit_annotations", submits=PartKind.ANNOTATIONS),
        )
    }
)
"""The MCP endpoint's tools of M3 (mcp-endpoint.md, Tools)."""

SELECTOR_VERSIONS: Final[Mapping[SelectorKind, frozenset[int]]] = MappingProxyType(
    {kind: frozenset({1}) for kind in SelectorKind}
)
"""Every selector kind renders at version 1 (`rendering.py`)."""


@final
class ThreadsStepCatalogue:
    """`StepCatalogue` of module C."""

    __slots__ = ()

    def tool(self, name: str) -> CatalogueTool | None:
        return DMW_TOOLS.get(name)

    def selector_versions(self, kind: SelectorKind) -> frozenset[int]:
        return SELECTOR_VERSIONS.get(kind, frozenset())

    def compaction_parameter_problems(
        self,
        method: str,
        version: int,
        parameters: Mapping[str, JsonValue],
        placeholder_names: frozenset[str],
    ) -> Sequence[str] | None:
        return compaction_parameter_problems(method, version, parameters, placeholder_names)
