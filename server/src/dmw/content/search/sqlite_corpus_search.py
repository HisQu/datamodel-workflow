"""`CorpusSearch` over SQLite FTS5: one index file per corpus (mcp-endpoint.md).

    <search index directory>/<collection id>.sqlite

- A corpus version is indexed on its first search, from its document blobs. Blobs are
  content hashes, so a document unchanged between versions is indexed once and shared.
- Each segment's own text is indexed once: the text of the segment that no child covers.
  So all of a document's text is searchable, and a hit names the deepest segment that
  holds it (`None` for text that only the document itself holds).
- Query terms are matched as quoted FTS5 strings, all of them required, so user input is
  never read as FTS5 syntax.
- The index holds nothing that is not in the repositories; a lost file is rebuilt.
"""

from __future__ import annotations

import contextlib
import sqlite3
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.documents import DocumentListing, DocumentListingEntry
from dmw.content.search.ports import SearchMatch
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, SegmentPath, VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence
    from pathlib import Path

    from dmw.content.domain.documents import CorpusDocument, Segment
    from dmw.content.search.ports import IndexedDocument
    from dmw.kernel.refs import CollectionVersionRef, SegmentStep

_SCHEMA_VERSION: Final = "1"
_BUSY_TIMEOUT_MILLISECONDS: Final = 30_000
_SNIPPET_TOKENS: Final = 16
_SCHEMA: Final = (
    "CREATE TABLE IF NOT EXISTS index_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
    """CREATE TABLE IF NOT EXISTS indexed_documents (
    blob TEXT PRIMARY KEY, item_id TEXT NOT NULL, document_key TEXT NOT NULL)""",
    "CREATE TABLE IF NOT EXISTS indexed_versions (commit_id TEXT PRIMARY KEY)",
    """CREATE TABLE IF NOT EXISTS version_documents (
    commit_id TEXT NOT NULL, blob TEXT NOT NULL, PRIMARY KEY (commit_id, blob))""",
    """CREATE VIRTUAL TABLE IF NOT EXISTS segment_texts USING fts5(
    text, blob UNINDEXED, segment_path UNINDEXED, segment_type UNINDEXED,
    tokenize = 'unicode61 remove_diacritics 2')""",
)
_SEARCH: Final = """
SELECT indexed_documents.item_id, segment_texts.blob, segment_texts.segment_path,
       indexed_documents.document_key,
       snippet(segment_texts, 0, '[', ']', '…', ?), bm25(segment_texts)
FROM segment_texts
JOIN version_documents ON version_documents.blob = segment_texts.blob
JOIN indexed_documents ON indexed_documents.blob = segment_texts.blob
WHERE segment_texts MATCH ? AND version_documents.commit_id = ?
  AND (? IS NULL OR segment_texts.segment_type = ?)
ORDER BY bm25(segment_texts)
LIMIT ?
"""


