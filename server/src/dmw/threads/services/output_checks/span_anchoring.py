"""Anchor a quote to an exact span of a document version (workflows.md W-6): an agent names
a segment path, a quote and which occurrence of it; the server finds the half-open
code-point offsets. Shared by annotations and the evidence of instance data (K-9)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError
from dmw.kernel.refs import SegmentPath, SegmentRef
from dmw.threads.domain.quote_occurrences import nth_occurrence, occurrence_count

if TYPE_CHECKING:
    from collections.abc import Iterator

    from dmw.content.public.corpus import CorpusDocument, Segment
    from dmw.kernel.refs import SegmentStep, VersionRef

SHOWN_QUOTE_CHARACTERS: Final = 60
"""A quote longer than this is cut where a reason names it; the index names it exactly."""
NAMED_SEGMENTS: Final = 3
"""At most this many segments are named where a quote occurs elsewhere."""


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
        return _missing_occurrence(document, segment, path, quote, occurrence, scope=scope)
    return AnchoredSpan(
        segment=str(SegmentRef(document=reference, segment_path=path)),
        start=segment.start + start,
        end=segment.start + start + len(quote),
    )


def _missing_occurrence(  # noqa: PLR0913 - the span as the agent named it, and its bounds
    document: CorpusDocument,
    segment: Segment,
    path: SegmentPath,
    quote: str,
    occurrence: int,
    *,
    scope: SegmentRef | None,
) -> str:
    """Why the named occurrence is not there, so the agent repairs this one span (TB3-03):
    how often the quote occurs in the segment, else the segments that hold it."""
    shown = quote if len(quote) <= SHOWN_QUOTE_CHARACTERS else f"{quote[:SHOWN_QUOTE_CHARACTERS]}…"
    named = f"'{shown}' in segment {path}"
    found = occurrence_count(document.text_of(segment), quote)
    if found > 0:
        return f"{named}: occurrence {occurrence} was given, but it occurs {found} time(s) there."
    within = (
        document.root_segment
        if scope is None
        else document.root_segment.descendant(scope.segment_path)
    )
    if within is None or quote not in document.text_of(within):
        place = "the document" if scope is None else "the subject segment"
        return f"{named}: the quote occurs nowhere in {place}; check its exact characters."
    steps = () if scope is None else scope.segment_path.steps
    holding = list(_segments_holding(document, within, steps, quote))
    if not holding:
        return f"{named}: the quote occurs only across segment boundaries."
    paths = ", ".join(str(held) for held in holding[:NAMED_SEGMENTS])
    return f"{named}: the quote does not occur there; it occurs in segment {paths}."


def _segments_holding(
    document: CorpusDocument, segment: Segment, steps: tuple[SegmentStep, ...], quote: str
) -> Iterator[SegmentPath]:
    """The innermost segments at or below `segment`, which holds the quote, that hold it, in
    document order; the document itself is no segment."""
    inner = [child for child in segment.children if quote in document.text_of(child)]
    if not inner:
        if steps:
            yield SegmentPath(steps)
        return
    for child in inner:
        yield from _segments_holding(document, child, (*steps, child.step), quote)
