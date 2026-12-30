"""A document's content annotation sets, for its page (F84 D-02): the `dmw-annotation-set/1`
artifacts that name a version of the document, merged on `main` and proposed in the change
sets of project content that are still open.

Content annotations are what a document contains (Q-43, processes.md P-7); the modelling
Workflow's review proposes them as artifacts, and curators merge them like any item. Module
D's extraction results are the other kind; the page composes the two. Read the way an
item's page reads its usage (`item_usage_reads.py`): every artifact at a commit, in a worker
thread.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, final

from dmw.content.domain.change_sets import STATES_THAT_TAKE_COMMITS
from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.artifacts import (
    ANNOTATION_SET_SCHEMA,
    ArtifactContent,
    annotation_set_basis,
)
from dmw.content.process.definition_files import parse_definition
from dmw.content.project.item_kinds import ProjectItemKind, item_location_of_path
from dmw.content.project.project_repository import list_item_files
from dmw.content.services.change_sets.change_set_heads import displayed_head_of
from dmw.content.services.context import in_worker_thread
from dmw.content.services.corpus.corpora import no_document_version
from dmw.content.services.corpus.own_documents import in_own_corpora
from dmw.content.versioning.blob_reads import required_blob
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import SegmentRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from pydantic import JsonValue

    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.domain.documents import DocumentVersion
    from dmw.content.services.context import ContentContext
    from dmw.content.services.corpus.corpora import CorpusService
    from dmw.content.services.project.project_content import ProjectContentService
    from dmw.content.versioning.ports import StoredFile, VersionStore
    from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId, ProjectId
    from dmw.kernel.refs import GitObjectId, SegmentPath, ThreadEntryRef


class AnnotationSetState(StrEnum):
    MERGED = "merged"
    """On `main`: part of the project's content."""
    PROPOSED = "proposed"
    """In a change set that still takes commits; curators have not merged it."""


@dataclass(frozen=True, slots=True)
class DocumentAnnotationSet:
    reference: VersionRef
    """The artifact version."""
    name: str
    state: AnnotationSetState
    change_set_id: ChangeSetId | None
    """For a proposed set: the change set that proposes it."""
    origin: tuple[ThreadEntryRef, ...]
    """For a proposed set: the Thread entries its change set was saved from (R-8)."""
    content: JsonValue
    """The set as the Thread showed it: `document`, `label_list`, `annotations`."""


@final
class DocumentAnnotationSets:
    __slots__ = ("_context", "_corpora", "_project_content")

    def __init__(
        self,
        context: ContentContext,
        project_content: ProjectContentService,
        corpora: CorpusService,
    ) -> None:
        self._context = context
        self._project_content = project_content
        self._corpora = corpora

    async def documents_of_set(self, annotation_set: VersionRef) -> tuple[DocumentVersion, ...]:
        """The document versions a set names, opened, in its order. Each is one of the project
        that holds the set, whichever project reads it; any other is refused as a document
        that does not exist, before one of them is opened."""
        held = await self._project_content.open_item(annotation_set)
        artifact = held.content if isinstance(held, ProcessItemVersion) else None
        basis = annotation_set_basis(artifact) if isinstance(artifact, ArtifactContent) else None
        if basis is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "The reference names no annotation set.",
                details={"resource_kind": "item_version", "reference": str(annotation_set)},
            )
        holder = await self._project_content.collection_of_item(annotation_set.item_id)
        for document in basis.documents:
            if not await in_own_corpora(self._context, holder.collection_id, document.item_id):
                raise no_document_version(reference=str(document))
        return tuple([await self._corpora.open_document(document) for document in basis.documents])

    async def of_document(
        self, project_id: ProjectId, document_id: ItemId
    ) -> list[DocumentAnnotationSet]:
        """The merged sets first, then the proposed ones, newest change set first. A project
        without content yet has none."""
        return [
            found
            for found in await self.of_project(project_id)
            if _names_document(found.content, document_id)
        ]

    async def of_project(self, project_id: ProjectId) -> list[DocumentAnnotationSet]:
        """Every set in the project, merged first, then proposed, newest change set first:
        what is attached to its documents (`attached.py`)."""
        context = self._context
        collection = await self._project_content.find_project_content(project_id)
        if collection is None:
            return []
        open_change_sets = await _change_sets_taking_commits(context, collection.collection_id)

        def read() -> list[DocumentAnnotationSet]:
            store = context.open_store(collection.collection_id)
            head = store.read_reference(context.main_branch)
            merged = (
                []
                if head is None
                else [
                    _annotation_set(store, stored, AnnotationSetState.MERGED, None)
                    for stored in _artifact_files_at(store, head)
                ]
            )
            proposed = [
                _annotation_set(store, stored, AnnotationSetState.PROPOSED, record)
                for record in open_change_sets
                for stored in _changed_artifacts(store, record)
            ]
            return [found for found in (*merged, *proposed) if found is not None]

        return await in_worker_thread(read)


