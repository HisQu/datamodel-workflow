"""`CorpusEntryIndex` over SQLite: entry keys and titles per corpus version, for pickers.

Entries are summarised when an import is committed (or on a version's first listing) and
live in the corpus's file (`sqlite_files.py`) in both search modes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.documents import DocumentListing, DocumentListingEntry
from dmw.content.search.ports import EntryOrder
from dmw.content.search.sqlite_files import (
    prepare_tables,
    read_transaction,
    restriction_condition,
    table_names,
    write_transaction,
)
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Callable, Sequence

    from dmw.content.search.attached import DocumentRestriction
    from dmw.content.search.ports import IndexedDocument
    from dmw.content.search.sqlite_files import CorpusIndexFiles
    from dmw.kernel.refs import CollectionVersionRef

_ENTRY_SCHEMA: Final = (
    """CREATE TABLE IF NOT EXISTS entry_summaries (
    blob TEXT PRIMARY KEY, item_id TEXT NOT NULL, document_key TEXT NOT NULL,
    key_folded TEXT NOT NULL, title_folded TEXT NOT NULL)""",
    "CREATE TABLE IF NOT EXISTS entry_versions (commit_id TEXT PRIMARY KEY)",
    """CREATE TABLE IF NOT EXISTS version_entries (
    commit_id TEXT NOT NULL, document_key TEXT NOT NULL, blob TEXT NOT NULL,
    PRIMARY KEY (commit_id, document_key, blob))""",
)
_TABLES: Final = frozenset({"entry_summaries", "entry_versions", "version_entries"})


@final
class SqliteEntryIndex:
    """`CorpusEntryIndex` in the corpora's SQLite files."""

    __slots__ = ("_files",)

    def __init__(self, files: CorpusIndexFiles) -> None:
        self._files = files

    def index_entries(
        self,
        corpus_version: CollectionVersionRef,
        documents: Callable[[], Sequence[IndexedDocument]],
        *,
        superseded: GitObjectId | None = None,
    ) -> None:
        with self._files.open(corpus_version.collection_id, _prepare_schema) as connection:
            commit = str(corpus_version.commit)
            if not _entries_are_indexed(connection, commit):
                with write_transaction(connection):
                    _index_entries(connection, commit, documents)
            if superseded is not None:
                # Safe for readers: a read holds its own snapshot (see `_search_entries`).
                with write_transaction(connection):
                    for table in ("entry_versions", "version_entries"):
                        connection.execute(
                            f"DELETE FROM {table} WHERE commit_id = ?",  # noqa: S608 - fixed names
                            (str(superseded),),
                        )

    def search_entries(  # noqa: PLR0913 - one version, its reader and the page's terms
        self,
        corpus_version: CollectionVersionRef,
        documents: Callable[[], Sequence[IndexedDocument]],
        *,
        query: str,
        offset: int,
        limit: int,
        restriction: DocumentRestriction | None = None,
        order: EntryOrder = EntryOrder.CREATION,
    ) -> DocumentListing:
        page = _Page(query=query, restriction=restriction, order=order, offset=offset, limit=limit)
        with self._files.open(corpus_version.collection_id, _prepare_schema) as connection:
            return _search_entries(connection, corpus_version, documents, page)


@dataclass(frozen=True, slots=True)
class _Page:
    query: str
    restriction: DocumentRestriction | None
    order: EntryOrder
    offset: int
    limit: int


_ORDER_BY: Final = {EntryOrder.CREATION: "s.item_id", EntryOrder.KEY: "s.key_folded, s.item_id"}


def _prepare_schema(connection: sqlite3.Connection) -> None:
    prepare_tables(connection, current=_schema_is_current, create=_create_schema)


def _schema_is_current(connection: sqlite3.Connection) -> bool:
    return table_names(connection) >= _TABLES and _entry_versions_have_keys(connection)


