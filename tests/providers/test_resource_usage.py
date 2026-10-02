"""Atomic shared resource allowance across actual personal/instance/local attempts."""

from __future__ import annotations

from datamodel_workflow.connections.usage_policy import (
    build_resource_scopes,
    UsageLimitExceeded,
    initial_usage,
    UsageReservation,
)


import asyncio
import pytest
from gta.completion import CompletionRequest, CompletionResponse, Message, Usage
from datamodel_workflow.connections.models import CreateConnection
from datamodel_workflow.core.errors import IntegrityViolation
from datamodel_workflow.runtime.connection_secrets import ConnectionKeyring
from datamodel_workflow.runtime.connections import ConnectionService
from datamodel_workflow.runtime.connection_usage import (
    ConnectionUsageService,
    MeteredAdapter,
)
from datamodel_workflow.core.usage import (
    ResourceUsagePolicy,
    UsageContext,
    UsagePolicy,
)

pytest_plugins = ("tests.support.mongo",)


def allowance(calls):
    return UsagePolicy(
        max_calls=calls, max_estimated_tokens=100000, max_output_tokens=20
    )


async def personal(database, owner):
    return (
        await ConnectionService(
            database.dmw_api_connections,
            keyring=ConnectionKeyring(active="v1", keys={"v1": b"a" * 32}),
        ).create(
            owner,
            CreateConnection(provider="openai", label="Personal", api_key="dummy"),
        )
    ).id


def request(mode="api"):
    return CompletionRequest(
        provider="openai",
        model="fixture",
        connection_mode=mode,
        messages=(Message(role="user", content="Hello"),),
        max_output_tokens=20,
    )


@pytest.mark.asyncio
@pytest.mark.integration
async def test_concurrent_mixed_connections_share_one_atomic_project_allowance(
    disposable_mongo,
):
    meter = ConnectionUsageService(
        disposable_mongo, resource_policy=ResourceUsagePolicy(project=allowance(1))
    )
    ids = [await personal(disposable_mongo, owner) for owner in ("alice", "bob")]
    sent = []

    class Adapter:
        async def complete(self, req, credentials):
            sent.append(req.connection_mode)
            return CompletionResponse(
                message=Message(role="assistant", content="ok"),
                usage=Usage(input_tokens=10, output_tokens=5),
            )

        async def close(self):
            pass

    choices = [
        ("alice", ids[0], "api"),
        ("bob", ids[1], "api"),
        ("charlie", "device", "local"),
        ("dave", "installation", "api"),
    ]
    results = await asyncio.gather(
        *[
            MeteredAdapter(
                Adapter(),
                meter,
                owner,
                identity,
                context=UsageContext(project_id="project", thread_id="thread-" + owner),
            ).complete(request(mode), None)
            for owner, identity, mode in choices
        ],
        return_exceptions=True,
    )
    assert sum(isinstance(result, CompletionResponse) for result in results) == 1
    assert sum(isinstance(result, UsageLimitExceeded) for result in results) == 3
    assert len(sent) == 1
    project_scope = build_resource_scopes(
        "alice", UsageContext(project_id="project", thread_id="x")
    )[0]
    summary = await meter.resource_summary(project_scope)
    assert (summary.reserved_calls, summary.completed_calls, summary.pending_calls) == (
        1,
        1,
        0,
    )
    assert (
        summary.reported_input_tokens,
        summary.reported_output_tokens,
        summary.guard_tokens,
    ) == (10, 5, 15)
    assert await disposable_mongo.dmw_api_connection_usage.count_documents({}) == 1


