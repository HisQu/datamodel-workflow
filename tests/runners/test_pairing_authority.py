"""Pairing authorization never trusts a redeeming device or its status projection."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from gta.completion import CompletionRequest, Message

from datamodel_workflow.runners.config import RunnerPolicy
from datamodel_workflow.runtime.runner_dispatch import DispatchStore, RunnerNotReady
from datamodel_workflow.runtime.runner_service import RunnerService, _digest


@pytest.mark.asyncio
async def test_unconfirmed_device_cannot_claim_report_or_receive_private_work():
    # A stale active projection still has no owner-confirmed authority grant.
    devices = SimpleNamespace(
        find_one=AsyncMock(
            return_value={
                "_id": "device",
                "owner_id": "alice",
                "status": "active",
            }
        ),
        find_one_and_update=AsyncMock(),
        update_one=AsyncMock(),
        count_documents=AsyncMock(),
    )
    authority = SimpleNamespace(find_one=AsyncMock(return_value=None))
    requests = SimpleNamespace(insert_one=AsyncMock())
    dispatch = DispatchStore(
        {
            "dmw_runner_devices": devices,
            "dmw_runner_pairings": authority,
            "dmw_runner_dispatches": requests,
        },
        policy=RunnerPolicy(),
        claim_is_current=AsyncMock(return_value=True),
    )
    assert (
        await dispatch.claim_session("stolen-code-credential-hash", "session") is None
    )
    assert not await dispatch.touch_session("alice", "device", "session", [])
    assert not await dispatch.session_active("alice", "device", "session")
    assert await dispatch.next_delivery("alice", "device", "session") is None
    context = SimpleNamespace(
        owner_id="alice", thread_id="thread", attempt_id="attempt", claim_token="claim"
    )
    with pytest.raises(RunnerNotReady):
        await dispatch.submit(
            context,
            "device",
            CompletionRequest(
                provider="openai",
                model="fixture",
                connection_mode="local",
                messages=(Message(role="user", content="victim corpus"),),
            ),
        )
    devices.find_one_and_update.assert_not_awaited()
    devices.update_one.assert_not_awaited()
    requests.insert_one.assert_not_awaited()


@pytest.mark.asyncio
async def test_confirmation_requires_exact_challenge_and_atomic_live_owner_grant():
    device = {
        "_id": "device",
        "owner_id": "alice",
        "status": "pending_confirmation",
        "challenge_hash": _digest("exact-device-proof"),
        "pairing_attempt_id": "attempt",
    }
    devices = SimpleNamespace(
        find_one=AsyncMock(return_value=device), update_one=AsyncMock()
    )
    authority = SimpleNamespace(
        find_one_and_update=AsyncMock(return_value=None),
        find_one=AsyncMock(return_value=None),
    )
    service = RunnerService(
        {
            "dmw_runner_devices": devices,
            "dmw_runner_pairings": authority,
            "dmw_runner_dispatches": SimpleNamespace(),
        },
        policy=RunnerPolicy(),
        claim_is_current=AsyncMock(return_value=True),
    )
    assert not await service.confirm("alice", "device", "wrong-proof")
    authority.find_one_and_update.assert_not_awaited()
    assert not await service.confirm("alice", "device", "exact-device-proof")
    query = authority.find_one_and_update.call_args.args[0]
    assert query["_id"] == "alice" and query["device_id"] == "device"
    assert query["attempt_id"] == "attempt"
    assert query["challenge_hash"] == _digest("exact-device-proof")
    assert "$gt" in query["expires_at"]
    devices.update_one.assert_not_awaited()
