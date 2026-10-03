"""Pairing and outbound status route contract on disposable storage."""

from __future__ import annotations

import asyncio
from concurrent.futures import CancelledError
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, UTC
from typing import Any
from collections.abc import Iterator
from uuid import uuid4

import pytest
from anyio.from_thread import BlockingPortal
from fastapi import FastAPI
from fastapi.testclient import TestClient
from gta.completion import CompletionRequest, CompletionResponse, Message
from httpx import ASGITransport, AsyncClient
from pymongo import AsyncMongoClient
from starlette.websockets import WebSocketDisconnect

from datamodel_workflow.http_transport.auth_dependencies import get_authorized_user
from datamodel_workflow.routes.runners import create_runners_router
from datamodel_workflow.runners.config import RunnerPolicy
from datamodel_workflow.runtime.runner_dispatch import (
    ClaimIsCurrent,
    ExecutionContextLike,
    RemoteCompletionAdapter,
    RemoteOutcomeUnknown,
    RunnerSessionBusy,
)
from datamodel_workflow.runtime.runner_service import RunnerService, _public

pytest_plugins = ("tests.support.mongo",)
TEST_POLICY = RunnerPolicy()


@dataclass(frozen=True)
class Context:
    owner_id: str = "alice"
    thread_id: str = "thread"
    attempt_id: str = "attempt"
    claim_token: str = "claim"


def test_online_projection_accepts_aware_and_naive_utc() -> None:
    now = datetime.now(UTC)
    base = {
        "_id": "device",
        "label": "Laptop",
        "status": "active",
        "created_at": now,
        "revoked_at": None,
    }
    for observed in (now, now.replace(tzinfo=None)):
        assert (
            _public({**base, "last_seen_at": observed}, now=now, policy=TEST_POLICY)[
                "online"
            ]
            is True
        )
    old = now - timedelta(seconds=TEST_POLICY.heartbeat_interval_seconds * 4)
    assert (
        _public({**base, "last_seen_at": old}, now=now, policy=TEST_POLICY)["online"]
        is False
    )


async def _current(_context: ExecutionContextLike) -> bool:
    return True


def _app(
    database: Any,
    *,
    policy: RunnerPolicy = TEST_POLICY,
    claim_is_current: ClaimIsCurrent = _current,
) -> FastAPI:
    app = FastAPI()

    async def service() -> RunnerService:
        return RunnerService(database, policy=policy, claim_is_current=claim_is_current)

    app.include_router(create_runners_router(service))
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "alice"}
    return app


@contextmanager
def _socket_harness(
    *, policy: RunnerPolicy = TEST_POLICY, claim_is_current: ClaimIsCurrent = _current
) -> Iterator[tuple[TestClient, BlockingPortal, RunnerService, Any]]:
    """Keep the disposable Mongo client on TestClient's event-loop portal."""
    uri = "mongodb://127.0.0.1:27027/?directConnection=true"
    db_name = f"dmw_test_disposable_{uuid4().hex}"
    assert db_name.startswith("dmw_test_disposable_")
    mongo: AsyncMongoClient[dict[str, Any]] = AsyncMongoClient(
        uri, serverSelectionTimeoutMS=2000
    )
    database = mongo[db_name]
    service = RunnerService(database, policy=policy, claim_is_current=claim_is_current)

    async def cleanup() -> None:
        await mongo.drop_database(db_name)
        await mongo.close()

    with TestClient(
        _app(database, policy=policy, claim_is_current=claim_is_current)
    ) as client:
        portal = client.portal
        assert portal is not None
        try:
            yield client, portal, service, database
        finally:
            portal.call(cleanup)


async def _paired(service: RunnerService) -> dict[str, str]:
    pairing = await service.create_pairing("alice")
    issued = await service.exchange(pairing["code"], "Laptop")
    assert issued is not None
    assert await service.confirm(
        "alice", issued["device_id"], issued["confirmation_challenge"]
    )
    return issued


