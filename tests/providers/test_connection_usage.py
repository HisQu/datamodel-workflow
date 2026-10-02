"""Real Mongo transactions guard owner-scoped personal connection usage."""

from __future__ import annotations

from datamodel_workflow.connections.usage_policy import (
    UsageLimitExceeded,
    UsagePolicyConflict,
    UsageReservation,
)


import asyncio

import pytest
from fastapi import FastAPI
from gta.completion import (
    CompletionRequest,
    Message,
    Usage,
)
from httpx import ASGITransport, AsyncClient

from datamodel_workflow.http_transport.auth_dependencies import get_authorized_user
from datamodel_workflow.connections.models import (
    ConnectionUnavailable,
    CreateConnection,
)
from datamodel_workflow.runtime.connection_secrets import ConnectionKeyring
from datamodel_workflow.runtime.connections import ConnectionService
from datamodel_workflow.runtime.connection_usage import (
    ConnectionUsageService,
    MeteredAdapter,
    UsagePolicyUpdate,
)
from datamodel_workflow.routes.connections import create_connections_router

pytest_plugins = ("tests.support.mongo",)


async def _connection(database):
    service = ConnectionService(
        database.dmw_api_connections,
        keyring=ConnectionKeyring(active="v1", keys={"v1": b"a" * 32}),
    )
    connection = await service.create(
        "alice",
        CreateConnection(
            provider="openai",
            label="Personal",
            api_key="dummy-secret",
        ),
    )
    usage = ConnectionUsageService(database)
    await usage.ensure_indexes()
    return service, usage, connection.id


@pytest.mark.asyncio
@pytest.mark.integration
async def test_policy_reservations_are_atomic_owner_scoped_and_replay_safe(
    disposable_mongo,
):
    service, usage, connection_id = await _connection(disposable_mongo)
    policy = await usage.set_policy(
        "alice",
        connection_id,
        UsagePolicyUpdate(
            max_calls=1,
            max_estimated_tokens=100,
            max_output_tokens=20,
            expected_version=0,
        ),
    )
    assert policy.policy_version == 1
    results = await asyncio.gather(
        usage.reserve(
            "alice",
            connection_id,
            "openai",
            UsageReservation(
                reservation_id="attempt-1", estimated_tokens=50, max_output_tokens=20
            ),
        ),
        usage.reserve(
            "alice",
            connection_id,
            "openai",
            UsageReservation(
                reservation_id="attempt-2", estimated_tokens=50, max_output_tokens=20
            ),
        ),
        return_exceptions=True,
    )
    assert sum(result is None for result in results) == 1
    assert sum(isinstance(result, UsageLimitExceeded) for result in results) == 1
    winner = "attempt-1" if results[0] is None else "attempt-2"
    before_replay = (await usage.summary("alice", connection_id)).model_dump()
    with pytest.raises(UsageLimitExceeded) as replay:
        await usage.reserve(
            "alice",
            connection_id,
            "openai",
            UsageReservation(
                reservation_id=winner, estimated_tokens=50, max_output_tokens=20
            ),
        )
    assert replay.value.code == "usage.reservation.replayed"
    assert (await usage.summary("alice", connection_id)).model_dump() == before_replay
    assert await usage.receipts.count_documents({}) == 1
    receipt = await usage.receipts.find_one({"_id": winner})
    assert (receipt["owner_id"], receipt["connection_id"], receipt["state"]) == (
        "alice",
        connection_id,
        "pending",
    )
    assert (
        next(
            result.code for result in results if isinstance(result, UsageLimitExceeded)
        )
        == "usage.limit.calls"
    )
    with pytest.raises(ConnectionUnavailable) as failure:
        await usage.summary("bob", connection_id)
    assert failure.value.code == "connection.unavailable"
    with pytest.raises(ConnectionUnavailable) as failure:
        await usage.reserve(
            "bob",
            connection_id,
            "openai",
            UsageReservation(
                reservation_id="bob-attempt", estimated_tokens=1, max_output_tokens=1
            ),
        )
    assert failure.value.code == "connection.unavailable"
    summary = await usage.summary("alice", connection_id)
    assert (summary.reserved_calls, summary.pending_calls, summary.guard_tokens) == (
        1,
        1,
        70,
    )
    assert summary.reported_input_tokens is None
    assert summary.provider_quota_remaining is None and summary.provider_cost is None
    assert await usage.finalize(
        "alice",
        connection_id,
        winner,
        Usage(
            input_tokens=12,
            output_tokens=8,
            cached_input_tokens=2,
        ),
    )
    assert not await usage.finalize("alice", connection_id, winner, Usage())
    summary = await usage.summary("alice", connection_id)
    assert (summary.pending_calls, summary.completed_calls, summary.guard_tokens) == (
        0,
        1,
        20,
    )
    assert (
        summary.reported_input_tokens,
        summary.reported_output_tokens,
        summary.reported_cached_input_tokens,
    ) == (12, 8, 2)
    assert await service.revoke("alice", connection_id)
    assert (await usage.summary("alice", connection_id)).policy_version == 1
    with pytest.raises(ConnectionUnavailable) as failure:
        await usage.reserve(
            "alice",
            connection_id,
            "openai",
            UsageReservation(
                reservation_id="after-revoke", estimated_tokens=1, max_output_tokens=1
            ),
        )
    assert failure.value.code == "connection.unavailable"


