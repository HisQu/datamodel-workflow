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

Tests write only to a MongoDB that the disposable test stack started for them, never another
one, production's least of all (F144, Johannes, 2 Nov 2026): its start marks its mongod
(scripts/mongo_search.py, DISPOSABLE_MARKER), and the URL is handed out, to a lease or to a test,
only once that marker was read. A MongoDB without it, or one that doesn't answer, is refused.

Only for tests marked `mongo_integration`; they are skipped without DMW_TEST_MONGO_URL.
"""

from __future__ import annotations

import os
import threading
import time
import uuid
from contextlib import contextmanager
from typing import TYPE_CHECKING, Final

from pymongo import MongoClient
from pymongo.errors import PyMongoError

from dmw.kernel.config import TEST_MONGO_URL_ENVIRONMENT_VARIABLE

if TYPE_CHECKING:
    from collections.abc import Iterator

    from pymongo.database import Database

_CONFIGURED_URL: Final = os.environ.get(TEST_MONGO_URL_ENVIRONMENT_VARIABLE)
"""Read once at import, before the autouse fixture clears every DMW_ variable. Tests reach it
only through `disposable_mongo_url`."""
TEST_MONGO_CONFIGURED: Final = _CONFIGURED_URL is not None
"""Whether this run was given a test MongoDB; without one its MongoDB tests are skipped."""
DISPOSABLE_MARKER: Final = ("local", "dmw_disposable", "disposable")
"""The literal copy of scripts/mongo_search.py's marker: database, collection, the _id."""
MARKER_DEADLINE_MILLISECONDS: Final = 5000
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

    def proven_client(self) -> MongoClient[dict[str, object]]:
        """This worker's client, once its MongoDB proved it is disposable."""
        return self._connected()

    def proven_url(self) -> str:
        """The URL, once its MongoDB proved it is disposable."""
        self._connected()
        return self._required_url()

    def _required_url(self) -> str:
        if self._url is None:
            message = "Test databases need DMW_TEST_MONGO_URL; mark the test mongo_integration."
            raise RuntimeError(message)
        return self._url

    def _connected(self) -> MongoClient[dict[str, object]]:
        url = self._required_url()
        with self._lock:
            if self._client is None:
                _require_disposable(url)
                self._client = MongoClient(url)
            return self._client


class NotDisposableError(RuntimeError):
    """A MongoDB the disposable test stack didn't start (F144)."""


def _require_disposable(url: str) -> None:
    """Refuse a MongoDB without the disposable stack's marker; one that doesn't answer within
    the deadline proves nothing and is refused alike. The URL may hold a password: never shown."""
    database, collection, identifier = DISPOSABLE_MARKER
    try:
        with MongoClient[dict[str, object]](
            url,
            serverSelectionTimeoutMS=MARKER_DEADLINE_MILLISECONDS,
            timeoutMS=MARKER_DEADLINE_MILLISECONDS,
        ) as probe:
            marker = probe[database][collection].find_one({"_id": identifier})
    except PyMongoError as error:
        reason = f"its marker could not be read ({type(error).__name__})"
    else:
        if marker is not None:
            return
        reason = "no disposable test stack started it"
    message = (
        f"Refusing the MongoDB in DMW_TEST_MONGO_URL: {reason}. Tests write only to a MongoDB that "
        "scripts/mongo_search.py started for them, never another one, production's least of all "
        "(F144). Run them with `just verify`, `just gate` or `python scripts/mongo_search.py run`."
    )
    raise NotDisposableError(message)


_SLOTS: Final = _Slots(_CONFIGURED_URL)


def disposable_mongo_url() -> str:
    """DMW_TEST_MONGO_URL, once its MongoDB proved it is disposable; NotDisposableError if not.
    The one way a test gets it, for an application's configuration or a client of its own."""
    return _SLOTS.proven_url()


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


TTL_PASS_DEADLINE_SECONDS: Final = 90.0
"""The monitor may be part way through its default 60 s sleep when the shorter one is set."""


def run_ttl_pass() -> None:
    """Wait until MongoDB's TTL monitor has made one whole pass from now on. It runs every 60 s
    on its own and deletes each document whose TTL-indexed time is past the real time; this
    lets a test see what such a pass leaves it. The monitor sleeps 1 s meanwhile, and its sleep
    goes back to what it was afterwards."""
    admin = _SLOTS.proven_client().admin
    sleep = admin.command({"getParameter": 1, "ttlMonitorSleepSecs": 1})["ttlMonitorSleepSecs"]
    started = _ttl_passes(admin)
    admin.command({"setParameter": 1, "ttlMonitorSleepSecs": 1})
    try:
        deadline = time.monotonic() + TTL_PASS_DEADLINE_SECONDS
        # The pass under way now may have begun before the call: wait for the one after it.
        while _ttl_passes(admin) < started + 2:
            if time.monotonic() > deadline:
                message = f"MongoDB's TTL monitor made no pass in {TTL_PASS_DEADLINE_SECONDS} s."
                raise TimeoutError(message)
            time.sleep(0.05)
    finally:
        admin.command({"setParameter": 1, "ttlMonitorSleepSecs": sleep})


def _ttl_passes(admin: Database[dict[str, object]]) -> int:
    metrics = admin.command("serverStatus")["metrics"]
    return int(metrics["ttl"]["passes"])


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
