"""Shared test fixtures. All data in tests is fictional."""

from __future__ import annotations

import io
import logging
import shutil
import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.config import TEST_MONGO_URL_ENVIRONMENT_VARIABLE
from dmw.kernel.structured_logging import JsonLogFormatter
from tests.mongo_databases import (
    TEST_MONGO_CONFIGURED,
    NotDisposableError,
    disposable_mongo_url,
    drop_leased_databases,
)
from tests.support import (
    LIBRARY_INSTALL_MARKER,
    MONGO_INTEGRATION_MARKER,
    JsonLogCapture,
    clear_dmw_environment,
    settings_with_local_configuration,
    unused_local_port,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from dmw.kernel.config import DmwSettings

pytest_plugins = ("tests.api.shipped_library", "tests.api.seeded_library")
"""Session fixtures that tests in several folders share. Only the root conftest may load them."""

XDIST_GROUP_MARKER: Final = "xdist_group"
SEEDED_LIBRARY_FIXTURE: Final = "seeded_library"
"""The session's seeded library (`tests/api/seeded_library.py`)."""
LIBRARY_SEED_GROUP: Final = "library_seed"
_SHORT_TEMPORARY_ROOT: Final = pytest.StashKey[Path]()


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config: pytest.Config) -> None:
    """On Windows, a run given no `--basetemp` keeps its temporary files in a short folder of
    its own, removed when the run ends (give `--basetemp` to keep them). Under pytest's own
    root (`%TEMP%\\pytest-of-<user>\\pytest-<n>`) and a worker's folder, a hosted workspace's
    intake ref reached 259 characters, past what libgit2 reads on Windows. Before pytest's
    temporary-path plugin reads the option (tryfirst); xdist workers get theirs inside it."""
    if sys.platform == "win32" and config.option.basetemp is None:
        root = Path(tempfile.mkdtemp(prefix="dmw-"))
        config.option.basetemp = str(root)
        config.stash[_SHORT_TEMPORARY_ROOT] = root


def pytest_unconfigure(config: pytest.Config) -> None:
    root = config.stash.get(_SHORT_TEMPORARY_ROOT, None)
    if root is not None:
        shutil.rmtree(root, ignore_errors=True)


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        if SEEDED_LIBRARY_FIXTURE in getattr(item, "fixturenames", ()):
            _join_library_seed_group(item)
    _library_installs_first(items)
    if TEST_MONGO_CONFIGURED:
        return
    skip_without_mongo = pytest.mark.skip(
        reason=f"{TEST_MONGO_URL_ENVIRONMENT_VARIABLE} is not set; this test needs the gate's "
        "service stage (MongoDB or the Docker CLI)"
    )
    for item in items:
        if item.get_closest_marker(MONGO_INTEGRATION_MARKER) is not None:
            item.add_marker(skip_without_mongo)


def pytest_sessionstart() -> None:
    """A run given a MongoDB that no disposable test stack started stops before its first test,
    with the rule's name, not with one refusal per test (F144, tests/mongo_databases.py)."""
    if TEST_MONGO_CONFIGURED:
        try:
            disposable_mongo_url()
        except NotDisposableError as refused:
            pytest.exit(str(refused), returncode=pytest.ExitCode.USAGE_ERROR)


def pytest_sessionfinish() -> None:
    """Each worker drops the test databases it leased (tests/mongo_databases.py)."""
    drop_leased_databases()


def _join_library_seed_group(item: pytest.Item) -> None:
    """Under `--dist=loadgroup`, the tests that use the session's seeded library, directly or
    through other fixtures, run on one worker, which seeds it once. Before xdist reads the
    groups (tryfirst): it joins a test's group names into a new group, so a library test in a
    second group would leave this one."""
    if item.get_closest_marker(XDIST_GROUP_MARKER) is not None:
        message = f"{item.nodeid} uses the seeded library and is in another xdist group as well."
        raise pytest.UsageError(message)
    item.add_marker(pytest.mark.xdist_group(LIBRARY_SEED_GROUP))


def _library_installs_first(items: list[pytest.Item]) -> None:
    """Each library install takes minutes, so it starts first: with `--no-loadscope-reorder`
    (pyproject.toml), `--dist=loadgroup` hands out its scopes, groups included, in collection
    order, so the installs start at once on separate workers instead of queueing behind each
    other or behind the largest groups. The sort is stable."""
    items.sort(key=lambda item: item.get_closest_marker(LIBRARY_INSTALL_MARKER) is None)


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
    if not TEST_MONGO_CONFIGURED:
        pytest.fail(f"Use this fixture only in tests marked {MONGO_INTEGRATION_MARKER}.")
    return settings_with_local_configuration(
        tmp_path,
        f"""
        [mongo]
        connection_url = "{disposable_mongo_url()}"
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