@pytest.mark.asyncio
@pytest.mark.integration
async def test_pairing_is_atomic_owner_bound_hashed_and_revocable(
    disposable_mongo: Any,
) -> None:
    service = RunnerService(
        disposable_mongo, policy=TEST_POLICY, claim_is_current=_current
    )
    await service.ensure_indexes()
    app = _app(disposable_mongo)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        pairing = await client.post("/api/runners/pairings")
        assert pairing.status_code == 201
        code = pairing.json()["code"]
        stored_pairing = await disposable_mongo.dmw_runner_pairings.find_one({})
        assert code not in repr(stored_pairing)
        malformed = await client.post(
            "/api/runners/pairings/exchange",
            json={
                "code": code,
                "label": "   ",
            },
        )
        assert malformed.status_code == 422
        attempts = await asyncio.gather(
            *[
                client.post(
                    "/api/runners/pairings/exchange",
                    json={"code": code, "label": "Laptop"},
                )
                for _ in range(5)
            ]
        )
        assert sorted(response.status_code for response in attempts) == [
            201,
            400,
            400,
            400,
            400,
        ]
        issued = next(
            response.json() for response in attempts if response.status_code == 201
        )
        assert issued["credential"] not in repr(
            await disposable_mongo.dmw_runner_devices.find_one({})
        )
        assert (
            await service.claim_session(issued["credential"], "stolen-unused-code")
            is None
        )
        pending = (await client.get("/api/runners")).json()["items"][0]
        assert pending["status"] == "pending_confirmation"
        assert not pending["ready"] and not pending["online"]
        assert issued["confirmation_challenge"] not in repr(pending)
        rejected = await client.post(
            f"/api/runners/pairings/{issued['device_id']}/confirm",
            json={"challenge": "private-wrong-challenge" * 2},
        )
        assert rejected.status_code == 422
        assert (
            rejected.json()["detail"]["code"] == "runner.pairing.confirmation_invalid"
        )
        assert "private-wrong-challenge" not in rejected.text
        app.dependency_overrides[get_authorized_user] = lambda: {"_id": "bob"}
        wrong_owner = await client.post(
            f"/api/runners/pairings/{issued['device_id']}/confirm",
            json={"challenge": issued["confirmation_challenge"]},
        )
        assert wrong_owner.status_code == 422
        assert issued["confirmation_challenge"] not in wrong_owner.text
        app.dependency_overrides[get_authorized_user] = lambda: {"_id": "alice"}
        scoped = await client.post(
            "/api/runners/pairings/status",
            json={
                "device_id": "f" * 32,
                "credential": issued["credential"],
            },
        )
        assert scoped.json() == {"device_id": "f" * 32, "status": "revoked"}
        confirmed = await client.post(
            f"/api/runners/pairings/{issued['device_id']}/confirm",
            json={"challenge": issued["confirmation_challenge"]},
        )
        assert confirmed.json() == {
            "device_id": issued["device_id"],
            "status": "active",
        }
        assert (await service.claim_session(issued["credential"], "test-session"))[
            "owner_id"
        ] == "alice"
        await service.dispatch.release_session(
            "alice", issued["device_id"], "test-session"
        )

        listed = await client.get("/api/runners")
        assert listed.json()["next_cursor"] is None
        item = listed.json()["items"][0]
        assert item["id"] == issued["device_id"]
        assert item["ready"] is False and item["online"] is False
        assert issued["credential"] not in listed.text
        app.dependency_overrides[get_authorized_user] = lambda: {"_id": "bob"}
        assert (await client.get("/api/runners")).json()["items"] == []
        assert (
            await client.delete(f"/api/runners/{issued['device_id']}")
        ).status_code == 404
        app.dependency_overrides[get_authorized_user] = lambda: {"_id": "alice"}
        assert (
            await client.delete(f"/api/runners/{issued['device_id']}")
        ).status_code == 204
        assert await service.claim_session(issued["credential"], "after-revoke") is None
        second_code = (await client.post("/api/runners/pairings")).json()["code"]
        second = (
            await client.post(
                "/api/runners/pairings/exchange",
                json={
                    "code": second_code,
                    "label": "Desktop",
                },
            )
        ).json()
        first_page = (await client.get("/api/runners", params={"limit": 1})).json()
        second_page = (
            await client.get(
                "/api/runners",
                params={
                    "limit": 1,
                    "after": first_page["next_cursor"],
                },
            )
        ).json()
        assert {first_page["items"][0]["id"], second_page["items"][0]["id"]} == {
            issued["device_id"],
            second["device_id"],
        }
        assert second_page["next_cursor"] is None
        assert (
            await client.delete(f"/api/runners/{second['device_id']}")
        ).status_code == 204
        assert await service.claim_session(second["credential"], "after-revoke") is None


