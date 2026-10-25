"""M3-9-C7: entry selection uses bounded pages and indexed exact keys."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.domain.documents import CorpusDocument, Segment
from dmw.content.search.ports import IndexedDocument
from dmw.content.search.sqlite_corpus_search import SqliteCorpusSearch
from dmw.kernel.ids import CollectionId, ItemId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId

if TYPE_CHECKING:
    from pathlib import Path


def test_large_entry_index_pages_titles_and_resolves_exact_keys_without_body_reads(
    tmp_path: Path,
) -> None:
    # Spec: M3-9-C7 requires exact keys directly and bounded, paged key/title matches.
    version = CollectionVersionRef(CollectionId.generate(), GitObjectId("a" * 40))
    reads = 0

    def document(number: int) -> IndexedDocument:
        def read() -> CorpusDocument:
            nonlocal reads
            reads += 1
            return CorpusDocument(
                ItemId.parse(f"00000000-0000-7000-8000-{number:012x}"),
                f"fiction-{number:05}",
                {"title": "Fictional register"},
                "Invented text",
                Segment("entry", None, 0, 13, ()),
            )

        return IndexedDocument(GitObjectId(f"{number + 1:040x}"), read)

    def documents() -> list[IndexedDocument]:
        return [document(number) for number in range(72_696)]

    search = SqliteCorpusSearch(tmp_path)
    first = search.search_entries(version, documents, query="register", offset=0, limit=30)
    assert first.total_document_count == 72_696
    assert len(first.documents) == 30
    assert first.documents[0].key == "fiction-00000"
    assert reads == 72_696

    def no_scan() -> list[IndexedDocument]:
        pytest.fail("A persisted entry index must not scan document metadata again.")

    # Reopen the adapter: this must survive a process restart, not only a memory cache.
    reopened = SqliteCorpusSearch(tmp_path)
    exact = reopened.search_entries(version, no_scan, query="fiction-72695", offset=0, limit=30)
    assert [entry.key for entry in exact.documents] == ["fiction-72695"]
    assert exact.total_document_count == 1
    second = reopened.search_entries(version, no_scan, query="REGISTER", offset=30, limit=30)
    assert second.documents[0].key == "fiction-00030"
    assert not set(first.documents) & set(second.documents)
    assert reads == 72_696


def test_literal_keys_win_over_case_insensitive_matches(tmp_path: Path) -> None:
    # Spec C7: distinct, case-sensitive import keys resolve to their own exact entry.
    version = CollectionVersionRef(CollectionId.generate(), GitObjectId("b" * 40))

    def indexed(key: str, number: int) -> IndexedDocument:
        return IndexedDocument(
            GitObjectId(f"{number:040x}"),
            lambda: CorpusDocument(
                ItemId.parse(f"00000000-0000-7000-8000-{number:012x}"),
                key,
                {},
                "Fictional",
                Segment("entry", None, 0, 9, ()),
            ),
        )

    search = SqliteCorpusSearch(tmp_path)

    def documents() -> list[IndexedDocument]:
        return [indexed("RG-1", 1), indexed("rg-1", 2)]

    for key in ("RG-1", "rg-1"):
        result = search.search_entries(version, documents, query=key, offset=0, limit=30)
        assert [entry.key for entry in result.documents] == [key]