@pytest.mark.asyncio
@pytest.mark.integration
async def test_unknown_usage_keeps_guard_and_policy_update_preserves_counters(
    disposable_mongo,
):
    _, usage, connection_id = await _connection(disposable_mongo)
    # No policy preserves existing personal-key dispatch, with metering still active.
    await usage.reserve(
        "alice",
        connection_id,
        "openai",
        UsageReservation(
            reservation_id="unknown-1", estimated_tokens=70, max_output_tokens=20
        ),
    )
    assert await usage.finalize(
        "alice",
        connection_id,
        "unknown-1",
        Usage(
            input_tokens=13,
        ),
    )
    summary = await usage.summary("alice", connection_id)
    assert summary.policy is None
    assert (summary.guard_tokens, summary.unknown_calls) == (90, 1)
    assert summary.reported_input_tokens == 13
    assert summary.reported_output_tokens is None
    with pytest.raises(UsagePolicyConflict) as below_charged:
        await usage.set_policy(
            "alice",
            connection_id,
            UsagePolicyUpdate(
                max_calls=1,
                max_estimated_tokens=80,
                max_output_tokens=20,
                expected_version=0,
            ),
        )
    assert below_charged.value.code == "usage.policy.below_charged"
    summary = await usage.set_policy(
        "alice",
        connection_id,
        UsagePolicyUpdate(
            max_calls=2,
            max_estimated_tokens=100,
            max_output_tokens=20,
            expected_version=0,
        ),
    )
    assert (summary.policy_version, summary.guard_tokens) == (1, 90)
    with pytest.raises(UsagePolicyConflict) as stale:
        await usage.set_policy(
            "alice",
            connection_id,
            UsagePolicyUpdate(
                max_calls=2,
                max_estimated_tokens=100,
                max_output_tokens=20,
                expected_version=0,
            ),
        )
    assert stale.value.code == "usage.policy.stale"
    with pytest.raises(UsageLimitExceeded) as failure:
        await usage.reserve(
            "alice",
            connection_id,
            "openai",
            UsageReservation(
                reservation_id="too-large", estimated_tokens=1, max_output_tokens=20
            ),
        )
    assert failure.value.code == "usage.limit.tokens"


@pytest.mark.asyncio
@pytest.mark.integration
async def test_metered_adapter_reserves_before_transport_and_keeps_failed_attempt(
    disposable_mongo,
):
    _, usage, connection_id = await _connection(disposable_mongo)
    await usage.set_policy(
        "alice",
        connection_id,
        UsagePolicyUpdate(
            max_calls=1,
            max_estimated_tokens=10000,
            max_output_tokens=10,
            expected_version=0,
        ),
    )

    failure = RuntimeError("transport failed")

    class FailingAdapter:
        calls = 0

        async def complete(self, request, credentials):
            self.calls += 1
            raise failure

        async def close(self):
            pass

    adapter = FailingAdapter()
    metered = MeteredAdapter(adapter, usage, "alice", connection_id)
    request = CompletionRequest(
        provider="openai",
        model="example",
        messages=(Message(role="user", content="Hi"),),
        max_output_tokens=10,
    )
    with pytest.raises(RuntimeError) as rejected:
        await metered.complete(request, None)
    assert rejected.value is failure
    assert adapter.calls == 1
    summary = await usage.summary("alice", connection_id)
    assert (summary.completed_calls, summary.unknown_calls, summary.pending_calls) == (
        1,
        1,
        0,
    )
    with pytest.raises(UsageLimitExceeded) as failure:
        await metered.complete(request, None)
    assert failure.value.code == "usage.limit.calls"
    assert adapter.calls == 1


@pytest.mark.asyncio
@pytest.mark.integration
async def test_usage_routes_are_owner_only_and_revoked_usage_stays_readable(
    disposable_mongo,
):
    service, _, connection_id = await _connection(disposable_mongo)
    app = FastAPI()

    async def collection_factory():
        return disposable_mongo.dmw_api_connections

    app.include_router(create_connections_router(collection_factory))
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "bob"}
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        url = f"/api/connections/{connection_id}/usage"
        masked = await client.get(url)
        missing = await client.get("/api/connections/missing/usage")
        assert masked.status_code == missing.status_code == 404
        assert masked.json() == missing.json() == {"detail": "Connection not found"}
        assert (
            await client.put(
                url + "-policy",
                json={
                    "expected_version": 0,
                    "max_calls": 2,
                    "max_estimated_tokens": 1000,
                    "max_output_tokens": 20,
                },
            )
        ).status_code == 404
        app.dependency_overrides[get_authorized_user] = lambda: {"_id": "alice"}
        first = await client.get(url)
        assert first.status_code == 200
        assert first.json()["policy"] is None
        assert first.json()["reported_input_tokens"] is None
        updated = await client.put(
            url + "-policy",
            json={
                "expected_version": 0,
                "max_calls": 2,
                "max_estimated_tokens": 1000,
                "max_output_tokens": 20,
            },
        )
        assert updated.status_code == 200
        assert updated.json()["policy_version"] == 1
        stale = await client.put(
            url + "-policy",
            json={
                "expected_version": 0,
                "max_calls": 2,
                "max_estimated_tokens": 1000,
                "max_output_tokens": 20,
            },
        )
        assert stale.status_code == 409
        assert stale.json() == {
            "detail": {"code": "usage.policy.stale", "message": "usage_policy_changed"}
        }
        assert await service.revoke("alice", connection_id)
        assert (await client.get(url)).status_code == 200
        revoked = await client.put(
            url + "-policy",
            json={
                "expected_version": 1,
                "max_calls": 3,
                "max_estimated_tokens": 1000,
                "max_output_tokens": 20,
            },
        )
        assert revoked.status_code == 404
        assert revoked.json() == masked.json()