@pytest.mark.asyncio
@pytest.mark.integration
async def test_expired_pairing_fails(disposable_mongo: Any) -> None:
    service = RunnerService(
        disposable_mongo, policy=TEST_POLICY, claim_is_current=_current
    )
    pairing = await service.create_pairing("alice")
    await disposable_mongo.dmw_runner_pairings.update_one(
        {},
        {
            "$set": {
                "expires_at": pairing["expires_at"].replace(year=2000),
            }
        },
    )
    assert await service.exchange(pairing["code"], "Laptop") is None


@pytest.mark.asyncio
@pytest.mark.integration
async def test_confirmation_is_owner_proof_bound_one_use_expiring_and_renewable(
    disposable_mongo: Any,
) -> None:
    service = RunnerService(
        disposable_mongo, policy=TEST_POLICY, claim_is_current=_current
    )
    pairing = await service.create_pairing("alice")
    attacker = await service.exchange(pairing["code"], "Attacker")
    assert attacker is not None
    assert await service.exchange(pairing["code"], "Actual device") is None
    device_id, proof = attacker["device_id"], attacker["confirmation_challenge"]
    assert not await service.confirm("bob", device_id, proof)
    assert not await service.confirm("alice", device_id, "wrong" * 8)
    assert await service.claim_session(attacker["credential"], "stolen-code") is None
    renewed = await service.create_pairing("alice")
    assert not await service.confirm("alice", device_id, proof)
    assert (await service.catalogue("alice", device_id))["status"] == "revoked"
    real = await service.exchange(renewed["code"], "Actual device")
    assert real is not None
    assert not await service.confirm("alice", real["device_id"], proof)
    assert await service.confirm(
        "alice", real["device_id"], real["confirmation_challenge"]
    )
    assert await service.confirm(
        "alice", real["device_id"], real["confirmation_challenge"]
    )
    assert await service.claim_session(real["credential"], "confirmed")
    await service.revoke("alice", real["device_id"])
    assert not await service.confirm(
        "alice", real["device_id"], real["confirmation_challenge"]
    )
    assert await service.claim_session(real["credential"], "replay") is None
    expired = await service.create_pairing("alice")
    pending = await service.exchange(expired["code"], "Expired")
    assert pending is not None
    await service.pairings.update_one(
        {"_id": "alice"}, {"$set": {"expires_at": datetime(2000, 1, 1, tzinfo=UTC)}}
    )
    assert not await service.confirm(
        "alice", pending["device_id"], pending["confirmation_challenge"]
    )
    assert (await service.pairing_status(pending["credential"]))["status"] == "revoked"


@pytest.mark.asyncio
@pytest.mark.integration
async def test_renewal_during_exchange_cannot_authorize_late_old_device(
    disposable_mongo: Any,
) -> None:
    from types import SimpleNamespace

    service = RunnerService(
        disposable_mongo, policy=TEST_POLICY, claim_is_current=_current
    )
    pairing = await service.create_pairing("alice")
    devices = service.devices
    inserting, proceed = asyncio.Event(), asyncio.Event()

    async def delayed_insert(row):
        inserting.set()
        await proceed.wait()
        await devices.insert_one(row)

    service.devices = SimpleNamespace(
        insert_one=delayed_insert,
        update_one=devices.update_one,
        find_one=devices.find_one,
    )
    exchange = asyncio.create_task(service.exchange(pairing["code"], "Old device"))
    await inserting.wait()
    await service.create_pairing("alice")
    proceed.set()
    old = await exchange
    assert old is not None
    assert not await service.confirm(
        "alice", old["device_id"], old["confirmation_challenge"]
    )
    assert await service.claim_session(old["credential"], "late") is None
    assert (await service.pairing_status(old["credential"]))["status"] == "revoked"


