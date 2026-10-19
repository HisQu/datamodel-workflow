"""Response and request bodies of corpus change sets: a proposed import, its documents and
where they came from (Q-30)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.api.routes.content.change_set_bodies import ChangeSetBody
from dmw.content import DocumentChangeKind, ImportMode

if TYPE_CHECKING:
    from dmw.content import CorpusChangeSetView, CorpusImportProvenance


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class CorpusMergeBody(_Body):
    reviewed_head: str = Field(description="The head the curator reviewed.")
    reason: str = Field(min_length=1, max_length=2000)


class ImportedSourceFileBody(_Body):
    input: str
    path: str = Field(description="Relative to the host's workspace; the file stays there.")
    sha256: str
    size_bytes: int


class CorpusImportProvenanceBody(_Body):
    tool: str = Field(description="The tool's VersionRef.")
    runtime: str
    environment_digest: str | None
    source_files: list[ImportedSourceFileBody]
    import_sha256: str
    mode: ImportMode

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
        )


class CorpusDocumentChangeBody(_Body):
    change: DocumentChangeKind
    item_id: str
    key: str
    characters: int
    segments: int
    metadata: dict[str, str]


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
                )
                for document in view.documents
            ],
            may_review=may_review,
        )
