"""Shared test fixtures. All data in tests is fictional."""

from __future__ import annotations

import io
import logging
import os
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.config import ENVIRONMENT_VARIABLE_PREFIX
from dmw.kernel.structured_logging import JsonLogFormatter
from tests.support import (
    MONGO_INTEGRATION_MARKER,
    JsonLogCapture,
    settings_with_local_configuration,
    unused_local_port,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from dmw.kernel.config import DmwSettings

TEST_MONGO_URL_ENVIRONMENT_VARIABLE: Final = "DMW_TEST_MONGO_URL"
TEST_MONGO_URL: Final = os.environ.get(TEST_MONGO_URL_ENVIRONMENT_VARIABLE)
"""Read once at import, before `isolated_environment` clears every DMW_ variable."""


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    if TEST_MONGO_URL is not None:
        return
    skip_without_mongo = pytest.mark.skip(
        reason=f"{TEST_MONGO_URL_ENVIRONMENT_VARIABLE} is not set; this test needs a real MongoDB"
    )
    for item in items:
        if item.get_closest_marker(MONGO_INTEGRATION_MARKER) is not None:
            item.add_marker(skip_without_mongo)


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the developer's DMW_ environment variables out of every test."""
    for name in list(os.environ):
        if name.upper().startswith(ENVIRONMENT_VARIABLE_PREFIX):
            monkeypatch.delenv(name)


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
