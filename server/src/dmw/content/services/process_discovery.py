"""Search and reverse usages at the caller's bound content version."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.domain.collections import CollectionKind
from dmw.content.process.discovery.ranking import rank_items
from dmw.content.services.context import in_worker_thread
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.process.discovery.index import ProcessIndex, ProcessUsage
    from dmw.content.process.discovery.ranking import RankedItem
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.content.services.context import ContentContext
    from dmw.kernel.refs import CollectionVersionRef


class ProcessDiscoveryService:
    def __init__(self, context: ContentContext) -> None:
        self._context = context

    async def find(
        self,
        version: CollectionVersionRef,
        query: str,
        *,
        kinds: Sequence[ProjectItemKind] | None = None,
        limit: int = 10,
    ) -> tuple[RankedItem, ...]:
        self._context.checked_page_size(limit)
        if len(query) > self._context.maximum_search_query_characters:
            raise DmwError(ErrorCode.INVALID_VALUE, "The search query is too long.")
        index = await self.index_at(version)
        items = (
            item
            for item in index.items
            if item.kind.is_process_definition and (kinds is None or item.kind in kinds)
        )
        return rank_items(query, items, limit=limit)

    async def usages(self, version: CollectionVersionRef, ref: str) -> tuple[ProcessUsage, ...]:
        """A bare ID matches all pins; an exact version matches only that version."""
        key = str(VersionRef.parse(ref)) if "@" in ref else str(ItemId.parse(ref))
        index = await self.index_at(version)
        return index.usages.get(key, ())

    async def index_at(self, version: CollectionVersionRef) -> ProcessIndex:
        await self._context.collection(version.collection_id, CollectionKind.PROJECT_CONTENT)
        context = self._context
        return await in_worker_thread(
            lambda: context.process_indexes.at(
                version,
                context.open_store(version.collection_id),
                context.item_files,
                context.step_catalogue,
            )
        )
