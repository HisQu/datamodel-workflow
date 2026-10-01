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
        "HOME",
        "LANG",
        "LC_ALL",
        "TERM",
        "CI",
    }
)


def pytest_addoption(parser: pytest.Parser) -> None:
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

    if request.node.get_closest_marker("integration") is not None:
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
