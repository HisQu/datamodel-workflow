"""The corpus search adapters the content module runs on (D-16), and light mode's: SQLite
FTS5 and the entry index, which is SQLite in both modes. Which engine runs is the
configuration's choice (`content.search_engine`), made here (`search_adapters`)."""

from __future__ import annotations

from typing import TYPE_CHECKING, TypedDict

from dmw.content.search.mongo_corpus_search import (
    DOCUMENTS_COLLECTION,
    VERSIONS_COLLECTION,
    MongoCorpusSearch,
)
from dmw.content.search.sqlite_corpus_search import SqliteCorpusSearch
from dmw.content.search.sqlite_entry_index import SqliteEntryIndex
from dmw.content.search.sqlite_files import CorpusIndexFiles
from dmw.kernel.config import SearchEngine

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content.search.ports import CorpusEntryIndex, CorpusSearch
    from dmw.kernel.config import ContentSettings
    from dmw.kernel.persistence.ports import DatabaseConnection


class SearchAdapters(TypedDict):
    corpus_search: CorpusSearch
    corpus_entry_index: CorpusEntryIndex


def light_search_adapters(index_directory: Path) -> SearchAdapters:
    """Light mode: SQLite FTS5 and the entry index, in one file per corpus."""
    files = CorpusIndexFiles(index_directory)
    return {
        "corpus_search": SqliteCorpusSearch(files),
        "corpus_entry_index": SqliteEntryIndex(files),
    }


def search_adapters(settings: ContentSettings, connection: DatabaseConnection) -> SearchAdapters:
    """The engine `content.search_engine` names, and the entry index, which is SQLite in
    both modes (D-16)."""
    light = light_search_adapters(settings.search_index_directory)
    if settings.search_engine is SearchEngine.SQLITE_FTS5:
        return light
    return {
        "corpus_search": MongoCorpusSearch(
            connection.document_collection(DOCUMENTS_COLLECTION),
            connection.document_collection(VERSIONS_COLLECTION),
            ready_timeout_seconds=settings.search_ready_timeout_seconds,
        ),
        "corpus_entry_index": light["corpus_entry_index"],
    }
