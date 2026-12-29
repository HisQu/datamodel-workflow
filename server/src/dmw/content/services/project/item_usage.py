"""An item's usage, for its page (authoring-ui AU-5, build plan M2-B5): the versions `main`
held, each with the merged change set that brought it, whose origin names the Thread and
so the Workflow that made it (processes.md P-13); and the steps, skills and Workflows at a
model version that read the item; and what taking over the versions around it does (his 19 Dec
12:20 word, "runs also started on the items we want to take over")."""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.change_sets import ChangeSetState
from dmw.content.project.item_kinds import item_paths
from dmw.content.services.change_sets.dependent_moves import taken_over_at
from dmw.content.services.context import in_worker_thread
from dmw.content.services.project.item_usage_reads import held_versions, item_readers
from dmw.content.versioning.branch_operations import first_commit_after
from dmw.content.versioning.main_history import FirstParentHistory
from dmw.kernel.bounded_cache import BoundedCache
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.content.services.change_sets.dependent_moves import TakenOver
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.process_items import ProcessItemService
    from dmw.content.services.project.item_usage_reads import HeldVersion, ItemReader
    from dmw.content.services.project.project_content import ProjectContentService
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import VersionRef


@dataclass(frozen=True, slots=True)
class ItemVersionOrigin:
    reference: VersionRef
    introduced_in: CollectionVersionRef
    """The model version that brought it."""
    change_set: ChangeSetRecord | None
    """The merged change set whose merge brought it; `None` if no merge did (the first
    commit, or a direct commit)."""


@dataclass(frozen=True, slots=True)
class ItemUsageReport:
    model_version: CollectionVersionRef
    """The version the readers were read at."""
    reference: VersionRef
    """The item at that version."""
    kind: ProjectItemKind
    versions: tuple[ItemVersionOrigin, ...]
    """Newest first."""
    readers: tuple[ItemReader, ...]


CACHED_TAKE_OVERS: Final = 64
"""Take-over reads kept, by model version and item: a version never changes, so each stays
right, and an item page visited again reads nothing."""


@final
class ItemUsageService:
    __slots__ = ("_context", "_process_items", "_project_content", "_take_overs")

    def __init__(
        self,
        context: ContentContext,
        project_content: ProjectContentService,
        process_items: ProcessItemService,
    ) -> None:
        self._context = context
        self._project_content = project_content
        self._process_items = process_items
        self._take_overs: BoundedCache[tuple[CollectionVersionRef, ItemId], TakenOver] = (
            BoundedCache(CACHED_TAKE_OVERS)
        )

    async def item_usage(
        self, model_version: CollectionVersionRef, item_id: ItemId
    ) -> ItemUsageReport:
        """`RESOURCE_NOT_FOUND` if the model version has no item with this ID."""
        reference = await self._process_items.find_item(model_version, item_id)
        kind = (await self._project_content.open_item(reference)).kind
        collection_id = model_version.collection_id
        main_branch = self._context.main_branch

        def read() -> tuple[list[HeldVersion], list[ItemReader]]:
            store = self._context.open_store(collection_id)
            head = store.read_reference(main_branch)
            if head is None:
                raise DmwError(
                    ErrorCode.STORED_CONTENT_INVALID,
                    "The project content repository has no main branch.",
                    details={"collection_id": str(collection_id)},
                )
            return (
                held_versions(store, head, kind, item_id),
                item_readers(store, model_version.commit, self._context.item_files, item_id),
            )

        versions, readers = await in_worker_thread(read)
        merged = await self._context.records.change_sets.list_for_collection(
            collection_id, ChangeSetState.MERGED, self._context.maximum_listed_items
        )
        by_merge_commit = {
            record.merge.merge_commit: record for record in merged if record.merge is not None
        }
        return ItemUsageReport(
            model_version=model_version,
            reference=reference,
            kind=kind,
            versions=tuple(
                ItemVersionOrigin(
                    reference=held.reference,
                    introduced_in=CollectionVersionRef(
                        collection_id=collection_id, commit=held.introduced_in
                    ),
                    change_set=by_merge_commit.get(held.introduced_in),
                )
                for held in versions
            ),
            readers=tuple(readers),
        )

    async def first_written(
        self, kind: ProjectItemKind, brought: Mapping[VersionRef, ChangeSetRecord]
    ) -> frozenset[VersionRef]:
        """Of these item versions of one kind, each with the merged change set that brought it,
        those its proposal's first commit wrote, as whoever opened it. The others came with a
        later commit, by hand or by another turn, which the change set's origin does not name."""

        def written(item: VersionRef, record: ChangeSetRecord) -> bool:
            if record.merge is None:
                return False
            store, base = self._context.open_store(record.collection_id), record.base_commit
            first = first_commit_after(store, base=base, head=record.merge.change_set_head)
            summary, paths = store.commit_summary(first), item_paths(kind, item.item_id)
            return (
                summary is not None
                and summary.author == record.opened_by
                and FirstParentHistory(store, first, 1).held(paths, item.version)
                and not FirstParentHistory(store, base, 1).held(paths, item.version)
            )

        return await in_worker_thread(
            lambda: frozenset(item for item, record in brought.items() if written(item, record))
        )

    async def take_over(self, model_version: CollectionVersionRef, item_id: ItemId) -> TakenOver:
        """The moves that take over, at the model version, the versions around the item: its
        own pins to older versions move to the versions there, and so does every pin to an older
        version of it, with the cascade; the "Take over new versions" Run proposes them.
        `RESOURCE_NOT_FOUND` if the model version has no item with this ID. Kept by model version
        and item (`CACHED_TAKE_OVERS`): the item page reads it on every visit."""
        read = partial(taken_over_at, self._context, model_version, item_id)
        return await in_worker_thread(
            partial(self._take_overs.get_or_build, (model_version, item_id), read)
        )
