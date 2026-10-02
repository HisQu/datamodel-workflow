"""Personal connections never expose secrets or cross an owner boundary."""

from __future__ import annotations

import asyncio
import base64
import json
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from gta.completion.errors import AuthenticationError

from datamodel_workflow.http_transport.auth_dependencies import get_authorized_user
from datamodel_workflow.connections.models import (
    ConnectionKeyUnavailable,
    ConnectionUnavailable,
    CreateConnection,
)
from datamodel_workflow.runtime.connection_secrets import ConnectionKeyring
from datamodel_workflow.runtime.connections import ConnectionService
from datamodel_workflow.routes.connections import create_connections_router

pytest_plugins = ("tests.support.mongo",)


def _keyring(active: str = "v1") -> ConnectionKeyring:
    return ConnectionKeyring(active=active, keys={"v1": b"a" * 32, "v2": b"b" * 32})


@pytest.mark.asyncio
@pytest.mark.integration
async def test_owner_isolation_revocation_and_metadata_projection(
    disposable_mongo,
) -> None:
    collection = disposable_mongo.dmw_api_connections
    service = ConnectionService(collection, keyring=_keyring())
    alice = await service.create(
        "alice",
        CreateConnection(
            provider="openai",
            label="Alice key",
            api_key="alice-secret",
        ),
    )
    bob = await service.create(
        "bob",
        CreateConnection(
            provider="openai",
            label="Bob key",
            api_key="bob-secret",
        ),
    )
    stored = await collection.find_one({"_id": alice.id})
    assert stored["owner_id"] == "alice"
    assert "api_key" not in stored
    assert "alice-secret" not in str(stored)
    assert set(stored["secret"]) == {"version", "key_id", "nonce", "ciphertext"}
    assert "alice-secret" not in repr(alice)
    assert "alice-secret" not in repr((await service.list_page("alice"))[0][0])
    assert [item.id for item in (await service.list_page("alice"))[0]] == [alice.id]
    assert not await service.revoke("bob", alice.id)
    with pytest.raises(ConnectionUnavailable) as failure:
        await service.credentials("bob", alice.id, "openai")
    assert failure.value.code == "connection.unavailable"
    alice_key, bob_key = await asyncio.gather(
        service.credentials("alice", alice.id, "openai"),
        service.credentials("bob", bob.id, "openai"),
    )
    assert (alice_key.api_key, bob_key.api_key) == ("alice-secret", "bob-secret")
    assert await service.revoke("alice", alice.id)
    assert "secret" not in await collection.find_one({"_id": alice.id})
    with pytest.raises(ConnectionUnavailable) as failure:
        await service.credentials("alice", alice.id, "openai")
    assert failure.value.code == "connection.unavailable"


@pytest.mark.asyncio
@pytest.mark.integration
async def test_active_connection_cursor_filters_revoked_before_page_limit(
    disposable_mongo,
) -> None:
    service = ConnectionService(
        disposable_mongo.dmw_api_connections, keyring=_keyring()
    )
    created = [
        await service.create(
            "owner",
            CreateConnection(
                provider="openai",
                label=f"Connection {index}",
                api_key="test-secret",
            ),
        )
        for index in range(4)
    ]
    ordered = sorted(created, key=lambda item: item.id)
    await service.revoke("owner", ordered[1].id)
    first, after = await service.list_page("owner", limit=1, status="active")
    second, after2 = await service.list_page(
        "owner", after=after, limit=1, status="active"
    )
    third, end = await service.list_page(
        "owner", after=after2, limit=1, status="active"
    )
    assert [item.id for item in (*first, *second, *third)] == [
        ordered[0].id,
        ordered[2].id,
        ordered[3].id,
    ]
    assert end is None


