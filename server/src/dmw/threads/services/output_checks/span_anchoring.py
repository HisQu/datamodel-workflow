"""Anchor a quote to an exact span of a document version (workflows.md W-6): an agent names
a segment path, a quote and which occurrence of it; the server finds the half-open
code-point offsets. Shared by annotations, the evidence of instance data (K-9) and a data
model's readiness, whose examples' quotes it anchors for module B (ADR-0045).

Where a quote may lie is one rule (`Admitted`): the entries a run selected, or its subject
segment, each unit with its context (a subentry with its head), or the whole document. It
admits a path and bounds where a refused quote's repair is looked for, so a hint never names
a segment the anchoring would refuse."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError
from dmw.kernel.refs import SegmentPath, SegmentRef, VersionRef
from dmw.threads.domain.quote_occurrences import nth_occurrence, occurrence_count

if TYPE_CHECKING:
    from collections.abc import Iterator

    from dmw.content.public.corpus import CorpusDocument, Segment
    from dmw.kernel.refs import SegmentStep

SHOWN_QUOTE_CHARACTERS: Final = 60
"""A quote longer than this is cut where a reason names it; the index names it exactly."""
NAMED_SEGMENTS: Final = 3
"""At most this many segments are named where a quote occurs elsewhere."""

type Admitted = tuple[SegmentRef | VersionRef, ...]
"""Where a quote may lie: the selected entries or the subject segment, each a document
version or one of its segments; empty: anywhere in the document."""

type _Root = tuple[SegmentStep, ...]
"""An admitted segment's path in the document; empty: the whole document."""


@dataclass(frozen=True, slots=True)
class AnchoredSpan:
    segment: str
    """The segment's `SegmentRef`, in text form."""
    start: int
    end: int


def anchor_span(  # noqa: PLR0913 - the draft's three parts and where it may lie
    document: CorpusDocument,
    reference: VersionRef,
    *,
    segment_path: str,
    quote: str,
    occurrence: int,
    within: Admitted,
) -> AnchoredSpan | str:
    """The span, or the reason the quote cannot be anchored."""
    try:
        path = SegmentPath.parse(segment_path)
    except DmwError:
        return "The segment path is not a valid path."
    roots = _roots(document, within, reference)
    if not any(path.steps[: len(root)] == root for root in roots):
        return "The path is outside the entries this step may annotate."
    segment = document.root_segment.descendant(path)
    if segment is None:
        return "The document version has no segment at this path."
    start = nth_occurrence(document.text_of(segment), quote, occurrence)
    if start is None:
        return _missing_occurrence(document, segment, path, quote, occurrence, roots=roots)
    return AnchoredSpan(
        segment=str(SegmentRef(document=reference, segment_path=path)),
        start=segment.start + start,
        end=segment.start + start + len(quote),
    )


class ThreadsQuoteAnchoring:
    """Module B's `QuoteAnchoring` for a data model's readiness (ADR-0045 D2): an example's
    quote lies in its passage exactly as a submission's evidence must, its first occurrence."""

    def refusal(self, document: CorpusDocument, passage: SegmentRef, quote: str) -> str | None:
        span = anchor_span(
            document,
            passage.document,
            segment_path=str(passage.segment_path),
            quote=quote,
            occurrence=1,
            within=(passage,),
        )
        return span if isinstance(span, str) else None


def _roots(document: CorpusDocument, within: Admitted, reference: VersionRef) -> tuple[_Root, ...]:
    """The admitted segments' paths in the document `reference` names, each unit's with the
    path of its context (`Segment.context_of`: a subentry's head, #104); none if it admits
    nothing of it."""
    if not within:
        return ((),)
    roots: dict[_Root, None] = {}
    for entry in within:
        if isinstance(entry, VersionRef):
            if entry == reference:
                roots[()] = None
        elif entry.document == reference:
            roots[entry.segment_path.steps] = None
            context = document.root_segment.context_of(entry.segment_path)
            if context is not None:
                roots[context.steps] = None
    return tuple(roots)


def _missing_occurrence(  # noqa: PLR0913 - the span as the agent named it, and where it may lie
    document: CorpusDocument,
    segment: Segment,
    path: SegmentPath,
    quote: str,
    occurrence: int,
    *,
    roots: tuple[_Root, ...],
) -> str:
    """Why the named occurrence is not there, so the agent repairs this one span (TB3-03):
    how often the quote occurs in the segment, else the admitted segments that hold it."""
    shown = quote if len(quote) <= SHOWN_QUOTE_CHARACTERS else f"{quote[:SHOWN_QUOTE_CHARACTERS]}…"
    named = f"'{shown}' in segment {path}"
    found = occurrence_count(document.text_of(segment), quote)
    if found > 0:
        return f"{named}: occurrence {occurrence} was given, but it occurs {found} time(s) there."
    admitted = [
        (root, held)
        for root in roots
        if (held := _segment_at(document, root)) is not None and quote in document.text_of(held)
    ]
    if not admitted:
        return (
            f"{named}: the quote occurs nowhere this step may annotate; check its exact characters."
        )
    holding = [
        found_path
        for root, held in admitted
        for found_path in _segments_holding(document, held, root, quote)
    ]
    if not holding:
        return f"{named}: the quote occurs only across segment boundaries."
    paths = ", ".join(str(held) for held in holding[:NAMED_SEGMENTS])
    return f"{named}: the quote does not occur there; it occurs in segment {paths}."


def _segment_at(document: CorpusDocument, root: _Root) -> Segment | None:
    return document.root_segment.descendant(SegmentPath(root)) if root else document.root_segment


def _segments_holding(
    document: CorpusDocument, segment: Segment, steps: _Root, quote: str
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
