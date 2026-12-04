"""Read-only SPARQL over one project's knowledge data (K-6): every recorded result's
assertion and provenance graph, proposals included, and nothing of other projects."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from dmw.data.knowledge.services.context import KnowledgeContext
    from dmw.data.knowledge.services.extractions import Extractions
    from dmw.data.knowledge.store.ports import SolutionTable
    from dmw.kernel.ids import ProjectId


@final
class KnowledgeQueries:
    __slots__ = ("_context", "_extractions")

    def __init__(self, context: KnowledgeContext, extractions: Extractions) -> None:
        self._context = context
        self._extractions = extractions

    async def select(self, project_id: ProjectId, query: str) -> SolutionTable:
        policy = self._context.policy
        if not query.strip() or len(query) > policy.maximum_query_characters:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"A query has 1 to {policy.maximum_query_characters} characters.",
                details={"field": "query"},
            )
        records = await self._context.records.extractions.list_of_project(
            project_id, state=None, limit=None
        )
        await self._extractions.ensure_in_store(records)
        iris = self._context.iris
        graphs = [
            graph
            for record in records
            for graph in (
                iris.extraction(record.facts.key),
                iris.provenance_graph(record.facts.key),
            )
        ]
        return await self._context.store.select(
            query, graphs=graphs, maximum_solutions=policy.maximum_query_solutions
        )
