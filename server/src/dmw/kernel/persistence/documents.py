"""Document collections: the port through which modules store their app records.

A module asks the `DatabaseConnection` for a `DocumentCollection` by name and builds its
own repositories on top; no module reads another module's collections (architecture
§4.3). Collection names start with the owning module's name, for example
`accounts_users`.

Documents are plain dictionaries of BSON-compatible values: `str`, `int`, `float`,
`bool`, `None`, timezone-aware `datetime` (stored with millisecond precision),
`uuid.UUID`, lists and nested dictionaries. Queries and updates use MongoDB's query and
update language, the one the MVP adapter speaks; another database would need an adapter
that interprets it.

Driver failures leave the port as `DmwError`: `DEPENDENCY_UNAVAILABLE` when the database
cannot be reached, `INTERNAL_ERROR` otherwise, both caused by the driver's error. A
unique-index violation on insert is not a failure but an `InsertOutcome`.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, IntEnum
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Sequence

type Document = dict[str, object]


class SortDirection(IntEnum):
    ASCENDING = 1
    DESCENDING = -1


type SortSpecification = Sequence[tuple[str, SortDirection]]


@dataclass(frozen=True, slots=True, kw_only=True)
class IndexDefinition:
    """An index a repository needs. Created by `DocumentCollection.ensure_indexes`.

    `partial_filter` limits the index (and its uniqueness) to matching documents.
    `expire_after_seconds` makes it a TTL index: the database deletes a document that long
    after the date in its single key field. Deletion is lazy (about once a minute), so
    code never relies on it for correctness.
    """

    name: str
    keys: tuple[tuple[str, SortDirection], ...]
    unique: bool = False
    partial_filter: Document | None = None
    expire_after_seconds: int | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class TextIndexDefinition:
    """A full-text index over string fields, for `DocumentCollection.find_text`. A
    collection has at most one. `default_language = "none"` indexes words as they are,
    without stemming or stop words, so text in any language is found the same way."""

    name: str
    fields: tuple[str, ...]
    default_language: str = "none"


@dataclass(frozen=True, slots=True, kw_only=True)
class SearchIndexDefinition:
    """A MongoDB Search index over a collection, served by `mongot` beside the database,
    for `DocumentCollection.search`. `definition` is the index definition as MongoDB
    Search takes it: analyzers and field mappings."""

    name: str
    definition: Document


SEARCH_SCORE_FIELD = "search_score"
"""The field `DocumentCollection.search` adds to each document: its relevance."""


class InsertOutcome(Enum):
    INSERTED = "inserted"
    DUPLICATE_KEY = "duplicate_key"
    """A unique index already holds a document with the same key; nothing was written."""


class DocumentCollection(Protocol):
    """One collection of documents. Every write is atomic for its one document."""

    @property
    def name(self) -> str: ...

    async def ensure_indexes(
        self, indexes: Sequence[IndexDefinition | TextIndexDefinition]
    ) -> None:
        """Create the indexes that do not exist yet. An existing index with the same name
        but other options is an error, never silently replaced."""
        ...

    async def insert_one(self, document: Document) -> InsertOutcome: ...

    async def insert_many(self, documents: Sequence[Document]) -> None:
        """Insert a batch, ignoring duplicate keys. Other errors still fail the call.
        Successful inserts survive a partial failure; retries are idempotent with IDs.
        """
        ...

    async def find_one(self, query: Document) -> Document | None: ...

    async def find_many(
        self,
        query: Document,
        *,
        sort: SortSpecification,
        limit: int | None,
        fields: Sequence[str] | None = None,
    ) -> list[Document]:
        """Matching documents; with `fields`, only those fields and `_id`."""
        ...

    async def find_text(
        self,
        text: str,
        query: Document,
        *,
        limit: int,
        offset: int = 0,
        fields: Sequence[str] | None = None,
    ) -> list[Document]:
        """Documents matching `query` whose text-indexed fields hold the words of `text`,
        best match first. Needs the collection's `TextIndexDefinition`."""
        ...

    async def ensure_search_index(self, index: SearchIndexDefinition) -> None:
        """Create the search index, or replace its definition if it changed. Building it
        takes `mongot` a while: `search_index_serves` tells when it serves queries with it.
        Without `mongot`, every search call raises `DEPENDENCY_UNAVAILABLE` naming it."""
        ...

    async def search_index_serves(self, index: SearchIndexDefinition) -> bool:
        """Whether the index answers queries with this definition, built. A changed index
        keeps answering with its old definition while `mongot` rebuilds it."""
        ...

    async def search(
        self,
        index: str,
        operator: Document,
        *,
        limit: int,
        fields: Sequence[str],
        offset: int = 0,
    ) -> list[Document]:
        """Documents matching a MongoDB Search operator (the body of `$search` without its
        `index`), best first, at most `limit` after the first `offset`, each with `fields`,
        `_id` and `SEARCH_SCORE_FIELD`. `mongot`
        applies writes asynchronously, a moment after they return."""
        ...

    async def search_count(self, index: str, operator: Document) -> int:
        """How many documents match the operator, as `search` sees them now."""
        ...

    async def count(self, query: Document) -> int: ...

    async def count_by(
        self, query: Document, fields: Sequence[str]
    ) -> dict[tuple[object, ...], int]:
        """How many matching documents hold each combination of values of `fields`, in their
        order; a combination no document holds is absent. The fields hold plain values, never
        lists or nested documents."""
        ...

    async def update_one(self, query: Document, update: Document) -> bool:
        """Apply `update` to the first document matching `query`. True if one matched."""
        ...

    async def update_many(self, query: Document, update: Document) -> int:
        """Apply `update` to every matching document; return how many matched."""
        ...

    async def find_one_and_update(self, query: Document, update: Document) -> Document | None:
        """Atomically update the first match and return it as updated, or None if nothing
        matched. The way to make a write conditional on the current state."""
        ...

    async def delete_one(self, query: Document) -> bool: ...

    async def delete_many(self, query: Document) -> int: ...

    def stored_size(self, document: Document) -> int:
        """The bytes `document` takes as this collection stores it, so a module can keep a
        record within a limit it sets. No I/O."""
        ...
