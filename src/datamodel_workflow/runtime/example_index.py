"""Thin exact-source adapter for upstream whole-document vector production."""

from __future__ import annotations

from pathlib import Path
from importlib import import_module
from typing import cast
from datamodel_workflow.core.errors import IntegrityViolation
from datamodel_workflow.core.text_references import DocumentRef
from collections.abc import Sequence

from embedding.index_builder import BatchEmbedder, IndexDocument, build_index
from embedding.index_provenance import DocumentReference, SegmentReference, text_hash

from datamodel_workflow.core.text_references import segment_text
from datamodel_workflow.knowledge.examples import document_vector_id, ExampleRanker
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


def load_document_index(path: str | Path, revision: str) -> ExampleRanker:
    """Lazy query-only upstream dependency; caller may pass None on missing index."""
    index_type = import_module("embedding.document_index").DocumentIndex
    index = index_type.load(path, revision)
    for reference in index.references.values():
        mapped = reference.document
        document = DocumentRef(
            project_id=mapped.project_id,
            corpus_id=mapped.corpus_id,
            document_id=mapped.document_id,
            revision=mapped.revision,
            text_sha256=mapped.text_sha256,
        )
        if mapped.document_key != document_vector_id(document):
            raise IntegrityViolation(
                "example index document key differs from its exact source mapping"
            )
    return cast(ExampleRanker, index)