@pytest.mark.asyncio
@pytest.mark.integration
async def test_batch_allowance_covers_children_and_finalize_is_idempotent(
    disposable_mongo,
):
    meter = ConnectionUsageService(
        disposable_mongo, resource_policy=ResourceUsagePolicy(batch=allowance(1))
    )
    contexts = [
        UsageContext(
            project_id="project", thread_id="child-" + str(index), batch_id="batch"
        )
        for index in range(2)
    ]
    await meter.reserve(
        "alice",
        "device",
        "openai",
        UsageReservation(
            reservation_id="first", estimated_tokens=10, max_output_tokens=20
        ),
        context=contexts[0],
        connection_mode="local",
    )
    with pytest.raises(UsageLimitExceeded) as failure:
        await meter.reserve(
            "alice",
            "installation",
            "openai",
            UsageReservation(
                reservation_id="second", estimated_tokens=10, max_output_tokens=20
            ),
            context=contexts[1],
        )
    assert failure.value.code == "usage.limit.calls"
    assert await meter.finalize("alice", "device", "first", None)
    assert not await meter.finalize(
        "alice", "device", "first", Usage(input_tokens=1, output_tokens=1)
    )
    scopes = build_resource_scopes("alice", contexts[0])
    for scope in scopes:
        summary = await meter.resource_summary(scope)
        assert (
            summary.reserved_calls,
            summary.unknown_calls,
            summary.pending_calls,
            summary.guard_tokens,
        ) == (1, 1, 0, 30)
    denied_thread = build_resource_scopes("alice", contexts[1])[1]
    assert (await meter.resource_summary(denied_thread)).reserved_calls == 0


@pytest.mark.asyncio
@pytest.mark.integration
async def test_cancelled_transport_remains_charged_across_resource_scopes(
    disposable_mongo,
):
    meter = ConnectionUsageService(
        disposable_mongo, resource_policy=ResourceUsagePolicy(project=allowance(1))
    )
    context = UsageContext(project_id="project", thread_id="thread", batch_id="batch")
    started = asyncio.Event()

    class Adapter:
        calls = 0

        async def complete(self, req, credentials):
            self.calls += 1
            started.set()
            await asyncio.Event().wait()

        async def close(self):
            pass

    adapter = Adapter()
    metered = MeteredAdapter(adapter, meter, "alice", "device", context=context)
    pending = asyncio.create_task(metered.complete(request("local"), None))
    await asyncio.wait_for(started.wait(), 2)
    pending.cancel()
    with pytest.raises(asyncio.CancelledError):
        await pending
    with pytest.raises(UsageLimitExceeded) as failure:
        await metered.complete(request("local"), None)
    assert failure.value.code == "usage.limit.calls"
    assert adapter.calls == 1
    for scope in build_resource_scopes("alice", context):
        summary = await meter.resource_summary(scope)
        assert (
            summary.reserved_calls,
            summary.unknown_calls,
            summary.pending_calls,
        ) == (1, 1, 0)
        assert summary.guard_tokens > 0


@pytest.mark.asyncio
@pytest.mark.integration
async def test_unmigrated_batch_cannot_bypass_configured_batch_allowance(
    disposable_mongo,
):
    meter = ConnectionUsageService(
        disposable_mongo, resource_policy=ResourceUsagePolicy(batch=allowance(1))
    )
    context = UsageContext(project_id="project", thread_id="old-child", batch_work=True)
    with pytest.raises(IntegrityViolation) as failure:
        await meter.reserve(
            "alice",
            "device",
            "openai",
            UsageReservation(
                reservation_id="unmigrated", estimated_tokens=10, max_output_tokens=20
            ),
            context=context,
            connection_mode="local",
        )
    assert failure.value.code == "integrity_violation"
    assert await disposable_mongo.dmw_api_connection_usage.count_documents({}) == 0


