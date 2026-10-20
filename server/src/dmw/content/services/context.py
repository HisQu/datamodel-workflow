"""What every content service needs, built once by `build_content_module`."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from dmw.content.model.collections import CollectionKind
from dmw.content.process.discovery.index import ProcessIndexes
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from dmw.content.conflicts.model import ConflictRules
    from dmw.content.corpus.import_input import ImportLimits
    from dmw.content.model.collections import CollectionRecord
    from dmw.content.model.segmentation import SegmentationLimits
    from dmw.content.process.catalogue import StepCatalogue
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.records.ports import ContentRecords
    from dmw.content.search.ports import CorpusSearch
    from dmw.content.versioning.ports import ReferenceName, VersionStore, VersionStoreProvider
    from dmw.kernel.checks import CheckEngine
    from dmw.kernel.config import SecondReviewerPolicy
    from dmw.kernel.ids import CollectionId


_RESOURCE_KIND_OF_COLLECTION_KIND: Final = {
    CollectionKind.CORPUS: "corpus",
    CollectionKind.PROJECT_CONTENT: "project_content",
}


@dataclass(frozen=True, slots=True)
class ContentContext:
    provider: VersionStoreProvider
    records: ContentRecords
    main_branch_name: str
    main_branch: ReferenceName
    import_limits: ImportLimits
    segmentation_limits: SegmentationLimits
    item_files: ItemFileCodec
    check_engine: CheckEngine
    step_catalogue: StepCatalogue
    corpus_search: CorpusSearch
    maximum_search_query_characters: int
    maximum_listed_items: int
    maximum_edits_per_commit: int
    maximum_listed_diff_triples: int
    conflict_rules: ConflictRules
    maximum_listed_conflict_findings: int
    possible_duplicate_similarity: float
    maximum_comment_characters: int
    maximum_listed_discussion_entries: int
    executable_items_require_second_reviewer: SecondReviewerPolicy
    now: Callable[[], datetime]
    process_indexes: ProcessIndexes = field(default_factory=ProcessIndexes)

    async def collection(
        self, collection_id: CollectionId, kind: CollectionKind | None = None
    ) -> CollectionRecord:
        """The collection's record, or `RESOURCE_NOT_FOUND` (also if it is of another kind)."""
        await self.records.ensure_ready()
        record = await self.records.collections.find(collection_id)
        if record is None or (kind is not None and record.kind is not kind):
            resource_kind = (
                "collection" if kind is None else _RESOURCE_KIND_OF_COLLECTION_KIND[kind]
            )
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
