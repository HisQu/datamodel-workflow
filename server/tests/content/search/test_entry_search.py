"""M3-9-C7: entry selection uses bounded pages and indexed exact keys."""

from __future__ import annotations

import asyncio
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from threading import Barrier, Event, Lock
from typing import TYPE_CHECKING, override

import pytest

from dmw.content.domain.documents import CorpusDocument, Segment
from dmw.content.search.ports import IndexedDocument, SearchedCorpus
from dmw.content.search.query import parse_search_query
from dmw.content.search.sqlite_corpus_search import SqliteCorpusSearch
from dmw.content.search.sqlite_entry_index import SqliteEntryIndex
from dmw.content.search.sqlite_files import CorpusIndexFiles
from dmw.kernel.ids import CollectionId, ItemId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from _typeshed import SupportsLenAndGetItem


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

    search = SqliteEntryIndex(CorpusIndexFiles(tmp_path))
    first = search.search_entries(version, documents, query="register", offset=0, limit=30)
    assert first.total_document_count == 72_696
    assert len(first.documents) == 30
    assert first.documents[0].key == "fiction-00000"
    assert reads == 72_696

    def no_scan() -> list[IndexedDocument]:
        pytest.fail("A persisted entry index must not scan document metadata again.")

    # Reopen the adapter: this must survive a process restart, not only a memory cache.
    reopened = SqliteEntryIndex(CorpusIndexFiles(tmp_path))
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

    search = SqliteEntryIndex(CorpusIndexFiles(tmp_path))

    def documents() -> list[IndexedDocument]:
        return [indexed("RG-1", 1), indexed("rg-1", 2)]

    for key in ("RG-1", "rg-1"):
        result = search.search_entries(version, documents, query=key, offset=0, limit=30)
        assert [entry.key for entry in result.documents] == [key]