def test_key_rotation_reads_old_version_and_uses_new_active_key() -> None:
    first = _keyring("v1").encrypt(
        owner_id="owner",
        connection_id="first",
        provider="google",
        api_key="first-secret",
    )
    rotated = _keyring("v2")
    second = rotated.encrypt(
        owner_id="owner",
        connection_id="second",
        provider="google",
        api_key="second-secret",
    )
    assert first["key_id"] == "v1"
    assert second["key_id"] == "v2"
    assert first["nonce"] != second["nonce"]
    assert (
        rotated.decrypt(
            owner_id="owner", connection_id="first", provider="google", sealed=first
        )
        == "first-secret"
    )
    with pytest.raises(ConnectionKeyUnavailable):
        ConnectionKeyring(active="v2", keys={"v2": b"b" * 32}).decrypt(
            owner_id="owner",
            connection_id="first",
            provider="google",
            sealed=first,
        )
    with pytest.raises(ConnectionKeyUnavailable):
        rotated.decrypt(
            owner_id="other",
            connection_id="first",
            provider="google",
            sealed=first,
        )
    with pytest.raises(ConnectionKeyUnavailable):
        rotated.decrypt(
            owner_id="owner",
            connection_id="first",
            provider="openai",
            sealed=first,
        )
    tampered = dict(first)
    tampered["ciphertext"] = second["ciphertext"]
    with pytest.raises(ConnectionKeyUnavailable):
        rotated.decrypt(
            owner_id="owner",
            connection_id="first",
            provider="google",
            sealed=tampered,
        )


def test_keyring_rejects_missing_or_invalid_deployment_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("DMW_CONNECTION_KEYRING", raising=False)
    with pytest.raises(ConnectionKeyUnavailable):
        ConnectionKeyring.from_environment()
    monkeypatch.setenv(
        "DMW_CONNECTION_KEYRING",
        json.dumps(
            {
                "active": "v1",
                "keys": {"v1": base64.b64encode(b"short").decode()},
            }
        ),
    )
    with pytest.raises(ConnectionKeyUnavailable):
        ConnectionKeyring.from_environment()


def test_environment_keyring_rotation_preserves_owner_binding_and_old_versions(
    monkeypatch,
):
    monkeypatch.setenv("DMW_CONNECTION_KEYRING", "unrelated-invalid-process-value")
    keys = {
        "v1": base64.b64encode(b"a" * 32).decode(),
        "v2": base64.b64encode(b"b" * 32).decode(),
    }
    environment = {"DMW_CONNECTION_KEYRING": json.dumps({"active": "v1", "keys": keys})}
    first = ConnectionKeyring.from_environment(environ=environment).encrypt(
        owner_id="owner",
        connection_id="connection",
        provider="google",
        api_key="synthetic-key",
    )
    environment["DMW_CONNECTION_KEYRING"] = json.dumps({"active": "v2", "keys": keys})
    rotated = ConnectionKeyring.from_environment(environ=environment)
    assert rotated.active == "v2" and first["key_id"] == "v1"
    assert (
        rotated.decrypt(
            owner_id="owner",
            connection_id="connection",
            provider="google",
            sealed=first,
        )
        == "synthetic-key"
    )
    with pytest.raises(ConnectionKeyUnavailable):
        rotated.decrypt(
            owner_id="other",
            connection_id="connection",
            provider="google",
            sealed=first,
        )


@pytest.mark.asyncio
@pytest.mark.integration
async def test_personal_provider_endpoint_comes_from_injected_deployment_config(
    disposable_mongo,
) -> None:
    service = ConnectionService(
        disposable_mongo.dmw_api_connections,
        keyring=_keyring(),
        provider_base_urls={"kisski": "https://example.invalid/v1"},
    )
    connection = await service.create(
        "owner",
        CreateConnection(
            provider="kisski",
            label="Research",
            api_key="personal-secret",
        ),
    )
    credentials = await service.credentials("owner", connection.id, "kisski")
    assert (credentials.api_key, credentials.base_url) == (
        "personal-secret",
        "https://example.invalid/v1",
    )


