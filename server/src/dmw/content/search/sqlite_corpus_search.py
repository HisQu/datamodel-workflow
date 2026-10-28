"""`CorpusSearch` over SQLite FTS5: light mode (content.md D-16), in the corpus's file.

- A corpus version is indexed on its first search, from its document blobs. Blobs are
  content hashes, so a document unchanged between versions is indexed once and shared.
- A document is one row of its segments' own texts (`segment_texts.py`), and one row per
  segment type it holds, for searches limited to a type. Segments are joined with a token
  no query can name, so a phrase never spans two segments while AND spans the document.
- BM25 ranks documents. The rank is taken in the full-text table before anything else is
  read, so a common word costs one ranked pass, not a sort across joins (the bench's
  `USE TEMP B-TREE FOR ORDER BY`); keys and items are read for the page only.
- Terms are quoted FTS5 strings, so user input is never read as FTS5 syntax. Fuzzy terms
  are not available in light mode (`description`).
- Several corpora are ranked each in its own file, then merged by reciprocal rank
  (`rank_fusion.py`): BM25 scores of different files are not comparable.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.content.search.ports import DocumentMatch, SearchEngineDescription
from dmw.content.search.query import FuzzyTerm
from dmw.content.search.rank_fusion import fuse_by_reciprocal_rank
from dmw.content.search.segment_texts import own_segment_texts
from dmw.content.search.sqlite_files import (
    prepare_tables,
    restriction_condition,
    table_names,
    write_transaction,
)
from dmw.kernel.config import SearchEngine
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Callable, Sequence

    from dmw.content.search.attached import DocumentRestriction
    from dmw.content.search.ports import IndexedDocument, SearchedCorpus
    from dmw.content.search.query import AllTerms, SearchQuery
    from dmw.content.search.sqlite_files import CorpusIndexFiles
    from dmw.kernel.refs import CollectionVersionRef

_SCHEMA_VERSION: Final = "2"
_SCHEMA_KEY: Final = "text_schema_version"
_TOKENIZER: Final = "tokenize = 'unicode61 remove_diacritics 2'"
_SEGMENT_BOUNDARY: Final = " ꙮ "
"""A letter of its own, so a token: phrases can't run across it, and no query is quoted
to match it (`_fts5_query` only quotes the user's words)."""
_TEXT_TABLES: Final = (
    "index_metadata",
    "indexed_documents",
    "indexed_versions",
    "version_documents",
    "text_rows",
    "document_texts",
    "typed_texts",
)
_SCHEMA: Final = (
    "CREATE TABLE IF NOT EXISTS index_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
    """CREATE TABLE IF NOT EXISTS indexed_documents (
    blob TEXT PRIMARY KEY, item_id TEXT NOT NULL, document_key TEXT NOT NULL)""",
    "CREATE TABLE IF NOT EXISTS indexed_versions (commit_id TEXT PRIMARY KEY)",
    """CREATE TABLE IF NOT EXISTS version_documents (
    commit_id TEXT NOT NULL, blob TEXT NOT NULL, PRIMARY KEY (commit_id, blob))""",
    """CREATE TABLE IF NOT EXISTS text_rows (
    row_id INTEGER PRIMARY KEY, blob TEXT NOT NULL, segment_type TEXT)""",
    f"CREATE VIRTUAL TABLE IF NOT EXISTS document_texts USING fts5(text, content='', {_TOKENIZER})",
    f"CREATE VIRTUAL TABLE IF NOT EXISTS typed_texts USING fts5(text, content='', {_TOKENIZER})",
)
_OLD_TABLES: Final = ("segment_texts", *_TEXT_TABLES[1:])
"""Schema 1 indexed segments, not documents; its text index is dropped and rebuilt."""
_SEARCH_DOCUMENTS: Final = """
SELECT text_rows.blob, document_texts.rank
FROM document_texts JOIN text_rows ON text_rows.row_id = document_texts.rowid
WHERE document_texts MATCH ?
  AND EXISTS (SELECT 1 FROM version_documents
              WHERE commit_id = ? AND version_documents.blob = text_rows.blob){restricted}
ORDER BY document_texts.rank
LIMIT ?
"""
_SEARCH_TYPED: Final = """
SELECT text_rows.blob, typed_texts.rank
FROM typed_texts JOIN text_rows ON text_rows.row_id = typed_texts.rowid
WHERE typed_texts MATCH ? AND text_rows.segment_type = ?
  AND EXISTS (SELECT 1 FROM version_documents
              WHERE commit_id = ? AND version_documents.blob = text_rows.blob){restricted}
ORDER BY typed_texts.rank
LIMIT ?
"""
_ROW_ITEM: Final = (
    "(SELECT item_id FROM indexed_documents WHERE indexed_documents.blob = text_rows.blob)"
)
_DESCRIPTION: Final = SearchEngineDescription(SearchEngine.SQLITE_FTS5, frozenset())


@final
class SqliteCorpusSearch:
    """`CorpusSearch` in the corpora's SQLite files, one per corpus."""

    __slots__ = ("_files",)

    def __init__(self, files: CorpusIndexFiles) -> None:
        self._files = files

    @property
    def description(self) -> SearchEngineDescription:
        return _DESCRIPTION

    async def search(
        self,
        corpora: Sequence[SearchedCorpus],
        query: SearchQuery,
        *,
        segment_type: str | None,
        limit: int,
        restriction: DocumentRestriction | None = None,
    ) -> list[DocumentMatch]:
        expression = _fts5_query(query)
        searched = _Searched(expression, segment_type, restriction, limit)

        def search_each() -> list[list[DocumentMatch]]:
            return [
                self._search_one(corpus.version, corpus.documents, searched) for corpus in corpora
            ]

        return fuse_by_reciprocal_rank(await asyncio.to_thread(search_each), limit=limit)

    def _search_one(
        self,
        version: CollectionVersionRef,
        documents: Callable[[], Sequence[IndexedDocument]],
        searched: _Searched,
    ) -> list[DocumentMatch]:
        commit = str(version.commit)
        restricted, restriction_parameters = restriction_condition(_ROW_ITEM, searched.restriction)
        with self._files.open(version.collection_id, _prepare_schema) as connection:
            _index_version(connection, commit, documents)
            ranked = connection.execute(
                *(
                    (
                        _SEARCH_DOCUMENTS.format(restricted=restricted),
                        (searched.expression, commit, *restriction_parameters, searched.limit),
                    )
                    if searched.segment_type is None
                    else (
                        _SEARCH_TYPED.format(restricted=restricted),
                        (
                            searched.expression,
                            searched.segment_type,
                            commit,
                            *restriction_parameters,
                            searched.limit,
                        ),
                    )
                )
            ).fetchall()
            placeholders = ", ".join("?" * len(ranked))
            page = f"SELECT blob, item_id, document_key FROM indexed_documents WHERE blob IN ({placeholders})"  # noqa: S608, E501 - placeholders only
            details = {
                blob: (item_id, key)
                for blob, item_id, key in connection.execute(page, [blob for blob, _ in ranked])
            }
        return [
            DocumentMatch(
                corpus_version=version,
                document=VersionRef(
                    item_id=ItemId.parse(details[blob][0]), version=GitObjectId(blob)
                ),
                document_key=details[blob][1],
                score=-float(rank),
            )
            for blob, rank in ranked
        ]


@dataclass(frozen=True, slots=True)
class _Searched:
    expression: str
    segment_type: str | None
    restriction: DocumentRestriction | None
    limit: int


def _fts5_query(query: SearchQuery) -> str:
    return " OR ".join(f"({_all_terms(alternative)})" for alternative in query.alternatives)


def _all_terms(alternative: AllTerms) -> str:
    quoted = []
    for term in alternative.terms:
        if isinstance(term, FuzzyTerm):
            message = "Light mode has no fuzzy search; the caller checks the features first."
            raise TypeError(message)
        quoted.append('"' + term.text.replace('"', '""') + '"')
    return " ".join(quoted)


def _prepare_schema(connection: sqlite3.Connection) -> None:
    prepare_tables(connection, current=_schema_is_current, create=_create_schema)


def _schema_is_current(connection: sqlite3.Connection) -> bool:
    if not table_names(connection) >= set(_TEXT_TABLES):
        return False
    row = connection.execute(
        "SELECT value FROM index_metadata WHERE key = ?", (_SCHEMA_KEY,)
    ).fetchone()
    return row is not None and row[0] == _SCHEMA_VERSION


def _create_schema(connection: sqlite3.Connection) -> None:
    for table in _OLD_TABLES:
        connection.execute(f"DROP TABLE IF EXISTS {table}")
    for statement in _SCHEMA:
        connection.execute(statement)
    connection.execute(
        "INSERT OR REPLACE INTO index_metadata (key, value) VALUES (?, ?)",
        (_SCHEMA_KEY, _SCHEMA_VERSION),
    )


def _version_is_indexed(connection: sqlite3.Connection, commit: str) -> bool:
    row = connection.execute(
        "SELECT 1 FROM indexed_versions WHERE commit_id = ?", (commit,)
    ).fetchone()
    return row is not None


def _index_version(
    connection: sqlite3.Connection,
    commit: str,
    documents: Callable[[], Sequence[IndexedDocument]],
) -> None:
    if _version_is_indexed(connection, commit):
        return
    listed = documents()
    with write_transaction(connection):
        if not _version_is_indexed(connection, commit):
            for document in listed:
                _index_document(connection, document)
            connection.executemany(
                "INSERT OR IGNORE INTO version_documents (commit_id, blob) VALUES (?, ?)",
                [(commit, str(document.blob)) for document in listed],
            )
            connection.execute("INSERT INTO indexed_versions (commit_id) VALUES (?)", (commit,))


def _index_document(connection: sqlite3.Connection, indexed: IndexedDocument) -> None:
    blob = str(indexed.blob)
    if connection.execute("SELECT 1 FROM indexed_documents WHERE blob = ?", (blob,)).fetchone():
        return
    document = indexed.read()
    connection.execute(
        "INSERT INTO indexed_documents (blob, item_id, document_key) VALUES (?, ?, ?)",
        (blob, str(document.item_id), document.key),
    )
    segments = list(own_segment_texts(document))
    by_type: dict[str, list[str]] = {}
    for segment in segments:
        by_type.setdefault(segment.segment_type, []).append(segment.text)
    rows: list[tuple[str | None, list[str]]] = [
        (None, [segment.text for segment in segments]),
        *by_type.items(),
    ]
    for segment_type, texts in rows:
        if not texts:
            continue
        cursor = connection.execute(
            "INSERT INTO text_rows (blob, segment_type) VALUES (?, ?)", (blob, segment_type)
        )
        table = "document_texts" if segment_type is None else "typed_texts"
        connection.execute(
            f"INSERT INTO {table} (rowid, text) VALUES (?, ?)",  # noqa: S608 - fixed names
            (cursor.lastrowid, _SEGMENT_BOUNDARY.join(texts)),
        )
