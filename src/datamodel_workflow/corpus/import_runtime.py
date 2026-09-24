"""Secret resolution and short-lived clients for explicitly installed sources."""

import os
from typing import Any

from pymongo import AsyncMongoClient

from .import_config import MongoConnection, MongoSourceConfig
from .mongo_source import MongoReadError, MongoReadResult, read_mongo_page


async def read_installed_mongo(connection: MongoConnection, after_id: str | None) -> MongoReadResult:
    uri = os.environ.get(connection.uri_env)
    if not uri:
        raise MongoReadError("unavailable", "Source connection is not configured")
    # The request supplies only a connection ID. Host, database, collection,
    # projection and time/size limits are controlled by the installation.
    client: AsyncMongoClient[dict[str, Any]] = AsyncMongoClient(
        uri, serverSelectionTimeoutMS=5000, connectTimeoutMS=5000,
        socketTimeoutMS=connection.max_time_ms + 1000,
        maxPoolSize=2, retryReads=False, appname="dmw-corpus-preview",
    )
    async with client:
        selection = MongoSourceConfig.model_validate(connection.model_dump(exclude={"label", "uri_env"}))
        return await read_mongo_page(client, selection, after_id=after_id)
