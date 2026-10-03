"""Snapshot availability conversion must not intercept typed domain failures."""

import pytest
import json
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pymongo.errors import PyMongoError

from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.http_transport.auth_dependencies import get_current_user
from datamodel_workflow.datamodel.snapshots.errors import SnapshotIntegrityError
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)
from datamodel_workflow.routes.core_preview import create_core_preview_router
from datamodel_workflow.routes.datamodel_snapshots import create_snapshot_router
from tests.support.snapshots import catalog


@pytest.mark.parametrize("endpoint", ["current", "historical", "core"])
@pytest.mark.parametrize(
    "error_type,status,code",
    [
        (RuntimeError, 500, "internal_error"),
        (IntegrityViolation, 500, "integrity_violation"),
        (SnapshotIntegrityError, 500, "integrity_violation"),
        (InvalidRequest, 422, "snapshot.selection_mismatch"),
        (ResourceNotFound, 404, "not_found"),
        (TimeoutError, 503, None),
        (PyMongoError, 503, None),
    ],
)
def test_snapshot_source_fault_classification(
    caplog, endpoint, error_type, status, code
):
    def source():
        if error_type is InvalidRequest:
            raise InvalidRequest(
                "Select a matching snapshot.", code="snapshot.selection_mismatch"
            )
        raise error_type("private cache response")

    app = FastAPI()
    app.dependency_overrides[get_current_user] = lambda: {"_id": "reader"}
    if endpoint == "core":
        app.include_router(
            create_core_preview_router(
                project_id=ApplicationSettings().project.project_id,
                catalog=catalog(),
                knowledge=None,
                source_factory=source,
            )
        )
        path = "/api/datamodel/core-preview"
    else:
        app.include_router(
            create_snapshot_router(
                catalog=catalog(), project_id="rg", source_factory=source
            )
        )
        path = "/api/datamodel/snapshots/" + (
            "current" if endpoint == "current" else "a" * 64
        )
    with TestClient(app) as client:
        response = client.get(path)
    assert response.status_code == status
    assert "private cache response" not in response.text + caplog.text
    if code is not None:
        assert response.json()["detail"]["code"] == code
    if status == 500:
        assert response.json()["detail"]["error_id"] in caplog.text
        diagnostic = json.loads(caplog.records[-1].args[-1])
        origin = diagnostic["exceptions"][-1]
        assert origin["type"] == error_type.__name__
        assert origin["frames"][-1]["function"] == "source"
    if error_type is InvalidRequest:
        assert response.json()["detail"]["message"] == "Select a matching snapshot."
