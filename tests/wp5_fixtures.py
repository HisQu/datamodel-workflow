"""Disposable local Mongo target used only by WP5 integration tests."""

from uuid import uuid4

import pytest_asyncio
from pymongo import AsyncMongoClient


@pytest_asyncio.fixture
async def disposable_wp5_db():
    uri = "mongodb://127.0.0.1:27027/?directConnection=true"
    db_name = f"dmw_wp5_disposable_{uuid4().hex}"
    assert uri == "mongodb://127.0.0.1:27027/?directConnection=true"
    assert db_name.startswith("dmw_wp5_disposable_")
    client = AsyncMongoClient(uri, serverSelectionTimeoutMS=2000)
    try:
        await client.admin.command("ping")
        database = client[db_name]
        yield database
    finally:
        await client.drop_database(db_name)
        await client.close()
