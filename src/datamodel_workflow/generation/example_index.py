"""Thin exact-source adapter for upstream whole-document vector production."""

from __future__ import annotations

from pathlib import Path
from collections.abc import Sequence

from embedding.index_builder import BatchEmbedder, IndexDocument, build_index
from embedding.index_provenance import DocumentReference, SegmentReference, text_hash

from datamodel_workflow.core.text_references import segment_text
from .examples import document_vector_id
from datamodel_workflow.core.source import SourceDocument


def index_document(source: SourceDocument) -> IndexDocument:
    document = source.document
    reference = DocumentReference(
        document_key=document_vector_id(document),
        project_id=document.project_id,
        corpus_id=document.corpus_id,
        document_id=document.document_id,
        revision=document.revision,
        text_sha256=document.text_sha256,
    )
    segments = tuple(
        SegmentReference(
            segment.segment_id,
            segment.start,
            segment.end,
            text_hash(segment_text(segment, source.text)),
        )
        for segment in source.segments
    )
    return IndexDocument(reference, source.text, segments)


def build_example_index(
    path: str | Path,
    sources: Sequence[SourceDocument],
    *,
    embedder: BatchEmbedder,
    model_id: str,
    model_version: str,
    dimension: int,
    preprocessing_version: str = "exact-whole-document-v1",
    batch_size: int = 32,
) -> str:
    """Build one configured index from exact caller-authorized source revisions."""
    return str(
        build_index(
            path,
            tuple(index_document(source) for source in sources),
            embedder=embedder,
            model_id=model_id,
            model_version=model_version,
            dimension=dimension,
            preprocessing_version=preprocessing_version,
            batch_size=batch_size,
        )
    )
