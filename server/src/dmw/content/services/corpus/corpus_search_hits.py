"""How the one search reads a hit from its document, the same way for every engine
(content.md D-16; R-5): the segment where it matches most, its snippet with its matches'
spans, and for a unit hit its unit and its context (#218)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.corpus.corpus_repository import read_document_version
from dmw.content.domain.documents import CorpusSearchHit
from dmw.content.search.matching import locate_hit, locate_unit, text_start
from dmw.content.search.query import AllTerms, PhraseTerm, SearchQuery
from dmw.content.search.segment_texts import indexed_units
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import SegmentRef

if TYPE_CHECKING:
    from dmw.content.domain.documents import CorpusDocument, SearchSnippet
    from dmw.content.search.ports import DocumentMatch
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.refs import VersionRef


def read_hit(
    store: VersionStore, match: DocumentMatch, query: SearchQuery, segment_type: str | None
) -> CorpusSearchHit:
    """The hit `match` names, read from its document now: the segment where it matches most
    and its snippet (R-5), or for a unit hit its unit, its context and both snippets."""
    document_version = read_document_version(store, match.document)
    if document_version is None:
        message = f"The search index names {match.document}, which the corpus lacks."
        raise DmwError(ErrorCode.STORED_CONTENT_INVALID, message)
    document = document_version.document
    if match.unit_path is not None:
        return _unit_hit(match, document, query)
    located = locate_hit(document, query, segment_type=segment_type)
    return CorpusSearchHit(
        corpus_version=match.corpus_version,
        document=match.document,
        segment=(
            None
            if located.segment_path is None
            else SegmentRef(document=match.document, segment_path=located.segment_path)
        ),
        document_key=match.document_key,
        snippet=located.snippet,
        score=match.score,
    )


def _unit_hit(
    match: DocumentMatch, document: CorpusDocument, query: SearchQuery
) -> CorpusSearchHit:
    """A unit hit: its snippet, and its context's, from the document read now."""
    unit = next(
        (each for each in indexed_units(document) if each.segment_path == match.unit_path),
        None,
    )
    if unit is None:
        message = f"The search index names {match.unit_path} in {match.document}, not there."
        raise DmwError(ErrorCode.STORED_CONTENT_INVALID, message)
    located = locate_unit(document, unit.segment_path, unit.context_path, query)
    reference = SegmentRef(document=match.document, segment_path=unit.segment_path)
    return CorpusSearchHit(
        corpus_version=match.corpus_version,
        document=match.document,
        segment=reference,
        document_key=match.document_key,
        snippet=located.snippet,
        score=match.score,
        unit=reference,
        context=located.context,
        context_segment=(
            None
            if unit.context_path is None
            else SegmentRef(document=match.document, segment_path=unit.context_path)
        ),
    )


def document_start(store: VersionStore, reference: VersionRef) -> SearchSnippet:
    document_version = read_document_version(store, reference)
    if document_version is None:
        message = f"The entry index names {reference}, which the corpus lacks."
        raise DmwError(ErrorCode.STORED_CONTENT_INVALID, message)
    return text_start(document_version.document.text)


def key_query(key: str) -> SearchQuery:
    """A query for the snippet of a document found by a key that is no search syntax."""
    return SearchQuery((AllTerms((PhraseTerm(key),)),))