@pytest.mark.asyncio
@pytest.mark.integration
async def test_revoke_during_confirmation_projection_cannot_revive_authority(
    disposable_mongo: Any,
) -> None:
    from types import SimpleNamespace

    service = RunnerService(
        disposable_mongo, policy=TEST_POLICY, claim_is_current=_current
    )
    pairing = await service.create_pairing("alice")
    pending = await service.exchange(pairing["code"], "Device")
    assert pending is not None
    devices = service.devices
    activating, proceed = asyncio.Event(), asyncio.Event()

    async def delayed_activate(query, update):
        if update.get("$set", {}).get("status") == "active":
            activating.set()
            await proceed.wait()
        return await devices.update_one(query, update)

    service.devices = SimpleNamespace(
        update_one=delayed_activate, find_one=devices.find_one
    )
    confirmation = asyncio.create_task(
        service.confirm(
            "alice", pending["device_id"], pending["confirmation_challenge"]
        )
    )
    await activating.wait()
    await service.revoke("alice", pending["device_id"])
    proceed.set()
    assert not await confirmation
    assert await service.claim_session(pending["credential"], "revived") is None
    assert not await service.confirm(
        "alice", pending["device_id"], pending["confirmation_challenge"]
    )


@pytest.mark.asyncio
@pytest.mark.integration
async def test_confirmed_device_limit_is_atomic_and_revocation_frees_grant(
    disposable_mongo: Any,
) -> None:
    policy = RunnerPolicy(max_confirmed_devices=1)
    service = RunnerService(disposable_mongo, policy=policy, claim_is_current=_current)
    first = await _paired(service)
    pairing = await service.create_pairing("alice")
    second = await service.exchange(pairing["code"], "Second")
    assert second is not None
    assert not await service.confirm(
        "alice", second["device_id"], second["confirmation_challenge"]
    )
    assert await service.confirm(
        "alice", first["device_id"], first["confirmation_challenge"]
    )
    await service.revoke("alice", first["device_id"])
    assert await service.confirm(
        "alice", second["device_id"], second["confirmation_challenge"]
    )


@pytest.mark.integration
def test_busy_device_lease_is_retryable_without_stealing_or_replaying() -> None:
    with _socket_harness() as (client, portal, service, database):
        issued = portal.call(_paired, service)
        portal.call(service.claim_session, issued["credential"], "orphaned-session")
        portal.call(
            database.dmw_runner_dispatches.insert_one,
            {
                "_id": "delivered-before-crash",
                "owner_id": "alice",
                "device_id": issued["device_id"],
                "session_id": "orphaned-session",
                "status": "delivered",
                "request": {"provider": "anthropic"},
            },
        )
        with pytest.raises(RunnerSessionBusy):
            portal.call(
                service.claim_session, issued["credential"], "competing-session"
            )
        with client.websocket_connect("/api/runners/connect") as socket:
            socket.send_json(
                {
                    "version": 1,
                    "type": "authenticate",
                    "credential": issued["credential"],
                }
            )
            with pytest.raises(WebSocketDisconnect) as busy:
                socket.receive_json()
            assert busy.value.code == 1013
        device = portal.call(
            database.dmw_runner_devices.find_one, {"_id": issued["device_id"]}
        )
        dispatch = portal.call(
            database.dmw_runner_dispatches.find_one, {"_id": "delivered-before-crash"}
        )
        assert device is not None and dispatch is not None
        assert device["session_id"] == "orphaned-session"
        assert dispatch["status"] == "delivered" and "request" in dispatch
        with client.websocket_connect("/api/runners/connect") as socket:
            socket.send_json(
                {"version": 1, "type": "authenticate", "credential": "x" * 40}
            )
            with pytest.raises(WebSocketDisconnect) as invalid:
                socket.receive_json()
            assert invalid.value.code == 1008
        portal.call(
            database.dmw_runner_devices.update_one,
            {"_id": issued["device_id"]},
            {"$set": {"session_expires_at": datetime(2000, 1, 1)}},
        )
        with client.websocket_connect("/api/runners/connect") as socket:
            socket.send_json(
                {
                    "version": 1,
                    "type": "authenticate",
                    "credential": issued["credential"],
                }
            )
            assert socket.receive_json()["type"] == "connected"
            dispatch = portal.call(
                database.dmw_runner_dispatches.find_one,
                {"_id": "delivered-before-crash"},
            )
            assert dispatch is not None
            assert dispatch["status"] == "uncertain" and "request" not in dispatch


