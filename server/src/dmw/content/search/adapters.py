"""The corpus search adapters the content module runs on (D-16), and light mode's: SQLite
FTS5 and the entry index, which is SQLite in both modes. Which engine runs is the composition
root's choice (`content.search_engine`, `dmw.content.services.module.search_adapters`)."""

from __future__ import annotations

from typing import TYPE_CHECKING, TypedDict

from dmw.content.search.sqlite_corpus_search import SqliteCorpusSearch
from dmw.content.search.sqlite_entry_index import SqliteEntryIndex
from dmw.content.search.sqlite_files import CorpusIndexFiles

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content.search.ports import CorpusEntryIndex, CorpusSearch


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
