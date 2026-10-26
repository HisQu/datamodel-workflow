"""The `CorpusSearch` port: full-text search over one corpus version (mcp-endpoint.md).

The MVP adapter is SQLite FTS5 (`sqlite_corpus_search.py`); a better engine can follow
behind the same port. Synchronous: callers run it in a worker thread.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from dmw.content.domain.documents import CorpusDocument, DocumentListing
    from dmw.kernel.refs import CollectionVersionRef, GitObjectId, SegmentPath, VersionRef


@dataclass(frozen=True, slots=True)
class IndexedDocument:
    """One document file of a corpus version: its item, blob and a way to read it."""

    blob: GitObjectId
    read: Callable[[], CorpusDocument]


@dataclass(frozen=True, slots=True)
class SearchMatch:
    """One leaf segment (or a document without segments) that matches the query."""

    document: VersionRef
    segment_path: SegmentPath | None
    """`None`: the document has no segments below itself."""
    document_key: str
    snippet: str
    score: float
    """Higher is better; comparable within one search only."""


class CorpusSearch(Protocol):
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

    def search_entries(
        self,
        corpus_version: CollectionVersionRef,
        documents: Callable[[], Sequence[IndexedDocument]],
        *,
        query: str,
        offset: int,
        limit: int,
    ) -> DocumentListing:
        """A bounded page of key/title matches; exact keys take precedence."""
        ...

    def search(
        self,
        corpus_version: CollectionVersionRef,
        documents: Callable[[], Sequence[IndexedDocument]],
        *,
        terms: Sequence[str],
        segment_type: str | None,
        limit: int,
    ) -> list[SearchMatch]:
        """Matches of every term in `corpus_version`, best first. The version's documents
        are listed and indexed on its first search; documents whose blobs were indexed for
        another version are reused."""
        ...
