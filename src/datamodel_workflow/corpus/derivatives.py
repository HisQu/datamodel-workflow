"""Pure, exact-text segmentation proposals; no source or database mutation."""

from __future__ import annotations

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest

import re
from dataclasses import dataclass
from datetime import datetime

from datamodel_workflow.core.content_hash import json_sha256, utf8_sha256
from datamodel_workflow.core.text_references import (
    DocumentRef,
    SegmentRef,
    document_text_matches,
    validate_text_span,
)
from .models import SourceRevision, valid_request_id


@dataclass(frozen=True)
class DerivedSegment:
    reference: SegmentRef
    text: str
    text_sha256: str


@dataclass(frozen=True)
class SegmentationRecipe:
    kind: str
    version: str
    label: str
    description: str


LINES_RECIPE = SegmentationRecipe(
    "lines",
    "1",
    "Lines",
    "Split on CRLF, CR or LF; preserve exact text and codepoint offsets.",
)


@dataclass(frozen=True)
class SegmentationProposal:
    name: str
    revision: str
    source: DocumentRef
    recipe_kind: str
    recipe_version: str
    segments: tuple[DerivedSegment, ...]


@dataclass(frozen=True)
class ReviewedDerivative(SegmentationProposal):
    reviewed_by: str
    review_reason: str
    reviewed_at: datetime


@dataclass(frozen=True)
class DerivativeSummary:
    name: str
    revision: str
    source: DocumentRef
    recipe_kind: str
    recipe_version: str
    segment_count: int
    reviewed_by: str
    review_reason: str
    reviewed_at: datetime


def segment_lines(
    source: SourceRevision, name: str, *, max_segments: int
) -> SegmentationProposal:
    """Split at CRLF, CR or LF, retaining exact nonempty codepoint spans.

    Empty lines are boundaries, not segments. Whitespace within a line is not
    trimmed or normalized. The recipe version changes if these rules change.
    """
    valid_request_id(name, "derivative name", code="corpus.derivative.name")
    if max_segments < 1:
        raise InvalidRequest(
            "segment limit must be positive", code="corpus.segmentation.segment_budget"
        )
    text = source.text
    if not document_text_matches(source.document, text):
        raise IntegrityViolation(
            "Document text does not match the reference text_sha256."
        )
    segments: list[DerivedSegment] = []

    def add(start: int, end: int) -> None:
        if start == end:
            return
        if len(segments) >= max_segments:
            raise InvalidRequest(
                f"segmentation exceeds {max_segments} segments",
                code="corpus.segmentation.segment_limit",
            )
        validate_text_span(text, start, end)
        part = text[start:end]
        reference = SegmentRef(
            document=source.document,
            segment_id=f"line-{len(segments) + 1}",
            start=start,
            end=end,
        )
        segments.append(DerivedSegment(reference, part, utf8_sha256(part)))

    start = 0
    for separator in re.finditer(r"\r\n|\r|\n", text):
        add(start, separator.start())
        start = separator.end()
    add(start, len(text))
    if not segments:
        raise InvalidRequest(
            "segmentation requires a nonempty line", code="corpus.segmentation.empty"
        )
    revision = json_sha256(
        {
            "source": source.document.model_dump(),
            "recipe_kind": LINES_RECIPE.kind,
            "recipe_version": LINES_RECIPE.version,
            "segments": [
                (
                    segment.reference.segment_id,
                    segment.reference.start,
                    segment.reference.end,
                    segment.text_sha256,
                )
                for segment in segments
            ],
        }
    )
    return SegmentationProposal(
        name,
        revision,
        source.document,
        LINES_RECIPE.kind,
        LINES_RECIPE.version,
        tuple(segments),
    )
