"""Retained mutation URLs cannot bypass the recorded human-action contract."""

from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from datamodel_workflow.http_transport.auth_dependencies import (
    get_authorized_root_user,
    get_authorized_user,
    get_current_user,
)
from datamodel_workflow.projects.administration import ProjectAccessDenied
from datamodel_workflow.routes import ner, ontology


MUTATIONS = [
    ("post", "/api/ner/accept", {"header_entities": [], "subentry_entities": []}),
    (
        "post",
        "/api/ner/copy-draft",
        {"source_version": "1.0.0", "target_version": "2.0.0"},
    ),
    ("post", "/api/ner/reject", {}),
    ("post", "/api/ner/delete", {}),
    ("patch", "/api/ontology/merge-review/tbox", {"tbox": "arbitrary Turtle"}),
    ("patch", "/api/ontology/merge-review/abox", {"abox": "arbitrary Turtle"}),
    ("post", "/api/ontology/reject", {"delete_linked_annotations": True}),
    ("post", "/api/ontology/delete", {"delete_linked_annotations": True}),
]


@pytest.fixture
def guarded_editor(monkeypatch):
    # Every old write started by resolving a branch; stop even reads before that.
    branch_io = AsyncMock(side_effect=AssertionError("Legacy storage accessed"))
    source_io = AsyncMock(side_effect=AssertionError("Legacy source accessed"))
    monkeypatch.setattr(ner.branch_storage, "resolve_branch_context", branch_io)
    monkeypatch.setattr(ner.records, "read_raw", source_io)

    def mount(authorize=None, *, legacy_publication=True):
        app = FastAPI()
        for dependency in (
            get_current_user,
            get_authorized_user,
            get_authorized_root_user,
        ):
            app.dependency_overrides[dependency] = lambda: {"_id": "editor"}
        app.include_router(ner.create_ner_router(authorize=authorize))
        app.include_router(
            ontology.create_ontology_router(
                legacy_publication=legacy_publication, authorize=authorize
            )
        )
        return TestClient(app)

    return mount, branch_io, source_io


@pytest.mark.parametrize("legacy_publication", [True, False])
@pytest.mark.parametrize("method,path,extra", MUTATIONS)
def test_unrecorded_mutation_requires_shared_command_before_io(
    guarded_editor, legacy_publication, method, path, extra
):
    mount, branch_io, source_io = guarded_editor
    with mount(legacy_publication=legacy_publication) as client:
        response = client.request(
            method,
            path,
            json={
                "regest_id": "r1",
                "version": "1.0.0",
                "branch": "main",
                **extra,
            },
        )
    assert response.status_code == 409
    detail = response.json()["detail"]
    assert detail["code"] == "result.recorded_action_required"
    assert "/api/runs/{thread_id}/human-input" in detail["message"]
    assert "expected_revision" in detail["message"] and "reason" in detail["message"]
    assert "bound_inputs" in detail["message"] and "ArtifactRef" in detail["message"]
    branch_io.assert_not_awaited()
    source_io.assert_not_awaited()


@pytest.mark.parametrize(
    "entity",
    [
        {"type": "UnknownLabel", "value": "Alice", "start": 0, "end": 5},
        {"type": "Person", "value": "absent quote"},
        {"type": "Person", "value": "Alice", "start": -1, "end": 9999},
    ],
)
def test_arbitrary_annotation_edits_cannot_be_saved_or_replayed(guarded_editor, entity):
    mount, branch_io, source_io = guarded_editor
    payload = {
        "regest_id": "r1",
        "version": "1.0.0",
        "header_entities": [entity],
        "subentry_entities": [],
        "expected_revision": 1,
        "operation_id": "same-operation",
        "reason": "A stated reason alone is insufficient",
    }
    with mount() as client:
        responses = [client.post("/api/ner/accept", json=payload) for _ in range(2)]
    assert all(response.status_code == 409 for response in responses)
    assert responses[0].json() == responses[1].json()
    branch_io.assert_not_awaited()
    source_io.assert_not_awaited()


@pytest.mark.parametrize("method,path,extra", MUTATIONS)
def test_project_denial_precedes_migration_and_io(guarded_editor, method, path, extra):
    mount, branch_io, source_io = guarded_editor
    authorize = AsyncMock(side_effect=ProjectAccessDenied("Denied"))
    with mount(authorize) as client:
        response = client.request(
            method,
            path,
            json={
                "regest_id": "r1",
                "version": "1.0.0",
                **extra,
            },
        )
    assert response.status_code == 403
    authorize.assert_awaited_once()
    branch_io.assert_not_awaited()
    source_io.assert_not_awaited()
