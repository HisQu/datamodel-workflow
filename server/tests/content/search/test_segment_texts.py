"""The pieces of text every engine indexes (content.md D-16). Fictional text."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from dmw.content.domain.documents import CorpusDocument, Segment
from dmw.content.search.matching import locate_hit
from dmw.content.search.ports import IndexedDocument, SearchedCorpus
from dmw.content.search.query import parse_search_query
from dmw.content.search.segment_texts import own_segment_texts
from dmw.content.search.sqlite_corpus_search import SqliteCorpusSearch
from dmw.content.search.sqlite_files import CorpusIndexFiles
from dmw.kernel.ids import CollectionId, ItemId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId
from tests.content.search.corpus_search_support import marked

if TYPE_CHECKING:
    from pathlib import Path

TEXT = "alpha unrelated beta"
DOCUMENT = CorpusDocument(
    ItemId.generate(),
    "fiction-1",
    {},
    TEXT,
    Segment("entry", None, 0, len(TEXT), (Segment("aside", 1, 6, 15, ()),)),
)


def test_a_segments_text_on_either_side_of_a_child_is_two_pieces(tmp_path: Path) -> None:
    pieces = [(piece.text, piece.segment_type) for piece in own_segment_texts(DOCUMENT)]

    assert pieces == [("alpha", "entry"), ("beta", "entry"), ("unrelated", "aside")]
    version = CollectionVersionRef(CollectionId.generate(), GitObjectId("a" * 40))
    corpus = SearchedCorpus(
        version, lambda: [IndexedDocument(GitObjectId("b" * 40), lambda: DOCUMENT)]
    )
    search = SqliteCorpusSearch(CorpusIndexFiles(tmp_path))
    asyncio.run(search.prepare(corpus))  # SG-8: prepared ahead, never by a search

    def keys(text: str) -> list[str]:
        query = parse_search_query(text)
        assert query is not None
        matches = asyncio.run(search.search([corpus], query, segment_type=None, limit=5))
        return [match.document_key for match in matches]

    assert keys('"alpha beta"') == []  # the text never says "alpha beta"
    assert keys("alpha beta") == ["fiction-1"]


def test_a_hit_names_the_segment_holding_most_terms_over_all_its_pieces() -> None:
    text = "alpha beta gamma delta epsilon zeta eta"
    document = CorpusDocument(
        ItemId.generate(),
        "fiction-2",
        {},
        text,
        Segment("entry", None, 0, len(text), (Segment("aside", 1, 11, 30, ()),)),
    )
    query = parse_search_query(text)
    assert query is not None

    located = locate_hit(document, query, segment_type=None)

    assert located.segment_path is None  # the entry's four words beat the child's three
    assert marked(located.snippet) == "[alpha beta]"
