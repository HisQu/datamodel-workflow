"""A leased test database starts empty, whatever the test before it left, and reuses its storage
instead of dropping it (tests/mongo_databases.py). Fictional data only."""

from __future__ import annotations

import re
import time
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
from pymongo import ASCENDING, MongoClient
from pymongo.operations import SearchIndexModel

from tests import mongo_databases
from tests.mongo_databases import (
    disposable_mongo_url,
    give_back_database,
    lease_database,
    leased_database,
)
from tests.support import unused_local_port

if TYPE_CHECKING:
    from collections.abc import Iterator

    from pymongo.database import Database

SENTINEL: Final[dict[str, object]] = {"_id": "sentinel", "text": "fictional sentinel Sonstwo"}
SEARCH_READY_SECONDS: Final = 120
TESTS: Final = Path(__file__).parent
SHAPING: Final = re.compile(
    r"(?<!\w)(create_index|create_indexes|create_collection|drop_index|IndexDefinition)\("
    r"|collMod"
)
"""A test's own index or collection options would outlive it in a reused slot."""
SLOT_OWNERS: Final = frozenset(
    {"mongo_databases.py", "stored_state.py", "test_mongo_databases.py", "test_stored_state.py"}
)


@pytest.fixture
def client() -> Iterator[MongoClient[dict[str, object]]]:
    connected: MongoClient[dict[str, object]] = MongoClient(disposable_mongo_url())
    with connected:
        yield connected


def identity(database: Database[dict[str, object]], name: str) -> object:
    """The collection's UUID: a dropped and recreated collection gets a new one."""
    return next(database.list_collections(filter={"name": name}))["info"]["uuid"]


@pytest.mark.mongo_integration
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


@pytest.mark.mongo_integration
def test_a_collection_with_options_is_dropped_not_emptied(
    client: MongoClient[dict[str, object]],
) -> None:
    with leased_database() as name:
        client[name].create_collection("bounded", capped=True, size=4096)
        client[name]["bounded"].insert_one(SENTINEL)
    with leased_database() as again:
        assert again == name
        assert "bounded" not in client[again].list_collection_names()


@pytest.mark.mongo_integration
def test_a_searched_collection_is_dropped_so_search_cannot_find_its_documents(
    client: MongoClient[dict[str, object]],
) -> None:
    with leased_database() as name:
        searched = client[name]["searched"]
        searched.insert_one(SENTINEL)
        definition = {"mappings": {"dynamic": False, "fields": {"text": {"type": "string"}}}}
        searched.create_search_index(SearchIndexModel(definition=definition, name="text"))
        wait_until_found(client[name], "Sonstwo")
    with leased_database() as again:
        assert again == name
        assert "searched" not in client[again].list_collection_names()
        recreated = client[again]["searched"]
        recreated.insert_one({"_id": "other", "text": "fictional Irgendwo"})
        recreated.create_search_index(SearchIndexModel(definition=definition, name="text"))
        wait_until_found(client[again], "Irgendwo")
        assert search(client[again], "Sonstwo") == []


def test_no_test_shapes_collections_or_indexes_of_its_own() -> None:
    """Slots keep the indexes the application declares; a test's own would leak into the next.
    Search indexes are fine: a reset drops their collection."""
    shaping = [
        f"{path.relative_to(TESTS).as_posix()}:{number}"
        for path in TESTS.rglob("*.py")
        if path.name not in SLOT_OWNERS
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if SHAPING.search(line.replace("SearchIndexDefinition(", ""))
    ]
    assert shaping == []


def test_a_lease_refuses_a_mongodb_it_cannot_prove_disposable() -> None:
    # Spec: F144 (Johannes, 2 Nov 2026), "the autoamted sandbox tests need to make sure they don't
    # actuallyconnect to the productio ndatabase or clutter anything": a target that doesn't
    # answer proves nothing, so the lease refuses it by the rule's name (a missing reading fails
    # closed). A reachable MongoDB without the marker: tests/setup/test_disposable_mongo.py.
    unreachable = (
        f"mongodb://127.0.0.1:{unused_local_port()}/"
        "?directConnection=true&serverSelectionTimeoutMS=500"
    )
    with pytest.raises(RuntimeError, match="F144"):
        mongo_databases._Slots(unreachable).lease()  # noqa: SLF001


@pytest.mark.mongo_integration
def test_simultaneous_leases_are_distinct_and_only_a_lease_is_given_back() -> None:
    first, second = lease_database(), lease_database()
    try:
        assert first != second
        with pytest.raises(RuntimeError, match="did not lease"):
            give_back_database("dmw")
    finally:
        give_back_database(first)
        give_back_database(second)


def search(database: Database[dict[str, object]], word: str) -> list[dict[str, object]]:
    query = [{"$search": {"index": "text", "text": {"query": word, "path": "text"}}}]
    return list(database["searched"].aggregate(query))


def wait_until_found(database: Database[dict[str, object]], word: str) -> None:
    deadline = time.monotonic() + SEARCH_READY_SECONDS
    while time.monotonic() < deadline:
        indexes = list(database["searched"].list_search_indexes("text"))
        if indexes and indexes[0].get("queryable") and search(database, word):
            return
        time.sleep(0.5)
    pytest.fail(f"MongoDB Search did not index '{word}' in time.")
