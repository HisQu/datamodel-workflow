"""Corpora: create, import, list versions and documents, and open exact versions.

Git work runs in a worker thread; records go through the record ports. Every write to
Git is one compare-and-swap, so concurrent imports never lose each other's changes: the
later one gets `CONTENT_VERSION_CONFLICT` and retries on the new version.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.content.corpus.corpus_repository import (
    commit_corpus_import,
    create_corpus_repository,
    document_reference_in_version,
    document_references,
    indexed_documents,
    iter_document_versions,
    list_documents,
    read_corpus_manifest,
    read_document_files,
    read_document_in_version,
    read_document_version,
    read_indexed_document,
)
from dmw.content.corpus.import_input import ImportMode, check_import_records, parse_json_lines
from dmw.content.corpus.import_planning import CorpusImportRequest, plan_corpus_import
from dmw.content.domain.collections import CollectionKind, CollectionRecord, CorpusImportResult
from dmw.content.domain.documents import SegmentVersion
from dmw.content.domain.segmentation import SegmentationConfiguration, check_segmentation_limits
from dmw.content.search.ports import EntryOrder
from dmw.content.services.context import in_worker_thread
from dmw.content.services.corpus.derived_records import DerivedRecordService
from dmw.content.services.corpus.version_preparation import prepare_new_version
from dmw.content.versioning.ports import CommitDescription
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId, ItemId
from dmw.kernel.refs import CollectionVersionRef, SegmentRef

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterator, Sequence

    from dmw.content.corpus.import_input import CorpusImportRecord
    from dmw.content.corpus.import_planning import CorpusImportPlan
    from dmw.content.domain.documents import DocumentListing, DocumentVersion
    from dmw.content.search.attached import DocumentRestriction
    from dmw.content.services.context import ContentContext
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.refs import GitObjectId, VersionRef

CORPUS_NAME_MAXIMUM_LENGTH: Final = 200


@dataclass(frozen=True, slots=True)
class CorpusOverview:
    """A corpus's record, its latest version, and that version's segmentation."""

    record: CollectionRecord
    latest_version: CollectionVersionRef
    segmentation: SegmentationConfiguration


@dataclass(frozen=True, slots=True)
class LatestDocumentVersion:
    """A document's version in the latest version of its corpus."""

    reference: VersionRef
    corpus_version: CollectionVersionRef


@dataclass(frozen=True, slots=True)
class _PlannedImport:
    expected_head: GitObjectId
    plan: CorpusImportPlan


