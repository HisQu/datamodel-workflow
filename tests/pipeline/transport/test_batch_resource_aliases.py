"""Canonical batch resources and compatibility aliases share one transport."""

from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.errors import ResourceNotFound
from datamodel_workflow.core.usage import UsageSummary
from datamodel_workflow.http_transport.auth_dependencies import get_authorized_user
from datamodel_workflow.routes import thread_batches
from datamodel_workflow.steps.kinds.installed import REGISTRY
from tests.pipeline.fixtures import prepared, source_document
from tests.support.pipeline_transport import PipelineRouteService


class BatchPorts(PipelineRouteService):
    def __init__(self, preview):
        super().__init__()
        self.rows = (
            self.thread.model_copy(
                update={"batch_id": "batch", "recipe_id": "annotation"}
            ),
        )
        self.preview = preview
        self.scopes = []

    async def batches(self, scope, *, branch=None):
        self.scopes.append(scope)
        return (self.rows,) if branch in (None, "main") else ()

    async def batch_members(self, scope, batch_id):
        self.scopes.append(scope)
        if batch_id != "batch":
            raise ResourceNotFound("Batch not found")
        return self.rows

    async def preview_batch(self, scope, command, *, branch, document_ids):
        self.scopes.append(scope)
        self.commands.append(command)
        assert branch == "main" and document_ids == ("doc",)
        return self.preview

    async def start_batch(self, scope, command, *, branch, document_ids, batch_id):
        self.scopes.append(scope)
        self.commands.append(command)
        assert (branch, document_ids, batch_id) == ("main", ("doc",), "batch")
        return self.rows


@pytest.mark.asyncio
async def test_canonical_batch_resources_match_compatibility_aliases(monkeypatch):
    service = BatchPorts(
        (await prepared(REGISTRY, "annotation", (source_document("doc"),)),)
    )
    usage = UsageSummary(
        policy=None,
        policy_version=0,
        reserved_calls=0,
        completed_calls=0,
        pending_calls=0,
        unknown_calls=0,
        guard_tokens=0,
        reported_input_tokens=None,
        reported_output_tokens=None,
        reported_cached_input_tokens=None,
        reported_input_calls=0,
        reported_output_calls=0,
        reported_cached_input_calls=0,
        observed_at=None,
    )
    usage_port = AsyncMock(return_value=usage)
    monkeypatch.setattr(thread_batches, "usage_summary", usage_port)
    branch_port = AsyncMock()

    async def factory():
        return service

    router = thread_batches.create_batch_router(
        project_id="project", service_factory=factory, check_branch=branch_port
    )
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "owner"}
    client = TestClient(app)
    body = {"document_ids": ["doc"], "intent": "Review the source"}
    cases = (
        ("GET", "", None, 200),
        ("GET", "?branch=other", None, 200),
        ("GET", "/batch", None, 200),
        ("GET", "/batch/usage", None, 200),
        ("GET", "/missing", None, 404),
        ("GET", "/missing/usage", None, 404),
        ("POST", "/preview", body, 200),
        ("POST", "", {**body, "batch_id": "batch"}, 202),
    )
    for method, suffix, payload, status in cases:
        canonical = client.request(method, f"/api/batches{suffix}", json=payload)
        legacy = client.request(method, f"/api/thread-batches{suffix}", json=payload)
        assert canonical.status_code == legacy.status_code == status, canonical.text
        assert canonical.json() == legacy.json()
    assert service.commands[0] == service.commands[1]
    assert service.commands[2] == service.commands[3]
    assert all(
        scope == ThreadScope(project_id="project", owner_id="owner")
        for scope in service.scopes
    )
    assert usage_port.await_count == 2
    assert usage_port.call_args.args == (
        service,
        ThreadScope(project_id="project", owner_id="owner"),
        service.rows[0],
        "batch",
    )
    assert all(call.args == ("main",) for call in branch_port.call_args_list)
    for route in router.routes:
        if route.path.startswith("/api/batches"):
            alias = route.path.replace("/api/batches", "/api/thread-batches", 1)
            matching = next(
                item
                for item in router.routes
                if item.path == alias and item.methods == route.methods
            )
            assert matching.endpoint is route.endpoint
            assert matching.response_model == route.response_model
