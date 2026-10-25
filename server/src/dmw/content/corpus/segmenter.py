"""Cut a document's text into its segment tree, by the corpus's configuration (D-6). Pure.

Boundary patterns run on RE2 (`model/boundary_patterns.py`), in time linear in the text.
Each is matched against the whole text, bounded to the parent's span, so `^` sees the real
line starts, also inside nested segments. The text is encoded once per document.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING

from dmw.content.domain.boundary_patterns import EncodedText, compile_boundary_pattern
from dmw.content.domain.documents import Segment

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.domain.boundary_patterns import BoundaryPattern
    from dmw.content.domain.segmentation import SegmentationConfiguration, SplitRule


@dataclass(frozen=True, slots=True)
class _PreparedRule:
    rule: SplitRule
    boundary_pattern: BoundaryPattern


@dataclass(frozen=True, slots=True)
class PreparedSegmentation:
    """A configuration with its patterns compiled once, for many documents."""

    document_segment_type: str
    rules: Mapping[str, _PreparedRule]


def prepare_segmentation(configuration: SegmentationConfiguration) -> PreparedSegmentation:
    return PreparedSegmentation(
        document_segment_type=configuration.document_segment_type,
        rules=MappingProxyType(
            {
                segment_type: _PreparedRule(
                    rule=rule, boundary_pattern=compile_boundary_pattern(rule.boundary_pattern)
                )
                for segment_type, rule in configuration.rules.items()
            }
        ),
    )


@dataclass(frozen=True, slots=True)
class _Span:
    """Where a segment-to-be lies, and what it is."""

    segment_type: str
    ordinal: int | None
    start: int
    end: int


def segment_text(text: str, segmentation: PreparedSegmentation) -> Segment:
    """The document's segment tree: the whole text, split by the rules from the top down."""
    whole_document = _Span(
        segment_type=segmentation.document_segment_type, ordinal=None, start=0, end=len(text)
    )
    return _segment(_DocumentText(text, EncodedText.of(text)), segmentation, whole_document)


@dataclass(frozen=True, slots=True)
class _DocumentText:
    text: str
    encoded: EncodedText


def _segment(document: _DocumentText, segmentation: PreparedSegmentation, span: _Span) -> Segment:
    prepared_rule = segmentation.rules.get(span.segment_type)
    child_spans = [] if prepared_rule is None else _child_spans(document, prepared_rule, span)
    return Segment(
        segment_type=span.segment_type,
        ordinal=span.ordinal,
        start=span.start,
        end=span.end,
        children=tuple(_segment(document, segmentation, child_span) for child_span in child_spans),
    )


def _child_spans(
    document: _DocumentText, prepared_rule: _PreparedRule, parent: _Span
) -> list[_Span]:
    rule = prepared_rule.rule
    text = document.text
    boundaries = prepared_rule.boundary_pattern.child_starts(
        document.encoded, parent.start, parent.end
    )
    spans: list[_Span] = []
    if rule.leading_segment_type is not None:
        first_boundary = boundaries[0] if boundaries else parent.end
        leading = _trimmed(text, parent.start, first_boundary, trim_whitespace=rule.trim_whitespace)
        if leading is not None:
            spans.append(_Span(rule.leading_segment_type, None, *leading))
    ordinal = 0
    part_ends = [*boundaries[1:], parent.end] if boundaries else []
    for boundary, next_boundary in zip(boundaries, part_ends, strict=True):
        part = _trimmed(text, boundary, next_boundary, trim_whitespace=rule.trim_whitespace)
        if part is not None:
            ordinal += 1
            spans.append(_Span(rule.repeated_segment_type, ordinal, *part))
    return spans


def _trimmed(text: str, start: int, end: int, *, trim_whitespace: bool) -> tuple[int, int] | None:
    """The span, without surrounding whitespace if asked; `None` if nothing is left."""
    if trim_whitespace:
        while start < end and text[start].isspace():
            start += 1
        while end > start and text[end - 1].isspace():
            end -= 1
    return (start, end) if start < end else None
