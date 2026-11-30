"""`CorpusSearch` over SQLite FTS5: light mode (content.md D-16), in the corpus's file.

- A corpus version is prepared ahead of its searches (`prepare`, in the background), from
  its document blobs; `indexed_versions` in the corpus's file records it. Blobs are content
  hashes, so a document unchanged between versions is indexed once and shared. A search
  indexes nothing.
- A document is one row of its segments' own texts (`segment_texts.py`), and one row per
  segment type it holds, for searches limited to a type. Segments are joined with a token
  no query can name, so a phrase never spans two segments while AND spans the document.
- A hit unit (`segment_texts.IndexedUnit`, #218) is one row of its own texts and, in a
  second column, its context's; FTS5 matches a term in either column and a phrase within
  one, and weighs the unit's own column higher (`_UNIT_WEIGHTS`, R-6). Its row names where
  it and its context lie (`attached.ItemSegment`), for the label filters.
- BM25 ranks documents. The rank is taken in the full-text table before anything else is
  read, so a common word costs one ranked pass, not a sort across joins (the bench's
  `USE TEMP B-TREE FOR ORDER BY`); keys and items are read for the page only.
- The `MATCH` expression is `sqlite_query.py`'s: quoted strings, never FTS5 syntax. Fuzzy
  terms are not available in light mode (`description`).
- Several corpora are ranked each in its own file, then merged by reciprocal rank
  (`ranking.py`, R-2): BM25 scores of different files are not comparable.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final, final

from dmw.content.search.attached import ItemSegment, OnlyDocuments
from dmw.content.search.ports import DocumentMatch, SearchEngineDescription, SearchScoring
from dmw.content.search.ranking import fuse_by_reciprocal_rank
from dmw.content.search.segment_texts import indexed_texts, indexed_units
from dmw.content.search.sqlite_files import (
    prepare_tables,
    read_transaction,
    restriction_condition,
    table_names,
    write_transaction,
)
from dmw.content.search.sqlite_query import fts5_expression
from dmw.kernel.config import SearchEngine
from dmw.kernel.ids import ItemId
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.refs import GitObjectId, SegmentPath, VersionRef

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Callable, Sequence

    from dmw.content.search.attached import DocumentRestriction
    from dmw.content.search.ports import IndexedDocument, SearchedCorpus
    from dmw.content.search.query import SearchQuery
    from dmw.content.search.sqlite_files import CorpusIndexFiles
    from dmw.kernel.refs import CollectionVersionRef

_SCHEMA_VERSION: Final = "4"
_SCHEMA_KEY: Final = "text_schema_version"
_TOKENIZER: Final = "tokenize = 'unicode61 remove_diacritics 2'"
_SEGMENT_BOUNDARY: Final = " ꙮ "
"""A letter of its own, so a token: phrases can't run across it, and no query is quoted
to match it (`sqlite_query.py` only quotes the user's words)."""
_TEXT_TABLES: Final = (
    "index_metadata",
    "indexed_documents",
    "indexed_versions",
    "version_documents",
    "text_rows",
    "document_texts",
    "typed_texts",
    "unit_texts",
)
_SCHEMA: Final = (
    "CREATE TABLE IF NOT EXISTS index_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
    """CREATE TABLE IF NOT EXISTS indexed_documents (
    blob TEXT PRIMARY KEY, item_id TEXT NOT NULL, document_key TEXT NOT NULL)""",
    "CREATE TABLE IF NOT EXISTS indexed_versions (commit_id TEXT PRIMARY KEY)",
    """CREATE TABLE IF NOT EXISTS version_documents (
    commit_id TEXT NOT NULL, blob TEXT NOT NULL, PRIMARY KEY (commit_id, blob))""",
    """CREATE TABLE IF NOT EXISTS text_rows (
    row_id INTEGER PRIMARY KEY, blob TEXT NOT NULL, segment_type TEXT, unit_path TEXT,
    unit_segment TEXT, context_segment TEXT)""",
    f"CREATE VIRTUAL TABLE IF NOT EXISTS document_texts USING fts5(text, content='', {_TOKENIZER})",
    f"CREATE VIRTUAL TABLE IF NOT EXISTS typed_texts USING fts5(text, content='', {_TOKENIZER})",
    "CREATE VIRTUAL TABLE IF NOT EXISTS unit_texts"
    f" USING fts5(text, context, content='', {_TOKENIZER})",
)
_OLD_TABLES: Final = ("segment_texts", *_TEXT_TABLES[1:])
"""An older schema's text index is dropped and rebuilt: schema 1 indexed segments, not
documents; schema 2 had no units, schema 3 not where they lie."""
_UNIT_WEIGHTS: Final = "bm25(1.0, 0.5)"
"""R-6: a term in the unit's own text counts twice one in its context (built provisionally,
to be measured with judged probes)."""
_DOCUMENTS_MATCHING: Final = """
FROM document_texts JOIN text_rows ON text_rows.row_id = document_texts.rowid
WHERE document_texts MATCH ?
  AND EXISTS (SELECT 1 FROM version_documents
              WHERE commit_id = ? AND version_documents.blob = text_rows.blob){restricted}
"""
_TYPED_MATCHING: Final = """
FROM typed_texts JOIN text_rows ON text_rows.row_id = typed_texts.rowid
WHERE typed_texts MATCH ? AND text_rows.segment_type = ?
  AND EXISTS (SELECT 1 FROM version_documents
              WHERE commit_id = ? AND version_documents.blob = text_rows.blob){restricted}
"""
_UNITS_MATCHING: Final = """
FROM unit_texts JOIN text_rows ON text_rows.row_id = unit_texts.rowid
WHERE unit_texts MATCH ? AND unit_texts.rank MATCH ?
  AND text_rows.segment_type = ?
  AND EXISTS (SELECT 1 FROM version_documents
              WHERE commit_id = ? AND version_documents.blob = text_rows.blob){restricted}
"""
_SEARCH_DOCUMENTS: Final = (
    "SELECT text_rows.blob, text_rows.unit_path, document_texts.rank"
    + _DOCUMENTS_MATCHING
    + "ORDER BY document_texts.rank LIMIT ? OFFSET ?"
)
_SEARCH_TYPED: Final = (
    "SELECT text_rows.blob, text_rows.unit_path, typed_texts.rank"
    + _TYPED_MATCHING
    + "ORDER BY typed_texts.rank LIMIT ? OFFSET ?"
)
_SEARCH_UNITS: Final = (
    "SELECT text_rows.blob, text_rows.unit_path, unit_texts.rank"
    + _UNITS_MATCHING
    + "ORDER BY unit_texts.rank LIMIT ? OFFSET ?"
)
_COUNT_DOCUMENTS: Final = "SELECT count(*)" + _DOCUMENTS_MATCHING
_COUNT_TYPED: Final = "SELECT count(DISTINCT text_rows.blob)" + _TYPED_MATCHING
_COUNT_UNITS: Final = "SELECT count(*)" + _UNITS_MATCHING
"""A unit has one row in `unit_texts`."""
"""A document has one row in `document_texts`, one per type it holds in `typed_texts`."""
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

    async def search(  # noqa: PLR0913 - the corpora, the query, and how it is narrowed and scored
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
        """With `constant`, FTS5's BM25 still picks the page; every hit then scores 1, as
        each matching term does in MongoDB Search, though FTS5 can't count the terms.
        Several corpora each give their first `offset + limit` for the fusion (R-2)."""
        fused_page = len(corpora) > 1
        searched = _Searched(
            fts5_expression(query),
            segment_type,
            unit_type,
            restriction,
            limit=offset + limit if fused_page else limit,
            offset=0 if fused_page else offset,
        )

        def search_each() -> list[list[DocumentMatch]]:
            return [self._search_one(corpus.version, searched) for corpus in corpora]

        fused = fuse_by_reciprocal_rank(
            await asyncio.to_thread(search_each), offset=offset, limit=limit
        )
        if scoring is SearchScoring.CONSTANT:
            return [replace(match, score=1.0) for match in fused]
        return fused

    async def count(
        self,
        corpora: Sequence[SearchedCorpus],
        query: SearchQuery,
        *,
        segment_type: str | None,
        unit_type: str | None = None,
        restriction: DocumentRestriction | None = None,
    ) -> int:
        searched = _Searched(
            fts5_expression(query), segment_type, unit_type, restriction, limit=0, offset=0
        )

        def count_each() -> int:
            total = 0
            for corpus in corpora:
                commit = str(corpus.version.commit)
                with self._files.open(corpus.version.collection_id, _prepare_schema) as connection:
                    statement, parameters = searched.statement(commit, counted=True)
                    (counted,) = connection.execute(statement, parameters).fetchone()
                    total += int(counted)
            return total

        return await asyncio.to_thread(count_each)

    async def unprepared(
        self, versions: Sequence[CollectionVersionRef]
    ) -> frozenset[CollectionVersionRef]:
        # Only reads, so a search never migrates or waits behind a writer: an outdated
        # schema is unprepared, and `prepare` migrates it.
        def unindexed() -> frozenset[CollectionVersionRef]:
            missing: set[CollectionVersionRef] = set()
            for version in versions:
                with (
                    self._files.open(version.collection_id, _read_only) as connection,
                    read_transaction(connection),
                ):
                    if not (
                        _schema_is_current(connection)
                        and _version_is_indexed(connection, str(version.commit))
                    ):
                        missing.add(version)
            return frozenset(missing)

        return await asyncio.to_thread(unindexed)

    async def prepare(self, corpus: SearchedCorpus) -> None:
        def index() -> None:
            with self._files.open(corpus.version.collection_id, _prepare_schema) as connection:
                _index_version(connection, str(corpus.version.commit), corpus.documents)

        await asyncio.to_thread(index)

    def _search_one(
        self, version: CollectionVersionRef, searched: _Searched
    ) -> list[DocumentMatch]:
        commit = str(version.commit)
        with self._files.open(version.collection_id, _prepare_schema) as connection:
            ranked = connection.execute(*searched.statement(commit, counted=False)).fetchall()
            placeholders = ", ".join("?" * len(ranked))
            page = f"SELECT blob, item_id, document_key FROM indexed_documents WHERE blob IN ({placeholders})"  # noqa: S608, E501 - placeholders only
            details = {
                blob: (item_id, key)
                for blob, item_id, key in connection.execute(page, [blob for blob, _, _ in ranked])
            }
        return [
            DocumentMatch(
                corpus_version=version,
                document=VersionRef(
                    item_id=ItemId.parse(details[blob][0]), version=GitObjectId(blob)
                ),
                document_key=details[blob][1],
                score=-float(rank),
                unit_path=None if unit_path is None else SegmentPath.parse(unit_path),
            )
            for blob, unit_path, rank in ranked
        ]


@dataclass(frozen=True, slots=True)
class _Searched:
    expression: str
    segment_type: str | None
    unit_type: str | None
    restriction: DocumentRestriction | None
    limit: int
    offset: int

    def statement(self, commit: str, *, counted: bool) -> tuple[str, tuple[object, ...]]:
        """The ranked page's SQL and parameters, or with `counted` the number of matches'."""
        restricted, parameters = restriction_condition(_ROW_ITEM, self.restriction)
        leading: tuple[object, ...]
        if self.unit_type is not None:
            labelled, labels = _labelled_condition(self.restriction)
            restricted, parameters = restricted + labelled, (*parameters, *labels)
            sql = _COUNT_UNITS if counted else _SEARCH_UNITS
            leading = (self.expression, _UNIT_WEIGHTS, self.unit_type, commit)
        elif self.segment_type is None:
            sql = _COUNT_DOCUMENTS if counted else _SEARCH_DOCUMENTS
            leading = (self.expression, commit)
        else:
            sql = _COUNT_TYPED if counted else _SEARCH_TYPED
            leading = (self.expression, self.segment_type, commit)
        page = () if counted else (self.limit, self.offset)
        return sql.format(restricted=restricted), (*leading, *parameters, *page)


def _labelled_condition(restriction: DocumentRestriction | None) -> tuple[str, tuple[str, ...]]:
    """For each label the filter names, a unit's row is left only where the unit or its
    context lies in a segment the label marks (`OnlyDocuments.labelled_segments`)."""
    if not isinstance(restriction, OnlyDocuments):
        return "", ()
    condition = (
        " AND (text_rows.unit_segment IN (SELECT value FROM json_each(?))"
        " OR text_rows.context_segment IN (SELECT value FROM json_each(?)))"
    )
    listed = [
        compact_json_text(sorted(map(str, segments))) for segments in restriction.labelled_segments
    ]
    return condition * len(listed), tuple(text for each in listed for text in (each, each))


def _prepare_schema(connection: sqlite3.Connection) -> None:
    prepare_tables(connection, current=_schema_is_current, create=_create_schema)


def _read_only(_connection: sqlite3.Connection) -> None:
    """Prepares no tables: a readiness question only reads."""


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
    indexed_text = indexed_texts(document)
    rows: list[tuple[str | None, tuple[str, ...]]] = [
        (None, indexed_text.texts),
        *indexed_text.texts_by_type.items(),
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
    for unit in indexed_units(document):
        if not unit.texts and not unit.context_texts:
            continue
        context = unit.context_path
        cursor = connection.execute(
            "INSERT INTO text_rows (blob, segment_type, unit_path, unit_segment, context_segment)"
            " VALUES (?, ?, ?, ?, ?)",
            (
                blob,
                unit.segment_type,
                str(unit.segment_path),
                str(ItemSegment(document.item_id, unit.segment_path)),
                None if context is None else str(ItemSegment(document.item_id, context)),
            ),
        )
        connection.execute(
            "INSERT INTO unit_texts (rowid, text, context) VALUES (?, ?, ?)",
            (
                cursor.lastrowid,
                _SEGMENT_BOUNDARY.join(unit.texts),
                _SEGMENT_BOUNDARY.join(unit.context_texts),
            ),
        )
