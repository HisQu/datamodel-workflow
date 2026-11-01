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
from typing import TYPE_CHECKING, final

from dmw.content.corpus.corpus_repository import read_corpus_manifest, read_indexed_document
from dmw.content.corpus.import_input import check_import_records
from dmw.content.corpus.import_planning import plan_corpus_import
from dmw.content.corpus.review_indexes import CorpusReviewIndexes
from dmw.content.corpus.segment_changes import (
    ChangeCounts,
    SegmentTextChange,
    compare_document_segments,
    segment_text,
    text_replacement,
)
from dmw.content.domain.change_sets import CHANGE_SET_STATE_MACHINE, ChangeSetEvent, ChangeSetState
from dmw.content.domain.collections import CollectionKind
from dmw.content.domain.segmentation import check_segmentation_limits
from dmw.content.services.change_sets.proposal_retries import (
    commit_initial,
    complete_proposal,
    ensure_proposal_branch,
    reserve_proposal,
)
from dmw.content.services.context import in_worker_thread
from dmw.content.services.corpus.corpus_change_set_reads import (
    CorpusDocumentChange,
    CorpusTextDiffPage,
    document_changes,
    document_pair,
    text_diff_page,
)
from dmw.content.services.corpus.entry_index import prepare_entry_index
from dmw.content.versioning.branch_operations import commit_on_branch
from dmw.content.versioning.ports import CommitDescription
from dmw.content.versioning.repository_layout import (
    ChangeSetArchiveOutcome,
    change_set_archive_reference,
    change_set_branch_reference,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from dmw.content.corpus.import_planning import CorpusImportPlan, CorpusImportRequest
    from dmw.content.domain.change_sets import ChangeSetOrigin, ChangeSetRecord
    from dmw.content.domain.collections import CollectionRecord
    from dmw.content.domain.corpus_imports import CorpusImportProvenance
    from dmw.content.domain.documents import DocumentVersion
    from dmw.content.impact.model import ImpactAcknowledgement
    from dmw.content.services.change_sets.change_sets import ChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.refs import SegmentPath

    type ImpactMergeCheck = Callable[
        [ChangeSetId, GitObjectId, ImpactAcknowledgement | None, UserId], Awaitable[None]
    ]

    type SourceImportListener = Callable[[CollectionId, CollectionId, GitObjectId], Awaitable[None]]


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
    """One page in item-ID creation order."""
    counts: ChangeCounts
    offset: int
    limit: int
    next_offset: int | None


@dataclass(frozen=True, slots=True)
class CorpusSegmentPage:
    head: GitObjectId
    document_text: SegmentTextChange
    counts: ChangeCounts
    segments: tuple[SegmentTextChange, ...]
    offset: int
    limit: int
    next_offset: int | None


def _check_head(head: GitObjectId, reviewed_head: GitObjectId | None) -> None:
    if reviewed_head is not None and head != reviewed_head:
        raise DmwError(
            ErrorCode.CONTENT_VERSION_CONFLICT,
            "The import changed since this review was opened. Reload the review.",
            details={"current_head": str(head)},
        )


@final
class CorpusChangeSetService:
    __slots__ = (
        "_change_sets",
        "_context",
        "_impact_merge_check",
        "_import_listeners",
        "_review_indexes",
    )

    def __init__(self, context: ContentContext, change_sets: ChangeSetService) -> None:
        self._review_indexes = CorpusReviewIndexes()
        self._context = context
        self._change_sets = change_sets
        self._import_listeners: list[SourceImportListener] = []
        self._impact_merge_check: ImpactMergeCheck | None = None

    async def propose_import(  # noqa: PLR0913 - the facts of one proposal, by keyword
        self,
        *,
        corpus_id: CollectionId,
        request: CorpusImportRequest,
        title: str,
        actor: UserId,
        origin: ChangeSetOrigin,
        provenance: CorpusImportProvenance,
        record_unchanged: bool = False,
        client_key: str | None = None,
    ) -> CorpusChangeSetView | None:
        """Open a change set holding the import; `None` if it would change nothing. With
        `client_key`, repeating the call resumes the change set it opened, so a tool turn's
        result recorded again after a stop proposes once (ADR-0026, option A)."""
        await self._context.collection(corpus_id, CollectionKind.CORPUS)
        check_import_records(request.records, self._context.import_limits)
        if request.segmentation is not None:
            check_segmentation_limits(request.segmentation, self._context.segmentation_limits)
        if client_key is not None:
            opened = await self._context.records.change_sets.find_by_client_key(
                corpus_id, actor, client_key
            )
            if opened is not None:
                await ensure_proposal_branch(self._context, opened)
                return await self._commit_import(opened, request, title, provenance, actor)
        main_head = await in_worker_thread(lambda: self._main_head(corpus_id))
        planned = await in_worker_thread(lambda: self._plan(corpus_id, request, main_head))
        if not planned.has_changes and not record_unchanged:
            return None
        if client_key is None:
            record = await self._change_sets.open_change_set(
                collection_id=corpus_id,
                title=title,
                actor=actor,
                origin=origin,
                corpus_import=provenance,
            )
        else:
            record = await reserve_proposal(
                self._context,
                collection_id=corpus_id,
                base=main_head,
                actor=actor,
                client_key=client_key,
                title=title,
                description="",
                origin=origin,
                corpus_import=provenance,
            )
        return await self._commit_import(
            record, request, title, provenance, actor, planned=(main_head, planned)
        )

    async def _commit_import(  # noqa: PLR0913 - the facts of one proposal
        self,
        record: ChangeSetRecord,
        request: CorpusImportRequest,
        title: str,
        provenance: CorpusImportProvenance,
        actor: UserId,
        *,
        planned: tuple[GitObjectId, CorpusImportPlan] | None = None,
    ) -> CorpusChangeSetView:
        """Commit the import on the change set's branch, unless a call with the same key did."""
        corpus_id, base = record.collection_id, record.base_commit
        store = self._context.open_store(corpus_id)
        branch = change_set_branch_reference(record.change_set_id)
        commit: Callable[[], Awaitable[GitObjectId]] | None = None
        if await in_worker_thread(lambda: store.read_reference(branch)) == base:
            # The branch starts where `main` was at the open; plan again if `main` moved.
            plan = (
                planned[1]
                if planned is not None and planned[0] == base
                else await in_worker_thread(lambda: self._plan(corpus_id, request, base))
            )
            await self._context.records.item_locations.register(corpus_id, plan.added_item_ids)
            description = CommitDescription(
                message="\n".join(
                    (_import_message(title, plan), "", *provenance.commit_message_lines())
                ),
                author=actor,
            )

            async def commit() -> GitObjectId:
                return await in_worker_thread(
                    lambda: commit_on_branch(
                        store,
                        branch=branch,
                        expected_head=base,
                        changes=plan.changes,
                        description=description,
                    )
                )

        if (head := await commit_initial(self._context, record, commit)) is not None:
            await complete_proposal(self._context, record, head=head)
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

    async def view(
        self,
        change_set_id: ChangeSetId,
        *,
        offset: int = 0,
        limit: int = 50,
        reviewed_head: GitObjectId | None = None,
    ) -> CorpusChangeSetView:
        self._check_page(offset, limit)
        record, corpus = await self.corpus_change_set(change_set_id)
        return await in_worker_thread(
            lambda: self._view(record, corpus, offset, limit, reviewed_head)
        )

    async def document_segments(
        self,
        change_set_id: ChangeSetId,
        item_id: ItemId,
        *,
        reviewed_head: GitObjectId,
        offset: int = 0,
        limit: int = 50,
    ) -> CorpusSegmentPage:
        self._check_page(offset, limit)
        record, _ = await self.corpus_change_set(change_set_id)

        def read() -> CorpusSegmentPage:
            old, new = self._document_pair(record, item_id, reviewed_head)
            comparison = compare_document_segments(old, new)
            end = offset + limit
            return CorpusSegmentPage(
                reviewed_head,
                comparison.document_text,
                comparison.counts,
                comparison.segments[offset:end],
                offset,
                limit,
                end if end < len(comparison.segments) else None,
            )

        return await in_worker_thread(read)

    async def segment_diff(  # noqa: PLR0913 - pinned segment and page coordinates
        self,
        change_set_id: ChangeSetId,
        item_id: ItemId,
        *,
        reviewed_head: GitObjectId,
        path: SegmentPath | None,
        offset: int = 0,
        limit: int = 500,
    ) -> CorpusTextDiffPage:
        self._check_page(offset, limit)
        record, _ = await self.corpus_change_set(change_set_id)

        def read() -> CorpusTextDiffPage:
            old, new = self._document_pair(record, item_id, reviewed_head)
            if path is not None and not any(
                version is not None and version.document.root_segment.descendant(path) is not None
                for version in (old, new)
            ):
                raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "No segment has this path.")
            return text_diff_page(
                text_replacement(segment_text(old, path), segment_text(new, path)),
                offset=offset,
                limit=limit,
            )

        return await in_worker_thread(read)

    def _document_pair(
        self,
        record: ChangeSetRecord,
        item_id: ItemId,
        reviewed_head: GitObjectId,
    ) -> tuple[DocumentVersion | None, DocumentVersion | None]:
        store = self._context.open_store(record.collection_id)
        _check_head(_displayed_head(store, record), reviewed_head)
        return document_pair(store, record.base_commit, reviewed_head, item_id)

    def _check_page(self, offset: int, limit: int) -> None:
        self._context.checked_page_size(limit)
        if offset < 0:
            raise DmwError(ErrorCode.INVALID_VALUE, "A page offset cannot be negative.")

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

    def check_impact_on_merge(self, check: ImpactMergeCheck) -> None:
        """Wire the impact gate at composition without a service dependency cycle."""
        self._impact_merge_check = check

    async def merge(
        self,
        change_set_id: ChangeSetId,
        *,
        reviewed_head: GitObjectId,
        actor: UserId,
        reason: str,
        impact_acknowledgement: ImpactAcknowledgement | None = None,
    ) -> CorpusChangeSetView:
        """Merge exactly `reviewed_head` with acknowledgement of its impact.

        The acknowledgement rule is built provisionally, awaiting acceptance.
        """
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
        if record.state is not ChangeSetState.MERGED and self._impact_merge_check is not None:
            CHANGE_SET_STATE_MACHINE.apply(record.state, ChangeSetEvent.MERGE)
            await self._impact_merge_check(
                change_set_id, reviewed_head, impact_acknowledgement, actor
            )
        await self._change_sets.merge_change_set(
            change_set_id, reviewed_head=reviewed_head, actor=actor, reason=reason
        )
        provenance = record.corpus_import
        if (
            provenance is not None
            and provenance.source_version is not None
            and provenance.source_version.source_id is not None
            and provenance.source_version.seed is None
        ):
            for listener in self._import_listeners:
                await listener(
                    CollectionId.parse(provenance.source_version.source_id),
                    corpus.collection_id,
                    GitObjectId.parse(provenance.source_version.new),
                )
        await prepare_entry_index(
            self._context,
            CollectionVersionRef(corpus.collection_id, self._main_head(corpus.collection_id)),
        )
        return await self.view(change_set_id)

    def on_source_imported(self, listener: SourceImportListener) -> None:
        """Call `listener(source, corpus, commit)` after a merged import of a source
        version (the source connections mark it imported). Register at composition."""
        self._import_listeners.append(listener)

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
            self._context.corpus_import_indexes.at(store, CollectionVersionRef(corpus_id, base)),
            request,
            blob_id_of=store.blob_id_of,
            new_item_id=ItemId.generate,
            maximum_segment_depth=self._context.segmentation_limits.maximum_segment_depth,
            read_document=lambda entry: read_indexed_document(store, entry),
        )

    def _view(
        self,
        record: ChangeSetRecord,
        corpus: CollectionRecord,
        offset: int,
        limit: int,
        reviewed_head: GitObjectId | None,
    ) -> CorpusChangeSetView:
        store = self._context.open_store(corpus.collection_id)
        head = _displayed_head(store, record)
        base = record.base_commit
        main_head = self._main_head(corpus.collection_id)
        _check_head(head, reviewed_head)
        index = self._review_indexes.at(
            store, CollectionVersionRef(corpus.collection_id, base), head
        )
        page = document_changes(store, base, head, offset=offset, limit=limit, index=index)
        return CorpusChangeSetView(
            record=record,
            corpus=corpus,
            head=head,
            corpus_moved=record.state is not ChangeSetState.MERGED and main_head != base,
            segmentation_changed=(
                read_corpus_manifest(store, base).segmentation
                != read_corpus_manifest(store, head).segmentation
            ),
            documents=page.documents,
            counts=page.counts,
            offset=page.offset,
            limit=page.limit,
            next_offset=page.next_offset,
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


def _import_message(title: str, plan: CorpusImportPlan) -> str:
    message = (
        f"Propose import '{title}': {len(plan.added_item_ids)} added, "
        f"{len(plan.modified_item_ids)} modified, {len(plan.removed_item_ids)} removed"
    )
    return f"{message}; segmentation changed" if plan.segmentation_changed else message
