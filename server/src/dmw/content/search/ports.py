"""The search ports of project content (content.md D-16).

`CorpusSearch` is DMW's one full-text search over corpus versions. Its engine is an
installation setting (`content.search_engine`): MongoDB Search, served by `mongot`, by
default (`mongo_corpus_search.py`), or SQLite FTS5 in light mode
(`sqlite_corpus_search.py`). Both take the same typed query (`query.py`); nothing outside
this package knows which engine runs.

`CorpusEntryIndex` lists a version's entries by key and title, for pickers. It is not a
full-text search and runs on SQLite in both modes. Synchronous: callers run it in a worker
thread.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from dmw.content.domain.documents import CorpusDocument, DocumentListing
    from dmw.content.search.attached import DocumentRestriction
    from dmw.content.search.query import SearchQuery
    from dmw.kernel.config import SearchEngine
    from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef


@dataclass(frozen=True, slots=True)
class IndexedDocument:
    """One document file of a corpus version: its blob and a way to read it."""

    blob: GitObjectId
    read: Callable[[], CorpusDocument]


@dataclass(frozen=True, slots=True)
class SearchedCorpus:
    """A corpus version to search, and how to list its documents to index it."""

    version: CollectionVersionRef
    documents: Callable[[], Sequence[IndexedDocument]]


@dataclass(frozen=True, slots=True)
class DocumentMatch:
    corpus_version: CollectionVersionRef
    document: VersionRef
    document_key: str
    score: float
    """Higher is better; comparable within one search only."""


class SearchFeature(StrEnum):
    """What a query may use beyond words, phrases, AND and OR, which every engine has."""

    FUZZY = "fuzzy"


class SearchScoring(StrEnum):
    """How the engine scores a document whose text matches (R-1): BM25, or Simeon's
    `constant`, where each matching term counts the same and ties keep the engine's order."""

    BM25 = "bm25"
    CONSTANT = "constant"


class SearchTarget(StrEnum):
    """Where a search matches its words: the documents' text, or what the statements
    attached to them say (F141)."""

    TEXT = "text"
    STATEMENTS = "statements"


@dataclass(frozen=True, slots=True)
class SearchEngineDescription:
    engine: SearchEngine
    features: frozenset[SearchFeature]


class CorpusSearch(Protocol):
    @property
    def description(self) -> SearchEngineDescription: ...

    async def search(  # noqa: PLR0913 - the corpora, the query, and how it is narrowed and scored
        self,
        corpora: Sequence[SearchedCorpus],
        query: SearchQuery,
        *,
        segment_type: str | None,
        limit: int,
        restriction: DocumentRestriction | None = None,
        scoring: SearchScoring = SearchScoring.BM25,
    ) -> list[DocumentMatch]:
        """Documents of `corpora` that match `query`, best first, at most `limit`, scored
        by `scoring`.

        A document matches when one alternative's every term occurs in it, in any of its
        segments; a phrase stands within one segment. With `segment_type`, only segments of
        that type count; with `restriction`, only the documents it leaves (an
        `OnlyDocuments` is never empty). A version is indexed on its first search; a
        document blob indexed for one version is reused by the others. The caller checks
        `query` against `description.features` first."""
        ...

    async def count(
        self,
        corpora: Sequence[SearchedCorpus],
        query: SearchQuery,
        *,
        segment_type: str | None,
        restriction: DocumentRestriction | None = None,
    ) -> int:
        """How many documents `search` matches with the same arguments, unlimited: v1's
        total (`$count` after `$search`)."""
        ...


class EntryOrder(StrEnum):
    """How a page of entries is ordered."""

    CREATION = "creation"
    """By item ID, a UUIDv7: the order the corpus received them."""
    KEY = "key"


class CorpusEntryIndex(Protocol):
    def index_entries(
        self,
        corpus_version: CollectionVersionRef,
        documents: Callable[[], Sequence[IndexedDocument]],
        *,
        superseded: GitObjectId | None = None,
    ) -> None:
        """Prepare entry summaries when an import is committed, before selection.

        `superseded`: the version the import replaced; its entries are dropped, so chunked
        imports keep one version's entries. Selecting it later indexes it again."""
        ...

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
        """A bounded page of key/title matches; exact keys take precedence. A blank
        `query` lists every entry `restriction` leaves."""
        ...