@pytest.mark.integration
def test_websocket_accepts_only_status_and_revocation_closes() -> None:
    with _socket_harness() as (client, portal, service, _database):
        issued = portal.call(_paired, service)
        with client.websocket_connect("/api/runners/connect") as socket:
            socket.send_json(
                {
                    "version": 1,
                    "type": "authenticate",
                    "credential": issued["credential"],
                }
            )
            connected = socket.receive_json()
            assert connected["type"] == "connected"
            assert (
                connected["heartbeat_interval_seconds"]
                == TEST_POLICY.heartbeat_interval_seconds
            )
            socket.send_json(
                {
                    "version": 1,
                    "type": "heartbeat",
                    "reported_providers": [
                        {
                            "provider": "openai",
                            "auth_state": "signed_in",
                            "cli_version": "1.0",
                        },
                    ],
                }
            )
            assert socket.receive_json()["type"] == "heartbeat_ack"
            socket.send_json(
                {
                    "version": 1,
                    "type": "heartbeat",
                    "reported_providers": [
                        {
                            "provider": "anthropic",
                            "installed": True,
                            "auth_state": "signed_in",
                            "auth_mode": "subscription",
                            "capability_state": "ready",
                            "reason_code": "verified_init",
                            "models": [
                                {
                                    "id": f"exact-model-{index:03d}",
                                    "label": "Model " + "x" * 80,
                                }
                                for index in range(100)
                            ],
                        },
                    ],
                }
            )
            assert socket.receive_json()["type"] == "heartbeat_ack"
            item = portal.call(service.list_page, "alice")[0][0]
            assert item["online"] is True and item["ready"] is False
            assert len(item["reported_providers"][0]["models"]) == 100
            portal.call(service.revoke, "alice", issued["device_id"])
            with pytest.raises(WebSocketDisconnect) as error:
                socket.receive_json()
            assert error.value.code == 1008
        with client.websocket_connect("/api/runners/connect") as socket:
            socket.send_json(
                {
                    "version": 1,
                    "type": "authenticate",
                    "credential": issued["credential"],
                }
            )
            with pytest.raises(WebSocketDisconnect):
                socket.receive_json()
        fresh = portal.call(_paired, service)
        with client.websocket_connect("/api/runners/connect") as socket:
            socket.send_json(
                {
                    "version": 1,
                    "type": "authenticate",
                    "credential": fresh["credential"],
                }
            )
            assert socket.receive_json()["type"] == "connected"
            socket.send_json({"version": 1, "type": "execute", "command": "shell"})
            with pytest.raises(WebSocketDisconnect) as error:
                socket.receive_json()
            assert error.value.code == 1008


