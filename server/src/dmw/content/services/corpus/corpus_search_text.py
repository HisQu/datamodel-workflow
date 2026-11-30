"""The text half of the one search (content.md D-16, R-1 to R-3): the page of key matches,
then of the hits whose text matches as the engine ranks them, and how many there are in all."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.search.attached import OnlyDocuments
from dmw.content.services.corpus.corpus_search_request import FoundPage

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.search.attached import DocumentRestriction
    from dmw.content.search.ports import CorpusSearch, DocumentMatch, SearchedCorpus, SearchScoring
    from dmw.content.search.query import SearchQuery
    from dmw.content.services.corpus.corpus_search_request import SearchPage
    from dmw.kernel.refs import CollectionVersionRef, SegmentPath, VersionRef


async def text_page(  # noqa: PLR0913 - the engine, the query, the keys found, the unit, page and filter
    engine: CorpusSearch,
    corpora: Sequence[SearchedCorpus],
    query: SearchQuery | None,
    keyed: Sequence[DocumentMatch],
    *,
    unit_type: str | None,
    segment_type: str | None,
    page: SearchPage,
    restriction: DocumentRestriction | None,
    scoring: SearchScoring,
) -> FoundPage:
    """The page of the key matches, then of the hits whose text matches, as the engine
    ranks them (R-1 to R-3), and how many there are in all (v1's total). A document
    version a key found is listed once, as the key's; the same item in another corpus
    version, or a unit of it (#218), is a hit of its own."""
    listed_keys = list(keyed[page.offset : page.end])
    if query is None:
        return FoundPage(listed_keys, len(keyed))
    wanted = page.limit - len(listed_keys)
    if unit_type is not None:
        # A key's hit is a document, or the part a citation names (F140), which may be a unit
        # the words match too: that unit is listed once, as the citation's.
        cited = {_unit_of(match) for match in keyed if match.unit_path is not None}
        start = max(0, page.offset - len(keyed))
        ranked = (
            await engine.search(
                corpora,
                query,
                segment_type=None,
                unit_type=unit_type,
                offset=0 if cited else start,
                limit=start + wanted + len(cited) if cited else wanted,
                restriction=restriction,
                scoring=scoring,
            )
            if wanted
            else []
        )
        matches = (
            [match for match in ranked if _unit_of(match) not in cited][start : start + wanted]
            if cited
            else ranked
        )
        matched = await engine.count(
            corpora, query, segment_type=None, unit_type=unit_type, restriction=restriction
        )
        if cited:  # every unit of the cited documents the words match, to count each once
            labelled = (
                restriction.labelled_segments if isinstance(restriction, OnlyDocuments) else ()
            )
            in_cited = await engine.search(
                corpora,
                query,
                segment_type=None,
                unit_type=unit_type,
                limit=page.reach,
                restriction=OnlyDocuments(frozenset(unit[1].item_id for unit in cited), labelled),
            )
            matched -= sum(_unit_of(match) in cited for match in in_cited)
        return FoundPage([*listed_keys, *matches], len(keyed) + matched)
    # The engine's first `page.end` hold the page: at most `len(keyed)` of them are keys'.
    named = {match.document for match in keyed}
    ranked = (
        await engine.search(
            corpora,
            query,
            segment_type=segment_type,
            limit=page.end,
            restriction=restriction,
            scoring=scoring,
        )
        if wanted
        else []
    )
    start = max(0, page.offset - len(keyed))
    rest = [match for match in ranked if match.document not in named][start : start + wanted]
    total = await _total(
        engine, corpora, query, keyed, segment_type=segment_type, restriction=restriction
    )
    return FoundPage([*listed_keys, *rest], total)


async def _total(  # noqa: PLR0913 - the engine, the query, the keys found and the filter
    engine: CorpusSearch,
    corpora: Sequence[SearchedCorpus],
    query: SearchQuery,
    keyed: Sequence[DocumentMatch],
    *,
    segment_type: str | None,
    restriction: DocumentRestriction | None,
) -> int:
    """v1's total, counted as the hits are listed (`keys_first`): every key match, then the
    word matches the engine counts, less those of a document a key found. A document is one
    version of an item (Sol r1, slice 3), and a key match is one per corpus version holding
    it (Sol r2), so both sides count matches, not documents."""
    matched = await engine.count(corpora, query, segment_type=segment_type, restriction=restriction)
    if not keyed:
        return matched
    keyed_versions = {match.document for match in keyed}
    named = OnlyDocuments(frozenset(version.item_id for version in keyed_versions))
    # Each corpus version holds one version of an item, so this limit reads them all.
    texts = await engine.search(
        corpora,
        query,
        segment_type=segment_type,
        limit=len(named.item_ids) * len(corpora),
        restriction=named,
    )
    listed_by_key = sum(match.document in keyed_versions for match in texts)
    return len(keyed) + matched - listed_by_key


def _unit_of(match: DocumentMatch) -> tuple[CollectionVersionRef, VersionRef, SegmentPath | None]:
    """A hit's identity: its corpus version, its document and its unit (#218)."""
    return match.corpus_version, match.document, match.unit_path
