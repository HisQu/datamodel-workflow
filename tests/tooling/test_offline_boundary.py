"""Fail visibly if a deterministic test attempts to contact an external service."""

import os
import socket
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit

import pytest_socket
from gta.model_definitions import DEFAULT_KISSKI_BASE_URL

import pytest
import requests
from dotenv import load_dotenv
from MongoDBAPI import database_connector
from pytest_socket import SocketBlockedError, SocketConnectBlockedError


def test_environment_preserves_os_architecture_without_private_configuration():
    conftest = Path(__file__).resolve().parents[1] / "conftest.py"
    script = """
import os, runpy, sys
from types import SimpleNamespace
boundary = runpy.run_path(sys.argv[1])
boundary['pytest_configure'](SimpleNamespace())
try:
    assert os.environ['PROCESSOR_ARCHITECTURE'] == 'fixture-architecture'
    assert 'DMW_TEST_FORBIDDEN_SECRET' not in os.environ
    assert os.environ['PYTHON_DOTENV_DISABLED'] == '1'
finally:
    boundary['pytest_unconfigure'](SimpleNamespace())
"""
    environment = {
        **os.environ,
        "PROCESSOR_ARCHITECTURE": "fixture-architecture",
        "DMW_TEST_FORBIDDEN_SECRET": "not-a-real-key",
    }
    completed = subprocess.run(
        [sys.executable, "-c", script, str(conftest)],
        env=environment,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert completed.returncode == 0, completed.stderr


def test_dotenv_cannot_load_credentials(tmp_path):
    dotenv = tmp_path / ".env"
    dotenv.write_text("DMW_TEST_FORBIDDEN_SECRET=not-a-real-key\n", encoding="utf-8")
    assert load_dotenv(dotenv, override=True) is False
    assert "DMW_TEST_FORBIDDEN_SECRET" not in os.environ


def test_http_network_boundary_is_closed():
    with pytest.raises(pytest.fail.Exception) as failure:
        requests.get("https://example.invalid/")
    assert any(
        entry.frame.code.raw is requests.sessions.Session.request.__code__
        for entry in failure.traceback
    )


@pytest.mark.asyncio
async def test_database_network_boundary_is_closed():
    with pytest.raises(pytest.fail.Exception) as failure:
        await database_connector.get_mongo_client()
    assert any(
        entry.frame.code.raw is database_connector.get_mongo_client.__code__
        for entry in failure.traceback
    )


@pytest.mark.asyncio
async def test_database_fallback_cannot_swallow_the_network_guard():
    with pytest.raises(pytest.fail.Exception) as failure:
        await database_connector.get_collection("dmw_test", "sentinel")
    assert any(
        entry.frame.code.raw is database_connector.get_mongo_client.__code__
        for entry in failure.traceback
    )


def test_external_socket_is_blocked():
    with (
        pytest.warns(UserWarning, match="A test tried to use socket"),
        pytest.raises((SocketBlockedError, SocketConnectBlockedError)),
        socket.socket() as connection,
    ):
        connection.connect(("192.0.2.1", 443))


def test_live_socket_policy_replaces_loopback_guard_and_keeps_other_tiers_offline(
    monkeypatch, request
):
    host = urlsplit(DEFAULT_KISSKI_BASE_URL).hostname
    provider_ip = "192.0.2.10"
    calls = []

    class FakeSocket:
        family = socket.AF_INET

        def connect(self, address):
            calls.append(address)

        def close(self):
            pass

    def resolve(name, *_):
        assert name in {host, "127.0.0.1", "::1"}
        address = provider_ip if name == host else name
        return [(socket.AF_INET, socket.SOCK_STREAM, 0, "", (address, 443))]

    monkeypatch.setattr(pytest_socket, "_true_socket", FakeSocket)
    monkeypatch.setattr(pytest_socket, "_true_connect", FakeSocket.connect)
    monkeypatch.setattr(socket, "socket", FakeSocket)
    monkeypatch.setattr(socket, "getaddrinfo", resolve)
    # Reproduce Windows' collection-time connect guard before the first live test.
    pytest_socket.socket_allow_hosts(["127.0.0.1", "::1"])
    with (
        pytest.warns(UserWarning, match="A test tried to use socket"),
        pytest.raises(SocketConnectBlockedError),
    ):
        socket.socket().connect((provider_ip, 443))

    expected_conftest = os.path.normcase(
        os.path.realpath(Path(__file__).resolve().parents[1] / "conftest.py")
    )
    conftest = next(
        plugin
        for name, plugin in request.config.pluginmanager.list_name_plugin()
        if isinstance(name, str)
        and os.path.normcase(os.path.realpath(name)) == expected_conftest
    )
    for tier in ("live", "integration", None):
        node = SimpleNamespace(
            get_closest_marker=lambda name, tier=tier: (
                object() if name == tier else None
            )
        )
        fixture = conftest.forbid_live_services.__wrapped__(
            monkeypatch, SimpleNamespace(node=node)
        )
        next(fixture)
        if tier == "live":
            socket.socket().connect((provider_ip, 443))
            socket.socket().connect(("127.0.0.1", 1234))
            with (
                pytest.warns(UserWarning, match="A test tried to use socket"),
                pytest.raises(SocketConnectBlockedError),
            ):
                socket.socket().connect(("192.0.2.99", 443))
        else:
            with (
                pytest.warns(UserWarning, match="A test tried to use socket"),
                pytest.raises((SocketBlockedError, SocketConnectBlockedError)),
            ):
                socket.socket().connect((provider_ip, 443))
        fixture.close()
    assert calls == [(provider_ip, 443), ("127.0.0.1", 1234)]
