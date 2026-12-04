"""A project's content: its one repository of ontology modules, shapes, competency
questions and process definitions (D-8, W-1), its model versions, and its items at exact
versions."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.collections import CollectionKind, CollectionRecord
from dmw.content.domain.project_items import ProjectItemEntry, ProjectItemListing
from dmw.content.project.item_files import display_name
from dmw.content.project.item_kinds import ITEM_KIND_LAYOUTS, item_location_of_path, item_paths
from dmw.content.project.project_repository import (
    create_project_content_repository,
    list_item_files,
    read_item_version,
)
from dmw.content.services.context import in_worker_thread
from dmw.content.versioning.blob_reads import required_blob
from dmw.content.versioning.ports import CommitDescription
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import CollectionId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterator

    from dmw.content.domain.project_items import ProjectItemVersion
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.content.project.project_repository import StoredItemFile
    from dmw.content.services.context import ContentContext
    from dmw.content.versioning.ports import CommitSummary, VersionStore
    from dmw.kernel.ids import ItemId, ProjectId, UserId

PROJECT_CONTENT_NAME: Final = "Project content"
_HISTORY_PAGE: Final = 256
"""Commits read from the store at a time while walking `main`."""


@final
class ProjectContentService:
    __slots__ = ("_context",)

    def __init__(self, context: ContentContext) -> None:
        self._context = context

    async def find_project_content(self, project_id: ProjectId) -> CollectionRecord | None:
        await self._context.records.ensure_ready()
        records = await self._context.records.collections.list_for_project(
            project_id, CollectionKind.PROJECT_CONTENT
        )
        return records[0] if records else None

    async def project_content(self, project_id: ProjectId) -> CollectionRecord:
        """The project's content record; `RESOURCE_NOT_FOUND` before its first change set."""
        record = await self.find_project_content(project_id)
        if record is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "The project has no content yet; it starts with the first change set.",
                details={"resource_kind": "project_content", "project_id": str(project_id)},
            )
        return record

    async def open_project_content(self, project_id: ProjectId, actor: UserId) -> CollectionRecord:
        """The project's content record, created with its repository if there is none yet.

        Two first callers may race: the unique index lets one record in, and the other
        uses it, leaving an unused repository behind (D-8)."""
        existing = await self.find_project_content(project_id)
        if existing is not None:
            return existing
        collection_id = CollectionId.generate()
        await in_worker_thread(
            lambda: create_project_content_repository(
                self._context.provider,
                collection_id=collection_id,
                main_branch=self._context.main_branch,
                description=CommitDescription(message="Create project content", author=actor),
            )
        )
        record = CollectionRecord(
            collection_id=collection_id,
            project_id=project_id,
            kind=CollectionKind.PROJECT_CONTENT,
            name=PROJECT_CONTENT_NAME,
            created_by=actor,
            created_at=self._context.now(),
        )
        try:
            await self._context.records.collections.insert(record)
        except DmwError as error:
            if error.code is not ErrorCode.RESOURCE_ALREADY_EXISTS:
                raise
            return await self.project_content(project_id)
        return record

    async def latest_version(self, project_id: ProjectId) -> CollectionVersionRef:
        """The newest merged model version: the head of `main`."""
        record = await self.project_content(project_id)
        head = await in_worker_thread(
            lambda: self._context.open_store(record.collection_id).read_reference(
                self._context.main_branch
            )
        )
        if head is None:
            raise DmwError(
                ErrorCode.STORED_CONTENT_INVALID,
                "The project content repository has no main branch.",
                details={"collection_id": str(record.collection_id)},
            )
        return CollectionVersionRef(collection_id=record.collection_id, commit=head)

    async def merged_version(
        self, project_id: ProjectId, commit: GitObjectId
    ) -> CollectionVersionRef:
        """`commit` as a model version, if it is on `main`'s first-parent history: a merged
        version, not a draft. `resource_not_found` otherwise."""
        latest = await self.latest_version(project_id)

        def find() -> bool:
            store = self._context.open_store(latest.collection_id)
            return any(
                summary.commit == commit for summary in _first_parent_line(store, latest.commit)
            )

        if not await in_worker_thread(find):
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "This commit is no merged model version of the project.",
                details={"resource_kind": "project_content_version", "commit": str(commit)},
            )
        return CollectionVersionRef(collection_id=latest.collection_id, commit=commit)

    async def list_items(
        self,
        version: CollectionVersionRef,
        *,
        offset: int,
        limit: int,
        language: str | None = None,
    ) -> ProjectItemListing:
        """One page of the items in a model version: by kind, then in creation order;
        `language`: Workflows named in it where they have it (processes.md P-21)."""
        await self._context.collection(version.collection_id, CollectionKind.PROJECT_CONTENT)
        page_size = self._context.checked_page_size(limit)

        def read_page() -> ProjectItemListing:
            store = self._context.open_store(version.collection_id)
            item_files = list_item_files(store, version.commit)
            page = item_files[max(offset, 0) : max(offset, 0) + page_size]
            return ProjectItemListing(
                version=version,
                items=tuple(_item_entry(store, item_file, language) for item_file in page),
                total_item_count=len(item_files),
            )

        return await in_worker_thread(read_page)

    async def iter_items(self, version: CollectionVersionRef) -> AsyncIterator[ProjectItemEntry]:
        """Every entry in listing order, in pages admitted by this service."""
        offset = 0
        while True:
            page = await self.list_items(
                version, offset=offset, limit=self._context.maximum_listed_items
            )
            for entry in page.items:
                yield entry
            offset += len(page.items)
            if not page.items or offset >= page.total_item_count:
                return

    async def iter_item_references(
        self, version: CollectionVersionRef, kind: ProjectItemKind
    ) -> AsyncIterator[VersionRef]:
        """References of one kind without a whole-project item list; bodies stay lazy."""
        await self._context.collection(version.collection_id, CollectionKind.PROJECT_CONTENT)
        references: Iterator[VersionRef] | None = None

        def walk() -> Iterator[VersionRef]:
            store = self._context.open_store(version.collection_id)
            for stored in store.iter_files(version.commit, ITEM_KIND_LAYOUTS[kind].directory):
                location = item_location_of_path(stored.path)
                if location is not None and location.kind is kind:
                    yield VersionRef(item_id=location.item_id, version=stored.blob)

        def read_next() -> VersionRef | None:
            nonlocal references
            if references is None:
                references = walk()
            return next(references, None)

        while (reference := await in_worker_thread(read_next)) is not None:
            yield reference

    async def item_version_is_merged(self, reference: VersionRef) -> bool:
        """Whether this exact item blob occurs on main's first-parent history.

        A retained plan remains runnable after another version replaces it. Draft blobs
        that merely exist in the repository are not published plans.
        """
        record = await self.collection_of_item(reference.item_id)
        item = await self.open_item(reference)

        def read() -> bool:
            store = self._context.open_store(record.collection_id)
            paths = item_paths(item.kind, reference.item_id)
            head = store.read_reference(self._context.main_branch)
            return any(
                (file := store.read_file(summary.commit, path)) is not None
                and file.blob == reference.version
                for summary in _first_parent_line(store, head)
                for path in paths
            )

        return await in_worker_thread(read)

    async def open_item(self, reference: VersionRef) -> ProjectItemVersion:
        """The exact item version a reference names (NFR-16)."""
        record = await self.collection_of_item(reference.item_id)
        item_version = await in_worker_thread(
            lambda: read_item_version(
                self._context.open_store(record.collection_id),
                reference,
                self._context.item_files,
            )
        )
        if item_version is None:
            raise _item_version_not_found(str(reference))
        return item_version

    async def item_file(self, reference: VersionRef) -> bytes:
        """The exact stored file of an item version, as committed (NFR-16): what a seed
        holds, so pins to it resolve."""
        await self.open_item(reference)
        record = await self.collection_of_item(reference.item_id)
        return required_blob(self._context.open_store(record.collection_id), reference.version)

    async def collection_of_item(self, item_id: ItemId) -> CollectionRecord:
        """The project content an item lives in, for checking who may read it."""
        await self._context.records.ensure_ready()
        collection_id = await self._context.records.item_locations.collection_of(item_id)
        if collection_id is None:
            raise _item_version_not_found(str(item_id))
        return await self._context.collection(collection_id, CollectionKind.PROJECT_CONTENT)

    async def find_project_of_item(self, item_id: ItemId) -> ProjectId | None:
        """The project whose content an item was committed to, if any: an item ID names one
        place on a server (D-3), so this finds where a seed's item was loaded."""
        await self._context.records.ensure_ready()
        collection_id = await self._context.records.item_locations.collection_of(item_id)
        if collection_id is None:
            return None
        record = await self._context.records.collections.find(collection_id)
        if record is None or record.kind is not CollectionKind.PROJECT_CONTENT:
            return None
        return record.project_id


def _item_entry(
    store: VersionStore, item_file: StoredItemFile, language: str | None
) -> ProjectItemEntry:
    kind = item_file.location.kind
    return ProjectItemEntry(
        kind=kind,
        item_id=item_file.location.item_id,
        name=display_name(kind, required_blob(store, item_file.file.blob), language),
        reference=VersionRef(item_id=item_file.location.item_id, version=item_file.file.blob),
    )


def _item_version_not_found(reference: str) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        "No item version matches this reference.",
        details={"resource_kind": "item_version", "reference": reference},
    )


def _first_parent_line(store: VersionStore, head: GitObjectId | None) -> Iterator[CommitSummary]:
    """`head` and its first-parent ancestors (`main`'s merged versions), newest first, read
    a page at a time."""
    commit = head
    while commit is not None:
        page = store.first_parent_history(commit, _HISTORY_PAGE)
        yield from page
        last = page[-1] if page else None
        commit = last.parents[0] if last is not None and last.parents else None