@final
class CorpusService:
    __slots__ = ("_context", "derived_records")

    def __init__(self, context: ContentContext) -> None:
        self._context = context
        # What tools derived from each document version, such as the corpus's vectors.
        self.derived_records: Final = DerivedRecordService(context, self)

    async def create_corpus(
        self,
        *,
        project_id: ProjectId,
        name: str,
        segmentation: SegmentationConfiguration,
        actor: UserId,
    ) -> CorpusOverview:
        """Create the corpus repository with its first version, then its record."""
        _check_corpus_name(name)
        check_segmentation_limits(segmentation, self._context.segmentation_limits)
        await self._context.records.ensure_ready()
        collection_id = CollectionId.generate()
        description = CommitDescription(message=f"Create corpus '{name}'", author=actor)
        first_version = await in_worker_thread(
            lambda: create_corpus_repository(
                self._context.provider,
                collection_id=collection_id,
                main_branch=self._context.main_branch,
                segmentation=segmentation,
                description=description,
            )
        )
        # Git first: a crash before the record leaves an unused repository, never a record
        # without one.
        record = CollectionRecord(
            collection_id=collection_id,
            project_id=project_id,
            kind=CollectionKind.CORPUS,
            name=name,
            created_by=actor,
            created_at=self._context.now(),
        )
        await self._context.records.collections.insert(record)
        return CorpusOverview(
            record=record,
            latest_version=CollectionVersionRef(collection_id=collection_id, commit=first_version),
            segmentation=segmentation,
        )

    async def prepare_search(self) -> None:
        """At the server's start: request the search of every live corpus's latest version,
        in the background (`version_preparation.py`); a deploy that changes the index
        definition is prepared here too. Returns once each is requested. An older version is
        prepared when it is first searched."""
        await self._context.records.ensure_ready()
        for record in await self._context.records.collections.list_of_kind(CollectionKind.CORPUS):
            if record.archived_at is None:
                version = await self.latest_version(record.collection_id)
                self._context.search_preparation.request(version)

    async def list_corpora(self, project_id: ProjectId) -> list[CollectionRecord]:
        await self._context.records.ensure_ready()
        return await self._context.records.collections.list_for_project(
            project_id, CollectionKind.CORPUS
        )

    async def corpus(self, corpus_id: CollectionId) -> CollectionRecord:
        """The corpus's record; `RESOURCE_NOT_FOUND` if there is no such corpus."""
        return await self._context.collection(corpus_id, CollectionKind.CORPUS)

    async def corpus_overview(self, corpus_id: CollectionId) -> CorpusOverview:
        record = await self._context.collection(corpus_id, CollectionKind.CORPUS)

        def read_latest() -> tuple[GitObjectId, SegmentationConfiguration]:
            store = self._context.open_store(corpus_id)
            head = self._required_head(store, corpus_id)
            return head, read_corpus_manifest(store, head).segmentation

        head, segmentation = await in_worker_thread(read_latest)
        return CorpusOverview(
            record=record,
            latest_version=CollectionVersionRef(collection_id=corpus_id, commit=head),
            segmentation=segmentation,
        )

    async def latest_version(self, corpus_id: CollectionId) -> CollectionVersionRef:
        await self._context.collection(corpus_id, CollectionKind.CORPUS)
        head = await in_worker_thread(
            lambda: self._required_head(self._context.open_store(corpus_id), corpus_id)
        )
        return CollectionVersionRef(collection_id=corpus_id, commit=head)

    async def latest_document_version(self, item_id: ItemId) -> LatestDocumentVersion:
        """The document's version in its corpus's latest version, found through the item
        location index (D-3) without listing the corpus. Not found (`item_version`) if no
        corpus holds it, or its corpus's latest version no longer does."""
        corpus = await self.corpus_of_item(item_id)
        corpus_id = corpus.collection_id

        def read_latest() -> LatestDocumentVersion | None:
            store = self._context.open_store(corpus_id)
            head = self._required_head(store, corpus_id)
            reference = document_reference_in_version(store, commit=head, item_id=item_id)
            if reference is None:
                return None
            return LatestDocumentVersion(
                reference=reference,
                corpus_version=CollectionVersionRef(collection_id=corpus_id, commit=head),
            )

        latest = await in_worker_thread(read_latest)
        if latest is None:
            raise _item_version_not_found(reference=str(item_id))
        return latest

    async def import_documents(
        self,
        *,
        corpus_id: CollectionId,
        request: CorpusImportRequest,
        expected_version: GitObjectId | None,
        actor: UserId,
    ) -> CorpusImportResult:
        """Import documents as one new corpus version, or none if nothing changed.

        `expected_version` makes the import conditional on the corpus version it was
        prepared against; `None` takes the latest. Either way the commit is a
        compare-and-swap on that version.
        """
        await self._context.collection(corpus_id, CollectionKind.CORPUS)
        check_import_records(request.records, self._context.import_limits)
        if request.segmentation is not None:
            check_segmentation_limits(request.segmentation, self._context.segmentation_limits)
        planned = await in_worker_thread(
            lambda: self._plan_import(corpus_id, request, expected_version)
        )
        plan = planned.plan
        version = planned.expected_head
        if plan.has_changes:
            # Locations first: every committed item can be found by its bare reference.
            await self._context.records.item_locations.register(corpus_id, plan.added_item_ids)
            description = CommitDescription(message=_import_message(plan), author=actor)
            version = await in_worker_thread(
                lambda: commit_corpus_import(
                    self._context.open_store(corpus_id),
                    main_branch=self._context.main_branch,
                    expected_head=planned.expected_head,
                    plan=plan,
                    description=description,
                )
            )
            # The next chunk of a seed plans against this version without re-reading it.
            await in_worker_thread(
                lambda: self._context.corpus_import_indexes.advance(
                    self._context.open_store(corpus_id),
                    CollectionVersionRef(corpus_id, planned.expected_head),
                    CollectionVersionRef(corpus_id, version),
                    plan,
                )
            )
        await prepare_new_version(
            self._context,
            CollectionVersionRef(corpus_id, version),
            superseded=planned.expected_head if plan.has_changes else None,
        )
        return CorpusImportResult(
            version=CollectionVersionRef(collection_id=corpus_id, commit=version),
            created_version=plan.has_changes,
            added_item_ids=plan.added_item_ids,
            modified_item_ids=plan.modified_item_ids,
            removed_item_ids=plan.removed_item_ids,
            unchanged_item_ids=plan.unchanged_item_ids,
            segmentation_changed=plan.segmentation_changed,
        )

    @property
    def maximum_import_bytes(self) -> int:
        """Callers stop reading an import body beyond this; it is rejected anyway."""
        return self._context.import_limits.maximum_import_bytes

    async def imported_records_match(
        self,
        corpus_id: CollectionId,
        *,
        records: Sequence[CorpusImportRecord],
        expected: GitObjectId,
    ) -> bool:
        """Check a bounded batch against this exact corpus version without a write."""
        check_import_records(records, self._context.import_limits)
        planned = await in_worker_thread(
            lambda: self._plan_import(
                corpus_id,
                CorpusImportRequest(
                    records=tuple(records), mode=ImportMode.UPSERT, segmentation=None
                ),
                expected,
            )
        )
        return not planned.plan.has_changes

    async def corpus_of_item(self, item_id: ItemId) -> CollectionRecord:
        """The corpus a document item lives in, for checking who may read it."""
        await self._context.records.ensure_ready()
        collection_id = await self._context.records.item_locations.collection_of(item_id)
        if collection_id is None:
            raise _item_version_not_found(reference=str(item_id))
        return await self._context.collection(collection_id, CollectionKind.CORPUS)

    def parse_json_lines_import(self, content: bytes) -> tuple[CorpusImportRecord, ...]:
        """Parse a JSON Lines import (D-7) within the configured limits."""
        return tuple(parse_json_lines(content, self._context.import_limits))

    async def list_documents(
        self, corpus_version: CollectionVersionRef, *, offset: int, limit: int
    ) -> DocumentListing:
        await self._context.collection(corpus_version.collection_id, CollectionKind.CORPUS)
        page_size = self._context.checked_page_size(limit)
        return await in_worker_thread(
            lambda: list_documents(
                self._context.open_store(corpus_version.collection_id),
                corpus_version=corpus_version,
                offset=max(offset, 0),
                limit=page_size,
            )
        )

    async def find_document_by_key(
        self, corpus_version: CollectionVersionRef, key: str
    ) -> DocumentVersion | None:
        """Find a listed key at this version, opening only the matching document."""
        await self._context.collection(corpus_version.collection_id, CollectionKind.CORPUS)

        def find() -> VersionRef | None:
            store = self._context.open_store(corpus_version.collection_id)
            page_size = self._context.maximum_listed_items
            offset = 0
            while True:
                page = list_documents(
                    store, corpus_version=corpus_version, offset=offset, limit=page_size
                )
                for entry in page.documents:
                    if entry.key == key:
                        return entry.reference
                offset += len(page.documents)
                if not page.documents or offset >= page.total_document_count:
                    return None

        reference = await in_worker_thread(find)
        return None if reference is None else await self.open_document(reference)

    async def search_entries(  # noqa: PLR0913 - one version and the page's terms
        self,
        corpus_version: CollectionVersionRef,
        query: str,
        *,
        offset: int,
        limit: int,
        restriction: DocumentRestriction | None = None,
        order: EntryOrder = EntryOrder.CREATION,
    ) -> DocumentListing:
        """Entry keys/titles from the persistent summaries of this exact version; a blank
        `query` lists every entry `restriction` leaves."""
        await self._context.collection(corpus_version.collection_id, CollectionKind.CORPUS)
        page_size = self._context.checked_page_size(limit)
        if len(query) > self._context.maximum_search_query_characters:
            raise DmwError(ErrorCode.INVALID_VALUE, "The entry search query is too long.")

        def search() -> DocumentListing:
            store = self._context.open_store(corpus_version.collection_id)
            if store.commit_summary(corpus_version.commit) is None:
                raise _collection_version_not_found(corpus_version)
            return self._context.corpus_entry_index.search_entries(
                corpus_version,
                lambda: indexed_documents(store, corpus_version.commit),
                query=query,
                offset=max(offset, 0),
                limit=page_size,
                restriction=restriction,
                order=order,
            )

        return await in_worker_thread(search)

    async def iter_documents(self, version: CollectionVersionRef) -> AsyncIterator[DocumentVersion]:
        """Walk a bound corpus with one body and a lazy Git tree cursor in memory."""
        await self._context.collection(version.collection_id, CollectionKind.CORPUS)
        documents: Iterator[DocumentVersion] | None = None

        def read_next() -> DocumentVersion | None:
            nonlocal documents
            if documents is None:
                documents = iter_document_versions(
                    self._context.open_store(version.collection_id), version
                )
            return next(documents, None)

        while (document := await in_worker_thread(read_next)) is not None:
            yield document

    async def document_references(self, version: CollectionVersionRef) -> frozenset[VersionRef]:
        """Every document version of one corpus version, from its tree, reading no body."""
        await self._context.collection(version.collection_id, CollectionKind.CORPUS)
        return await in_worker_thread(
            lambda: frozenset(
                document_references(self._context.open_store(version.collection_id), version)
            )
        )

    async def document_files(
        self, version: CollectionVersionRef, references: Sequence[VersionRef]
    ) -> AsyncIterator[list[tuple[VersionRef, bytes]]]:
        """Documents' stored files in one corpus version, in order, a few MiB per batch (F162)."""
        await self._context.collection(version.collection_id, CollectionKind.CORPUS)
        store = await in_worker_thread(lambda: self._context.open_store(version.collection_id))
        remaining = iter(references)
        while batch := await in_worker_thread(lambda: read_document_files(store, remaining)):
            yield batch

    async def open_document(self, reference: VersionRef) -> DocumentVersion:
        """The exact document version a reference names (FR-CORPUS-4, NFR-16)."""
        await self._context.records.ensure_ready()
        collection_id = await self._context.records.item_locations.collection_of(reference.item_id)
        document_version = (
            None
            if collection_id is None
            else await in_worker_thread(
                lambda: read_document_version(self._context.open_store(collection_id), reference)
            )
        )
        if document_version is None:
            raise _item_version_not_found(reference=str(reference))
        return document_version

    async def open_document_in_version(
        self, corpus_version: CollectionVersionRef, item_id: ItemId
    ) -> DocumentVersion:
        await self._context.collection(corpus_version.collection_id, CollectionKind.CORPUS)
        document_version = await in_worker_thread(
            lambda: read_document_in_version(
                self._context.open_store(corpus_version.collection_id),
                commit=corpus_version.commit,
                item_id=item_id,
            )
        )
        if document_version is None:
            raise _item_version_not_found(reference=f"{item_id} in {corpus_version}")
        return document_version

    async def open_segment(self, reference: SegmentRef) -> SegmentVersion:
        document_version = await self.open_document(reference.document)
        segment = document_version.document.root_segment.descendant(reference.segment_path)
        if segment is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "The document version has no segment at this path.",
                details={"resource_kind": "segment", "reference": str(reference)},
            )
        return SegmentVersion(
            reference=reference,
            segment=segment,
            text=document_version.document.text_of(segment),
        )

    def _required_head(self, store: VersionStore, corpus_id: CollectionId) -> GitObjectId:
        head = store.read_reference(self._context.main_branch)
        if head is None:
            raise DmwError(
                ErrorCode.STORED_CONTENT_INVALID,
                "The corpus repository has no main branch.",
                details={"collection_id": str(corpus_id)},
            )
        return head

    def _plan_import(
        self,
        corpus_id: CollectionId,
        request: CorpusImportRequest,
        expected_version: GitObjectId | None,
    ) -> _PlannedImport:
        store = self._context.open_store(corpus_id)
        head = store.read_reference(self._context.main_branch)
        if head is None or (expected_version is not None and head != expected_version):
            raise DmwError(
                ErrorCode.CONTENT_VERSION_CONFLICT,
                "The corpus has a newer version than the one this import was prepared for.",
                details={
                    "expected_version": str(expected_version) if expected_version else None,
                    "current_version": str(head) if head else None,
                },
            )
        plan = plan_corpus_import(
            self._context.corpus_import_indexes.at(store, CollectionVersionRef(corpus_id, head)),
            request,
            blob_id_of=store.blob_id_of,
            new_item_id=ItemId.generate,
            maximum_segment_depth=self._context.segmentation_limits.maximum_segment_depth,
            read_document=lambda entry: read_indexed_document(store, entry),
        )
        return _PlannedImport(expected_head=head, plan=plan)


def _check_corpus_name(name: str) -> None:
    if not name.strip() or len(name) > CORPUS_NAME_MAXIMUM_LENGTH or name != name.strip():
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            f"A corpus name has 1 to {CORPUS_NAME_MAXIMUM_LENGTH} characters and no "
            "surrounding whitespace.",
            details={"field": "name"},
        )


def _import_message(plan: CorpusImportPlan) -> str:
    message = (
        f"Import documents: {len(plan.added_item_ids)} added, "
        f"{len(plan.modified_item_ids)} modified, {len(plan.removed_item_ids)} removed"
    )
    return f"{message}; segmentation changed" if plan.segmentation_changed else message


def _collection_version_not_found(version: CollectionVersionRef) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        "The corpus has no version with this commit.",
        details={"resource_kind": "collection_version", "version": str(version)},
    )


def _item_version_not_found(*, reference: str) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        "No document version matches this reference.",
        details={"resource_kind": "item_version", "reference": reference},
    )
