"""Resolve a source scope against one corpus version (vector-search.md V-1).

Resolution is deterministic: the same scope over the same corpus version gives the same
units in the same order, and so the same digest. It reads only what the scope needs: the
document list always, document files only for metadata and segment forms.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, final

from dmw.content.corpus.corpus_repository import list_documents, read_document_version
from dmw.content.corpus.source_scopes import (
    CorpusScope,
    DocumentsScope,
    ExceptScope,
    IntersectionScope,
    ListedDocument,
    MetadataScope,
    ResolvedScope,
    SegmentRefsScope,
    SegmentsScope,
    SelectionScope,
    UnionScope,
    document_unit,
    documents_with_metadata,
    named_segment_unit,
    ordered,
    scope_digest,
    segment_units,
)
from dmw.content.domain.collections import CollectionKind
from dmw.content.services.context import in_worker_thread
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import SegmentRef, VersionRef

if TYPE_CHECKING:
    from dmw.content.corpus.source_scopes import ScopeUnit, SourceScope
    from dmw.content.domain.documents import CorpusDocument
    from dmw.content.services.context import ContentContext
    from dmw.kernel.refs import CollectionVersionRef


@final
class SourceScopeService:
    __slots__ = ("_context",)

    def __init__(self, context: ContentContext) -> None:
        self._context = context

    async def resolve(
        self, corpus_version: CollectionVersionRef, scope: SourceScope, *, maximum_units: int
    ) -> ResolvedScope:
        """The scope's units at `corpus_version`; `content_limit_exceeded` above
        `maximum_units`, so nothing runs over a scope larger than the caller allows."""
        await self._context.collection(corpus_version.collection_id, CollectionKind.CORPUS)
        reading = _Reading(self._context, corpus_version)
        units = ordered(await reading.units(scope))
        if len(units) > maximum_units:
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                f"The scope names {len(units)} documents or segments; at most "
                f"{maximum_units} are allowed.",
                details={"limit": maximum_units, "count": len(units)},
            )
        return ResolvedScope(corpus_version=corpus_version, units=units, digest=scope_digest(units))


@dataclass
class _Reading:
    """One resolution: the corpus version's document list and the files read, each once."""

    context: ContentContext
    corpus_version: CollectionVersionRef
    listed: list[ListedDocument] | None = None
    opened: dict[str, CorpusDocument] = field(default_factory=dict)

    async def units(self, scope: SourceScope) -> set[ScopeUnit]:  # noqa: PLR0911 - one case per form
        match scope:
            case CorpusScope():
                return {document_unit(listed) for listed in await self._documents()}
            case DocumentsScope():
                return {document_unit(await self._named(name)) for name in scope.documents}
            case MetadataScope():
                documents = [
                    (listed, (await self._open(listed)).metadata)
                    for listed in await self._documents()
                ]
                return set(documents_with_metadata(documents, scope.metadata))
            case SegmentsScope():
                return await self._segments(scope)
            case SegmentRefsScope():
                return {await self._segment(text) for text in scope.segment_refs}
            case UnionScope():
                found: set[ScopeUnit] = set()
                for part in scope.union:
                    found |= await self.units(part)
                return found
            case IntersectionScope():
                first, *rest = scope.intersection
                common = await self.units(first)
                for part in rest:
                    common &= await self.units(part)
                return common
            case ExceptScope():
                kept, removed = scope.except_
                return await self.units(kept) - await self.units(removed)
            case SelectionScope():
                raise DmwError(
                    ErrorCode.DEFINITION_INVALID,
                    "A batch has no Run, so no selection: name its documents instead.",
                )
            case _:
                raise DmwError(
                    ErrorCode.DEFINITION_INVALID,
                    "Batch subjects require document or segment scopes; "
                    "item and term scopes are tool inputs.",
                )

    async def _segments(self, scope: SegmentsScope) -> set[ScopeUnit]:
        found: set[ScopeUnit] = set()
        listed_by_reference = {str(listed.reference): listed for listed in await self._documents()}
        for unit in await self.units(scope.segments.within):
            if unit.segment_path is None:
                listed = listed_by_reference[unit.reference]
                within = None
            else:
                segment = SegmentRef.parse(unit.reference)
                listed = listed_by_reference[str(segment.document)]
                within = segment.segment_path
            document = await self._open(listed)
            found.update(
                segment_units(listed, document, within=within, of_type=scope.segments.type)
            )
        return found

    async def _segment(self, text: str) -> ScopeUnit:
        reference = SegmentRef.parse(text)
        listed = await self._named(str(reference.document))
        unit = named_segment_unit(listed, await self._open(listed), reference.segment_path)
        if unit is None:
            raise _not_in_corpus(text, "The document version has no segment at this path.")
        return unit

    async def _named(self, name: str) -> ListedDocument:
        """A document by key, or by its `VersionRef` at this corpus version."""
        documents = await self._documents()
        if "@" in name:
            reference = VersionRef.parse(name)
            found = next((listed for listed in documents if listed.reference == reference), None)
        else:
            found = next((listed for listed in documents if listed.key == name), None)
        if found is None:
            raise _not_in_corpus(name, "The corpus version has no such document.")
        return found

    async def _documents(self) -> list[ListedDocument]:
        if self.listed is None:
            self.listed = await in_worker_thread(self._list_all)
        return self.listed

    def _list_all(self) -> list[ListedDocument]:
        store = self.context.open_store(self.corpus_version.collection_id)
        listed: list[ListedDocument] = []
        page_size = self.context.maximum_listed_items
        while True:
            page = list_documents(
                store, corpus_version=self.corpus_version, offset=len(listed), limit=page_size
            )
            first = len(listed)
            listed.extend(
                ListedDocument(order=first + offset, key=entry.key, reference=entry.reference)
                for offset, entry in enumerate(page.documents)
            )
            if not page.documents or len(listed) >= page.total_document_count:
                return listed

    async def _open(self, listed: ListedDocument) -> CorpusDocument:
        key = str(listed.reference)
        if key not in self.opened:
            store = self.context.open_store(self.corpus_version.collection_id)
            version = await in_worker_thread(lambda: read_document_version(store, listed.reference))
            if version is None:
                raise _not_in_corpus(key, "The document version cannot be read.")
            self.opened[key] = version.document
        return self.opened[key]


def _not_in_corpus(reference: str, message: str) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        message,
        details={"resource_kind": "scope_unit", "reference": reference},
    )
