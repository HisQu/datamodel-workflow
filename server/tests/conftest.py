"""Shared test fixtures. All data in tests is fictional."""

from __future__ import annotations

import io
import logging
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.config import TEST_MONGO_URL_ENVIRONMENT_VARIABLE
from dmw.kernel.structured_logging import JsonLogFormatter
from tests.mongo_databases import TEST_MONGO_URL, drop_leased_databases
from tests.support import (
    LIBRARY_SEED_MARKER,
    MONGO_INTEGRATION_MARKER,
    JsonLogCapture,
    clear_dmw_environment,
    settings_with_local_configuration,
    unused_local_port,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from dmw.kernel.config import DmwSettings

XDIST_GROUP_MARKER: Final = "xdist_group"
LIBRARY_SEED_GROUP: Final = "library_seed"


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        if item.get_closest_marker(LIBRARY_SEED_MARKER) is not None:
            _join_library_seed_group(item)
    if TEST_MONGO_URL is not None:
        return
    skip_without_mongo = pytest.mark.skip(
        reason=f"{TEST_MONGO_URL_ENVIRONMENT_VARIABLE} is not set; this test needs a real MongoDB"
    )
    for item in items:
        if item.get_closest_marker(MONGO_INTEGRATION_MARKER) is not None:
            item.add_marker(skip_without_mongo)


def pytest_sessionfinish() -> None:
    """Each worker drops the test databases it leased (tests/mongo_databases.py)."""
    drop_leased_databases()


def _join_library_seed_group(item: pytest.Item) -> None:
    """Under `--dist=loadgroup`, every library seed runs on one worker, one at a time. Before
    xdist reads the groups (tryfirst): it joins a test's group names into a new group, so a
    library test in a second group would leave this one."""
    if item.get_closest_marker(XDIST_GROUP_MARKER) is not None:
        message = f"{item.nodeid} seeds the library and is in another xdist group as well."
        raise pytest.UsageError(message)
    item.add_marker(pytest.mark.xdist_group(LIBRARY_SEED_GROUP))


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the developer's DMW_ environment variables out of every test."""
    clear_dmw_environment(monkeypatch)


@pytest.fixture
def unreachable_mongo_settings(tmp_path: Path) -> DmwSettings:
    return settings_with_local_configuration(
        tmp_path,
        f"""
        [mongo]
        connection_url = "mongodb://127.0.0.1:{unused_local_port()}"
        server_selection_timeout_milliseconds = 300
        connect_timeout_milliseconds = 300
        """,
    )


@pytest.fixture
def reachable_mongo_settings(tmp_path: Path) -> DmwSettings:
    """Settings for the real test MongoDB. Only for tests marked `mongo_integration`."""
    if TEST_MONGO_URL is None:
        pytest.fail(f"Use this fixture only in tests marked {MONGO_INTEGRATION_MARKER}.")
    return settings_with_local_configuration(
        tmp_path,
        f"""
        [mongo]
        connection_url = "{TEST_MONGO_URL}"
        database_name = "dmw_test"
        """,
    )


@pytest.fixture
def json_logs() -> Iterator[JsonLogCapture]:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonLogFormatter())
    root_logger = logging.getLogger()
    previous_level = root_logger.level
    root_logger.addHandler(handler)
    root_logger.setLevel(logging.DEBUG)
    try:
        yield JsonLogCapture(stream)
    finally:
        root_logger.removeHandler(handler)
        root_logger.setLevel(previous_level)