@pytest.mark.integration
def test_completion_transport_delivers_once_and_rejects_stale_result() -> None:
    policy = RunnerPolicy(
        enabled_completion_providers=frozenset({"openai"}),
        revocation_check_seconds=1,
        dispatch_poll_seconds=0.01,
    )
    current = True

    async def claim_is_current(_context: ExecutionContextLike) -> bool:
        return current

    request = CompletionRequest(
        provider="openai",
        model="exact-test-model",
        connection_mode="local",
        messages=(Message(role="user", content="hello"),),
    )
    response = CompletionResponse(
        message=Message(role="assistant", content="hello back")
    )

    async def wait_uncertain(database: Any, request_id: str, device_id: str) -> None:
        async def settled() -> None:
            while True:
                row = await database.dmw_runner_dispatches.find_one({"_id": request_id})
                device = await database.dmw_runner_devices.find_one({"_id": device_id})
                if row and row["status"] == "uncertain" and "session_id" not in device:
                    return
                await asyncio.sleep(0.01)

        await asyncio.wait_for(settled(), timeout=5)

    with _socket_harness(policy=policy, claim_is_current=claim_is_current) as (
        client,
        portal,
        service,
        database,
    ):
        portal.call(service.ensure_indexes)
        issued = portal.call(_paired, service)
        adapter = RemoteCompletionAdapter(
            service.dispatch, context=Context(), device_id=issued["device_id"]
        )
        with client.websocket_connect("/api/runners/connect") as socket:
            socket.send_json(
                {
                    "version": 1,
                    "type": "authenticate",
                    "credential": issued["credential"],
                }
            )
            assert socket.receive_json()["type"] == "connected"
            socket.send_json(
                {
                    "version": 1,
                    "type": "heartbeat",
                    "reported_providers": [
                        {
                            "provider": "openai",
                            "installed": True,
                            "cli_version": "1.0",
                            "auth_state": "signed_in",
                            "auth_mode": "subscription",
                            "capability_state": "ready",
                            "reason_code": "verified_init",
                            "models": [
                                {"id": "exact-test-model", "label": "Exact test model"}
                            ],
                        },
                    ],
                    "connect_version": "0.9.3",
                }
            )
            assert socket.receive_json()["type"] == "heartbeat_ack"
            projection = portal.call(service.catalogue, "alice", issued["device_id"])
            assert projection["reported_providers"][0]["ready"] is True
            first = portal.start_task_soon(adapter.complete, request, None)
            complete = socket.receive_json()
            assert complete["type"] == "complete"
            assert complete["request"] == request.to_dict()
            assert "claim_token" not in complete and "owner_id" not in complete
            portal.call(
                service.devices.update_one,
                {"_id": issued["device_id"]},
                {"$set": {"connect_version": "0.9.4"}},
            )
            socket.send_json(
                {
                    "version": 1,
                    "type": "result",
                    "request_id": complete["request_id"],
                    "response": response.to_dict(),
                }
            )
            ack = socket.receive_json()
            assert ack == {
                "version": 1,
                "type": "result_ack",
                "request_id": complete["request_id"],
                "accepted": True,
                "duplicate": False,
            }
            recorded = first.result(timeout=5)
            assert recorded.message == response.message
            assert recorded.runner.device_id == issued["device_id"]
            assert recorded.runner.connect_version == "0.9.3"
            socket.send_json(
                {
                    "version": 1,
                    "type": "result",
                    "request_id": complete["request_id"],
                    "response": response.to_dict(),
                }
            )
            assert socket.receive_json()["duplicate"] is True

            second = portal.start_task_soon(adapter.complete, request, None)
            delivered = socket.receive_json()
            assert delivered["type"] == "complete"
            second.cancel()
            with pytest.raises(CancelledError):
                second.result(timeout=5)
            assert socket.receive_json() == {
                "version": 1,
                "type": "cancel",
                "request_id": delivered["request_id"],
            }
            socket.send_json(
                {
                    "version": 1,
                    "type": "result",
                    "request_id": delivered["request_id"],
                    "response": response.to_dict(),
                }
            )
            assert socket.receive_json()["accepted"] is False

            third = portal.start_task_soon(adapter.complete, request, None)
            lost = socket.receive_json()
            assert lost["type"] == "complete"
        portal.call(wait_uncertain, database, lost["request_id"], issued["device_id"])
        with pytest.raises(RemoteOutcomeUnknown):
            third.result(timeout=5)
        stored = portal.call(
            database.dmw_runner_dispatches.find_one, {"_id": lost["request_id"]}
        )
        assert stored["status"] == "uncertain"
        device_state = portal.call(
            database.dmw_runner_devices.find_one, {"_id": issued["device_id"]}
        )
        assert "session_id" not in device_state, device_state
        with client.websocket_connect("/api/runners/connect") as socket:
            socket.send_json(
                {
                    "version": 1,
                    "type": "authenticate",
                    "credential": issued["credential"],
                }
            )
            assert socket.receive_json()["type"] == "connected"
            socket.send_json(
                {
                    "version": 1,
                    "type": "result",
                    "request_id": lost["request_id"],
                    "response": response.to_dict(),
                }
            )
            assert socket.receive_json()["accepted"] is False


