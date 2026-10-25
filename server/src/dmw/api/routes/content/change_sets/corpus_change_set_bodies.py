"""Response and request bodies of corpus change sets: a proposed import, its documents and
where they came from (Q-30)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.api.routes.content.change_sets.change_set_bodies import ChangeSetBody
from dmw.content.public.corpus import ImportMode, SeedSource, SegmentChangeKind
from dmw.content.public.services import DocumentChangeKind

if TYPE_CHECKING:
    from dmw.content.public.corpus import (
        ChangeCounts,
        CorpusImportProvenance,
        SegmentTextChange,
        TextSnapshot,
    )
    from dmw.content.public.services import (
        CorpusChangeSetView,
        CorpusSegmentPage,
        CorpusTextDiffPage,
    )


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ImpactAcknowledgementBody(_Body):
    note: str = Field(min_length=1, max_length=2000)


class CorpusMergeBody(_Body):
    reviewed_head: str = Field(description="The head the curator reviewed.")
    reason: str = Field(min_length=1, max_length=2000)
    impact_acknowledgement: ImpactAcknowledgementBody | None = None


class ImportedSourceFileBody(_Body):
    input: str
    path: str = Field(description="Relative to the host's workspace; the file stays there.")
    sha256: str
    size_bytes: int


class SourceVersionChangeBody(_Body):
    source_id: str | None
    old: str | None
    new: str
    seed: SeedSource | None = None


class CorpusImportProvenanceBody(_Body):
    tool: str = Field(description="The tool's VersionRef.")
    runtime: str
    environment_digest: str | None
    source_files: list[ImportedSourceFileBody]
    import_sha256: str
    mode: ImportMode
    source_version: SourceVersionChangeBody | None

    @classmethod
    def of(cls, provenance: CorpusImportProvenance) -> Self:
        return cls(
            tool=provenance.tool,
            runtime=provenance.runtime,
            environment_digest=provenance.environment_digest,
            source_files=[
                ImportedSourceFileBody(
                    input=source.input,
                    path=source.path,
                    sha256=source.sha256,
                    size_bytes=source.size_bytes,
                )
                for source in provenance.source_files
            ],
            import_sha256=provenance.import_sha256,
            mode=provenance.mode,
            source_version=(
                SourceVersionChangeBody(
                    source_id=provenance.source_version.source_id,
                    old=provenance.source_version.old,
                    new=provenance.source_version.new,
                    seed=provenance.source_version.seed,
                )
                if provenance.source_version is not None
                else None
            ),
        )


class CorpusDocumentChangeBody(_Body):
    change: DocumentChangeKind
    item_id: str
    key: str
    characters: int
    segments: int
    metadata: dict[str, str]
    old_reference: str | None
    new_reference: str | None


class ChangeCountsBody(_Body):
    added: int
    modified: int
    removed: int
    unchanged: int
    total: int

    @classmethod
    def of(cls, counts: ChangeCounts) -> Self:
        return cls(
            added=counts.added,
            modified=counts.modified,
            removed=counts.removed,
            unchanged=counts.unchanged,
            total=counts.total,
        )


class TextSnapshotBody(_Body):
    reference: str
    start: int
    end: int
    text_sha256: str

    @classmethod
    def of(cls, snapshot: TextSnapshot | None) -> Self | None:
        return (
            None
            if snapshot is None
            else cls(
                reference=str(snapshot.reference),
                start=snapshot.start,
                end=snapshot.end,
                text_sha256=snapshot.text_sha256,
            )
        )


class SegmentTextChangeBody(_Body):
    path: str = Field(description="Empty for the document root, which uses a VersionRef.")
    change: SegmentChangeKind
    old: TextSnapshotBody | None
    new: TextSnapshotBody | None

    @classmethod
    def of(cls, change: SegmentTextChange) -> Self:
        return cls(
            path=str(change.path) if change.path else "",
            change=change.change,
            old=TextSnapshotBody.of(change.old),
            new=TextSnapshotBody.of(change.new),
        )


class CorpusSegmentPageBody(_Body):
    head: str
    document_text: SegmentTextChangeBody
    counts: ChangeCountsBody
    segments: list[SegmentTextChangeBody]
    offset: int
    limit: int
    next_offset: int | None

    @classmethod
    def of(cls, page: CorpusSegmentPage) -> Self:
        return cls(
            head=str(page.head),
            document_text=SegmentTextChangeBody.of(page.document_text),
            counts=ChangeCountsBody.of(page.counts),
            segments=[SegmentTextChangeBody.of(change) for change in page.segments],
            offset=page.offset,
            limit=page.limit,
            next_offset=page.next_offset,
        )


class TextReplacementBody(_Body):
    prefix_characters: int
    suffix_characters: int
    removed_characters: int
    added_characters: int
    removed: str
    added: str
    offset: int
    limit: int
    next_offset: int | None

    @classmethod
    def of(cls, diff: CorpusTextDiffPage) -> Self:
        return cls.model_validate(diff, from_attributes=True)


class CorpusChangeSetBody(_Body):
    change_set: ChangeSetBody
    corpus_id: str
    corpus_name: str
    head: str = Field(description="The head a review and a merge name.")
    corpus_moved: bool = Field(
        description="The corpus has a newer version than the import was planned on; it cannot "
        "be merged and must be proposed again."
    )
    segmentation_changed: bool
    provenance: CorpusImportProvenanceBody | None
    documents: list[CorpusDocumentChangeBody]
    counts: ChangeCountsBody
    offset: int
    limit: int
    next_offset: int | None
    may_review: bool = Field(description="The caller curates this corpus: may merge or scrap.")

    @classmethod
    def of(cls, view: CorpusChangeSetView, *, may_review: bool) -> Self:
        provenance = view.record.corpus_import
        return cls(
            change_set=ChangeSetBody.of(view.record, view.corpus.project_id),
            corpus_id=str(view.corpus.collection_id),
            corpus_name=view.corpus.name,
            head=str(view.head),
            corpus_moved=view.corpus_moved,
            segmentation_changed=view.segmentation_changed,
            provenance=CorpusImportProvenanceBody.of(provenance) if provenance else None,
            documents=[
                CorpusDocumentChangeBody(
                    change=document.change,
                    item_id=str(document.item_id),
                    key=document.key,
                    characters=document.characters,
                    segments=document.segments,
                    metadata=dict(document.metadata),
                    old_reference=str(document.old_reference) if document.old_reference else None,
                    new_reference=str(document.new_reference) if document.new_reference else None,
                )
                for document in view.documents
            ],
            counts=ChangeCountsBody.of(view.counts),
            offset=view.offset,
            limit=view.limit,
            next_offset=view.next_offset,
            may_review=may_review,
        )
