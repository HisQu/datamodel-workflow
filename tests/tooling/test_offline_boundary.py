"""Fail visibly if a deterministic test attempts to contact an external service."""

import os
import socket

import pytest
import requests
from dotenv import load_dotenv
from MongoDBAPI import database_connector
from pytest_socket import SocketBlockedError, SocketConnectBlockedError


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