def test_simultaneous_old_cache_migrations_are_serialized(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Spec C7: concurrent entry selections must safely rebuild a disposable old cache.
    version = CollectionVersionRef(CollectionId.generate(), GitObjectId("c" * 40))
    cache = tmp_path / f"{version.collection_id}.sqlite"
    SqliteEntryIndex(CorpusIndexFiles(tmp_path)).index_entries(version, list)
    setup = sqlite3.connect(cache)
    try:
        setup.executescript(
            "DROP TABLE entry_versions; DROP TABLE version_entries;"
            "CREATE TABLE entry_versions (commit_id TEXT PRIMARY KEY);"
            "CREATE TABLE version_entries (commit_id TEXT, key_folded TEXT, blob TEXT);"
        )
    finally:
        setup.close()
    barrier = Barrier(2)
    first_dropped = Event()
    second_tried = Event()
    drop_lock = Lock()
    drop_calls = 0

    class SimultaneousSchemaReaders(sqlite3.Connection):
        @override
        def execute(
            self, sql: str, parameters: SupportsLenAndGetItem[object] | Mapping[str, object] = (), /
        ) -> sqlite3.Cursor:
            cursor = super().execute(sql, parameters)
            if sql == "PRAGMA table_info(version_entries)" and not self.in_transaction:
                # Force the old check-then-drop interleaving. A transaction avoids it.
                barrier.wait(timeout=5)
            return cursor

        @override
        def executescript(self, sql_script: str, /) -> sqlite3.Cursor:
            nonlocal drop_calls
            if not sql_script.startswith("DROP TABLE entry_versions;"):
                return super().executescript(sql_script)
            with drop_lock:
                drop_calls += 1
                first = drop_calls == 1
            if first:
                cursor = super().executescript(sql_script)
                first_dropped.set()
                assert second_tried.wait(timeout=5)
                return cursor
            assert first_dropped.wait(timeout=5)
            try:
                return super().executescript(sql_script)
            finally:
                second_tried.set()

    monkeypatch.setattr(
        sqlite3, "connect", partial(sqlite3.connect, factory=SimultaneousSchemaReaders)
    )
    search = SqliteEntryIndex(CorpusIndexFiles(tmp_path))

    def select() -> int:
        return search.search_entries(
            version, list, query="missing", offset=0, limit=1
        ).total_document_count

    with ThreadPoolExecutor(max_workers=2) as executor:
        calls = [executor.submit(select) for _ in range(2)]
        assert [call.result() for call in calls] == [0, 0]


def test_searches_read_an_indexed_version_while_another_request_holds_the_write_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Spec C7: a long first index or entry priming must not fail concurrent searches.
    version = CollectionVersionRef(CollectionId.generate(), GitObjectId("d" * 40))
    indexed = IndexedDocument(
        GitObjectId("e" * 40),
        lambda: CorpusDocument(
            ItemId.parse("00000000-0000-7000-8000-000000000001"),
            "fiction-1",
            {"title": "Fictional register"},
            "Invented text",
            Segment("entry", None, 0, 13, ()),
        ),
    )
    first = CorpusIndexFiles(tmp_path)
    SqliteEntryIndex(first).index_entries(version, lambda: [indexed])
    query = parse_search_query("invented")
    assert query is not None
    corpus = SearchedCorpus(version, lambda: [indexed])
    asyncio.run(SqliteCorpusSearch(first).prepare(corpus))  # SG-8: prepared ahead
    assert asyncio.run(
        SqliteCorpusSearch(first).search([corpus], query, segment_type=None, limit=1)
    )
    monkeypatch.setattr("dmw.content.search.sqlite_files._BUSY_TIMEOUT_MILLISECONDS", 100)
    files = CorpusIndexFiles(tmp_path)  # new connections, with the short timeout
    writer = sqlite3.connect(tmp_path / f"{version.collection_id}.sqlite", isolation_level=None)
    try:
        writer.execute("BEGIN IMMEDIATE")
        listing = SqliteEntryIndex(files).search_entries(
            version, list, query="register", offset=0, limit=1
        )
        matches = asyncio.run(
            SqliteCorpusSearch(files).search(
                [SearchedCorpus(version, list)], query, segment_type=None, limit=1
            )
        )
    finally:
        writer.execute("ROLLBACK")
        writer.close()
    assert [entry.key for entry in listing.documents] == ["fiction-1"]
    assert [match.document_key for match in matches] == ["fiction-1"]


@pytest.mark.parametrize(
    "pruned_before",
    ["document_key = ? LIMIT 1", "ORDER BY s.item_id"],
    ids=["after-marker-check", "between-count-and-page"],
)
def test_a_read_keeps_its_version_while_priming_a_newer_one_prunes_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pruned_before: str
) -> None:
    # Spec C7: corpus versions are immutable, so a read never sees its version empty.
    collection = CollectionId.generate()
    old = CollectionVersionRef(collection, GitObjectId("1" * 40))
    new = CollectionVersionRef(collection, GitObjectId("2" * 40))

    def indexed(number: int) -> IndexedDocument:
        return IndexedDocument(
            GitObjectId(f"{number:040x}"),
            lambda: CorpusDocument(
                ItemId.parse(f"00000000-0000-7000-8000-{number:012x}"),
                f"fiction-{number}",
                {"title": "Fictional register"},
                "Invented text",
                Segment("entry", None, 0, 13, ()),
            ),
        )

    SqliteEntryIndex(CorpusIndexFiles(tmp_path)).index_entries(old, lambda: [indexed(1)])
    pruned = False

    class PruneDuringRead(sqlite3.Connection):
        @override
        def execute(
            self, sql: str, parameters: SupportsLenAndGetItem[object] | Mapping[str, object] = (), /
        ) -> sqlite3.Cursor:
            nonlocal pruned
            if pruned_before in sql and not pruned:
                pruned = True
                # A second connection primes the newer version and drops the old one's rows.
                SqliteEntryIndex(CorpusIndexFiles(tmp_path)).index_entries(
                    new, lambda: [indexed(1), indexed(2)], superseded=old.commit
                )
            return super().execute(sql, parameters)

    monkeypatch.setattr(sqlite3, "connect", partial(sqlite3.connect, factory=PruneDuringRead))

    def no_scan() -> list[IndexedDocument]:
        pytest.fail("The old version was indexed when the read began.")

    search = SqliteEntryIndex(CorpusIndexFiles(tmp_path))
    listing = search.search_entries(old, no_scan, query="register", offset=0, limit=30)
    assert pruned
    assert [entry.key for entry in listing.documents] == ["fiction-1"]
    assert listing.total_document_count == 1
    # Read again after the prune, the old version is rebuilt rather than read as empty.
    rebuilt = search.search_entries(old, lambda: [indexed(1)], query="", offset=0, limit=30)
    assert [entry.key for entry in rebuilt.documents] == ["fiction-1"]
    assert rebuilt.total_document_count == 1
