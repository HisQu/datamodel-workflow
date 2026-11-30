"""The one search's first strategy: the documents a whole query names by key or cites at one
of their parts (search guide R-3; `document_keys.py`, `segment_citations.py`)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.corpus.corpus_repository import read_document_version
from dmw.content.domain.document_keys import keys_written
from dmw.content.domain.documents import CorpusSearchHit
from dmw.content.search.attached import ItemSegment, OnlyDocuments
from dmw.content.search.matching import text_start
from dmw.content.search.ports import DocumentMatch
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import SegmentPath, SegmentRef

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content.domain.documents import Segment
    from dmw.content.domain.segmentation import SegmentationConfiguration
    from dmw.content.search.attached import DocumentRestriction
    from dmw.content.search.ports import SearchedCorpus
    from dmw.content.services.context import ContentContext
    from dmw.kernel.refs import CollectionVersionRef, VersionRef


def documents_by_key(
    context: ContentContext,
    corpora: Sequence[SearchedCorpus],
    segmentations: Mapping[CollectionVersionRef, SegmentationConfiguration],
    query: str,
    restriction: DocumentRestriction | None,
) -> list[DocumentMatch]:
    """The documents whose key the whole query is, in full or in a short form its corpus
    declares (TR-B5-02, TR-B4-03), or which it cites at one of their parts: such a match's
    unit is the part the citation names (#218), what its hit opens (F140). Each document once
    per corpus version; a citation of a part the document lacks finds nothing."""
    found: list[DocumentMatch] = []
    for corpus in corpora:
        segmentation = segmentations[corpus.version]
        wanted: list[tuple[str, SegmentPath | None]] = [
            (key, None) for key in keys_written(query, segmentation.key_forms)
        ]
        wanted += [
            (key, citation.segment_path)
            for citation in segmentation.cited_segments(query)
            for key in keys_written(citation.document, segmentation.key_forms)
        ]
        for key, segment_path in wanted:
            listing = context.corpus_entry_index.search_entries(
                corpus.version,
                corpus.documents,
                query=key,
                offset=0,
                limit=1,
                restriction=restriction,
            )
            for entry in listing.documents:
                if entry.key != key or any(
                    (each.corpus_version, each.document) == (corpus.version, entry.reference)
                    for each in found
                ):
                    continue
                if segment_path is not None and not _cited_and_labelled(
                    context, corpus.version, entry.reference, segment_path, restriction
                ):
                    continue
                found.append(
                    DocumentMatch(
                        corpus.version, entry.reference, entry.key, 0.0, unit_path=segment_path
                    )
                )
    return found


def cited_hit(context: ContentContext, match: DocumentMatch, path: SegmentPath) -> CorpusSearchHit:
    """A cited document's hit at the part its citation names, its unit, from that part's start."""
    found = _cited_segment(context, match.corpus_version, match.document, path)
    if found is None:
        message = f"The search cited {path} of {match.document}, which it lacks."
        raise DmwError(ErrorCode.STORED_CONTENT_INVALID, message)
    text, segment = found
    reference = SegmentRef(document=match.document, segment_path=path)
    return CorpusSearchHit(
        corpus_version=match.corpus_version,
        document=match.document,
        segment=reference,
        document_key=match.document_key,
        snippet=text_start(text[segment.start : segment.end]),
        score=match.score,
        unit=reference,
    )


def _cited_and_labelled(
    context: ContentContext,
    corpus_version: CollectionVersionRef,
    document: VersionRef,
    path: SegmentPath,
    restriction: DocumentRestriction | None,
) -> bool:
    """Whether the document has the part a citation names and every label the filter names
    lies on that part or on the segment that leads it (`Segment.units`, #167, #218), as the
    engines ask of a unit hit: a citation's hit is that part, in either kind of search."""
    store = context.open_store(corpus_version.collection_id)
    document_version = read_document_version(store, document)
    if document_version is None:
        return False
    root = document_version.document.root_segment
    if root.descendant(path) is None:
        return False
    if not isinstance(restriction, OnlyDocuments) or not restriction.labelled_segments:
        return True
    *above, last = path.steps
    parent = root.descendant(SegmentPath(tuple(above))) if above else root
    leading = (
        next((lead for child, lead in parent.units() if child.step == last), None)
        if parent is not None
        else None
    )
    item = document.item_id
    lead = None if leading is None else ItemSegment(item, SegmentPath((*above, leading.step)))
    return restriction.leaves_unit(ItemSegment(item, path), lead)


def _cited_segment(
    context: ContentContext,
    corpus_version: CollectionVersionRef,
    document: VersionRef,
    path: SegmentPath,
) -> tuple[str, Segment] | None:
    """The document's text and its segment at `path`, or `None` if it has no such part."""
    store = context.open_store(corpus_version.collection_id)
    document_version = read_document_version(store, document)
    if document_version is None:
        return None
    segment = document_version.document.root_segment.descendant(path)
    return None if segment is None else (document_version.document.text, segment)
