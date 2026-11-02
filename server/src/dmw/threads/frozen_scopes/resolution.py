"""Streaming scope resolution through module B's public reads, with disk set algebra."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.corpus import (
    CorpusScope,
    DocumentsScope,
    ExceptScope,
    IntersectionScope,
    ItemsScope,
    MetadataScope,
    SegmentRefsScope,
    SegmentsScope,
    SelectionScope,
    TermsScope,
    UnionScope,
    WithoutRecordsScope,
)
from dmw.content.public.process import ANNOTATION_SET_SCHEMA, OntologyTermKind
from dmw.content.public.project import FewShotExampleVersion, ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, SegmentPath, SegmentRef, VersionRef
from dmw.threads.domain.turn_entries import AnnotationSet

if TYPE_CHECKING:
    from collections.abc import Iterator

    from dmw.content import ContentModule
    from dmw.content.public.corpus import Segment, SourceScope
    from dmw.kernel.refs import SegmentStep
    from dmw.threads.domain.settings import ThreadBindings
    from dmw.threads.frozen_scopes.manifests import ManifestBuilder


class ScopeResolver:
    def __init__(
        self, content: ContentModule, bindings: ThreadBindings, manifest: ManifestBuilder
    ) -> None:
        self.content = content
        self.bindings = bindings
        self.manifest = manifest

    async def resolve(self, scope: SourceScope) -> str:  # noqa: PLR0911 - one closed scope form per branch
        match scope:
            case UnionScope():
                return self.manifest.combine(
                    "UNION", [await self.resolve(part) for part in scope.union]
                )
            case IntersectionScope():
                return self.manifest.combine(
                    "INTERSECT", [await self.resolve(part) for part in scope.intersection]
                )
            case ExceptScope():
                return self.manifest.combine(
                    "EXCEPT", [await self.resolve(part) for part in scope.except_]
                )
            case ItemsScope():
                return await self._items(scope)
            case TermsScope():
                return await self._terms(scope)
            case SegmentsScope():
                return await self._segments(scope)
            case SegmentRefsScope():
                return await self._named_segments(scope)
            case SelectionScope():
                return await self._selection()
            case WithoutRecordsScope():
                return await self._without_records(scope)
            case _:
                return await self._documents(scope)

    def corpus(self) -> CollectionVersionRef:
        if self.bindings.corpus_version is None:
            raise DmwError(
                ErrorCode.DEFINITION_INVALID, "A corpus source scope needs a bound corpus version."
            )
        return CollectionVersionRef.parse(self.bindings.corpus_version)

    async def _documents(self, scope: CorpusScope | DocumentsScope | MetadataScope) -> str:
        version = self.corpus()
        table = self.manifest.table()
        wanted = set(scope.documents) if isinstance(scope, DocumentsScope) else set()
        remaining = wanted.copy()
        async for opened in self.content.corpora.iter_documents(version):
            document = opened.document
            reference = str(opened.reference)
            if (
                isinstance(scope, DocumentsScope)
                and document.key not in wanted
                and reference not in wanted
            ):
                continue
            if isinstance(scope, MetadataScope) and not all(
                document.metadata.get(k) == v for k, v in scope.metadata.items()
            ):
                continue
            self.manifest.add(table, reference, "document", document.text)
            remaining.difference_update((document.key, reference))
        if remaining:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "The bound corpus has no such document.",
                details={"references": ", ".join(sorted(remaining))},
            )
        return table

    async def _selection(self) -> str:
        """The whole documents of the Run's selected entries, or of its subject, once each
        (E4); the manifest keeps them in reference order, as for every scope."""
        version = self.corpus()
        entries = self.bindings.selection or (
            (self.bindings.subject,) if self.bindings.subject is not None else ()
        )
        if not entries:
            raise DmwError(
                ErrorCode.DEFINITION_INVALID,
                "The Run was started on no entry, so it has no selection to read.",
            )
        documents = dict.fromkeys(_document_of(entry) for entry in entries)
        table = self.manifest.table()
        for reference in documents:
            opened = await self.content.corpora.open_document_in_version(version, reference.item_id)
            if opened.reference != reference:
                raise DmwError(
                    ErrorCode.RESOURCE_NOT_FOUND,
                    "A selected entry is outside the bound corpus version.",
                    details={"reference": str(reference)},
                )
            self.manifest.add(table, str(reference), "document", opened.document.text)
        return table

    async def _without_records(self, scope: WithoutRecordsScope) -> str:
        """The documents of `within` that module B says still lack a record of the kind."""
        within = await self.resolve(scope.without_records.within)
        documents: list[VersionRef] = []
        for unit in self.manifest.units(within):
            if unit.kind != "document":
                raise DmwError(
                    ErrorCode.DEFINITION_INVALID,
                    "Documents without records needs a scope of documents.",
                )
            documents.append(VersionRef.parse(unit.unit))
        missing = await self.content.derived_records.without_records(
            self.corpus().collection_id, scope.without_records.kind, documents
        )
        return self.manifest.keep(within, sorted(str(document) for document in missing))

    async def _named_segments(self, scope: SegmentRefsScope) -> str:
        version = self.corpus()
        table = self.manifest.table()
        for text in scope.segment_refs:
            reference = SegmentRef.parse(text)
            document = await self.content.corpora.open_document_in_version(
                version, reference.document.item_id
            )
            if document.reference != reference.document:
                raise DmwError(
                    ErrorCode.RESOURCE_NOT_FOUND, "The segment is outside the bound corpus version."
                )
            segment = await self.content.corpora.open_segment(reference)
            self.manifest.add(table, text, "segment", segment.text)
        return table

    async def _segments(self, scope: SegmentsScope) -> str:
        within = await self.resolve(scope.segments.within)
        table = self.manifest.table()
        for unit in self.manifest.units(within):
            if unit.kind not in {"document", "segment"}:
                raise DmwError(
                    ErrorCode.DEFINITION_INVALID,
                    "Segments within a scope require documents or segments.",
                )
            ref = SegmentRef.parse(unit.unit) if unit.kind == "segment" else None
            document_ref = ref.document if ref else VersionRef.parse(unit.unit)
            document = (await self.content.corpora.open_document(document_ref)).document
            prefix = ref.segment_path.steps if ref else ()
            root = (
                document.root_segment.descendant(SegmentPath(prefix))
                if ref
                else document.root_segment
            )
            if root is None:
                raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "The source segment is unavailable.")
            for path, segment in _segments(root, prefix):
                if path and segment.segment_type == scope.segments.type:
                    reference = str(
                        SegmentRef(document=document_ref, segment_path=SegmentPath(path))
                    )
                    self.manifest.add(table, reference, "segment", document.text_of(segment))
        return table

    async def _items(self, scope: ItemsScope) -> str:
        if scope.items.filter.accepted is not None:
            return await self._accepted_annotation_sets(scope)
        table = self.manifest.table()
        version = CollectionVersionRef.parse(self.bindings.content_version)
        async for reference in self.content.project_content.iter_item_references(
            version, scope.items.kind
        ):
            opened = await self.content.project_content.open_item(reference)
            tags = opened.content.tags if isinstance(opened, FewShotExampleVersion) else ()
            if not set(scope.items.filter.tags) <= set(tags):
                continue
            if isinstance(
                opened, FewShotExampleVersion
            ) and not await self.content.examples.eligible(version, opened):
                continue  # a retired term, or older than the cut-off (V-7, Q-OS-5)
            text = await item_text(self.content, reference)
            self.manifest.add(table, str(reference), "item", text)
        return table

    async def _accepted_annotation_sets(self, scope: ItemsScope) -> str:
        """The annotation pool (vector-search.md V-1, workflow-design-proposal.md 0.4): every
        `dmw-annotation-set/1` artifact merged into `main` at the bound content version that
        the eligibility owner lets count, each with its raw entry as text. Drafts never
        count; nothing else filters here."""
        if scope.items.kind is not ProjectItemKind.ARTIFACT or scope.items.filter.tags:
            raise DmwError(
                ErrorCode.DEFINITION_INVALID,
                "'accepted: true' selects accepted annotation sets: items of kind 'artifact', "
                "without tags.",
            )
        table = self.manifest.table()
        version = CollectionVersionRef.parse(self.bindings.content_version)
        items = self.content.process_items
        async for reference in self.content.project_content.iter_item_references(
            version, ProjectItemKind.ARTIFACT
        ):
            artifact = await items.open_artifact(reference)
            if artifact.schema_name != ANNOTATION_SET_SCHEMA:
                continue
            if not await items.is_reviewed(reference, ProjectItemKind.ARTIFACT):
                continue  # a draft in an open change set is never accepted
            annotation_set = AnnotationSet.stored(artifact.content)
            if not await self.content.examples.annotation_set_eligible(
                version, reference, VersionRef.parse(annotation_set.label_list)
            ):
                continue
            documents = annotation_set.documents or (annotation_set.document,)
            text = "\n\n".join(
                [
                    (
                        await self.content.corpora.open_document(VersionRef.parse(document))
                    ).document.text
                    for document in documents
                ]
            )
            self.manifest.add(table, str(reference), "item", text)
        return table

    async def _terms(self, scope: TermsScope) -> str:
        version = CollectionVersionRef.parse(self.bindings.content_version)
        modules = [
            (
                await self.content.process_items.resolve_item(
                    version, module, ProjectItemKind.ONTOLOGY_MODULE
                )
            ).item_id
            for module in scope.terms.modules
        ]
        listing = await self.content.ontology.terms(
            version,
            term_kinds=frozenset(OntologyTermKind(kind) for kind in scope.terms.term_kinds),
            modules=modules or None,
        )
        table = self.manifest.table()
        for term in listing.terms:
            text = await term_text(self.content, version, term.iri)
            self.manifest.add(table, term.iri, "term", text)
        return table


def _segments(
    segment: Segment, path: tuple[SegmentStep, ...]
) -> Iterator[tuple[tuple[SegmentStep, ...], Segment]]:
    yield path, segment
    for child in segment.children:
        yield from _segments(child, (*path, child.step))


async def item_text(content: ContentModule, reference: VersionRef) -> str:
    item = await content.project_content.open_item(reference)
    if isinstance(item, FewShotExampleVersion):
        return item.content.input_text
    # No implicit serialization of code, RDF or arbitrary JSON as unit text.
    if item.kind is ProjectItemKind.ARTIFACT:
        artifact = await content.process_items.open_artifact(reference)
        if isinstance(artifact.content, str):
            return artifact.content
        if isinstance(artifact.content, dict):
            text = artifact.content.get("text")
            if isinstance(text, str):
                return text
    raise DmwError(
        ErrorCode.DEFINITION_INVALID,
        "This item kind has no declared source-scope text field.",
        details={"kind": item.kind.value},
    )


async def term_text(content: ContentModule, version: CollectionVersionRef, iri: str) -> str:
    cards = await content.ontology.term_cards(version, [iri], annotation_properties=())
    if not cards.cards or not isinstance(cards.cards[0], dict):
        raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "The source term has no card.")
    card = cards.cards[0]
    labels = card.get("labels", [])
    parents = card.get("parents", [])
    label_text = (
        ", ".join(str(label["text"]) for label in labels if isinstance(label, dict))
        if isinstance(labels, list)
        else ""
    )
    parent_text = ", ".join(str(parent) for parent in parents) if isinstance(parents, list) else ""
    return " · ".join((label_text, str(card.get("definition") or ""), parent_text))


def _document_of(entry: str) -> VersionRef:
    """A selected entry's document version: the entry itself, or the document its segment
    lies in."""
    return SegmentRef.parse(entry).document if "#" in entry else VersionRef.parse(entry)
