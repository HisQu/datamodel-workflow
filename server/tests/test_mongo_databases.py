"""A leased test database starts empty, whatever the test before it left, and reuses its storage
instead of dropping it (tests/mongo_databases.py). Fictional data only."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Final

import pytest
from pymongo import ASCENDING, MongoClient
from pymongo.operations import SearchIndexModel

from tests.mongo_databases import (
    TEST_MONGO_URL,
    give_back_database,
    lease_database,
    leased_database,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from pymongo.database import Database

pytestmark = pytest.mark.mongo_integration
SENTINEL: Final[dict[str, object]] = {"_id": "sentinel", "text": "fictional sentinel Sonstwo"}
SEARCH_READY_SECONDS: Final = 120


@pytest.fixture
def client() -> Iterator[MongoClient[dict[str, object]]]:
    connected: MongoClient[dict[str, object]] = MongoClient(TEST_MONGO_URL)
    with connected:
        yield connected


def identity(database: Database[dict[str, object]], name: str) -> object:
    """The collection's UUID: a dropped and recreated collection gets a new one."""
    return next(database.list_collections(filter={"name": name}))["info"]["uuid"]


def test_the_next_lease_finds_no_document_and_reuses_collections_and_indexes(
    client: MongoClient[dict[str, object]],
) -> None:
    with leased_database() as name:
        records = client[name]["records"]
        records.create_index([("text", ASCENDING)], name="by_text")
        records.insert_one(SENTINEL)
        before = identity(client[name], "records")
    with leased_database() as again:
        database = client[again]
        assert again == name
        assert database["records"].find_one({}) is None
        assert "by_text" in database["records"].index_information()
        assert identity(database, "records") == before


def test_a_collection_with_options_is_dropped_not_emptied(
    client: MongoClient[dict[str, object]],
) -> None:
    with leased_database() as name:
        client[name].create_collection("bounded", capped=True, size=4096)
        client[name]["bounded"].insert_one(SENTINEL)
    with leased_database() as again:
        assert again == name
        assert "bounded" not in client[again].list_collection_names()


def test_a_searched_collection_is_dropped_so_search_cannot_find_its_documents(
    client: MongoClient[dict[str, object]],
) -> None:
    with leased_database() as name:
        searched = client[name]["searched"]
        searched.insert_one(SENTINEL)
        definition = {"mappings": {"dynamic": False, "fields": {"text": {"type": "string"}}}}
        searched.create_search_index(SearchIndexModel(definition=definition, name="text"))
        wait_until_found(client[name])
    with leased_database() as again:
        assert again == name
        assert "searched" not in client[again].list_collection_names()


def test_simultaneous_leases_are_distinct_and_only_a_lease_is_given_back() -> None:
    first, second = lease_database(), lease_database()
    try:
        assert first != second
        with pytest.raises(RuntimeError, match="did not lease"):
            give_back_database("dmw")
    finally:
        give_back_database(first)
        give_back_database(second)


def wait_until_found(database: Database[dict[str, object]]) -> None:
    query = [{"$search": {"index": "text", "text": {"query": "Sonstwo", "path": "text"}}}]
    deadline = time.monotonic() + SEARCH_READY_SECONDS
    while time.monotonic() < deadline:
        indexes = list(database["searched"].list_search_indexes("text"))
        if indexes and indexes[0].get("queryable") and list(database["searched"].aggregate(query)):
            return
        time.sleep(0.5)
    pytest.fail("MongoDB Search did not index the sentinel in time.")
