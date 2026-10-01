"""Immutable exact-text references and one explicit browser offset boundary.

Core spans are half-open Unicode code-point positions, not grapheme positions.
Conversion preserves text, including combining marks and CRLF line endings.
"""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from .content_hash import utf8_sha256

ReferenceId = Annotated[
    str, StringConstraints(strict=True, strip_whitespace=True, min_length=1)
]
TextSha256 = Annotated[str, StringConstraints(strict=True, pattern=r"^[0-9a-f]{64}$")]
OffsetUnit = Literal["codepoint", "utf16"]


class DocumentRef(BaseModel):
    """Address of one exact text revision, scoped to its project and corpus."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    project_id: ReferenceId
    corpus_id: ReferenceId
    document_id: ReferenceId
    revision: ReferenceId
    text_sha256: TextSha256


class SegmentRef(BaseModel):
    """Stable segment identity and a nonempty code-point span in its document."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    document: DocumentRef
    segment_id: ReferenceId
    start: int = Field(strict=True, ge=0)
    end: int = Field(strict=True, gt=0)

    @model_validator(mode="after")
    def _ordered_span(self) -> Self:
        if self.start >= self.end:
            raise ValueError("A segment span requires start < end.")
        return self


def document_reference(
    *, project_id: str, corpus_id: str, document_id: str, revision: str, text: str
) -> DocumentRef:
    return DocumentRef(
        project_id=project_id,
        corpus_id=corpus_id,
        document_id=document_id,
        revision=revision,
        text_sha256=utf8_sha256(text),
    )


def document_text_matches(reference: DocumentRef, text: str) -> bool:
    """Test whether exact text is bound to this immutable document reference."""
    try:
        return utf8_sha256(text) == reference.text_sha256
    except UnicodeEncodeError:
        return False


def require_document_text(reference: DocumentRef, text: str) -> None:
    """Reject a stale reference before interpreting any offsets against text."""
    if not document_text_matches(reference, text):
        raise ValueError("Document text does not match the reference text_sha256.")


def validate_text_span(text: str, start: int, end: int) -> None:
    """Require a nonempty half-open span of code points in this exact text."""
    _require_ordered_offsets(start, end)
    if end > len(text):
        raise ValueError("Span end is outside the document text.")


def _require_ordered_offsets(start: int, end: int) -> None:
    if type(start) is not int or type(end) is not int:
        raise ValueError("Span offsets must be integers, not booleans or strings.")
    if not 0 <= start < end:
        raise ValueError("A span requires 0 <= start < end.")


def convert_text_span(
    text: str,
    start: int,
    end: int,
    *,
    from_unit: OffsetUnit,
    to_unit: OffsetUnit,
) -> tuple[int, int]:
    """Convert a span without rounding UTF-16 positions inside a surrogate pair.

    A single forward pass stores only the two requested boundaries. It also
    validates UTF-16 spans when the requested input/output units are identical.
    """
    _require_ordered_offsets(start, end)
    if from_unit not in ("codepoint", "utf16") or to_unit not in ("codepoint", "utf16"):
        raise ValueError("Offset units must be codepoint or utf16.")
    if from_unit == "codepoint":
        validate_text_span(text, start, end)
        if to_unit == "codepoint":
            return start, end

    source_position = 0
    target_position = 0
    converted_start = 0 if start == 0 else None
    for character in text:
        scalar = ord(character)
        if 0xD800 <= scalar <= 0xDFFF:
            raise ValueError("Document text contains a lone Unicode surrogate.")
        utf16_width = 2 if scalar > 0xFFFF else 1
        source_position += utf16_width if from_unit == "utf16" else 1
        target_position += utf16_width if to_unit == "utf16" else 1
        if source_position == start:
            converted_start = target_position
        if source_position == end and converted_start is not None:
            return converted_start, target_position
        if source_position >= end:
            raise ValueError("UTF-16 span splits a surrogate pair.")
    raise ValueError("Span end is outside the document text.")


def segment_reference(
    *,
    document: DocumentRef,
    segment_id: str,
    text: str,
    start: int,
    end: int,
    offset_unit: OffsetUnit = "codepoint",
) -> SegmentRef:
    """Validate exact text and convert a boundary span into a core reference."""
    require_document_text(document, text)
    start, end = convert_text_span(
        text, start, end, from_unit=offset_unit, to_unit="codepoint"
    )
    return SegmentRef(document=document, segment_id=segment_id, start=start, end=end)


def segment_span(
    reference: SegmentRef, text: str, *, offset_unit: OffsetUnit = "codepoint"
) -> tuple[int, int]:
    """Return validated offsets for the requested consumer boundary."""
    require_document_text(reference.document, text)
    return convert_text_span(
        text,
        reference.start,
        reference.end,
        from_unit="codepoint",
        to_unit=offset_unit,
    )


def segment_text(reference: SegmentRef, text: str) -> str:
    start, end = segment_span(reference, text)
    return text[start:end]
