"""A read-only view of the persistence port: every read passes through, every write and index
creation is refused before it reaches the database.

For a command that may only read a database it shares with a running server, such as
counting what the server holds (`dmw.usage_counts`). The view holds the wrapped connection
privately and offers no way back to it, so code given the view cannot write.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, NoReturn, final

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.persistence.documents import (
        Document,
        DocumentCollection,
        SearchIndexDefinition,
        SortSpecification,
    )
    from dmw.kernel.persistence.ports import DatabaseConnection

WRITE_REFUSED_MESSAGE: Final = "This connection is read-only."


@final
class ReadOnlyDatabaseConnection:
    """`DatabaseConnection` whose collections refuse every write."""

    __slots__ = ("_connection",)

    def __init__(self, connection: DatabaseConnection) -> None:
        self._connection = connection

    async def verify_reachable(self) -> None:
        await self._connection.verify_reachable()

    def document_collection(self, name: str) -> ReadOnlyDocumentCollection:
        return ReadOnlyDocumentCollection(self._connection.document_collection(name))


@final
class ReadOnlyDocumentCollection:
    """`DocumentCollection` that reads through and refuses, with `PERMISSION_DENIED`, every
    call that would write a document or create an index."""

    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    @property
    def name(self) -> str:
        return self._collection.name

    async def find_one(self, query: Document) -> Document | None:
        return await self._collection.find_one(query)

    async def find_many(
        self,
        query: Document,
        *,
        sort: SortSpecification,
        limit: int | None,
        fields: Sequence[str] | None = None,
    ) -> list[Document]:
        return await self._collection.find_many(query, sort=sort, limit=limit, fields=fields)

    async def find_text(
        self,
        text: str,
        query: Document,
        *,
        limit: int,
        offset: int = 0,
        fields: Sequence[str] | None = None,
    ) -> list[Document]:
        return await self._collection.find_text(
            text, query, limit=limit, offset=offset, fields=fields
        )

    async def search_index_serves(self, index: SearchIndexDefinition) -> bool:
        return await self._collection.search_index_serves(index)

    async def search(
        self,
        index: str,
        operator: Document,
        *,
        limit: int,
        fields: Sequence[str],
        offset: int = 0,
    ) -> list[Document]:
        return await self._collection.search(
            index, operator, limit=limit, fields=fields, offset=offset
        )

    async def search_count(self, index: str, operator: Document) -> int:
        return await self._collection.search_count(index, operator)

    async def count(self, query: Document) -> int:
        return await self._collection.count(query)

    async def count_by(
        self, query: Document, fields: Sequence[str]
    ) -> dict[tuple[object, ...], int]:
        return await self._collection.count_by(query, fields)

    def stored_size(self, document: Document) -> int:
        return self._collection.stored_size(document)

    async def ensure_indexes(self, *_arguments: object, **_keywords: object) -> NoReturn:
        self._refuse("ensure_indexes")

    async def ensure_search_index(self, *_arguments: object, **_keywords: object) -> NoReturn:
        self._refuse("ensure_search_index")

    async def insert_one(self, *_arguments: object, **_keywords: object) -> NoReturn:
        self._refuse("insert_one")

    async def insert_many(self, *_arguments: object, **_keywords: object) -> NoReturn:
        self._refuse("insert_many")

    async def update_one(self, *_arguments: object, **_keywords: object) -> NoReturn:
        self._refuse("update_one")

    async def update_many(self, *_arguments: object, **_keywords: object) -> NoReturn:
        self._refuse("update_many")

    async def find_one_and_update(self, *_arguments: object, **_keywords: object) -> NoReturn:
        self._refuse("find_one_and_update")

    async def delete_one(self, *_arguments: object, **_keywords: object) -> NoReturn:
        self._refuse("delete_one")

    async def delete_many(self, *_arguments: object, **_keywords: object) -> NoReturn:
        self._refuse("delete_many")

    def _refuse(self, operation: str) -> NoReturn:
        raise DmwError(
            ErrorCode.PERMISSION_DENIED,
            WRITE_REFUSED_MESSAGE,
            details={"collection": self._collection.name, "operation": operation},
        )
