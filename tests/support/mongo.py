"""One disposable local database per integration test; never use application credentials."""

from uuid import uuid4

import pytest_asyncio
from pymongo import AsyncMongoClient


@pytest_asyncio.fixture
async def disposable_mongo():
    uri = "mongodb://127.0.0.1:27027/?directConnection=true"
    db_name = f"dmw_test_disposable_{uuid4().hex}"
    assert uri == "mongodb://127.0.0.1:27027/?directConnection=true"
    assert db_name.startswith("dmw_test_disposable_")
    client = AsyncMongoClient(uri, serverSelectionTimeoutMS=2000)
    try:
        await client.admin.command("ping")
        database = client[db_name]
        yield database
    finally:
        await client.drop_database(db_name)
        await client.close()
