"""MongoDB adapter of the persistence port, on the official async PyMongo driver."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, Final, final

from pymongo import AsyncMongoClient
from pymongo.errors import ConfigurationError, PyMongoError

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from pymongo.asynchronous.database import AsyncDatabase

    from dmw.kernel.config import MongoSettings

type MongoDocument = dict[str, object]

APPLICATION_NAME: Final = "dmw-server"
"""Shown in MongoDB's server logs and `currentOp`, to tell DMW's connections apart."""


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
            raise DmwError(
                ErrorCode.DEPENDENCY_UNAVAILABLE,
                "MongoDB is not reachable.",
                details={"dependency": "mongodb"},
                cause=error,
            ) from error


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
