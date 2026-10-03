"""Legacy endpoints authorize task access before storage or Git I/O."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from datamodel_workflow.http_transport.auth_dependencies import (
    get_authorized_user,
    get_current_user,
)
from datamodel_workflow.projects.administration import ProjectAccessDenied
from datamodel_workflow.projects.permissions import Permission
from datamodel_workflow.routes import ner, ontology_branches, github_annotation


@pytest.mark.parametrize(
    ("method", "path", "payload", "permission"),
    [
        ("get", "/api/ner/versions/r1", None, Permission.CORPUS_READ),
        (
            "post",
            "/api/ner/review",
            {"regest_id": "r1", "version": "1.0.0"},
            Permission.RESULT_REVIEW,
        ),
        (
            "post",
            "/api/ner/accept",
            {
                "regest_id": "r1",
                "version": "1.0.0",
                "header_entities": [],
                "subentry_entities": [],
            },
            Permission.RESULT_ACCEPT,
        ),
    ],
)
def test_ner_distinguishes_tasks_before_io(
    monkeypatch, method, path, payload, permission
):
    calls = []

    async def deny(owner, task):
        calls.append((owner, task))
        raise ProjectAccessDenied("Denied")

    async def forbidden_io(*args, **kwargs):
        pytest.fail("Storage accessed before authorization")

    monkeypatch.setattr(ner.branch_storage, "resolve_branch_context", forbidden_io)
    app = FastAPI()
    app.dependency_overrides[get_current_user] = lambda: {"_id": "member"}
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "member"}
    app.include_router(ner.create_ner_router(authorize=deny))
    with TestClient(app) as client:
        response = client.request(method, path, json=payload)
    assert response.status_code == 403
    assert calls == [("member", permission)]


def test_branch_import_cannot_bypass_publication_permission(monkeypatch):
    async def deny(owner, task):
        assert task == Permission.ONTOLOGY_PUBLISH
        raise ProjectAccessDenied("Denied")

    async def forbidden_io(*args, **kwargs):
        pytest.fail("Branch import accessed storage before authorization")

    monkeypatch.setattr(
        ontology_branches.branch_storage, "import_latest_branch_examples", forbidden_io
    )
    app = FastAPI()
    app.dependency_overrides[get_current_user] = lambda: {"_id": "member"}
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "member"}
    app.include_router(
        ontology_branches.create_ontology_branches_router(authorize=deny)
    )
    with TestClient(app) as client:
        response = client.post(
            "/api/github_ontology/branches/import",
            json={"source_branch": "main", "target_branch": "work", "import_all": True},
        )
    assert response.status_code == 403


def test_github_annotation_read_denied_before_git(monkeypatch):
    async def deny(owner, task):
        assert task == Permission.CORPUS_READ
        raise ProjectAccessDenied("Denied")

    def forbidden_io(*args, **kwargs):
        pytest.fail("Git accessed before authorization")

    monkeypatch.setattr(
        github_annotation, "get_relevant_annotation_labels_from_github", forbidden_io
    )
    app = FastAPI()
    app.dependency_overrides[get_current_user] = lambda: {"_id": "member"}
    app.include_router(
        github_annotation.create_github_annotation_router(authorize=deny)
    )
    with TestClient(app) as client:
        response = client.get("/api/github_annotation/labels")
    assert response.status_code == 403
