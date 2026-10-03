"""Offline test boundary: no personal configuration, provider calls or database.

The full generation application is tested separately with disposable integrations.
HTTP contract tests mount individual routers and inject their I/O dependencies.
"""

from __future__ import annotations

import os
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pytest
import pytest_socket

pytest.register_assert_rewrite("tests.support")

_ENVIRONMENT = pytest.MonkeyPatch()
_TEMP: tempfile.TemporaryDirectory[str] | None = None

# Keep only operating-system necessities, not inherited application credentials.
_SYSTEM_VARIABLES = frozenset(
    {
        "PATH",
        "SYSTEMROOT",
        "SYSTEMDRIVE",
        "WINDIR",
        "COMSPEC",
        "TEMP",
        "TMP",
        "TMPDIR",
        "USERPROFILE",
        "HOMEDRIVE",
        "HOMEPATH",
        "LOCALAPPDATA",
        "APPDATA",
        "PROGRAMDATA",
        "PROGRAMFILES",
        "PROGRAMFILES(X86)",
        "PROCESSOR_ARCHITECTURE",
        "HOME",
        "LANG",
        "LC_ALL",
        "TERM",
        "CI",
    }
)


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--store-check-url",
        default=None,
        help="Loopback base URL of a store implementing dmw-store-check/1 (e.g. NRESE)",
    )
    parser.addoption(
        "--fuseki-endpoint",
        default=None,
        help="Explicit disposable loopback Fuseki dataset URL for store integration tests",
    )
    parser.addoption(
        "--qlever-endpoint",
        default=None,
        help="Explicit disposable loopback QLever URL for store integration tests",
    )
    parser.addoption(
        "--live-kisski",
        action="store_true",
        help="Run the opt-in live tests against KISSKI (free, rate-limited)",
    )
    parser.addoption(
        "--kisski-key-file",
        default=".local/kisski.env",
        help="Ignored env file with KISSKI_API_KEY (never printed)",
    )
    parser.addoption(
        "--kisski-model",
        default=None,
        help="KISSKI model for live tests (default: tests.support.live_kisski)",
    )
    parser.addoption(
        "--live-max-calls",
        type=int,
        default=30,
        help="Hard cap on live provider calls in one test session",
    )
    parser.addoption(
        "--live-record-dir",
        default=".local/live-runs",
        help="Where live runs are saved for scripts/compare_recorded_runs.py",
    )
    parser.addoption(
        "--qlever-token-file",
        default=None,
        help="Explicit ignored local QLever fixture token file (never printed)",
    )


def pytest_configure(config: pytest.Config) -> None:
    global _TEMP
    for name in tuple(os.environ):
        if name.upper() not in _SYSTEM_VARIABLES:
            _ENVIRONMENT.delenv(name)
    _TEMP = tempfile.TemporaryDirectory(prefix="dmw-offline-tests-")
    values = {
        "PYTHON_DOTENV_DISABLED": "1",
        "MONGO_URI": "mongodb://127.0.0.1:1/dmw_test",
        "MONGO_DB": "dmw_test",
        "JWT_SECRET": "offline-tests-only-not-a-deployment-secret",
        "SEND_EMAILS": "false",
        "GITHUB_CACHE_PATH": str(Path(_TEMP.name) / "github.sqlite"),
    }
    for name, value in values.items():
        _ENVIRONMENT.setenv(name, value)
    _block_network()


def pytest_collection_modifyitems(
    config: pytest.Config, items: list[pytest.Item]
) -> None:
    if config.getoption("--live-kisski"):
        return
    skip = pytest.mark.skip(reason="live provider test; pass --live-kisski to run")
    for item in items:
        if item.get_closest_marker("live") is not None:
            item.add_marker(skip)


@pytest.fixture(scope="session")
def kisski(pytestconfig: pytest.Config) -> Any:
    from tests.support.live_kisski import (
        DEFAULT_MODEL,
        CallGuard,
        LiveKisski,
        read_key,
        record_dir,
    )

    root = pytestconfig.rootpath
    model = pytestconfig.getoption("--kisski-model") or DEFAULT_MODEL
    return LiveKisski(
        key=read_key(root / pytestconfig.getoption("--kisski-key-file")),
        model=model,
        guard=CallGuard(max_calls=pytestconfig.getoption("--live-max-calls")),
        record_dir=record_dir(
            root / pytestconfig.getoption("--live-record-dir"), model
        ),
    )


def _block_network() -> None:
    # Guard both collection-time imports and fixtures when pytest runs directly.
    if os.name == "nt":
        # Windows event-loop socketpair uses loopback sockets, not AF_UNIX.
        pytest_socket.socket_allow_hosts(["127.0.0.1", "::1"])
    else:
        pytest_socket.disable_socket(allow_unix_socket=True)


def pytest_unconfigure(config: pytest.Config) -> None:
    pytest_socket.enable_socket()
    _ENVIRONMENT.undo()
    github_io = sys.modules.get("datamodel_workflow.runtime.github")
    if github_io is not None:
        github_io.session.close()
    if _TEMP is not None:
        _TEMP.cleanup()


@pytest.fixture(autouse=True)
def forbid_live_services(
    monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest
) -> Iterator[None]:
    import requests

    if request.node.get_closest_marker("live") is not None:
        # Replace the collection-time loopback guard; enable_socket leaves connect guarded.
        from gta.model_definitions import DEFAULT_KISSKI_BASE_URL

        host = urlsplit(DEFAULT_KISSKI_BASE_URL).hostname
        assert host is not None
        pytest_socket.enable_socket()
        pytest_socket.socket_allow_hosts(
            ["127.0.0.1", "::1", host], allow_unix_socket=True
        )
    elif request.node.get_closest_marker("integration") is not None:
        # Disposable Mongo uses loopback on both CI/Linux and local Windows.
        # Keep every external destination blocked even in the integration tier.
        pytest_socket.enable_socket()
        pytest_socket.socket_allow_hosts(["127.0.0.1", "::1"], allow_unix_socket=True)
    else:
        _block_network()

    def forbidden(*args: Any, **kwargs: Any) -> Any:
        # pytest outcomes bypass broad application `except Exception` fallbacks.
        pytest.fail(
            "Offline test attempted live I/O; inject the boundary.", pytrace=False
        )

    async def no_database(*args: Any, **kwargs: Any) -> Any:
        return forbidden()

    monkeypatch.setattr(requests.sessions.Session, "request", forbidden)
    monkeypatch.setattr("MongoDBAPI.database_connector.get_mongo_client", no_database)
    yield
