"""Anchor a quote to an exact span of a document version (workflows.md W-6): an agent names
a segment path, a quote and which occurrence of it; the server finds the half-open
code-point offsets. Shared by annotations and the evidence of instance data (K-9)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.kernel.errors import DmwError
from dmw.kernel.refs import SegmentPath, SegmentRef

if TYPE_CHECKING:
    from dmw.content.public.corpus import CorpusDocument
    from dmw.kernel.refs import VersionRef


@dataclass(frozen=True, slots=True)
class AnchoredSpan:
    segment: str
    """The segment's `SegmentRef`, in text form."""
    start: int
    end: int


def anchor_span(  # noqa: PLR0913 - the draft's three parts and where it must lie
    document: CorpusDocument,
    reference: VersionRef,
    *,
    segment_path: str,
    quote: str,
    occurrence: int,
    scope: SegmentRef | None,
) -> AnchoredSpan | str:
    """The span, or the reason the quote cannot be anchored."""
    try:
        path = SegmentPath.parse(segment_path)
    except DmwError:
        return "The segment path is not a valid path."
    segment = document.root_segment.descendant(path)
    if scope is not None and (
        reference != scope.document
        or path.steps[: len(scope.segment_path.steps)] != scope.segment_path.steps
    ):
        return "The path is outside the subject segment."
    if segment is None:
        return "The document version has no segment at this path."
    start = nth_occurrence(document.text_of(segment), quote, occurrence)
    if start is None:
        return "The quote does not occur that often in the segment."
    return AnchoredSpan(
        segment=str(SegmentRef(document=reference, segment_path=path)),
        start=segment.start + start,
        end=segment.start + start + len(quote),
    )


def occurrence_at(text: str, quote: str, position: int) -> int | None:
    """Which occurrence of `quote` in `text` starts at `position`, as `nth_occurrence`
    counts them; `None` when it does not start there."""
    if text.find(quote, position) != position:
        return None
    count, found = 0, text.find(quote)
    while 0 <= found <= position:
        count += 1
        found = text.find(quote, found + 1)
    return count


def nth_occurrence(text: str, quote: str, occurrence: int) -> int | None:
    position = -1
    for _ in range(occurrence):
        position = text.find(quote, position + 1)
        if position < 0:
            return None
    return position
