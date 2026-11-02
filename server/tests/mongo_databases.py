"""The test MongoDB's databases: one owner leases each test its database and takes it back.

A pytest worker reuses a few databases (slots) instead of creating and dropping one per test.
MongoDB keeps a dropped collection's or index's storage until its snapshot history window (300 s)
and a checkpoint have passed, about 100 KiB each: with a few dozen per test, the suite's mongod
grew by gigabytes of storage waiting to be reclaimed (21,040 pending after 313 tests, 2.2 GiB
allocated, 2 live collections; probe of 27 Oct 2026). Taking a slot back deletes its documents
and keeps its collections and ordinary indexes, which the next test's application would create
alike. What a delete cannot reset is dropped: a collection with options (a validator, a cap) or
one MongoDB Search indexes, whose index follows deletes only later. A slot that still holds a
document afterwards is dropped whole, never leased again.

Only for tests marked `mongo_integration`; they are skipped without DMW_TEST_MONGO_URL.
"""

from __future__ import annotations

import os
import threading
import uuid
from contextlib import contextmanager
from typing import TYPE_CHECKING, Final

from pymongo import MongoClient

from dmw.kernel.config import TEST_MONGO_URL_ENVIRONMENT_VARIABLE

if TYPE_CHECKING:
    from collections.abc import Iterator

    from pymongo.database import Database

TEST_MONGO_URL: Final = os.environ.get(TEST_MONGO_URL_ENVIRONMENT_VARIABLE)
"""Read once at import, before the autouse fixture clears every DMW_ variable."""
_RUN: Final = os.environ.get("PYTEST_XDIST_TESTRUNUID", uuid.uuid4().hex)[:8]
_WORKER: Final = os.environ.get("PYTEST_XDIST_WORKER", "main")
_SEARCH_INDEX_COMMAND: Final = "createSearchIndexes"


class _Slots:
    """This worker's databases on the MongoDB at `url`: the leased ones, the free ones, and how
    many it named."""

    def __init__(self, url: str | None) -> None:
        self._url = url
        self._lock = threading.Lock()
        self._leased: dict[str, int | None] = {}
        """Each leased slot, with the server's search index count when it was leased."""
        self._free: list[str] = []
        self._named = 0
        self._client: MongoClient[dict[str, object]] | None = None

    def lease(self) -> str:
        search_indexes = self._search_indexes()
        with self._lock:
            if self._free:
                name = self._free.pop()
            else:
                self._named += 1
                name = _slot_name(self._named)
            self._leased[name] = search_indexes
        return name

    def give_back(self, name: str) -> None:
        with self._lock:
            if name not in self._leased:
                message = f"Refusing to reset '{name}': this worker did not lease it."
                raise RuntimeError(message)
            before = self._leased.pop(name)
        after = self._search_indexes()
        searched = before is None or after is None or before != after
        database = self._connected()[name]
        if _reset(database, searched=searched):
            with self._lock:
                self._free.append(name)
        else:
            database.client.drop_database(name)

    def drop_all(self) -> None:
        if self._client is None:
            return
        for number in range(1, self._named + 1):
            self._client.drop_database(_slot_name(number))
        self._client.close()
        self._client = None

    def _search_indexes(self) -> int | None:
        """How many MongoDB Search indexes the server was asked to create so far, by any test:
        when the count moved during a lease, the slot's collections are checked one by one."""
        status = self._connected().admin.command("serverStatus")
        counted = status.get("metrics", {}).get("commands", {}).get(_SEARCH_INDEX_COMMAND, {})
        total = counted.get("total") if isinstance(counted, dict) else None
        return None if total is None else int(total)

    def _connected(self) -> MongoClient[dict[str, object]]:
        if self._url is None:
            message = "Test databases need DMW_TEST_MONGO_URL; mark the test mongo_integration."
            raise RuntimeError(message)
        with self._lock:
            if self._client is None:
                self._client = MongoClient(self._url)
            return self._client


_SLOTS: Final = _Slots(TEST_MONGO_URL)


def lease_database() -> str:
    """The name of an empty test database of this test's own. Give it back with
    `give_back_database` once every application that uses it has stopped."""
    return _SLOTS.lease()


def give_back_database(name: str) -> None:
    """Reset a database this worker leased, for the next test; refuse any other."""
    _SLOTS.give_back(name)


@contextmanager
def leased_database() -> Iterator[str]:
    """`lease_database` for the block; stop every application that uses it inside it."""
    name = lease_database()
    try:
        yield name
    finally:
        give_back_database(name)


def drop_leased_databases() -> None:
    """At the end of the run: drop every database this worker named."""
    _SLOTS.drop_all()


def _slot_name(number: int) -> str:
    return f"test_{_RUN}_{_WORKER}_{number}"


def _reset(database: Database[dict[str, object]], *, searched: bool) -> bool:
    """Delete every document and drop what deleting can't reset; False if a document remains."""
    for listed in database.list_collections():
        collection = database[str(listed["name"])]
        plain = listed.get("type") == "collection" and not listed.get("options")
        if not plain or (searched and list(collection.list_search_indexes())):
            collection.drop()
        else:
            collection.delete_many({})
    return all(database[name].find_one({}) is None for name in database.list_collection_names())
