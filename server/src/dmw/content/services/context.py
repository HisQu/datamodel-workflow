"""What every content service needs, built once by `build_content_module`."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.model.collections import CollectionKind
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from dmw.content.corpus.import_input import ImportLimits
    from dmw.content.model.collections import CollectionRecord
    from dmw.content.model.segmentation import SegmentationLimits
    from dmw.content.records.ports import ContentRecords
    from dmw.content.versioning.ports import ReferenceName, VersionStore, VersionStoreProvider
    from dmw.kernel.ids import CollectionId


@dataclass(frozen=True, slots=True)
class ContentContext:
    provider: VersionStoreProvider
    records: ContentRecords
    main_branch_name: str
    main_branch: ReferenceName
    import_limits: ImportLimits
    segmentation_limits: SegmentationLimits
    maximum_listed_items: int
    now: Callable[[], datetime]

    async def collection(
        self, collection_id: CollectionId, kind: CollectionKind | None = None
    ) -> CollectionRecord:
        """The collection's record, or `RESOURCE_NOT_FOUND` (also if it is of another kind)."""
        await self.records.ensure_ready()
        record = await self.records.collections.find(collection_id)
        if record is None or (kind is not None and record.kind is not kind):
            resource_kind = "corpus" if kind is CollectionKind.CORPUS else "collection"
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                f"No {resource_kind} has this ID.",
                details={"resource_kind": resource_kind, "collection_id": str(collection_id)},
            )
        return record

    def open_store(self, collection_id: CollectionId) -> VersionStore:
        return self.provider.open(collection_id)

    def checked_page_size(self, limit: int) -> int:
        if not 1 <= limit <= self.maximum_listed_items:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"A page holds 1 to {self.maximum_listed_items} entries.",
                details={"setting": "content.maximum_listed_items", "limit": limit},
            )
        return limit


async def in_worker_thread[ResultT](work: Callable[[], ResultT]) -> ResultT:
    """Run blocking Git work off the event loop."""
    return await asyncio.to_thread(work)
