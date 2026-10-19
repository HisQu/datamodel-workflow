"""Health routes: live never depends on MongoDB; ready reports it as problem details."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from dmw.api.problem_responses import PROBLEM_JSON_MEDIA_TYPE
from dmw.api.request_ids import REQUEST_ID_HEADER

if TYPE_CHECKING:
    from dmw.kernel.config import DmwSettings
    from tests.support import JsonLogCapture


def test_live_and_not_ready_while_mongo_is_unreachable(
    unreachable_mongo_settings: DmwSettings, json_logs: JsonLogCapture
) -> None:
    with TestClient(create_app(unreachable_mongo_settings)) as client:
        live = client.get("/api/health/live")
        ready = client.get("/api/health/ready")

    assert live.status_code == 200
    assert live.json() == {"status": "live"}

    assert ready.status_code == 503
    assert ready.headers["content-type"] == PROBLEM_JSON_MEDIA_TYPE
    body = ready.json()
    assert body["code"] == "dependency_unavailable"
    assert body["details"] == {"dependency": "mongodb"}
    assert body["request_id"] == ready.headers[REQUEST_ID_HEADER]

    (error_entry,) = json_logs.entries_at_level("error")
    assert error_entry["request_id"] == body["request_id"]
    assert "ServerSelectionTimeoutError" in str(error_entry["exception"]), (
        "driver error is the cause"
    )


@pytest.mark.mongo_integration
def test_ready_when_mongo_is_reachable(reachable_mongo_settings: DmwSettings) -> None:
    with TestClient(create_app(reachable_mongo_settings)) as client:
        ready = client.get("/api/health/ready")

    assert ready.status_code == 200
    assert ready.json() == {"status": "ready"}


def test_openapi_documents_problem_details(unreachable_mongo_settings: DmwSettings) -> None:
    with TestClient(create_app(unreachable_mongo_settings)) as client:
        schema = client.get("/api/openapi.json").json()

    readiness_responses = schema["paths"]["/api/health/ready"]["get"]["responses"]
    assert PROBLEM_JSON_MEDIA_TYPE in readiness_responses["503"]["content"]
    assert "ProblemDetails" in schema["components"]["schemas"]


def test_routes_live_under_api_and_public_iris_keep_their_path(
    unreachable_mongo_settings: DmwSettings,
) -> None:
    """One public origin (Q-35): the web server forwards /api and /id unchanged."""
    with TestClient(create_app(unreachable_mongo_settings)) as client:
        paths = set(client.get("/api/openapi.json").json()["paths"])
        assert client.get("/health/live").status_code == 404
        assert client.get("/mcp").status_code == 404
        assert client.get("/api/mcp").status_code == 405

    assert {path for path in paths if not path.startswith("/api/")} == {"/id/{iri_path}"}
