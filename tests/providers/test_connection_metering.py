"""The durable meter surrounds actual GTA transport attempts."""

from __future__ import annotations

import asyncio

import pytest
from gta.completion import (
    CompletionRequest,
    CompletionResponse,
    CompletionService,
    Message,
    RateLimitedError,
    RetryPolicy,
    ToolDefinition,
    Usage,
    MockAdapter,
)

from datamodel_workflow.connections.models import CreateConnection
from datamodel_workflow.runtime.connection_secrets import ConnectionKeyring
from datamodel_workflow.runtime.connections import ConnectionService
from datamodel_workflow.runtime.connection_usage import (
    ConnectionUsageService,
    MeteredAdapter,
    UsageLimitExceeded,
    UsagePolicyUpdate,
)

pytest_plugins = ("tests.support.mongo",)


async def _meter(database, *, calls: int | None):
    connection = await ConnectionService(
        database.dmw_api_connections,
        keyring=ConnectionKeyring(active="v1", keys={"v1": b"a" * 32}),
    ).create(
        "alice",
        CreateConnection(
            provider="openai",
            label="Personal",
            api_key="dummy-secret",
        ),
    )
    meter = ConnectionUsageService(database)
    if calls is not None:
        await meter.set_policy(
            "alice",
            connection.id,
            UsagePolicyUpdate(
                max_calls=calls,
                max_estimated_tokens=100000,
                max_output_tokens=20,
                expected_version=0,
            ),
        )
    return meter, connection.id


def _request(*, emulated: bool = False, output: int | None = 20):
    return CompletionRequest(
        provider="openai",
        model="example",
        messages=(Message(role="user", content="Hello"),),
        max_output_tokens=output,
        tools=(
            ToolDefinition(
                name="lookup", description="Lookup", parameters={"type": "object"}
            ),
        )
        if emulated
        else (),
        tool_mode="emulated" if emulated else "native",
    )


@pytest.mark.asyncio
@pytest.mark.integration
async def test_gta_retry_cannot_send_unreserved_second_transport(disposable_mongo):
    meter, connection_id = await _meter(disposable_mongo, calls=1)

    class RetryAdapter:
        calls = 0

        async def complete(self, request, credentials):
            self.calls += 1
            raise RateLimitedError(retry_after=0)

        async def close(self):
            pass

    adapter = RetryAdapter()
    async with CompletionService(
        MeteredAdapter(adapter, meter, "alice", connection_id),
        policy=RetryPolicy(
            max_attempts=2, initial_delay_seconds=0, max_delay_seconds=0
        ),
    ) as service:
        with pytest.raises(UsageLimitExceeded) as failure:
            await service.complete(_request())
        assert failure.value.code == "usage.limit.calls"
    assert adapter.calls == 1
    summary = await meter.summary("alice", connection_id)
    assert (summary.reserved_calls, summary.unknown_calls, summary.pending_calls) == (
        1,
        1,
        0,
    )


@pytest.mark.asyncio
@pytest.mark.integration
async def test_retry_retains_unknown_and_reported_submission_facts(disposable_mongo):
    meter, connection_id = await _meter(disposable_mongo, calls=2)

    class RetryAdapter:
        calls = 0

        async def complete(self, request, credentials):
            self.calls += 1
            if self.calls == 1:
                raise RateLimitedError(retry_after=0)
            return CompletionResponse(
                message=Message(role="assistant", content="done"),
                provider_model="observed",
                request_id="second-response",
            )

        async def close(self):
            pass

    async with CompletionService(
        MeteredAdapter(RetryAdapter(), meter, "alice", connection_id),
        policy=RetryPolicy(
            max_attempts=2, initial_delay_seconds=0, max_delay_seconds=0
        ),
    ) as service:
        await service.complete(_request())
    receipts = (
        await meter.receipts.find({"owner_id": "alice"})
        .sort("created_at", 1)
        .to_list(length=None)
    )
    assert (
        len(receipts) == 2
        and receipts[0]["request_sha256"] == receipts[1]["request_sha256"]
    )
    assert receipts[0]["response_facts"] is None
    assert receipts[1]["response_facts"]["request_id"] == "second-response"
    assert receipts[1]["response_facts"]["provider_model"] == "observed"
    assert all(
        row["state"] == "unknown" for row in receipts
    )  # Missing usage does not erase reported IDs.


