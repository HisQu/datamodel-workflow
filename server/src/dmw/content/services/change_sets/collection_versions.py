"""Versions of any collection: history, resolution and item-level diffs.

The diff is by file, so by item. The triple-level diff of Turtle items (FR-VERSION-7) is
added in M2 on top of `ItemChange`, comparing the two blobs of a modified item.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.content.domain.collections import CollectionVersion
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.project_libraries import ProjectLibraryService
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, SegmentRef, VersionRef

if TYPE_CHECKING:
    from dmw.content.services.context import ContentContext
    from dmw.content.versioning.ports import CommitSummary, FileChangeKind
    from dmw.kernel.ids import CollectionId, ProjectId
    from dmw.kernel.refs import GitObjectId

type ExactReference = VersionRef | SegmentRef | CollectionVersionRef


@dataclass(frozen=True, slots=True)
class ItemChange:
    """How one item (one file) differs between two versions of a collection."""

    path: str
    kind: FileChangeKind
    old_blob: GitObjectId | None
    new_blob: GitObjectId | None


@final
class CollectionVersionService:
    __slots__ = ("_context", "_libraries")

    def __init__(
        self, context: ContentContext, libraries: ProjectLibraryService | None = None
    ) -> None:
        self._context = context
        self._libraries = libraries or ProjectLibraryService(context)

    async def list_versions(
        self, collection_id: CollectionId, *, limit: int
    ) -> list[CollectionVersion]:
        """Versions on the main branch, newest first: its first-parent history."""
        await self._context.collection(collection_id)
        page_size = self._context.checked_page_size(limit)

        def read_history() -> list[CommitSummary]:
            store = self._context.open_store(collection_id)
            head = store.read_reference(self._context.main_branch)
            return [] if head is None else store.first_parent_history(head, page_size)

        return [
            _collection_version(collection_id, summary)
            for summary in await in_worker_thread(read_history)
        ]

    async def require_in_project(self, project_id: ProjectId, reference: ExactReference) -> None:
        """Return if `reference` names an item, document or version of one of the project's
        own collections (its content or a corpus), or of a library its `main` pins (PG-5);
        `RESOURCE_NOT_FOUND` otherwise, as if it did not exist. Every reference a caller or
        an agent supplies passes here before it is read, so another project's references
        are neither read nor confirmed (security review M-3). Pins inside reviewed items
        are the project's own content or its libraries'."""
        await self._context.records.ensure_ready()
        match reference:
            case CollectionVersionRef():
                collection_id: CollectionId | None = reference.collection_id
            case SegmentRef():
                collection_id = await self._context.records.item_locations.collection_of(
                    reference.document.item_id
                )
            case VersionRef():
                collection_id = await self._context.records.item_locations.collection_of(
                    reference.item_id
                )
        if collection_id is None or not await self._libraries.may_read(project_id, collection_id):
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "Nothing in this project has this reference.",
                details={"resource_kind": "version_reference", "reference": str(reference)},
            )

    async def resolve_version(
        self, collection_id: CollectionId, commit: GitObjectId
    ) -> CollectionVersion:
        """The version this commit is; `RESOURCE_NOT_FOUND` if the collection has no such commit."""
        await self._context.collection(collection_id)
        summary = await in_worker_thread(
            lambda: self._context.open_store(collection_id).commit_summary(commit)
        )
        if summary is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "The collection has no version with this commit ID.",
                details={
                    "resource_kind": "collection_version",
                    "reference": str(CollectionVersionRef(collection_id, commit)),
                },
            )
        return _collection_version(collection_id, summary)

    async def diff_versions(
        self, collection_id: CollectionId, *, from_commit: GitObjectId, to_commit: GitObjectId
    ) -> list[ItemChange]:
        await self.resolve_version(collection_id, from_commit)
        await self.resolve_version(collection_id, to_commit)
        changes = await in_worker_thread(
            lambda: self._context.open_store(collection_id).changed_files(from_commit, to_commit)
        )
        return [
            ItemChange(
                path=change.path.text,
                kind=change.kind,
                old_blob=change.old_blob,
                new_blob=change.new_blob,
            )
            for change in changes
        ]


def _collection_version(collection_id: CollectionId, summary: CommitSummary) -> CollectionVersion:
    return CollectionVersion(
        reference=CollectionVersionRef(collection_id=collection_id, commit=summary.commit),
        parents=summary.parents,
        message=summary.message,
        author=summary.author,
        committed_at=summary.committed_at,
    )