@pytest.mark.asyncio
@pytest.mark.integration
async def test_expired_session_revoke_failure_and_stale_claim(
    disposable_mongo: Any,
) -> None:
    active = True

    async def claim_is_current(_context: ExecutionContextLike) -> bool:
        return active

    policy = RunnerPolicy(
        enabled_completion_providers=frozenset({"openai"}), dispatch_poll_seconds=0.01
    )
    service = RunnerService(
        disposable_mongo, policy=policy, claim_is_current=claim_is_current
    )
    await service.ensure_indexes()
    request = CompletionRequest(
        provider="openai",
        model="exact-test-model",
        connection_mode="local",
        messages=(Message(role="user", content="hello"),),
    )
    response = CompletionResponse(message=Message(role="assistant", content="done"))
    observations = [
        {
            "provider": "openai",
            "installed": True,
            "auth_state": "signed_in",
            "auth_mode": "subscription",
            "capability_state": "ready",
            "cli_version": "1.0",
            "reason_code": "verified_init",
            "models": [{"id": "exact-test-model", "label": "Exact test model"}],
        }
    ]
    pairing = await service.create_pairing("alice")
    issued = await service.exchange(pairing["code"], "Laptop")
    assert issued is not None
    assert await service.confirm(
        "alice", issued["device_id"], issued["confirmation_challenge"]
    )
    device_id = issued["device_id"]
    assert await service.claim_session(issued["credential"], "old")
    assert await service.dispatch.touch_session(
        "alice", device_id, "old", observations, connect_version="0.9.3"
    )
    lost_id = await service.dispatch.submit(Context(), device_id, request)
    assert (await service.dispatch.next_delivery("alice", device_id, "old"))[
        "request_id"
    ] == lost_id
    await disposable_mongo.dmw_runner_devices.update_one(
        {"_id": device_id},
        {"$set": {"session_expires_at": datetime(2000, 1, 1)}},
    )
    assert await service.claim_session(issued["credential"], "new")
    # A call delivered before this session's first heartbeat must not inherit
    # the previous installation's distribution version.
    unknown_version_id = await service.dispatch.submit(Context(), device_id, request)
    assert (await service.dispatch.next_delivery("alice", device_id, "new"))[
        "request_id"
    ] == unknown_version_id
    assert await service.dispatch.accept_result(
        "alice", device_id, "new", unknown_version_id, response.to_dict()
    ) == (True, False)
    recorded = await service.dispatch.wait(unknown_version_id)
    assert recorded.runner.device_id == device_id
    assert recorded.runner.connect_version is None
    stored = await disposable_mongo.dmw_runner_dispatches.find_one(
        {"_id": unknown_version_id}
    )
    assert stored["runner"] == {"device_id": device_id}
    assert (await disposable_mongo.dmw_runner_dispatches.find_one({"_id": lost_id}))[
        "status"
    ] == "uncertain"
    assert await service.dispatch.accept_result(
        "alice", device_id, "old", lost_id, response.to_dict()
    ) == (False, False)
    assert await service.dispatch.accept_result(
        "alice", device_id, "new", lost_id, response.to_dict()
    ) == (False, False)

    assert await service.dispatch.touch_session("alice", device_id, "new", observations)
    failed_id = await service.dispatch.submit(Context(), device_id, request)
    assert (await service.dispatch.next_delivery("alice", device_id, "new"))[
        "request_id"
    ] == failed_id
    assert await service.dispatch.accept_failure(
        "alice",
        device_id,
        "new",
        failed_id,
        "provider_failed",
    ) == (True, False)
    assert await service.dispatch.accept_failure(
        "alice",
        device_id,
        "new",
        failed_id,
        "provider_failed",
    ) == (True, True)
    failed = await disposable_mongo.dmw_runner_dispatches.find_one({"_id": failed_id})
    assert (failed["status"], failed["error_code"]) == ("failed", "provider_failed")
    with pytest.raises(RemoteOutcomeUnknown):
        await service.dispatch.wait(failed_id)
    assert (
        await disposable_mongo.dmw_runner_dispatches.find_one({"_id": failed_id})
        == failed
    )

    stale_id = await service.dispatch.submit(Context(), device_id, request)
    active = False
    assert await service.dispatch.next_delivery("alice", device_id, "new") is None
    assert (await disposable_mongo.dmw_runner_dispatches.find_one({"_id": stale_id}))[
        "status"
    ] == "cancelled"
    active = True
    revoked_id = await service.dispatch.submit(Context(), device_id, request)
    assert (await service.dispatch.next_delivery("alice", device_id, "new"))[
        "request_id"
    ] == revoked_id
    assert await service.revoke("alice", device_id)
    assert await service.revoke("alice", device_id)
    assert (await disposable_mongo.dmw_runner_dispatches.find_one({"_id": revoked_id}))[
        "status"
    ] == "cancelled"
    assert await service.dispatch.accept_result(
        "alice", device_id, "new", revoked_id, response.to_dict()
    ) == (False, False)
