"""Owner usage projections use the existing ledger and thread/batch authorities."""

from __future__ import annotations

from datamodel_workflow.routes.thread_dependencies import ThreadPreparations
from datamodel_workflow.routes.thread_dependencies import ThreadServices

from datamodel_workflow.connections.usage import UsageReservation
import pytest
from fastapi import FastAPI, Header
from httpx import ASGITransport, AsyncClient
from datamodel_workflow.auth import get_authorized_user
from datamodel_workflow.connections.usage import ConnectionUsageService
from datamodel_workflow.connections.usage_models import UsageContext
from datamodel_workflow.routes.threads import create_thread_router
from tests.support.batches import request

pytest_plugins = ("tests.support.mongo", "tests.support.batches")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_usage_routes_hide_other_owners_and_share_exact_ledger(batch_env):
    env = batch_env
    created = await env.client.post("/api/thread-batches", json=request("metered"))
    assert created.status_code == 202, created.text
    meter = ConnectionUsageService(env.db)
    context = UsageContext(project_id="rg", thread_id="metered_000", batch_id="metered")
    await meter.reserve(
        "alice",
        "device",
        "anthropic",
        UsageReservation(
            reservation_id="attempt", estimated_tokens=5, max_output_tokens=20
        ),
        context=context,
        connection_mode="local",
    )
    await meter.finalize("alice", "device", "attempt", None)
    batch = await env.client.get("/api/thread-batches/metered/usage")
    assert batch.status_code == 200, batch.text
    assert batch.json()["reserved_calls"] == batch.json()["unknown_calls"] == 1
    assert (
        await env.client.get(
            "/api/thread-batches/metered/usage", headers={"x-test-owner": "bob"}
        )
    ).status_code == 404
    assert (
        await env.client.get("/api/thread-batches/missing/usage")
    ).status_code == 404

    async def service():
        return env.service

    async def unused(*args):
        raise AssertionError("usage must not prepare provider work")

    async def branch(value):
        assert value == "review"

    async def authorized(x_test_owner: str = Header(default="alice")):
        return {"_id": x_test_owner}

    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = authorized
    app.include_router(
        create_thread_router(
            project_id="rg",
            services=ThreadServices(service_factory=service, check_branch=branch),
            preparations=ThreadPreparations(annotation=unused),
        )
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        result = await client.get("/api/threads/metered_000/usage")
        assert result.status_code == 200, result.text
        assert result.json() == batch.json()
        assert (
            await client.get(
                "/api/threads/metered_000/usage", headers={"x-test-owner": "bob"}
            )
        ).status_code == 404
        assert (await client.get("/api/threads/missing/usage")).status_code == 404
