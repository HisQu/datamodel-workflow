"""Catalogue callback errors retain the shared thread error classification."""

from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pymongo.errors import PyMongoError

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)
from datamodel_workflow.datamodel_snapshots.content_cache import SnapshotIntegrityError
from datamodel_workflow.routes.thread_modelling import create_modelling_router
from datamodel_workflow.core.scopes import ThreadScope
from tests.support.threads import thread_record


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "error_type,status,code",
    [
        (RuntimeError, 500, "internal_error"),
        (IntegrityViolation, 500, "integrity_violation"),
        (SnapshotIntegrityError, 500, "integrity_violation"),
        (InvalidRequest, 422, "cq.catalogue.closure_mismatch"),
        (ResourceNotFound, 404, "not_found"),
        (TimeoutError, 503, None),
        (PyMongoError, 503, None),
    ],
)
async def test_catalogue_callback_has_typed_and_availability_boundaries(
    caplog,
    error_type,
    status,
    code,
):
    async def get(thread_id, scope):
        return thread_record(
            thread_id=thread_id, owner_id=scope.owner_id, branch="main"
        )

    async def service_factory():
        return SimpleNamespace(repository=SimpleNamespace(get=get))

    async def check_branch(_branch):
        return None

    async def read(_closure, _modules):
        if error_type is InvalidRequest:
            raise InvalidRequest(
                "Select matching catalogue inputs.",
                code="cq.catalogue.closure_mismatch",
            )
        raise error_type("private catalogue response")

    def scope():
        return ThreadScope(project_id="rg", owner_id="alice")

    app = FastAPI()
    app.include_router(
        create_modelling_router(
            scope=scope,
            service_factory=service_factory,
            check_branch=check_branch,
            prepare=None,
            catalogue_reader=read,
        ),
        prefix="/api/threads",
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/api/threads/t1/cq-catalogue")
    assert response.status_code == status
    assert "private catalogue response" not in response.text + caplog.text
    if code is not None:
        assert response.json()["detail"]["code"] == code
    if status == 500:
        assert response.json()["detail"]["error_id"] in caplog.text
    if error_type is InvalidRequest:
        assert (
            response.json()["detail"]["message"] == "Select matching catalogue inputs."
        )