@pytest.mark.asyncio
@pytest.mark.integration
async def test_route_never_returns_secret_and_rechecks_revocation_after_discovery(
    disposable_mongo,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    collection = disposable_mongo.dmw_api_connections
    monkeypatch.setenv(
        "DMW_CONNECTION_KEYRING",
        json.dumps(
            {
                "active": "v1",
                "keys": {"v1": base64.b64encode(b"a" * 32).decode()},
            }
        ),
    )
    application = FastAPI()

    async def factory() -> Any:
        return collection

    application.include_router(create_connections_router(factory))
    application.dependency_overrides[get_authorized_user] = lambda: {"_id": "alice"}
    async with AsyncClient(
        transport=ASGITransport(app=application), base_url="http://test"
    ) as client:
        created = await client.post(
            "/api/connections",
            json={
                "provider": "openai",
                "label": "My key",
                "api_key": "private-test-key",
            },
        )
        assert created.status_code == 201
        connection_id = created.json()["id"]
        assert "private-test-key" not in created.text
        listed = await client.get("/api/connections")
        assert listed.status_code == 200 and listed.json()["next_cursor"] is None
        assert "private-test-key" not in listed.text
        assert listed.json()["items"][0]["id"] == connection_id
        application.dependency_overrides[get_authorized_user] = lambda: {"_id": "bob"}
        assert (await client.get("/api/connections")).json()["items"] == []
        assert (
            await client.post(f"/api/connections/{connection_id}/test")
        ).status_code == 404
        assert (
            await client.delete(f"/api/connections/{connection_id}")
        ).status_code == 404
        application.dependency_overrides[get_authorized_user] = lambda: {"_id": "alice"}
        second = await client.post(
            "/api/connections",
            json={
                "provider": "google",
                "label": "Second key",
                "api_key": "second-private-key",
            },
        )
        assert second.status_code == 201
        first_page = await client.get("/api/connections?limit=1")
        assert first_page.status_code == 200
        assert len(first_page.json()["items"]) == 1
        next_page = await client.get(
            "/api/connections",
            params={
                "limit": 1,
                "after": first_page.json()["next_cursor"],
            },
        )
        assert next_page.status_code == 200
        assert {
            first_page.json()["items"][0]["id"],
            next_page.json()["items"][0]["id"],
        } == {
            connection_id,
            second.json()["id"],
        }
        assert next_page.json()["next_cursor"] is None

        async def discover(**_kwargs: Any) -> list[Any]:
            await ConnectionService(collection).revoke("alice", connection_id)
            return []

        monkeypatch.setattr(
            "datamodel_workflow.runtime.model_catalog.list_registered_model_capabilities",
            discover,
        )
        checked = await client.post(f"/api/connections/{connection_id}/test")
        assert checked.status_code == 404
        assert "private-test-key" not in checked.text
        again = await client.post(f"/api/connections/{connection_id}/test")
        assert again.status_code == 404


@pytest.mark.asyncio
@pytest.mark.integration
async def test_failed_discovery_still_checks_for_concurrent_revocation(
    disposable_mongo,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    collection = disposable_mongo.dmw_api_connections
    monkeypatch.setenv(
        "DMW_CONNECTION_KEYRING",
        json.dumps(
            {
                "active": "v1",
                "keys": {"v1": base64.b64encode(b"a" * 32).decode()},
            }
        ),
    )
    application = FastAPI()

    async def factory() -> Any:
        return collection

    application.include_router(create_connections_router(factory))
    application.dependency_overrides[get_authorized_user] = lambda: {"_id": "alice"}
    async with AsyncClient(
        transport=ASGITransport(app=application), base_url="http://test"
    ) as client:
        created = await client.post(
            "/api/connections",
            json={
                "provider": "openai",
                "label": "My key",
                "api_key": "private-test-key",
            },
        )
        connection_id = created.json()["id"]

        async def discover(**_kwargs: Any) -> list[Any]:
            await ConnectionService(collection).revoke("alice", connection_id)
            raise AuthenticationError("private transport detail")

        monkeypatch.setattr(
            "datamodel_workflow.runtime.model_catalog.list_registered_model_capabilities",
            discover,
        )
        checked = await client.post(f"/api/connections/{connection_id}/test")
        assert checked.status_code == 404
        assert "private transport detail" not in checked.text
