"""The durable meter surrounds actual GTA transport attempts."""

from __future__ import annotations

import asyncio

import pytest
from gta.completion import (
    CompletionRequest, CompletionResponse, CompletionService, Message,
    RateLimitedError, RetryPolicy, ToolDefinition, Usage,
)

from src.datamodel_workflow.connections.models import CreateConnection
from src.datamodel_workflow.connections.secrets import ConnectionKeyring
from src.datamodel_workflow.connections.service import ConnectionService
from src.datamodel_workflow.connections.usage import (
    ConnectionUsageService, MeteredAdapter, UsageLimitExceeded,
    UsagePolicyUpdate,
)

pytest_plugins = ("tests.support.mongo",)


async def _meter(database, *, calls: int | None):
    connection = await ConnectionService(
        database.dmw_api_connections,
        keyring=ConnectionKeyring(active="v1", keys={"v1": b"a" * 32}),
    ).create("alice", CreateConnection(
        provider="openai", label="Personal", api_key="dummy-secret",
    ))
    meter = ConnectionUsageService(database)
    if calls is not None:
        await meter.set_policy("alice", connection.id, UsagePolicyUpdate(
            max_calls=calls, max_estimated_tokens=100000,
            max_output_tokens=20, expected_version=0,
        ))
    return meter, connection.id


def _request(*, emulated: bool = False, output: int | None = 20):
    return CompletionRequest(
        provider="openai", model="example",
        messages=(Message(role="user", content="Hello"),),
        max_output_tokens=output,
        tools=(ToolDefinition(name="lookup", description="Lookup", parameters={"type": "object"}),)
        if emulated else (),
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
        policy=RetryPolicy(max_attempts=2, initial_delay_seconds=0, max_delay_seconds=0),
    ) as service:
        with pytest.raises(UsageLimitExceeded):
            await service.complete(_request())
    assert adapter.calls == 1
    summary = await meter.summary("alice", connection_id)
    assert (summary.reserved_calls, summary.unknown_calls, summary.pending_calls) == (1, 1, 0)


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
    assert (summary.reserved_calls, summary.completed_calls, summary.guard_tokens) == (2, 2, 30)
    assert (summary.reported_input_tokens, summary.reported_output_tokens) == (20, 10)


@pytest.mark.asyncio
@pytest.mark.integration
async def test_cancelled_transport_keeps_unknown_reservation(disposable_mongo):
    meter, connection_id = await _meter(disposable_mongo, calls=1)
    entered = asyncio.Event()

    class WaitingAdapter:
        async def complete(self, request, credentials):
            entered.set()
            await asyncio.Event().wait()

        async def close(self):
            pass

    metered = MeteredAdapter(WaitingAdapter(), meter, "alice", connection_id)
    task = asyncio.create_task(metered.complete(_request(), None))
    await asyncio.wait_for(entered.wait(), timeout=2)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    summary = await meter.summary("alice", connection_id)
    assert (summary.reserved_calls, summary.unknown_calls, summary.pending_calls) == (1, 1, 0)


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

    response = await MeteredAdapter(Adapter(), meter, "alice", connection_id).complete(
        _request(output=None), None,
    )
    assert response.message.content == "done"
    assert (await meter.summary("alice", connection_id)).guard_tokens == 3
