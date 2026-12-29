"""MongoDB adapter of the persistence port, on the official async PyMongo driver."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, contextmanager, suppress
from typing import TYPE_CHECKING, Final, final

import bson
from pymongo import AsyncMongoClient, IndexModel, ReturnDocument, pool_shared
from pymongo.errors import (
    BulkWriteError,
    CollectionInvalid,
    ConfigurationError,
    ConnectionFailure,
    DuplicateKeyError,
    OperationFailure,
    PyMongoError,
)
from pymongo.operations import SearchIndexModel

from dmw.kernel.errors import INTERNAL_ERROR_MESSAGE, DmwError, ErrorCode
from dmw.kernel.persistence.documents import (
    SEARCH_SCORE_FIELD,
    InsertOutcome,
    TextIndexDefinition,
)

if TYPE_CHECKING:
    import socket
    from collections.abc import AsyncIterator, Iterator, Sequence

    from pymongo.asynchronous.collection import AsyncCollection
    from pymongo.asynchronous.database import AsyncDatabase
    from pymongo.pool_options import PoolOptions

    from dmw.kernel.config import MongoSettings
    from dmw.kernel.persistence.documents import (
        Document,
        IndexDefinition,
        SearchIndexDefinition,
        SortSpecification,
    )

_TEXT_SCORE_FIELD: Final = "_text_score"

type MongoDocument = dict[str, object]

APPLICATION_NAME: Final = "dmw-server"
"""Shown in MongoDB's server logs and `currentOp`, to tell DMW's connections apart."""

# PyMongo 4.19 catches OSError but leaks a raw socket if a monitor connect is cancelled.
# Drain the attempt (bounded by connectTimeoutMS), close its result, then propagate
# cancellation. Otherwise GC reports the leak much later in unrelated schema building.
_driver_connect = pool_shared._async_create_connection  # noqa: SLF001 - driver compatibility


async def cancellation_safe_connect(
    address: tuple[str, int | None], options: PoolOptions
) -> socket.socket:
    pending = asyncio.create_task(_driver_connect(address, options))
    try:
        return await asyncio.shield(pending)
    except asyncio.CancelledError:
        try:
            connected = await pending
        except OSError:
            # The driver closed the failed socket itself.
            pass
        else:
            connected.close()
        raise


def install_connection_cleanup() -> None:
    pool_shared._async_create_connection = cancellation_safe_connect  # noqa: SLF001


install_connection_cleanup()


@final
class MongoDatabaseConnection:
    """`DatabaseConnection` backed by one `AsyncMongoClient` and one database."""

    __slots__ = ("_database",)

    def __init__(self, database: AsyncDatabase[MongoDocument]) -> None:
        self._database = database

    async def verify_reachable(self) -> None:
        try:
            await self._database.command("ping")
        except PyMongoError as error:
            raise _unavailable_error(error) from error

    def document_collection(self, name: str) -> MongoDocumentCollection:
        return MongoDocumentCollection(self._database[name])


@final
class MongoDocumentCollection:
    """`DocumentCollection` backed by one MongoDB collection."""

    __slots__ = ("_collection",)

    def __init__(self, collection: AsyncCollection[MongoDocument]) -> None:
        self._collection = collection

    @property
    def name(self) -> str:
        return self._collection.name

    async def ensure_indexes(
        self, indexes: Sequence[IndexDefinition | TextIndexDefinition]
    ) -> None:
        if not indexes:
            return
        with self._driver_errors_translated("ensure_indexes"):
            await self._collection.create_indexes([_index_model(index) for index in indexes])

    async def insert_one(self, document: Document) -> InsertOutcome:
        with self._driver_errors_translated("insert_one"):
            try:
                # The driver adds `_id` to the dictionary it is given, so it gets a copy.
                await self._collection.insert_one(dict(document))
            except DuplicateKeyError:
                return InsertOutcome.DUPLICATE_KEY
        return InsertOutcome.INSERTED

    async def insert_many(self, documents: Sequence[Document]) -> None:
        if not documents:
            return
        with self._driver_errors_translated("insert_many"):
            try:
                await self._collection.insert_many(
                    [dict(document) for document in documents], ordered=False
                )
            except BulkWriteError as error:
                details = error.details or {}
                if details.get("writeConcernErrors") or any(
                    failure.get("code") != 11000 for failure in details.get("writeErrors", [])
                ):
                    raise

    async def find_one(self, query: Document) -> Document | None:
        with self._driver_errors_translated("find_one"):
            return await self._collection.find_one(query)

    async def find_many(
        self,
        query: Document,
        *,
        sort: SortSpecification,
        limit: int | None,
        fields: Sequence[str] | None = None,
    ) -> list[Document]:
        with self._driver_errors_translated("find_many"):
            cursor = self._collection.find(
                query, None if fields is None else dict.fromkeys(fields, 1)
            )
            if sort:
                cursor = cursor.sort([(field, int(direction)) for field, direction in sort])
            if limit is not None:
                cursor = cursor.limit(limit)
            return await cursor.to_list()

    async def find_text(
        self,
        text: str,
        query: Document,
        *,
        limit: int,
        offset: int = 0,
        fields: Sequence[str] | None = None,
    ) -> list[Document]:
        score = {"$meta": "textScore"}
        projection: dict[str, object] = {_TEXT_SCORE_FIELD: score}
        if fields is not None:
            projection.update(dict.fromkeys(fields, 1))
        with self._driver_errors_translated("find_text"):
            cursor = (
                self._collection.find({**query, "$text": {"$search": text}}, projection)
                .sort([(_TEXT_SCORE_FIELD, score), ("_id", 1)])
                .skip(offset)
                .limit(limit)
            )
            found = await cursor.to_list()
        for document in found:
            document.pop(_TEXT_SCORE_FIELD, None)
        return found

    async def ensure_search_index(self, index: SearchIndexDefinition) -> None:
        # MongoDB Search indexes only a collection that exists; an existing one is fine.
        with self._driver_errors_translated("ensure_search_index"), suppress(CollectionInvalid):
            await self._collection.database.create_collection(self._collection.name)
        with self._search_errors_translated("ensure_search_index"):
            existing = await (await self._collection.list_search_indexes(index.name)).to_list()
            if not existing:
                await self._collection.create_search_index(
                    SearchIndexModel(definition=index.definition, name=index.name)
                )
            elif existing[0].get("latestDefinition") != index.definition:
                await self._collection.update_search_index(index.name, index.definition)

    async def search_index_serves(self, index: SearchIndexDefinition) -> bool:
        # No collection, no index: asked before anything was prepared, which is no error.
        with self._driver_errors_translated("search_index_serves"):
            named = {"name": self._collection.name}
            if not await self._collection.database.list_collection_names(filter=named):
                return False
        with self._search_errors_translated("search_index_serves"):
            existing = await (await self._collection.list_search_indexes(index.name)).to_list()
        if not existing:
            return False
        found = existing[0]
        return (
            found.get("queryable") is True
            and found.get("status") == "READY"
            and found.get("latestDefinition") == index.definition
        )

    async def search(
        self,
        index: str,
        operator: Document,
        *,
        limit: int,
        fields: Sequence[str],
        offset: int = 0,
    ) -> list[Document]:
        projection: dict[str, object] = dict.fromkeys(fields, 1)
        projection[SEARCH_SCORE_FIELD] = {"$meta": "searchScore"}
        skipped: list[Document] = [{"$skip": offset}] if offset else []
        pipeline: list[Document] = [
            {"$search": {"index": index, **operator}},
            *skipped,
            {"$limit": limit},
            {"$project": projection},
        ]
        with self._search_errors_translated("search"):
            return await (await self._collection.aggregate(pipeline)).to_list()

    async def search_count(self, index: str, operator: Document) -> int:
        pipeline: list[Document] = [
            {"$searchMeta": {"index": index, **operator, "count": {"type": "total"}}}
        ]
        with self._search_errors_translated("search_count"):
            found = await (await self._collection.aggregate(pipeline)).to_list()
        count = found[0].get("count", {}) if found else {}
        total = count.get("total", 0) if isinstance(count, dict) else 0
        return int(total) if isinstance(total, int) else 0

    async def count(self, query: Document) -> int:
        with self._driver_errors_translated("count"):
            return await self._collection.count_documents(query)

    async def count_by(
        self, query: Document, fields: Sequence[str]
    ) -> dict[tuple[object, ...], int]:
        pipeline: list[Document] = [
            {"$match": query},
            {"$group": {"_id": [f"${field}" for field in fields], "count": {"$sum": 1}}},
        ]
        with self._driver_errors_translated("count_by"):
            groups = await (await self._collection.aggregate(pipeline)).to_list()
        return {
            tuple(values): count
            for group in groups
            if isinstance(values := group["_id"], list) and isinstance(count := group["count"], int)
        }

    async def update_one(self, query: Document, update: Document) -> bool:
        with self._driver_errors_translated("update_one"):
            result = await self._collection.update_one(query, update)
        return result.matched_count == 1

    async def update_many(self, query: Document, update: Document) -> int:
        with self._driver_errors_translated("update_many"):
            result = await self._collection.update_many(query, update)
        return result.matched_count

    async def find_one_and_update(self, query: Document, update: Document) -> Document | None:
        with self._driver_errors_translated("find_one_and_update"):
            return await self._collection.find_one_and_update(
                query, update, return_document=ReturnDocument.AFTER
            )

    async def delete_one(self, query: Document) -> bool:
        with self._driver_errors_translated("delete_one"):
            result = await self._collection.delete_one(query)
        return result.deleted_count == 1

    async def delete_many(self, query: Document) -> int:
        with self._driver_errors_translated("delete_many"):
            result = await self._collection.delete_many(query)
        return result.deleted_count

    @staticmethod
    def stored_size(document: Document) -> int:
        """Its BSON encoding."""
        return len(bson.encode(document))

    @contextmanager
    def _driver_errors_translated(self, operation: str) -> Iterator[None]:
        try:
            yield
        except ConnectionFailure as error:
            raise _unavailable_error(error) from error
        except PyMongoError as error:
            raise DmwError(
                ErrorCode.INTERNAL_ERROR,
                INTERNAL_ERROR_MESSAGE,
                details={"collection": self._collection.name, "operation": operation},
                cause=error,
            ) from error

    @contextmanager
    def _search_errors_translated(self, operation: str) -> Iterator[None]:
        """A database that refuses a search command serves no MongoDB Search: `mongot` is
        missing or not wired to it."""
        try:
            with self._driver_errors_translated(operation):
                yield
        except DmwError as error:
            if not isinstance(error.__cause__, OperationFailure):
                raise
            raise DmwError(
                ErrorCode.DEPENDENCY_UNAVAILABLE,
                "MongoDB Search is not available: mongot is not running beside the "
                "database. Start DMW with it, or in light mode (--light).",
                details={"dependency": "mongot", "operation": operation},
                cause=error.__cause__,
            ) from error.__cause__


def _unavailable_error(error: PyMongoError) -> DmwError:
    return DmwError(
        ErrorCode.DEPENDENCY_UNAVAILABLE,
        "MongoDB is not reachable.",
        details={"dependency": "mongodb"},
        cause=error,
    )


def _index_model(index: IndexDefinition | TextIndexDefinition) -> IndexModel:
    if isinstance(index, TextIndexDefinition):
        return IndexModel(
            [(field, "text") for field in index.fields],
            name=index.name,
            default_language=index.default_language,
        )
    options: dict[str, object] = {"name": index.name, "unique": index.unique}
    if index.partial_filter is not None:
        options["partialFilterExpression"] = index.partial_filter
    if index.expire_after_seconds is not None:
        options["expireAfterSeconds"] = index.expire_after_seconds
    return IndexModel([(field, int(direction)) for field, direction in index.keys], **options)


@asynccontextmanager
async def open_mongo_database_connection(
    settings: MongoSettings,
) -> AsyncIterator[MongoDatabaseConnection]:
    """Create the client (no I/O yet), yield the connection, and always close the client."""
    try:
        client: AsyncMongoClient[MongoDocument] = AsyncMongoClient(
            settings.connection_url.get_secret_value(),
            appname=APPLICATION_NAME,
            serverSelectionTimeoutMS=settings.server_selection_timeout_milliseconds,
            connectTimeoutMS=settings.connect_timeout_milliseconds,
            tz_aware=True,
            uuidRepresentation="standard",
        )
    except (ConfigurationError, ValueError) as error:
        # The driver rejects a malformed URL with ConfigurationError or a bare ValueError.
        # Its message may quote the URL, which can hold credentials, so only the error type
        # is kept. The failure itself is raised, not hidden.
        raise DmwError(
            ErrorCode.CONFIGURATION_INVALID,
            "mongo.connection_url is not a valid MongoDB connection URL.",
            details={"setting": "mongo.connection_url", "driver_error": type(error).__name__},
        ) from None
    try:
        yield MongoDatabaseConnection(client[settings.database_name])
    finally:
        await client.close()
