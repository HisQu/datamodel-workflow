"""The search ports of project content (content.md D-16).

`CorpusSearch` is DMW's one full-text search over corpus versions. Its engine is an
installation setting (`content.search_engine`): MongoDB Search, served by `mongot`, by
default (`mongo_corpus_search.py`), or SQLite FTS5 in light mode
(`sqlite_corpus_search.py`). Both take the same typed query (`query.py`); nothing outside
this package knows which engine runs. Both prepare a version ahead of its searches and
say which versions they can't answer for yet; the engine's own store records what is
prepared, so it holds across restarts.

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
    from dmw.kernel.refs import CollectionVersionRef, GitObjectId, SegmentPath, VersionRef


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
    unit_path: SegmentPath | None = None
    """The hit unit's segment (`segment_texts.IndexedUnit`); `None` for a whole document.
    With the corpus version and the document, the hit's identity (#218)."""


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
        offset: int = 0,
        unit_type: str | None = None,
        restriction: DocumentRestriction | None = None,
        scoring: SearchScoring = SearchScoring.BM25,
    ) -> list[DocumentMatch]:
        """Documents of `corpora` that match `query`, best first, at most `limit` after the
        first `offset`, scored by `scoring`.

        A document matches when one alternative's every term occurs in it, in any of its
        segments; a phrase stands within one segment. With `segment_type`, only segments of
        that type count. With `unit_type`, a hit is one unit of that type instead
        (`segment_texts.IndexedUnit`): an alternative's every term occurs in the unit or its
        context, a phrase within one segment, and a match in the unit's own text scores
        higher than one only in its context, so it tends to rank above it (R-6);
        `segment_type` is then `None`. With `restriction`,
        only the documents it leaves (an `OnlyDocuments` is never empty). Every corpus is
        prepared (`unprepared` names none of them); a search never indexes. The caller
        checks `query` against `description.features` first."""
        ...

    async def unprepared(
        self, versions: Sequence[CollectionVersionRef]
    ) -> frozenset[CollectionVersionRef]:
        """The versions a search can't answer for yet: never prepared, or prepared for an
        index the engine no longer serves (a new index definition). Prepares nothing, so a
        person's request may ask it."""
        ...

    async def prepare(self, corpus: SearchedCorpus) -> None:
        """Make the version searchable: index what it lacks and wait until the engine
        answers for all of its documents. It may take minutes, so it runs in the background
        (`version_preparation.py`), never in a person's request. Repeating it is harmless,
        and so is stopping it part way: a version is prepared only once all of it is. A
        document blob indexed for one version is reused by the others."""
        ...

    async def count(
        self,
        corpora: Sequence[SearchedCorpus],
        query: SearchQuery,
        *,
        segment_type: str | None,
        unit_type: str | None = None,
        restriction: DocumentRestriction | None = None,
    ) -> int:
        """How many hits `search` matches with the same arguments, unlimited: v1's total
        (`$count` after `$search`)."""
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
