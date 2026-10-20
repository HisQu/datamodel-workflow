"""Cutting text by the rules: where a split finds its boundaries, and a document's segment
tree in the form DMW imports (content D-4, Q-31). Pure.

A tree is the document's own pre-split segments, checked by the server as
`server/src/dmw/content/corpus/input_segments.py` says: half-open spans in code points,
the top segment the whole text, each child inside its parent and after its previous
sibling, never empty; only a leading first child goes without an ordinal, the others count
per type among their siblings from 1. Every span here leaves out surrounding whitespace.
"""

from __future__ import annotations

import re
from bisect import bisect_left, bisect_right
from collections import Counter
from dataclasses import dataclass
from functools import cache
from typing import TYPE_CHECKING, Final

from dmw_text_corpus.rules import SplitKind

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw_text_corpus.rules import SegmentLevel, Split

type Span = tuple[int, int]
type SegmentValue = dict[str, str | int | list[SegmentValue] | None]

_PARAGRAPH: Final = re.compile(r"[^\n]*\S[^\n]*(?:\n[^\n]*\S[^\n]*)*")
"""A run of non-blank lines."""


@dataclass(frozen=True, slots=True)
class Boundary:
    start: int
    heading_end: int | None = None
    """For a heading: where its line ends."""


@dataclass(frozen=True, slots=True)
class Segment:
    segment_type: str
    start: int
    end: int
    children: tuple[Segment, ...]
    leading: bool
    """Made of the text before the first boundary, or a heading line: such a segment has no
    ordinal if it is its parent's first child."""


@cache
def _heading_pattern(level: int) -> re.Pattern[str]:
    return re.compile(rf"^#{{{level}}}(?!#)[ \t]+\S[^\n]*$", re.MULTILINE)


def boundaries(
    split: Split, text: str, span: Span, page_starts: Sequence[int] = ()
) -> list[Boundary]:
    """Where `split` starts a part inside `span`, in text order; empty if nowhere."""
    start, end = span
    found: list[Boundary] = []
    match split.kind:
        case SplitKind.HEADINGS:
            assert split.heading_level is not None  # noqa: S101 - checked by the rules
            found = [
                Boundary(match.start(), match.end())
                for match in _heading_pattern(split.heading_level).finditer(text, start, end)
            ]
        case SplitKind.PARAGRAPHS:
            found = [Boundary(match.start()) for match in _PARAGRAPH.finditer(text, start, end)]
        case SplitKind.PAGES:
            inside = page_starts[bisect_left(page_starts, start) : bisect_left(page_starts, end)]
            found = [Boundary(offset) for offset in inside]
        case SplitKind.PATTERN:
            assert split.pattern is not None  # noqa: S101 - checked by the rules
            found = [
                Boundary(_match_start(match)) for match in split.pattern.finditer(text, start, end)
            ]
    unique: list[Boundary] = []
    for boundary in found:
        if not unique or boundary.start > unique[-1].start:
            unique.append(boundary)
    return unique


def _match_start(match: re.Match[str]) -> int:
    if "start" in match.re.groupindex and match.start("start") >= 0:
        return match.start("start")
    return match.start()


def trimmed(text: str, start: int, end: int) -> Span | None:
    """`[start, end)` without surrounding whitespace; `None` if nothing is left."""
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return (start, end) if start < end else None


def parts(
    text: str, span: Span, found: Sequence[Boundary]
) -> tuple[Span | None, list[tuple[Span, Boundary]]]:
    """The text before the first boundary, and each boundary's part up to the next one."""
    leading = trimmed(text, span[0], found[0].start) if found else trimmed(text, *span)
    pieces: list[tuple[Span, Boundary]] = []
    for index, boundary in enumerate(found):
        stop = found[index + 1].start if index + 1 < len(found) else span[1]
        piece = trimmed(text, boundary.start, stop)
        if piece is not None:
            pieces.append((piece, boundary))
    return leading, pieces


