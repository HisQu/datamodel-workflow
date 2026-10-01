"""Exact source text and spans, without RDF or generation dependencies."""

from __future__ import annotations

from typing import Self

from pydantic import Field, model_validator

from .models import FrozenModel
from .text_references import (
    DocumentRef,
    SegmentRef,
    require_document_text,
    segment_text,
)


class SourceDocument(FrozenModel):
    """Server-assigned short ID binds the model output to one exact source revision."""

    source_id: str = Field(pattern=r"^[a-zA-Z0-9_.-]{1,120}$")
    document: DocumentRef
    text: str
    segments: tuple[SegmentRef, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def exact_segments(self) -> Self:
        require_document_text(self.document, self.text)
        ids = [segment.segment_id for segment in self.segments]
        if len(ids) != len(set(ids)):
            raise ValueError("segment IDs must be unique within a source")
        for segment in self.segments:
            if segment.document != self.document:
                raise ValueError("segment belongs to another document revision")
            segment_text(segment, self.text)
        return self
