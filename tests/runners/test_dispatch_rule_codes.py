"""Runner transport guards preserve local billing and bounded caller payloads."""

from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from gta.completion import CompletionRequest, CompletionResponse, Credentials, Message

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.runners.config import RunnerPolicy
from datamodel_workflow.runtime.runner_dispatch import (
    DispatchStore,
    RemoteCompletionAdapter,
)


class Collection:
    def __init__(self, device):
        self.device = device
        self.inserted = []

    async def find_one(self, _query):
        return self.device

    async def insert_one(self, row):
        self.inserted.append(row)


def transport():
    device = {
        "status": "active",
        "last_seen_at": datetime.now(UTC),
        "reported_providers": [
            {
                "provider": "openai",
                "auth_state": "signed_in",
                "capability_state": "ready",
                "models": [{"id": "fixture"}],
            }
        ],
    }
    devices, dispatches = Collection(device), Collection(None)

    async def current(_context):
        return True

    store = DispatchStore(
        {
            "dmw_runner_devices": devices,
            "dmw_runner_dispatches": dispatches,
            "dmw_runner_pairings": Collection(
                {"confirmed_devices": {"device": "proof"}}
            ),
        },
        policy=RunnerPolicy(
            enabled_completion_providers=frozenset({"openai"}),
            max_completion_frame_bytes=1000,
        ),
        claim_is_current=current,
    )
    context = SimpleNamespace(
        owner_id="alice", thread_id="thread", attempt_id="attempt", claim_token="claim"
    )
    request = CompletionRequest(
        provider="openai",
        model="fixture",
        connection_mode="local",
        messages=(Message(role="user", content="exact"),),
    )
    return store, context, request, dispatches


@pytest.mark.asyncio
async def test_dispatch_rejects_nonlocal_internal_route_and_accepts_local():
    store, context, request, dispatches = transport()
    with pytest.raises(IntegrityViolation) as failure:
        await store.submit(
            context,
            "device",
            CompletionRequest.model_validate(
                {**request.model_dump(), "connection_mode": "api"}
            ),
        )
    assert failure.value.code == "integrity_violation"
    assert dispatches.inserted == []
    request_id = await store.submit(context, "device", request)
    assert dispatches.inserted[0]["_id"] == request_id
    assert dispatches.inserted[0]["request"] == request.to_dict()


@pytest.mark.asyncio
async def test_dispatch_rejects_oversized_frame_and_accepts_same_bounded_request():
    store, context, request, dispatches = transport()
    oversized = CompletionRequest(
        provider=request.provider,
        model=request.model,
        connection_mode="local",
        messages=(Message(role="user", content="x" * 2000),),
    )
    with pytest.raises(InvalidRequest) as failure:
        await store.submit(context, "device", oversized)
    assert failure.value.code == "runner.request.frame_limit"
    assert dispatches.inserted == []
    await store.submit(context, "device", request)
    assert len(dispatches.inserted) == 1


@pytest.mark.asyncio
async def test_local_adapter_rejects_internal_api_credentials_and_accepts_none(
    monkeypatch,
):
    store, context, request, dispatches = transport()
    expected = CompletionResponse(message=Message(role="assistant", content="result"))

    async def completed(_request_id):
        return expected

    monkeypatch.setattr(store, "wait", completed)
    adapter = RemoteCompletionAdapter(store, context=context, device_id="device")
    with pytest.raises(IntegrityViolation) as failure:
        await adapter.complete(request, Credentials(api_key="fixture"))
    assert failure.value.code == "integrity_violation"
    assert dispatches.inserted == []
    assert await adapter.complete(request, None) is expected
    assert len(dispatches.inserted) == 1
