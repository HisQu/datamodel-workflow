"""A search hit is one unit with one identity (#218, F140): when hits are units and a citation
already found one, the words' hit of that same unit is not listed or counted a second time.
In memory, with a stand-in engine that ranks fixed units."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.search.attached import OnlyDocuments
from dmw.content.search.ports import DocumentMatch, SearchEngineDescription, SearchScoring
from dmw.content.search.query import parse_search_query
from dmw.content.services.corpus.corpus_search_request import SearchPage
from dmw.content.services.corpus.corpus_search_text import text_page
from dmw.kernel.config.content import SearchEngine
from dmw.kernel.ids import CollectionId, ItemId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, SegmentPath, VersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.search.attached import DocumentRestriction
    from dmw.content.search.ports import SearchedCorpus
    from dmw.content.search.query import SearchQuery

pytestmark = pytest.mark.asyncio

_CORPUS = CollectionVersionRef(CollectionId.generate(), GitObjectId("a" * 40))
_VITA = VersionRef(ItemId.generate(), GitObjectId("b" * 40))
_OTHER = VersionRef(ItemId.generate(), GitObjectId("c" * 40))


def _unit(document: VersionRef, path: str, score: float) -> DocumentMatch:
    return DocumentMatch(_CORPUS, document, "key", score, unit_path=SegmentPath.parse(path))


_RANKED = (
    _unit(_VITA, "subentry.1", 3.0),
    _unit(_OTHER, "subentry.1", 2.0),
    _unit(_VITA, "subentry.2", 1.0),
)


class _RankedUnits:
    """Every query matches the same units, in this order."""

    @property
    def description(self) -> SearchEngineDescription:
        return SearchEngineDescription(SearchEngine.SQLITE_FTS5, frozenset())

    async def search(
        self,
        corpora: Sequence[SearchedCorpus],
        query: SearchQuery,
        *,
        segment_type: str | None,
        limit: int,
        offset: int = 0,
        unit_type: str | None = None,
        restriction: DocumentRestriction | None = None,
        scoring: SearchScoring = SearchScoring.BM25,
    ) -> list[DocumentMatch]:
        del corpora, query, segment_type, unit_type, scoring
        kept = [
            match
            for match in _RANKED
            if not isinstance(restriction, OnlyDocuments)
            or match.document.item_id in restriction.item_ids
        ]
        return kept[offset : offset + limit]

    async def count(
        self,
        corpora: Sequence[SearchedCorpus],
        query: SearchQuery,
        *,
        segment_type: str | None,
        unit_type: str | None = None,
        restriction: DocumentRestriction | None = None,
    ) -> int:
        del corpora, query, segment_type, unit_type, restriction
        return len(_RANKED)

    async def unprepared(
        self, versions: Sequence[CollectionVersionRef]
    ) -> frozenset[CollectionVersionRef]:
        del versions
        return frozenset()

    async def prepare(self, corpus: SearchedCorpus) -> None:
        del corpus


async def _page(offset: int, limit: int) -> tuple[list[DocumentMatch], int]:
    cited = DocumentMatch(_CORPUS, _VITA, "key", 0.0, unit_path=SegmentPath.parse("subentry.1"))
    found = await text_page(
        _RankedUnits(),
        [],
        parse_search_query("asks"),
        [cited],
        unit_type="subentry",
        segment_type=None,
        page=SearchPage(offset, limit, reach=500),
        restriction=None,
        scoring=SearchScoring.BM25,
    )
    return found.matches, found.total


def _listed(matches: list[DocumentMatch]) -> list[tuple[VersionRef, str]]:
    return [(match.document, str(match.unit_path)) for match in matches]


async def test_a_cited_unit_the_words_match_too_is_one_hit() -> None:
    matches, total = await _page(0, 10)
    assert _listed(matches) == [
        (_VITA, "subentry.1"),
        (_OTHER, "subentry.1"),
        (_VITA, "subentry.2"),
    ]
    assert matches[0].score == 0.0  # the citation's hit, first
    assert total == 3


async def test_later_pages_skip_the_cited_unit_too() -> None:
    assert _listed((await _page(1, 1))[0]) == [(_OTHER, "subentry.1")]
    assert _listed((await _page(2, 5))[0]) == [(_VITA, "subentry.2")]
