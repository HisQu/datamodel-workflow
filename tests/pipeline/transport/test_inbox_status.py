"""One typed inbox status group retains private cursor and request rejection rules."""

from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.http_transport.auth_dependencies import get_authorized_user
from datamodel_workflow.routes.threads import create_thread_router
from datamodel_workflow.threads.thread_queries import (
    ThreadListQuery,
    ThreadPageCursor,
    selected_thread_statuses,
)


def test_attention_group_uses_existing_public_status_selections():
    assert selected_thread_statuses("needs_attention") == (
        "needs_review",
        "needs_input",
    )
    assert selected_thread_statuses("needs_input") == ("needs_input",)
    assert selected_thread_statuses(None) == ()
    with pytest.raises(InvalidRequest) as failure:
        ThreadListQuery(status="unknown")
    assert failure.value.code == "thread.query_status"


def test_attention_cursor_cannot_change_filter_or_private_scope():
    scope = ThreadScope(project_id="project", owner_id="owner")
    query = ThreadListQuery(
        status="needs_attention", search="[literal]", sort="name", limit=1
    )
    cursor = ThreadPageCursor(
        query_sha256=query.identity(scope),
        thread_id="one",
        name="one",
        updated_at="2026-10-03T00:00:00Z",
        manual_rank=0,
    ).encode()
    assert (
        ThreadPageCursor.decode(
            cursor, query.model_copy(update={"limit": 2}), scope
        ).thread_id
        == "one"
    )
    for selection, consumer in (
        (query.model_copy(update={"status": "needs_review"}), scope),
        (query.model_copy(update={"search": "different"}), scope),
        (query, scope.model_copy(update={"owner_id": "someone-else"})),
        (query, scope.model_copy(update={"project_id": "other"})),
    ):
        with pytest.raises(InvalidRequest) as failure:
            ThreadPageCursor.decode(cursor, selection, consumer)
        assert failure.value.code == "thread.cursor_selection"


def test_mounted_inbox_rejects_invalid_status_before_reading_service():
    factory = AsyncMock(
        side_effect=AssertionError("Invalid selection must not read storage")
    )
    app = FastAPI()
    app.include_router(
        create_thread_router(
            project_id="project", service_factory=factory, check_branch=AsyncMock()
        )
    )
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "owner"}
    response = TestClient(app).get("/api/threads", params={"status": "unknown"})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "thread.query_status"
    factory.assert_not_awaited()
    status = next(
        value
        for value in app.openapi()["paths"]["/api/threads"]["get"]["parameters"]
        if value["name"] == "status"
    )
    assert "needs_attention" in status["schema"]["enum"]
