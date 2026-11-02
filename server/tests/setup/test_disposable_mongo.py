"""F144: tests touch only a MongoDB that the disposable test stack started for them. A real
mongod, started here as anyone could start one, fictional data only."""

from __future__ import annotations

import importlib
import secrets
import shutil
import subprocess
from typing import TYPE_CHECKING, Final

import pytest
from pymongo import MongoClient

from tests import mongo_databases

if TYPE_CHECKING:
    from collections.abc import Iterator
    from types import ModuleType

SEARCH: Final[ModuleType] = importlib.import_module("mongo_search")
LABELS: Final[ModuleType] = importlib.import_module("docker_labels")
PINNED: Final[ModuleType] = importlib.import_module("pinned_versions")
OWNER: Final = "f144-disposable-proof"
READY_MILLISECONDS: Final = 60000


@pytest.fixture
def unmarked_mongod() -> Iterator[tuple[object, str]]:
    """A plain mongod on a loopback port: no disposable stack started it, so nothing marked it.
    Its stack name, as scripts/mongo_search.py names containers, and its URL."""
    docker = shutil.which("docker")
    assert docker is not None, "these tests start a real mongod with the Docker CLI"
    stack = SEARCH.SearchStack.named(f"dmw-f144-{secrets.token_hex(4)}")
    image = PINNED.load().images["mongo"].reference
    labels = LABELS.label_arguments(LABELS.owned(OWNER))
    subprocess.run(  # noqa: S603 - argv built here, a container of this test's own
        [
            docker, "run", "--detach", "--rm", "--name", stack.mongo, *labels,
            "--memory", "512m", "--cpus", "1", "--tmpfs", "/data/db",
            "--publish", "127.0.0.1::27017",
            image, "mongod", "--bind_ip_all", "--wiredTigerCacheSizeGB", "0.25",
        ],
        check=True,
        capture_output=True,
        timeout=120,
    )  # fmt: skip
    try:
        published = subprocess.run(  # noqa: S603 - argv built here
            [docker, "port", stack.mongo, "27017/tcp"],
            check=True,
            capture_output=True,
            text=True,
            timeout=30,
        ).stdout.split()
        address = next(line for line in published if line.startswith("127.0.0.1:"))
        url = SEARCH.loopback_url(address)
        with MongoClient[dict[str, object]](
            url, serverSelectionTimeoutMS=READY_MILLISECONDS
        ) as ready:
            ready.admin.command("ping")
        yield stack, url
    finally:
        subprocess.run(  # noqa: S603 - only the container this fixture started
            [docker, "rm", "--force", "--volumes", stack.mongo],
            check=False,
            capture_output=True,
            timeout=60,
        )


@pytest.mark.mongo_integration
def test_a_lease_refuses_a_mongodb_no_disposable_stack_marked_and_takes_it_once_marked(
    unmarked_mongod: tuple[object, str],
) -> None:
    # Spec: F144 (Johannes, 2 Nov 2026), "the autoamted sandbox tests need to make sure they don't
    # actuallyconnect to the productio ndatabase or clutter anything. i would like that neforced":
    # a MongoDB proves it is disposable by the marker only the disposable stack's own start
    # writes. Without it the lease refuses before naming a database there; with it, it leases.
    stack, url = unmarked_mongod
    with pytest.raises(RuntimeError, match="F144"):
        mongo_databases._Slots(url).lease()  # noqa: SLF001
    with MongoClient[dict[str, object]](url) as client:
        assert [name for name in client.list_database_names() if name.startswith("test_")] == []

    SEARCH.mark_disposable("docker", stack)
    slots = mongo_databases._Slots(url)  # noqa: SLF001
    try:
        slots.give_back(slots.lease())
    finally:
        slots.drop_all()


def test_the_lease_reads_the_marker_where_the_stack_writes_it() -> None:
    # Spec: F144: the two sides of one marker, scripts/mongo_search.py (standard library only)
    # and the test databases' owner (the server's tests), can't import each other.
    assert mongo_databases.DISPOSABLE_MARKER == SEARCH.DISPOSABLE_MARKER