@final
class SqliteCorpusSearch:
    """`CorpusSearch` with one SQLite FTS5 file per corpus under `index_directory`."""

    __slots__ = ("_index_directory",)

    def __init__(self, index_directory: Path) -> None:
        self._index_directory = index_directory

    def index_entries(
        self,
        corpus_version: CollectionVersionRef,
        documents: Callable[[], Sequence[IndexedDocument]],
        *,
        superseded: GitObjectId | None = None,
    ) -> None:
        with self._connection(corpus_version) as connection:
            commit = str(corpus_version.commit)
            if not _entries_are_indexed(connection, commit):
                with _write_transaction(connection):
                    _index_entries(connection, commit, documents)
            if superseded is not None:
                # Safe for readers: a read holds its own snapshot (see `_search_entries`).
                with _write_transaction(connection):
                    for table in ("entry_versions", "version_entries"):
                        connection.execute(
                            f"DELETE FROM {table} WHERE commit_id = ?",  # noqa: S608 - fixed names
                            (str(superseded),),
                        )

    def search_entries(
        self,
        corpus_version: CollectionVersionRef,
        documents: Callable[[], Sequence[IndexedDocument]],
        *,
        query: str,
        offset: int,
        limit: int,
    ) -> DocumentListing:
        with self._connection(corpus_version) as connection:
            return _search_entries(
                connection, corpus_version, documents, query=query, offset=offset, limit=limit
            )

    def search(
        self,
        corpus_version: CollectionVersionRef,
        documents: Callable[[], Sequence[IndexedDocument]],
        *,
        terms: Sequence[str],
        segment_type: str | None,
        limit: int,
    ) -> list[SearchMatch]:
        query = " ".join('"' + term.replace('"', '""') + '"' for term in terms)
        commit = str(corpus_version.commit)
        with self._connection(corpus_version) as connection:
            self._index_version(connection, commit, documents)
            rows = connection.execute(
                _SEARCH, (_SNIPPET_TOKENS, query, commit, segment_type, segment_type, limit)
            ).fetchall()
        return [
            SearchMatch(
                document=VersionRef(item_id=ItemId.parse(item_id), version=GitObjectId(blob)),
                segment_path=SegmentPath.parse(path) if path is not None else None,
                document_key=document_key,
                snippet=snippet,
                score=-float(rank),
            )
            for item_id, blob, path, document_key, snippet, rank in rows
        ]

    @contextlib.contextmanager
    def _connection(self, corpus_version: CollectionVersionRef) -> Iterator[sqlite3.Connection]:
        try:
            self._index_directory.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(
                self._index_directory / f"{corpus_version.collection_id}.sqlite",
                timeout=_BUSY_TIMEOUT_MILLISECONDS / 1000,
                isolation_level=None,
            )
        except (OSError, sqlite3.Error) as error:
            raise _index_failed(error) from error
        try:
            connection.execute("PRAGMA journal_mode = WAL")
            _prepare_schema(connection)
            yield connection
        except sqlite3.Error as error:
            raise _index_failed(error) from error
        finally:
            connection.close()

    def _index_version(
        self,
        connection: sqlite3.Connection,
        commit: str,
        documents: Callable[[], Sequence[IndexedDocument]],
    ) -> None:
        if _version_is_indexed(connection, commit):
            return
        listed = documents()
        with _write_transaction(connection):
            if not _version_is_indexed(connection, commit):
                for document in listed:
                    _index_document(connection, document)
                connection.executemany(
                    "INSERT OR IGNORE INTO version_documents (commit_id, blob) VALUES (?, ?)",
                    [(commit, str(document.blob)) for document in listed],
                )
                connection.execute("INSERT INTO indexed_versions (commit_id) VALUES (?)", (commit,))


def _write_transaction(connection: sqlite3.Connection) -> contextlib.AbstractContextManager[None]:
    return _transaction(connection, "BEGIN IMMEDIATE")


def _read_transaction(connection: sqlite3.Connection) -> contextlib.AbstractContextManager[None]:
    """One snapshot for every statement inside: under WAL, writers don't change it."""
    return _transaction(connection, "BEGIN")


@contextlib.contextmanager
def _transaction(connection: sqlite3.Connection, begin: str) -> Iterator[None]:
    connection.execute(begin)
    try:
        yield
    except BaseException:
        connection.execute("ROLLBACK")
        raise
    connection.execute("COMMIT")


def _version_is_indexed(connection: sqlite3.Connection, commit: str) -> bool:
    row = connection.execute(
        "SELECT 1 FROM indexed_versions WHERE commit_id = ?", (commit,)
    ).fetchone()
    return row is not None


def _index_document(connection: sqlite3.Connection, indexed: IndexedDocument) -> None:
    blob = str(indexed.blob)
    if connection.execute("SELECT 1 FROM indexed_documents WHERE blob = ?", (blob,)).fetchone():
        return
    document = indexed.read()
    connection.execute(
        "INSERT INTO indexed_documents (blob, item_id, document_key) VALUES (?, ?, ?)",
        (blob, str(document.item_id), document.key),
    )
    connection.executemany(
        "INSERT INTO segment_texts (text, blob, segment_path, segment_type) VALUES (?, ?, ?, ?)",
        [
            (text, blob, path, segment_type)
            for text, path, segment_type in _own_texts(document, document.root_segment, ())
        ],
    )


def _own_texts(
    document: CorpusDocument, segment: Segment, path: tuple[SegmentStep, ...]
) -> Iterator[tuple[str, str | None, str]]:
    """(own text, segment path or None for the document, segment type), depth first."""
    pieces: list[str] = []
    position = segment.start
    for child in segment.children:
        pieces.append(document.text[position : child.start])
        position = child.end
    pieces.append(document.text[position : segment.end])
    own_text = " ".join(piece.strip() for piece in pieces if piece.strip())
    if own_text:
        yield own_text, str(SegmentPath(path)) if path else None, segment.segment_type
    for child in segment.children:
        yield from _own_texts(document, child, (*path, child.step))