async def _change_sets_taking_commits(
    context: ContentContext, collection_id: CollectionId
) -> list[ChangeSetRecord]:
    """The change sets that still take commits, newest first, selected by state before
    the listing limit applies, so closed history never hides one. More of one state than
    the limit is `content_limit_exceeded`, never a list cut short."""
    limit = context.maximum_listed_items
    pending: list[ChangeSetRecord] = []
    for state in STATES_THAT_TAKE_COMMITS:
        records = await context.records.change_sets.list_for_collection(
            collection_id, state, limit + 1, with_pending_proposals=True
        )
        if len(records) > limit:
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                f"More than {limit} change sets are {state.value}: the document's proposed "
                "annotation sets cannot all be listed.",
                details={"setting": "content.maximum_listed_items", "limit": limit},
            )
        pending.extend(records)
    return sorted(pending, key=lambda record: record.opened_at, reverse=True)


def _artifact_files_at(store: VersionStore, commit: GitObjectId) -> Iterable[StoredFile]:
    return (
        item.file
        for item in list_item_files(store, commit)
        if item.location.kind is ProjectItemKind.ARTIFACT
    )


def _changed_artifacts(store: VersionStore, record: ChangeSetRecord) -> Iterable[StoredFile]:
    """The artifacts the change set adds or changes, at the head it shows."""
    head = displayed_head_of(store, record)
    for change in store.changed_files(record.base_commit, head):
        location = item_location_of_path(change.path)
        if location is None or location.kind is not ProjectItemKind.ARTIFACT:
            continue
        stored = store.read_file(head, change.path)
        if stored is not None:
            yield stored


def _annotation_set(
    store: VersionStore,
    stored: StoredFile,
    state: AnnotationSetState,
    record: ChangeSetRecord | None,
) -> DocumentAnnotationSet | None:
    location = item_location_of_path(stored.path)
    content = parse_definition(required_blob(store, stored.blob)).content
    if (
        location is None
        or not isinstance(content, ArtifactContent)
        or content.schema_name != ANNOTATION_SET_SCHEMA
    ):
        return None
    return DocumentAnnotationSet(
        reference=VersionRef(item_id=location.item_id, version=stored.blob),
        name=content.name,
        state=state,
        change_set_id=record.change_set_id if record is not None else None,
        origin=record.origin.thread_entries if record is not None and record.origin else (),
        content=content.content,
    )


@dataclass(frozen=True, slots=True)
class AnnotatedDocuments:
    """What a set's content says it annotates. The content is the Thread's set as it was
    proposed; B stores it unchecked, so what is not a reference is left out."""

    labels: Mapping[ItemId, frozenset[AnnotationMark]]
    """Each document of the versions it annotates, alone or in a batch, with what its
    annotations mark on that document."""
    label_list: VersionRef | None


@dataclass(frozen=True, slots=True)
class AnnotationMark:
    """One annotation's label key, the segment it lies in (F141) and the text it marks."""

    key: str
    segment_path: SegmentPath
    quote: str


def annotated_documents(content: JsonValue) -> AnnotatedDocuments:
    if not isinstance(content, dict):
        return AnnotatedDocuments({}, None)
    listed = content.get("documents")
    named = [content.get("document"), *(listed if isinstance(listed, list) else [])]
    labels: dict[ItemId, set[AnnotationMark]] = {
        reference.item_id: set() for reference in map(_version_ref, named) if reference is not None
    }
    annotations = content.get("annotations")
    for annotation in annotations if isinstance(annotations, list) else []:
        if not isinstance(annotation, dict):
            continue
        label, segment = annotation.get("label"), _segment_ref(annotation.get("segment"))
        quote = annotation.get("quote")
        if isinstance(label, str) and segment is not None and segment.document.item_id in labels:
            labels[segment.document.item_id].add(
                AnnotationMark(
                    label,
                    segment.segment_path,
                    quote if isinstance(quote, str) else "",
                )
            )
    return AnnotatedDocuments(
        labels={document: frozenset(marks) for document, marks in labels.items()},
        label_list=_version_ref(content.get("label_list")),
    )


def _names_document(content: JsonValue, document_id: ItemId) -> bool:
    return document_id in annotated_documents(content).labels


def _segment_ref(value: JsonValue) -> SegmentRef | None:
    if not isinstance(value, str):
        return None
    try:
        return SegmentRef.parse(value)
    except DmwError:
        return None


def _version_ref(value: JsonValue) -> VersionRef | None:
    if not isinstance(value, str):
        return None
    try:
        return VersionRef.parse(value)
    except DmwError:
        return None