@pytest.mark.asyncio
@pytest.mark.integration
async def test_emulated_tool_correction_reserves_each_transport(disposable_mongo):
    meter, connection_id = await _meter(disposable_mongo, calls=2)

    class CorrectionAdapter:
        calls = 0

        async def complete(self, request, credentials):
            self.calls += 1
            text = "```gta-tools\nnot json\n```" if self.calls == 1 else "done"
            return CompletionResponse(
                message=Message(role="assistant", content=text),
                usage=Usage(input_tokens=10, output_tokens=5),
                provider_model="reported-model",
                request_id=f"provider-request-{self.calls}",
            )

        async def close(self):
            pass

    adapter = CorrectionAdapter()
    async with CompletionService(
        MeteredAdapter(adapter, meter, "alice", connection_id),
        policy=RetryPolicy(max_attempts=1),
    ) as service:
        response = await service.complete(_request(emulated=True))
    assert response.message.content == "done"
    assert adapter.calls == 2
    summary = await meter.summary("alice", connection_id)
    assert (summary.reserved_calls, summary.completed_calls, summary.guard_tokens) == (
        2,
        2,
        30,
    )
    assert (summary.reported_input_tokens, summary.reported_output_tokens) == (20, 10)
    receipts = (
        await meter.receipts.find({"owner_id": "alice"})
        .sort("created_at", 1)
        .to_list(length=None)
    )
    assert [row["response_facts"]["request_id"] for row in receipts] == [
        "provider-request-1",
        "provider-request-2",
    ]
    assert {row["response_facts"]["provider_model"] for row in receipts} == {
        "reported-model"
    }
    assert {row["requested_model"] for row in receipts} == {"example"}
    assert len({row["request_sha256"] for row in receipts}) == 2
    assert all(
        "Hello" not in str(row) and "dummy-secret" not in str(row) for row in receipts
    )
    assert not await meter.finalize("alice", connection_id, receipts[0]["_id"], None)
    assert await meter.receipts.find_one({"_id": receipts[0]["_id"]}) == receipts[0]


@pytest.mark.asyncio
@pytest.mark.integration
@pytest.mark.parametrize("output", [20, None])
async def test_cancelled_transport_keeps_unknown_reservation(disposable_mongo, output):
    meter, connection_id = await _meter(disposable_mongo, calls=1)
    if output is None:
        await meter.set_policy(
            "alice",
            connection_id,
            UsagePolicyUpdate(
                max_calls=1,
                max_estimated_tokens=100000,
                max_output_tokens=None,
                expected_version=1,
            ),
        )
    entered = asyncio.Event()

    class WaitingAdapter:
        async def complete(self, request, credentials):
            entered.set()
            await asyncio.Event().wait()

        async def close(self):
            pass

    metered = MeteredAdapter(
        WaitingAdapter(), meter, "alice", connection_id, estimated_output_tokens=20
    )
    task = asyncio.create_task(metered.complete(_request(output=output), None))
    await asyncio.wait_for(entered.wait(), timeout=2)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    summary = await meter.summary("alice", connection_id)
    assert (summary.reserved_calls, summary.unknown_calls, summary.pending_calls) == (
        1,
        1,
        0,
    )


@pytest.mark.asyncio
@pytest.mark.integration
async def test_absent_policy_preserves_unbounded_output_request(disposable_mongo):
    meter, connection_id = await _meter(disposable_mongo, calls=None)

    class Adapter:
        async def complete(self, request, credentials):
            return CompletionResponse(
                message=Message(role="assistant", content="done"),
                usage=Usage(input_tokens=2, output_tokens=1),
            )

        async def close(self):
            pass

    response = await MeteredAdapter(
        Adapter(), meter, "alice", connection_id, estimated_output_tokens=20
    ).complete(
        _request(output=None),
        None,
    )
    assert response.message.content == "done"
    assert (await meter.summary("alice", connection_id)).guard_tokens == 3


@pytest.mark.integration
@pytest.mark.asyncio
async def test_personal_cap_requires_explicit_null_and_adapter_accounts_native_aggregate(
    disposable_mongo,
):
    from datamodel_workflow.core.usage import UsageContext

    meter, connection_id = await _meter(disposable_mongo, calls=1)
    context = UsageContext(project_id="project", thread_id="thread")
    native = MockAdapter(
        [
            CompletionResponse(
                message=Message(role="assistant", content="done"),
                usage=Usage(input_tokens=10, output_tokens=50),
            )
        ]
    )
    adapter = MeteredAdapter(
        native,
        meter,
        "alice",
        connection_id,
        context=context,
        estimated_output_tokens=20,
    )
    with pytest.raises(UsageLimitExceeded) as failure:
        await adapter.complete(_request(output=None), None)
    assert failure.value.code == "usage.limit.output_cap_required"
    assert native.requests == [] and await meter.receipts.count_documents({}) == 0
    await meter.set_policy(
        "alice",
        connection_id,
        UsagePolicyUpdate(
            max_calls=1,
            max_estimated_tokens=1000,
            max_output_tokens=None,
            expected_version=1,
        ),
    )
    await adapter.complete(_request(output=None), None)
    assert len(native.requests) == 1 and native.requests[0].max_output_tokens is None
    personal = await meter.summary("alice", connection_id)
    assert (
        personal.reserved_calls,
        personal.guard_tokens,
        personal.reported_output_tokens,
    ) == (1, 60, 50)
    with pytest.raises(UsageLimitExceeded) as failure:
        await adapter.complete(_request(output=None), None)
    assert failure.value.code == "usage.limit.calls"
    assert len(native.requests) == 1