@pytest.mark.asyncio
@pytest.mark.integration
async def test_missing_context_cannot_bypass_limits_and_summary_uses_current_policy(
    disposable_mongo,
):
    connection = await personal(disposable_mongo, "alice")
    meter = ConnectionUsageService(
        disposable_mongo, resource_policy=ResourceUsagePolicy(project=allowance(2))
    )
    with pytest.raises(IntegrityViolation) as failure:
        await meter.reserve(
            "alice",
            connection,
            "openai",
            UsageReservation(
                reservation_id="missing", estimated_tokens=10, max_output_tokens=20
            ),
        )
    assert failure.value.code == "integrity_violation"
    context = UsageContext(project_id="project", thread_id="thread")
    await meter.reserve(
        "alice",
        connection,
        "openai",
        UsageReservation(
            reservation_id="first", estimated_tokens=10, max_output_tokens=20
        ),
        context=context,
    )
    await meter.finalize(
        "alice", connection, "first", Usage(input_tokens=10, output_tokens=5)
    )
    stricter = ConnectionUsageService(
        disposable_mongo, resource_policy=ResourceUsagePolicy(project=allowance(1))
    )
    scope = build_resource_scopes("alice", context)[0]
    summary = await stricter.resource_summary(scope)
    assert summary.policy.max_calls == 1 and summary.reserved_calls == 1
    with pytest.raises(UsageLimitExceeded) as failure:
        await stricter.reserve(
            "alice",
            connection,
            "openai",
            UsageReservation(
                reservation_id="second", estimated_tokens=10, max_output_tokens=20
            ),
            context=context,
        )
    assert failure.value.code == "usage.limit.calls"
    assert (await meter.summary("alice", connection)).reserved_calls == 1


@pytest.mark.asyncio
@pytest.mark.integration
@pytest.mark.parametrize("missing_bucket", ["connection", "resource"])
async def test_vanished_charged_bucket_is_integrity_failure_and_rolls_back_finalization(
    disposable_mongo, missing_bucket
):
    connection = await personal(disposable_mongo, "alice")
    meter = ConnectionUsageService(disposable_mongo)
    context = UsageContext(project_id="project", thread_id="thread")
    await meter.reserve(
        "alice",
        connection,
        "openai",
        UsageReservation(
            reservation_id="charged",
            estimated_tokens=10,
            max_output_tokens=20,
        ),
        context=context,
    )
    scopes = build_resource_scopes("alice", context)
    if missing_bucket == "connection":
        await meter.connections.delete_one({"_id": connection})
    else:
        await meter.resources.delete_one(scopes[1])
    with pytest.raises(IntegrityViolation) as failure:
        await meter.finalize(
            "alice", connection, "charged", Usage(input_tokens=1, output_tokens=1)
        )
    assert failure.value.code == "integrity_violation"
    receipt = await meter.receipts.find_one({"_id": "charged"})
    assert receipt["state"] == "pending"
    project = await meter.resource_summary(scopes[0])
    assert (project.pending_calls, project.completed_calls, project.guard_tokens) == (
        1,
        0,
        30,
    )


@pytest.mark.asyncio
@pytest.mark.integration
async def test_missing_authoritative_bucket_after_bootstrap_fails_closed(
    disposable_mongo, monkeypatch
):
    meter = ConnectionUsageService(disposable_mongo)

    async def missing(*args, **kwargs):
        return None

    monkeypatch.setattr(meter.resources, "find_one", missing)
    with pytest.raises(IntegrityViolation) as failure:
        await meter.reserve(
            "alice",
            "device",
            "openai",
            UsageReservation(
                reservation_id="missing-bucket",
                estimated_tokens=0,
                max_output_tokens=1,
            ),
            context=UsageContext(project_id="project", thread_id="thread"),
            connection_mode="local",
        )
    assert failure.value.code == "integrity_violation"
    assert await meter.receipts.count_documents({}) == 0


@pytest.mark.asyncio
@pytest.mark.integration
async def test_bootstrap_preserves_corrupt_scope_and_cannot_grant_reservation(
    disposable_mongo,
):
    meter = ConnectionUsageService(disposable_mongo)
    context = UsageContext(project_id="project", thread_id="thread")
    scope = build_resource_scopes("alice", context)[0]
    corrupt = {**scope, "project_id": "different-project", "usage": initial_usage()}
    await meter.resources.insert_one(corrupt)
    with pytest.raises(IntegrityViolation) as failure:
        await meter.reserve(
            "alice",
            "device",
            "openai",
            UsageReservation(
                reservation_id="corrupt-scope",
                estimated_tokens=0,
                max_output_tokens=1,
            ),
            context=context,
            connection_mode="local",
        )
    assert failure.value.code == "integrity_violation"
    assert await meter.resources.find_one({"_id": scope["_id"]}) == corrupt
    assert await meter.receipts.count_documents({}) == 0
