"""Corpus change sets: an import proposed for review instead of committed to `main` (Q-30).

A Workflow's tool step can make documents for its Thread's corpus (processes.md P-7). They
are not imported straight away: the import is planned against the corpus's `main`,
committed on a change-set branch of the corpus repository, and a curator of the corpus
merges it (FR-VERSION-3). The merge is the new corpus version. Its provenance is the
change set's record (the source files by SHA-256, the tool version and its environment,
the Thread entry of the run), the import commit's message, and the merge entry (who
approved it).

A corpus change set merges only onto the version it was planned on. Documents match by
key, so an import planned on an older version could add a key a newer version already
has; asking for a new proposal is simpler and safer than re-planning at merge time.
"""

from __future__ import annotations

import heapq
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, final

from dmw.content.corpus.corpus_repository import read_corpus_manifest, read_corpus_state
from dmw.content.corpus.import_input import check_import_records
from dmw.content.corpus.import_planning import plan_corpus_import
from dmw.content.corpus.serialisation import parse_document
from dmw.content.corpus.tree_layout import DOCUMENTS_DIRECTORY
from dmw.content.model.change_sets import ChangeSetState
from dmw.content.model.collections import CollectionKind
from dmw.content.model.segmentation import check_segmentation_limits
from dmw.content.services.context import in_worker_thread
from dmw.content.versioning.branch_operations import commit_on_branch
from dmw.content.versioning.ports import CommitDescription, FileChangeKind
from dmw.content.versioning.repository_layout import (
    ChangeSetArchiveOutcome,
    change_set_archive_reference,
    change_set_branch_reference,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, ItemId

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.corpus.import_planning import CorpusImportPlan, CorpusImportRequest
    from dmw.content.model.change_sets import ChangeSetOrigin, ChangeSetRecord
    from dmw.content.model.collections import CollectionRecord
    from dmw.content.model.corpus_imports import CorpusImportProvenance
    from dmw.content.model.documents import CorpusDocument, Segment
    from dmw.content.services.change_sets import ChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import CollectionId, ProjectId, UserId
    from dmw.kernel.refs import GitObjectId


class DocumentChangeKind(StrEnum):
    ADDED = "added"
    MODIFIED = "modified"
    REMOVED = "removed"


@dataclass(frozen=True, slots=True)
class CorpusDocumentChange:
    """One document the change set adds, changes or removes, as a reviewer sees it."""

    change: DocumentChangeKind
    item_id: ItemId
    key: str
    characters: int
    """Of the text the change set leaves (the removed text for a removal)."""
    segments: int
    metadata: Mapping[str, str]


@dataclass(frozen=True, slots=True)
class CorpusChangeSetView:
    record: ChangeSetRecord
    corpus: CollectionRecord
    head: GitObjectId
    """The head the change set shows: its branch while open, its archive ref after."""
    corpus_moved: bool
    """`main` is no longer the version the import was planned on, so it cannot merge."""
    segmentation_changed: bool
    documents: tuple[CorpusDocumentChange, ...]
    """In creation order, the source's order, as the corpus lists its documents."""


@final
class CorpusChangeSetService:
    __slots__ = ("_change_sets", "_context")

    def __init__(self, context: ContentContext, change_sets: ChangeSetService) -> None:
        self._context = context
        self._change_sets = change_sets

    async def propose_import(  # noqa: PLR0913 - the facts of one proposal, by keyword
        self,
        *,
        corpus_id: CollectionId,
        request: CorpusImportRequest,
        title: str,
        actor: UserId,
        origin: ChangeSetOrigin,
        provenance: CorpusImportProvenance,
    ) -> CorpusChangeSetView | None:
        """Open a change set holding the import; `None` if it would change nothing."""
        await self._context.collection(corpus_id, CollectionKind.CORPUS)
        check_import_records(request.records, self._context.import_limits)
        if request.segmentation is not None:
            check_segmentation_limits(request.segmentation, self._context.segmentation_limits)
        main_head = await in_worker_thread(lambda: self._main_head(corpus_id))
        planned = await in_worker_thread(lambda: self._plan(corpus_id, request, main_head))
        if not planned.has_changes:
            return None
        record = await self._change_sets.open_change_set(
            collection_id=corpus_id,
            title=title,
            actor=actor,
            origin=origin,
            corpus_import=provenance,
        )
        # The branch starts where `main` is now; plan again if an import moved it meanwhile.
        base = record.base_commit
        plan = (
            planned
            if base == main_head
            else await in_worker_thread(lambda: self._plan(corpus_id, request, base))
        )
        await self._context.records.item_locations.register(corpus_id, plan.added_item_ids)
        description = CommitDescription(
            message="\n".join(
                (_import_message(title, plan), "", *provenance.commit_message_lines())
            ),
            author=actor,
        )
        await in_worker_thread(
            lambda: commit_on_branch(
                self._context.open_store(corpus_id),
                branch=change_set_branch_reference(record.change_set_id),
                expected_head=base,
                changes=plan.changes,
                description=description,
            )
        )
        return await self.view(record.change_set_id)

    async def corpus_change_set(
        self, change_set_id: ChangeSetId
    ) -> tuple[ChangeSetRecord, CollectionRecord]:
        """The change set and its corpus; `RESOURCE_NOT_FOUND` for one of project content."""
        record = await self._change_sets.change_set(change_set_id)
        corpus = await self._context.records.collections.find(record.collection_id)
        if corpus is None or corpus.kind is not CollectionKind.CORPUS:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No change set of a corpus has this ID.",
                details={"resource_kind": "change_set", "change_set_id": str(change_set_id)},
            )
        return record, corpus

    async def view(self, change_set_id: ChangeSetId) -> CorpusChangeSetView:
        record, corpus = await self.corpus_change_set(change_set_id)
        return await in_worker_thread(lambda: self._view(record, corpus))

    async def list_for_project(
        self, project_id: ProjectId, *, state: ChangeSetState | None, limit: int
    ) -> list[ChangeSetRecord]:
        """The change sets of every corpus of the project, newest first."""
        page_size = self._context.checked_page_size(limit)
        records = self._context.records
        await records.ensure_ready()
        listed = [
            await records.change_sets.list_for_collection(corpus.collection_id, state, page_size)
            for corpus in await records.collections.list_for_project(
                project_id, CollectionKind.CORPUS
            )
        ]
        newest_first = heapq.merge(*listed, key=lambda record: record.opened_at, reverse=True)
        return list(newest_first)[:page_size]

    async def merge(
        self, change_set_id: ChangeSetId, *, reviewed_head: GitObjectId, actor: UserId, reason: str
    ) -> CorpusChangeSetView:
        """Merge exactly `reviewed_head` onto the version the import was planned on."""
        record, corpus = await self.corpus_change_set(change_set_id)
        if record.state is not ChangeSetState.MERGED:
            main_head = await in_worker_thread(lambda: self._main_head(corpus.collection_id))
            if main_head != record.base_commit:
                raise DmwError(
                    ErrorCode.CONTENT_VERSION_CONFLICT,
                    "The corpus has a newer version than the one this import was planned on. "
                    "Scrap this change set and run the import again.",
                    details={
                        "change_set_id": str(change_set_id),
                        "expected_version": str(record.base_commit),
                        "current_version": str(main_head),
                    },
                )
        await self._change_sets.merge_change_set(
            change_set_id, reviewed_head=reviewed_head, actor=actor, reason=reason
        )
        return await self.view(change_set_id)

    async def scrap(
        self, change_set_id: ChangeSetId, *, actor: UserId, reason: str
    ) -> CorpusChangeSetView:
        await self.corpus_change_set(change_set_id)
        await self._change_sets.scrap_change_set(change_set_id, actor=actor, reason=reason)
        return await self.view(change_set_id)

    def _main_head(self, corpus_id: CollectionId) -> GitObjectId:
        head = self._context.open_store(corpus_id).read_reference(self._context.main_branch)
        if head is None:
            raise DmwError(
                ErrorCode.STORED_CONTENT_INVALID,
                "The corpus repository has no main branch.",
                details={"collection_id": str(corpus_id)},
            )
        return head

    def _plan(
        self, corpus_id: CollectionId, request: CorpusImportRequest, base: GitObjectId
    ) -> CorpusImportPlan:
        store = self._context.open_store(corpus_id)
        return plan_corpus_import(
            read_corpus_state(store, base),
            request,
            blob_id_of=store.blob_id_of,
            new_item_id=ItemId.generate,
            maximum_segment_depth=self._context.segmentation_limits.maximum_segment_depth,
        )

    def _view(self, record: ChangeSetRecord, corpus: CollectionRecord) -> CorpusChangeSetView:
        store = self._context.open_store(corpus.collection_id)
        head = _displayed_head(store, record)
        base = record.base_commit
        main_head = self._main_head(corpus.collection_id)
        documents = sorted(
            (
                _document_change(store, change.kind, change.old_blob, change.new_blob)
                for change in store.changed_files(base, head)
                if change.path.text.startswith(f"{DOCUMENTS_DIRECTORY.text}/")
            ),
            key=lambda document: document.item_id.value,
        )
        return CorpusChangeSetView(
            record=record,
            corpus=corpus,
            head=head,
            corpus_moved=record.state is not ChangeSetState.MERGED and main_head != base,
            segmentation_changed=(
                read_corpus_manifest(store, base).segmentation
                != read_corpus_manifest(store, head).segmentation
            ),
            documents=tuple(documents),
        )