def _create_schema(connection: sqlite3.Connection) -> None:
    if not _entry_versions_have_keys(connection):
        # Entry summaries are disposable; the text index beside them is independent.
        connection.execute("DROP TABLE IF EXISTS entry_versions")
        connection.execute("DROP TABLE IF EXISTS version_entries")
    for statement in _ENTRY_SCHEMA:
        connection.execute(statement)


def _entry_versions_have_keys(connection: sqlite3.Connection) -> bool:
    columns = {row[1] for row in connection.execute("PRAGMA table_info(version_entries)")}
    return "document_key" in columns


def _search_entries(
    connection: sqlite3.Connection,
    version: CollectionVersionRef,
    documents: Callable[[], Sequence[IndexedDocument]],
    page: _Page,
) -> DocumentListing:
    """Check the version's entries and list them in one snapshot.

    Priming a newer version may drop this one's entries at any time; a snapshot taken
    before sees them all, one taken after misses them and rebuilds them under the write
    lock, so a version never reads as empty or as a count without its page.
    """
    commit = str(version.commit)
    with read_transaction(connection):
        if _entries_are_indexed(connection, commit):
            return _list_entries(connection, version, page)
    with write_transaction(connection):
        _index_entries(connection, commit, documents)
        return _list_entries(connection, version, page)


def _list_entries(
    connection: sqlite3.Connection, version: CollectionVersionRef, page: _Page
) -> DocumentListing:
    commit = str(version.commit)
    literal = page.query.strip()
    needle = literal.casefold()
    exact = connection.execute(
        "SELECT 1 FROM version_entries WHERE commit_id = ? AND document_key = ? LIMIT 1",
        (commit, literal),
    ).fetchone()
    condition = "v.commit_id = ?"
    parameters: tuple[str, ...] = (commit,)
    if exact is not None:
        condition += " AND v.document_key = ?"
        parameters += (literal,)
    elif needle:
        condition += " AND (instr(s.key_folded, ?) > 0 OR instr(s.title_folded, ?) > 0)"
        parameters += (needle, needle)
    restricted, restriction_parameters = restriction_condition("s.item_id", page.restriction)
    condition += restricted
    parameters += restriction_parameters
    selection = (
        " FROM version_entries v JOIN entry_summaries s ON s.blob = v.blob WHERE " + condition
    )
    (total,) = connection.execute("SELECT count(*)" + selection, parameters).fetchone()
    rows = connection.execute(
        "SELECT s.item_id, s.blob, s.document_key"
        + selection
        + f" ORDER BY {_ORDER_BY[page.order]} LIMIT ? OFFSET ?",
        (*parameters, page.limit, page.offset),
    ).fetchall()
    return DocumentListing(
        version,
        tuple(
            DocumentListingEntry(key, VersionRef(ItemId.parse(item), GitObjectId(blob)))
            for item, blob, key in rows
        ),
        total,
    )


def _entries_are_indexed(connection: sqlite3.Connection, commit: str) -> bool:
    row = connection.execute("SELECT 1 FROM entry_versions WHERE commit_id = ?", (commit,))
    return row.fetchone() is not None


def _index_entries(
    connection: sqlite3.Connection,
    commit: str,
    documents: Callable[[], Sequence[IndexedDocument]],
) -> None:
    """Index the version's entries unless present; the caller holds the write lock."""
    if not _entries_are_indexed(connection, commit):
        for indexed in documents():
            blob = str(indexed.blob)
            known = connection.execute(
                "SELECT document_key FROM entry_summaries WHERE blob = ?", (blob,)
            ).fetchone()
            if known is None:
                document = indexed.read()
                key = document.key
                connection.execute(
                    "INSERT INTO entry_summaries VALUES (?, ?, ?, ?, ?)",
                    (
                        blob,
                        str(document.item_id),
                        document.key,
                        key.casefold(),
                        document.metadata.get("title", "").casefold(),
                    ),
                )
            else:
                (key,) = known
            connection.execute("INSERT INTO version_entries VALUES (?, ?, ?)", (commit, key, blob))
        connection.execute("INSERT INTO entry_versions VALUES (?)", (commit,))
