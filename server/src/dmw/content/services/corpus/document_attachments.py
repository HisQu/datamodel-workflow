"""What is attached to a project's documents, for DMW's one search and the document lists
(F88, F91; `search/attached.py`). Two owners hold it: module B's content annotation sets,
read here, and module D's recorded results, through the `RecordedResults` port.

A content set is accepted once merged and proposed while its change set is open. An
annotation's model terms, a set's or a recorded result's, are the ones its label keys stand
for in its label list's version at the project's latest model version, the version the
choices name terms by (PC-5). This was built provisionally for D2 on 2 Nov 2026 and awaits
acceptance. It reverses "the label list version it used": a label's key is its identity
across the list's versions, which an ontology move keeps so that reviewed annotation sets
stay valid (carry-over CO-12, amended 2 Nov). The version an annotation used stays its
record (`AttachedData.label_list`). A list the project no longer
holds keeps the terms of that version. Each label list version is read once: a version
never changes.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, final

from dmw.content.corpus.corpus_repository import read_corpus_manifest
from dmw.content.domain.collections import CollectionKind
from dmw.content.domain.document_keys import short_key
from dmw.content.domain.documents import AttachedListing, DocumentListing
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.search.attached import (
    AttachedData,
    AttachedKind,
    AttachedState,
    LabelMark,
    LabelRef,
    OnlyDocuments,
    attachments_by_document,
    choices_of,
    restriction_of,
)
from dmw.content.search.ports import EntryOrder
from dmw.content.services.context import in_worker_thread
from dmw.content.services.project.document_annotations import (
    AnnotationSetState,
    annotated_documents,
)
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from dmw.content.search.attached import (
        AttachedChoices,
        AttachedFilter,
        DocumentAttachments,
        DocumentRestriction,
    )
    from dmw.content.services.context import ContentContext
    from dmw.content.services.corpus.corpora import CorpusService
    from dmw.content.services.process.process_items import ProcessItemService
    from dmw.content.services.project.document_annotations import (
        DocumentAnnotationSet,
        DocumentAnnotationSets,
    )
    from dmw.content.services.project.project_content import ProjectContentService
    from dmw.kernel.ids import ItemId, ProjectId
    from dmw.kernel.refs import CollectionVersionRef, VersionRef


@final
class DocumentAttachmentsService:
    __slots__ = (
        "_annotation_sets",
        "_context",
        "_corpora",
        "_label_terms",
        "_process_items",
        "_project_content",
    )

    def __init__(
        self,
        context: ContentContext,
        annotation_sets: DocumentAnnotationSets,
        process_items: ProcessItemService,
        corpora: CorpusService,
        project_content: ProjectContentService,
    ) -> None:
        self._context = context
        self._project_content = project_content
        self._annotation_sets = annotation_sets
        self._process_items = process_items
        self._corpora = corpora
        self._label_terms: dict[VersionRef, Mapping[str, frozenset[str]]] = {}

    async def attached(self, project_id: ProjectId) -> list[AttachedData]:
        """Every set of data attached to the project's documents, accepted or proposed, each
        annotation with the terms its labels stand for now."""
        content = [
            data
            for found in await self._annotation_sets.of_project(project_id)
            for data in await self._content_data(found)
        ]
        recorded = await self._context.recorded_results.attached_to_documents(project_id)
        return await self._named_now(project_id, [*content, *recorded])

    async def _named_now(
        self, project_id: ProjectId, attached: list[AttachedData]
    ) -> list[AttachedData]:
        """`attached`, each annotation whose label list has a newer version in the project's
        latest model version with the terms its label keys stand for there."""
        now = (
            await self._label_lists_now(project_id)
            if any(data.label_list is not None for data in attached)
            else {}
        )
        named: list[AttachedData] = []
        for data in attached:
            current = None if data.label_list is None else now.get(data.label_list.item_id)
            if current is None or current == data.label_list:
                named.append(data)
                continue
            by_label = await self._terms_of_labels(current)
            terms = frozenset(
                term for label in data.labels for term in by_label.get(label.key, frozenset())
            )
            named.append(replace(data, terms=terms))
        return named

    async def _label_lists_now(self, project_id: ProjectId) -> dict[ItemId, VersionRef]:
        """Each label list's version in the project's latest model version; none without
        project content."""
        if await self._project_content.find_project_content(project_id) is None:
            return {}
        latest = await self._project_content.latest_version(project_id)
        return {
            reference.item_id: reference
            async for reference in self._project_content.iter_item_references(
                latest, ProjectItemKind.LABEL_LIST
            )
        }

    async def across(
        self,
        projects: Iterable[ProjectId],
        wanted: AttachedFilter | None,
        *,
        segment_type: str | None = None,
        by_unit: bool = False,
    ) -> tuple[DocumentRestriction | None, dict[ItemId, DocumentAttachments]]:
        """The documents `wanted` leaves (`None` without a filter), its labels taken from
        `segment_type` alone if one is named (F141), with `by_unit` where they lie, and what
        is attached to the projects' documents: what a search or a list over their corpora
        shows."""
        attached = [data for project in projects for data in await self.attached(project)]
        restriction = (
            None
            if wanted is None
            else restriction_of(attached, wanted, segment_type=segment_type, by_unit=by_unit)
        )
        return restriction, attachments_by_document(attached)

    async def choices(self, project_id: ProjectId) -> AttachedChoices:
        """The choices, with the model version to name their terms by (PC-5)."""
        content = await self._project_content.find_project_content(project_id)
        named_at = (
            None if content is None else await self._project_content.latest_version(project_id)
        )
        return choices_of(await self.attached(project_id), terms_named_at=named_at)

    async def list_documents(  # noqa: PLR0913 - one version and the page's terms
        self,
        corpus_version: CollectionVersionRef,
        *,
        query: str,
        attached: AttachedFilter | None,
        order: EntryOrder,
        offset: int,
        limit: int,
        segment_type: str | None = None,
    ) -> AttachedListing:
        """A page of the version's documents, with what is attached to each and each key as
        the version's key forms write it short (F136): those whose key or title holds `query`
        and that `attached` leaves, its labels taken from `segment_type` alone if the search
        is limited to it (F141), in `order`. Without any of them, the page is read from the
        version itself, in creation order."""
        record = await self._context.collection(corpus_version.collection_id, CollectionKind.CORPUS)
        restriction, attachments = await self.across(
            (record.project_id,), attached, segment_type=segment_type
        )
        corpora = self._corpora
        if isinstance(restriction, OnlyDocuments) and not restriction.item_ids:
            listing = DocumentListing(corpus_version, (), 0)
        elif restriction is None and not query.strip() and order is EntryOrder.CREATION:
            listing = await corpora.list_documents(corpus_version, offset=offset, limit=limit)
        else:
            listing = await corpora.search_entries(
                corpus_version,
                query,
                offset=offset,
                limit=limit,
                restriction=restriction,
                order=order,
            )
        listed = {entry.reference.item_id for entry in listing.documents}
        return AttachedListing(
            listing=await in_worker_thread(lambda: self._with_short_keys(listing)),
            attachments={
                document: found for document, found in attachments.items() if document in listed
            },
        )

    def _with_short_keys(self, listing: DocumentListing) -> DocumentListing:
        """The page with each key as its version's key forms write it short, read when listed,
        so a corpus shows them as soon as its version declares them."""
        if not listing.documents:
            return listing
        store = self._context.open_store(listing.corpus_version.collection_id)
        forms = read_corpus_manifest(store, listing.corpus_version.commit).segmentation.key_forms
        if not forms:
            return listing
        return replace(
            listing,
            documents=tuple(
                replace(entry, short_key=short_key(entry.key, forms)) for entry in listing.documents
            ),
        )

    async def _content_data(self, found: DocumentAnnotationSet) -> list[AttachedData]:
        """One per document the set annotates, with the labels of its spans on that document
        alone, what each marks and where, and the model terms those labels stand for
        in the list version the set used (`attached` names them by a newer one)."""
        annotated = annotated_documents(found.content)
        label_list = annotated.label_list
        by_label = {} if label_list is None else await self._terms_of_labels(label_list)
        state = (
            AttachedState.ACCEPTED
            if found.state is AnnotationSetState.MERGED
            else AttachedState.PROPOSED
        )
        return [
            AttachedData(
                document=document,
                kind=AttachedKind.ANNOTATION,
                label_list=label_list,
                state=state,
                labels=frozenset()
                if label_list is None
                else frozenset(LabelRef(label_list.item_id, mark.key) for mark in marks),
                terms=frozenset(
                    term for mark in marks for term in by_label.get(mark.key, frozenset())
                ),
                label_marks=frozenset()
                if label_list is None
                else frozenset(
                    LabelMark(LabelRef(label_list.item_id, mark.key), mark.segment_path, mark.quote)
                    for mark in marks
                ),
            )
            for document, marks in annotated.labels.items()
        ]

    async def _terms_of_labels(self, label_list: VersionRef) -> Mapping[str, frozenset[str]]:
        """Each label's model terms in the list version; none if it can't be read."""
        known = self._label_terms.get(label_list)
        if known is not None:
            return known
        try:
            content = await self._process_items.open_label_list(label_list)
        except DmwError:  # unreadable here: its labels still count, without terms
            return {}
        read = {label.key: frozenset(label.ontology_terms) for label in content.labels}
        self._label_terms[label_list] = read
        return read