def _displayed_head(store: VersionStore, record: ChangeSetRecord) -> GitObjectId:
    """The branch head while open; the merged head, or the scrapped archive, after."""
    if record.merge is not None:
        return record.merge.change_set_head
    for reference in (
        change_set_branch_reference(record.change_set_id),
        change_set_archive_reference(record.change_set_id, ChangeSetArchiveOutcome.SCRAPPED),
    ):
        head = store.read_reference(reference)
        if head is not None:
            return head
    return record.base_commit


def _document_change(
    store: VersionStore,
    kind: FileChangeKind,
    old_blob: GitObjectId | None,
    new_blob: GitObjectId | None,
) -> CorpusDocumentChange:
    shown = new_blob if new_blob is not None else old_blob
    content = store.read_blob(shown) if shown is not None else None
    if content is None:
        raise DmwError(ErrorCode.STORED_CONTENT_INVALID, "A changed document's blob is missing.")
    document = parse_document(content)
    return CorpusDocumentChange(
        change=DocumentChangeKind(kind.value),
        item_id=document.item_id,
        key=document.key,
        characters=len(document.text),
        segments=_segment_count(document),
        metadata=document.metadata,
    )


def _segment_count(document: CorpusDocument) -> int:
    pending: list[Segment] = [document.root_segment]
    count = 0
    while pending:
        segment = pending.pop()
        count += 1
        pending.extend(segment.children)
    return count


def _import_message(title: str, plan: CorpusImportPlan) -> str:
    message = (
        f"Propose import '{title}': {len(plan.added_item_ids)} added, "
        f"{len(plan.modified_item_ids)} modified, {len(plan.removed_item_ids)} removed"
    )
    return f"{message}; segmentation changed" if plan.segmentation_changed else message