def _index_failed(error: Exception) -> DmwError:
    return DmwError(
        ErrorCode.CONTENT_STORE_FAILED,
        "The corpus search index cannot be read or written.",
        details={"component": "corpus_search_index"},
        cause=error,
    )


_ENTRY_SCHEMA: Final = (
    """CREATE TABLE IF NOT EXISTS entry_summaries (
    blob TEXT PRIMARY KEY, item_id TEXT NOT NULL, document_key TEXT NOT NULL,
    key_folded TEXT NOT NULL, title_folded TEXT NOT NULL)""",
    "CREATE TABLE IF NOT EXISTS entry_versions (commit_id TEXT PRIMARY KEY)",
    """CREATE TABLE IF NOT EXISTS version_entries (
    commit_id TEXT NOT NULL, document_key TEXT NOT NULL, blob TEXT NOT NULL,
    PRIMARY KEY (commit_id, document_key, blob))""",
)
_TABLES: Final = frozenset(
    {
        "index_metadata",
        "indexed_documents",
        "indexed_versions",
        "version_documents",
        "segment_texts",
        "entry_summaries",
        "entry_versions",
        "version_entries",
    }
)


def _prepare_schema(connection: sqlite3.Connection) -> None:
    """Create or migrate the tables, taking the write lock only when they need it.

    Opening a current index only reads, so searches don't wait for a long indexing write.
    """
    if _schema_is_current(connection):
        return
    with _write_transaction(connection):
        # Recheck after acquiring the write lock: another request may have migrated it.
        if not _schema_is_current(connection):
            if not _entry_versions_have_keys(connection):
                # Entry summaries are disposable; preserve the independent text index.
                connection.execute("DROP TABLE IF EXISTS entry_versions")
                connection.execute("DROP TABLE IF EXISTS version_entries")
            for statement in (*_SCHEMA, *_ENTRY_SCHEMA):
                connection.execute(statement)
            connection.execute(
                "INSERT OR IGNORE INTO index_metadata (key, value) VALUES ('schema_version', ?)",
                (_SCHEMA_VERSION,),
            )


def _schema_is_current(connection: sqlite3.Connection) -> bool:
    tables = {name for (name,) in connection.execute("SELECT name FROM sqlite_master")}
    return tables >= _TABLES and _entry_versions_have_keys(connection)


def _entry_versions_have_keys(connection: sqlite3.Connection) -> bool:
    columns = {row[1] for row in connection.execute("PRAGMA table_info(version_entries)")}
    return "document_key" in columns


def _search_entries(  # noqa: PLR0913 - connection, exact version and bounded query
    connection: sqlite3.Connection,
    version: CollectionVersionRef,
    documents: Callable[[], Sequence[IndexedDocument]],
    *,
    query: str,
    offset: int,
    limit: int,
) -> DocumentListing:
    """Check the version's entries and list them in one snapshot.

    Priming a newer version may drop this one's entries at any time; a snapshot taken
    before sees them all, one taken after misses them and rebuilds them under the write
    lock, so a version never reads as empty or as a count without its page.
    """
    commit = str(version.commit)
    with _read_transaction(connection):
        if _entries_are_indexed(connection, commit):
            return _list_entries(connection, version, query=query, offset=offset, limit=limit)
    with _write_transaction(connection):
        _index_entries(connection, commit, documents)
        return _list_entries(connection, version, query=query, offset=offset, limit=limit)


def _list_entries(
    connection: sqlite3.Connection,
    version: CollectionVersionRef,
    *,
    query: str,
    offset: int,
    limit: int,
) -> DocumentListing:
    commit = str(version.commit)
    literal = query.strip()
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
    selection = (
        " FROM version_entries v JOIN entry_summaries s ON s.blob = v.blob WHERE " + condition
    )
    (total,) = connection.execute("SELECT count(*)" + selection, parameters).fetchone()
    rows = connection.execute(
        "SELECT s.item_id, s.blob, s.document_key"
        + selection
        + " ORDER BY s.item_id LIMIT ? OFFSET ?",
        (*parameters, limit, offset),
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