@dataclass(frozen=True, slots=True)
class TreeBuilder:
    text: str
    levels: tuple[SegmentLevel, ...]
    page_starts: tuple[int, ...] = ()

    def children(self, span: Span, level_index: int = 0) -> list[Segment]:
        """The segments of `span` from `levels[level_index]` down. A level that finds no
        boundary in the span is skipped."""
        for index in range(level_index, len(self.levels)):
            level = self.levels[index]
            found = boundaries(level.split, self.text, span, self.page_starts)
            if found:
                return self._cut(level, index + 1, span, found)
        return []

    def headed(
        self, span: Span, heading_end: int | None, heading_type: str | None, level_index: int
    ) -> list[Segment]:
        """A heading line's segment (if typed) and the segments of the text after it."""
        segments: list[Segment] = []
        body_start = span[0]
        if heading_end is not None:
            heading = trimmed(self.text, span[0], min(heading_end, span[1]))
            if heading is not None and heading_type is not None:
                segments.append(Segment(heading_type, *heading, (), leading=True))
            body_start = heading[1] if heading is not None else heading_end
        body = trimmed(self.text, body_start, span[1])
        if body is not None:
            segments.extend(self.children(body, level_index))
        return segments

    def _cut(
        self, level: SegmentLevel, below: int, span: Span, found: list[Boundary]
    ) -> list[Segment]:
        leading, pieces = parts(self.text, span, found)
        segments: list[Segment] = []
        if leading is not None:
            inner = self.children(leading, below)
            if level.leading_segment_type is not None:
                segments.append(
                    Segment(level.leading_segment_type, *leading, tuple(inner), leading=True)
                )
            else:
                segments.extend(inner)
        for piece, boundary in pieces:
            inner = self.headed(piece, boundary.heading_end, level.heading_segment_type, below)
            segments.append(Segment(level.segment_type, *piece, tuple(inner), leading=False))
        return segments


@dataclass(frozen=True, slots=True)
class NumberedSegment:
    """A segment as DMW stores it: numbered among its siblings, spans in the document."""

    segment_type: str
    ordinal: int | None
    start: int
    end: int
    children: tuple[NumberedSegment, ...]

    def step(self) -> str:
        """Its step of a segment path, such as `scene.2` (kernel refs)."""
        return self.segment_type if self.ordinal is None else f"{self.segment_type}.{self.ordinal}"

    def value(self) -> SegmentValue:
        """The import record's form of the tree (`segments`)."""
        return {
            "children": [child.value() for child in self.children],
            "end": self.end,
            "ordinal": self.ordinal,
            "start": self.start,
            "type": self.segment_type,
        }


def document_tree(
    document_segment_type: str, span: Span, children: Sequence[Segment]
) -> NumberedSegment:
    """The tree of the document that is `span` of the file's text: the top spans the whole
    document, spans count from its start."""
    top = Segment(document_segment_type, span[0], span[1], tuple(children), leading=True)
    return _numbered(top, None, span[0])


def _numbered(segment: Segment, ordinal: int | None, offset: int) -> NumberedSegment:
    counts: Counter[str] = Counter()
    children: list[NumberedSegment] = []
    for index, child in enumerate(segment.children):
        if index == 0 and child.leading:
            children.append(_numbered(child, None, offset))
            continue
        counts[child.segment_type] += 1
        children.append(_numbered(child, counts[child.segment_type], offset))
    return NumberedSegment(
        segment.segment_type, ordinal, segment.start - offset, segment.end - offset, tuple(children)
    )


def page_map(page_starts: Sequence[int], span: Span) -> list[tuple[int, str, int]]:
    """The pages a document `span` of the file's text covers, as the web app reads the
    `pages` metadata (pdf page from 1, printed label, offset in the document's text)."""
    if not page_starts:
        return []
    first = max(bisect_right(page_starts, span[0]) - 1, 0)
    last = bisect_left(page_starts, span[1])
    return [(first + 1, "", 0)] + [
        (number + 1, "", page_starts[number] - span[0]) for number in range(first + 1, last)
    ]
