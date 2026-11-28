"""The text each segment holds itself: what none of its children covers (content.md D-16).

Every engine indexes these pieces, so all of a document's text is searchable once, and a
hit names the deepest segment that holds it (`None` for text only the document holds).
A segment's text on either side of a child is two pieces, so no phrase joins across it.
`indexed_texts` is what both engines store for one document.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.kernel.refs import SegmentPath

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from dmw.content.domain.documents import CorpusDocument, Segment
    from dmw.kernel.refs import SegmentStep


@dataclass(frozen=True, slots=True)
class SegmentText:
    text: str
    segment_path: SegmentPath | None
    """`None`: the document's own text, outside every segment below it."""
    segment_type: str


@dataclass(frozen=True, slots=True)
class IndexedTexts:
    """What an engine indexes for one document: every piece, and the pieces by segment type
    (types in the order they first occur) for searches limited to one type."""

    texts: tuple[str, ...]
    texts_by_type: Mapping[str, tuple[str, ...]]


def indexed_texts(document: CorpusDocument) -> IndexedTexts:
    pieces = list(own_segment_texts(document))
    by_type: dict[str, list[str]] = {}
    for piece in pieces:
        by_type.setdefault(piece.segment_type, []).append(piece.text)
    return IndexedTexts(
        texts=tuple(piece.text for piece in pieces),
        texts_by_type={segment_type: tuple(texts) for segment_type, texts in by_type.items()},
    )


@dataclass(frozen=True, slots=True)
class IndexedUnit:
    """One hit unit an engine indexes beside its document (#218): a segment that repeats
    among its siblings, as a register's subentry does, with the segment that leads those
    siblings as its context, as the register's head leads each subentry. The same rule picks
    what a Run started on the segment reads (`entrySelection.segmentEntries`, #104)."""

    segment_path: SegmentPath
    segment_type: str
    texts: tuple[str, ...]
    """The unit's own pieces and its children's; a phrase stays within one."""
    context_path: SegmentPath | None
    context_texts: tuple[str, ...]


def indexed_units(document: CorpusDocument) -> tuple[IndexedUnit, ...]:
    """Every segment with an ordinal, in text order, each with the first ordinal-less
    sibling as its context, if it has one (content D-4: a leading child has no ordinal)."""
    pieces = tuple(own_segment_texts(document))
    units: list[IndexedUnit] = []
    _collect_units(document.root_segment, (), pieces, units)
    return tuple(units)


def _collect_units(
    segment: Segment,
    path: tuple[SegmentStep, ...],
    pieces: tuple[SegmentText, ...],
    units: list[IndexedUnit],
) -> None:
    leading = next((child for child in segment.children if child.ordinal is None), None)
    context_path = None if leading is None else SegmentPath((*path, leading.step))
    for child in segment.children:
        child_path = SegmentPath((*path, child.step))
        if child.ordinal is not None:
            units.append(
                IndexedUnit(
                    segment_path=child_path,
                    segment_type=child.segment_type,
                    texts=_texts_within(pieces, child_path),
                    context_path=context_path,
                    context_texts=(
                        () if context_path is None else _texts_within(pieces, context_path)
                    ),
                )
            )
        _collect_units(child, child_path.steps, pieces, units)


def pieces_within(pieces: Sequence[SegmentText], path: SegmentPath) -> tuple[SegmentText, ...]:
    """The pieces of the segment at `path` and of its children."""
    depth = len(path.steps)
    return tuple(
        piece
        for piece in pieces
        if piece.segment_path is not None and piece.segment_path.steps[:depth] == path.steps
    )


def _texts_within(pieces: Sequence[SegmentText], path: SegmentPath) -> tuple[str, ...]:
    return tuple(piece.text for piece in pieces_within(pieces, path))


def own_segment_texts(document: CorpusDocument) -> Iterator[SegmentText]:
    """Each segment's own pieces of text, then its children's, depth first; empty pieces
    are left out."""
    return _own_texts(document, document.root_segment, ())


def _own_texts(
    document: CorpusDocument, segment: Segment, path: tuple[SegmentStep, ...]
) -> Iterator[SegmentText]:
    pieces: list[str] = []
    position = segment.start
    for child in segment.children:
        pieces.append(document.text[position : child.start])
        position = child.end
    pieces.append(document.text[position : segment.end])
    for piece in pieces:
        if piece.strip():
            yield SegmentText(
                piece.strip(), SegmentPath(path) if path else None, segment.segment_type
            )
    for child in segment.children:
        yield from _own_texts(document, child, (*path, child.step))
