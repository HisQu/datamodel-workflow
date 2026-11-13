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
    from collections.abc import Iterator, Mapping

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
