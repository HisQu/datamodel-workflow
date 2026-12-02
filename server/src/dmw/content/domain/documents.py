"""Corpus documents and their segments, as typed values (D-4, D-6).

A document stores its text once. Its segments are a tree of half-open spans over that
text, in Unicode code points: every child's span lies inside its parent's, and siblings do
not overlap.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from dmw.kernel.refs import SegmentPath, SegmentStep

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping

    from dmw.content.search.attached import DocumentAttachments
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import CollectionVersionRef, SegmentRef, VersionRef


@dataclass(frozen=True, slots=True)
class Segment:
    """One segment: its type, its ordinal among repeated siblings, and its span."""

    segment_type: str
    ordinal: int | None
    start: int
    end: int
    children: tuple[Segment, ...]

    @property
    def step(self) -> SegmentStep:
        return SegmentStep(segment_type=self.segment_type, ordinal=self.ordinal)

    def units(self) -> Iterator[tuple[Segment, Segment | None]]:
        """Its children that are hit units, each with the sibling that leads it (#218,
        #104): a unit is a child with an ordinal, as a register's subentry is, and the
        first child without one leads them, as the register's head (content D-4). The one
        rule for what a search hit shows beside a unit and what a Run on it reads."""
        leading = next((child for child in self.children if child.ordinal is None), None)
        return ((child, leading) for child in self.children if child.ordinal is not None)

    def context_of(self, path: SegmentPath) -> SegmentPath | None:
        """The path of the segment that leads the unit at `path` below this one (`units`),
        or `None` where `path` names no unit or its siblings have no leading segment."""
        *above, step = path.steps
        parent = self.descendant(SegmentPath(tuple(above))) if above else self
        if parent is None:
            return None
        leading = next((leading for unit, leading in parent.units() if unit.step == step), None)
        return None if leading is None else SegmentPath((*above, leading.step))

    def descendant(self, path: SegmentPath) -> Segment | None:
        """The segment at `path` below this one, or `None`."""
        segment = self
        for step in path.steps:
            found = next((child for child in segment.children if child.step == step), None)
            if found is None:
                return None
            segment = found
        return segment


@dataclass(frozen=True, slots=True)
class CorpusDocument:
    """One document: stable item ID, the user's key (its display name), text and segments."""

    item_id: ItemId
    key: str
    metadata: Mapping[str, str]
    text: str
    root_segment: Segment

    def text_of(self, segment: Segment) -> str:
        return self.text[segment.start : segment.end]


@dataclass(frozen=True, slots=True)
class DocumentVersion:
    """A document at one exact version, with the reference that names it."""

    reference: VersionRef
    document: CorpusDocument


@dataclass(frozen=True, slots=True)
class SegmentVersion:
    """A segment of one exact document version, with its exact text."""

    reference: SegmentRef
    segment: Segment
    text: str


@dataclass(frozen=True, slots=True)
class DocumentListing:
    """One page of the documents in a corpus version, in creation order (by item ID, a
    UUIDv7). Listing reads only the page's files, never the whole corpus."""

    corpus_version: CollectionVersionRef
    documents: tuple[DocumentListingEntry, ...]
    total_document_count: int


@dataclass(frozen=True, slots=True)
class DocumentListingEntry:
    key: str
    reference: VersionRef
    short_key: str | None = None
    """The key as the corpus version's first key form writes it short (F136), if one does."""


@dataclass(frozen=True, slots=True)
class SearchSnippet:
    """An excerpt shown for a hit, and where the query matches in it: character ranges, so
    a text's own brackets stay text (#218)."""

    text: str
    matches: tuple[tuple[int, int], ...] = ()
    """Ranges `[start, end)` of `text`, in order, never overlapping."""


@dataclass(frozen=True, slots=True)
class CorpusSearchHit:
    """A document version that matches a search, or one unit of it (#218), with the segment
    where it matches most (`None`: the document's own text, outside every segment below it).
    Its identity is its corpus version, its document and its unit."""

    corpus_version: CollectionVersionRef
    document: VersionRef
    segment: SegmentRef | None
    document_key: str
    snippet: SearchSnippet
    score: float
    """Higher is better; comparable within one search only."""
    by_key: bool = False
    """The query is this document's key, as the corpus writes it in full or short."""
    short_key: str | None = None
    """The key as the corpus version's first key form writes it short (F136), if one does."""
    unit: SegmentRef | None = None
    """The hit unit, where a hit is one: what the hit opens and a Run started from it works on
    (#104). A unit searched for (`segment_texts.IndexedUnit`, #218), or the part the query cites
    in one of the corpus's citation forms (F140). `None`: the whole document."""
    context: SearchSnippet | None = None
    """A unit hit's context, as the head of a register entry is each subentry's."""
    context_segment: SegmentRef | None = None
    """The segment `context` is from: what a Run started on the unit reads with it (#104)."""


class SearchIndexState(StrEnum):
    """Whether the text search could answer: every corpus version searched is prepared, or
    one is still being prepared in the background (D-16), and the words were not matched."""

    READY = "ready"
    PREPARING = "preparing"


@dataclass(frozen=True, slots=True)
class CorpusSearchResult:
    corpus_versions: tuple[CollectionVersionRef, ...]
    """The versions searched, each once."""
    hits: tuple[CorpusSearchHit, ...]
    attachments: Mapping[ItemId, DocumentAttachments]
    """What is attached to the hits' documents; one with nothing attached is left out."""
    cleared: bool = False
    """The query was `/clear`: the screen clears its search settings; nothing was searched."""
    total: int = 0
    """How many hits match in all, beyond the page (v1's total)."""
    next_offset: int | None = None
    """Where the next page starts; `None` when no more can be listed."""
    index: SearchIndexState = SearchIndexState.READY
    """`PREPARING`: the words were not searched yet; key matches are still listed."""


@dataclass(frozen=True, slots=True)
class AttachedListing:
    """A page of documents with what is attached to them."""

    listing: DocumentListing
    attachments: Mapping[ItemId, DocumentAttachments]
    """One with nothing attached is left out."""


def segment_paths(root_segment: Segment) -> list[SegmentPath]:
    """Every segment path below the document, depth first, in text order."""
    paths: list[SegmentPath] = []

    def collect(segment: Segment, prefix: tuple[SegmentStep, ...]) -> None:
        for child in segment.children:
            child_steps = (*prefix, child.step)
            paths.append(SegmentPath(child_steps))
            collect(child, child_steps)

    collect(root_segment, ())
    return paths
