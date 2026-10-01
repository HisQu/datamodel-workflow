"""Legacy ontology fault boundaries keep private diagnostics off the wire."""

import pytest
import requests
from fastapi import FastAPI
from fastapi.testclient import TestClient

from datamodel_workflow.application_settings import ApplicationSettings
from datamodel_workflow.auth import (
    get_authorized_root_user,
    get_authorized_user,
    get_current_user,
)
from datamodel_workflow.routes import (
    ontology_branches,
    ontology_merge,
    ontology_publication,
    ontology_reads,
    ontology_review,
)


@pytest.mark.parametrize("action", ["merge", "upload"])
def test_unexpected_ontology_fault_uses_safe_correlated_error(
    monkeypatch, caplog, action
):
    async def broken(*_args, **_kwargs):
        raise RuntimeError("private ontology driver response")

    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "editor"}
    if action == "merge":
        monkeypatch.setattr(
            ontology_merge.branch_storage, "resolve_branch_context", broken
        )
        app.include_router(ontology_merge.create_ontology_merge_router())
        path = "/api/ontology/merge-review"
        payload = {
            "regest_id": "r1",
            "version": "1.0.0",
            "target_ontology_version": "1.0.0",
        }
    else:
        monkeypatch.setattr(
            ontology_publication, "_upload_ontology_files_to_github", broken
        )
        app.include_router(
            ontology_publication.create_ontology_publication_router(
                ApplicationSettings()
            )
        )
        path = "/api/github_ontology/upload"
        payload = {"version": "1.0.0", "ontology_files": [], "changelog_entry": "test"}
    with TestClient(app) as client:
        response = client.post(path, json=payload)
    assert response.status_code == 500
    detail = response.json()["detail"]
    assert detail["code"] == "internal_error"
    assert detail["error_id"] in caplog.text
    assert "private ontology driver response" not in response.text + caplog.text


@pytest.mark.parametrize(
    "action", ["tags", "refs", "files", "viewer", "branches", "import"]
)
@pytest.mark.parametrize("upstream", [False, True])
def test_remaining_ontology_faults_keep_private_messages_out_of_response_and_log(
    monkeypatch,
    caplog,
    action,
    upstream,
):
    error = (requests.RequestException if upstream else RuntimeError)(
        "private upstream response"
    )

    async def broken(*_args, **_kwargs):
        raise error

    app = FastAPI()
    app.dependency_overrides[get_current_user] = lambda: {"_id": "reader"}
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "editor"}
    if action in {"branches", "import"}:
        monkeypatch.setattr(ontology_branches.branch_storage, "list_branches", broken)
        monkeypatch.setattr(
            ontology_branches.branch_storage, "import_latest_branch_examples", broken
        )
        app.include_router(
            ontology_branches.create_ontology_branches_router(ApplicationSettings())
        )
        path = "/api/github_ontology/branches"
    else:
        monkeypatch.setattr(
            ontology_reads.branch_storage, "resolve_branch_context", broken
        )
        monkeypatch.setattr(ontology_reads.branch_storage, "list_branches", broken)
        monkeypatch.setattr(ontology_reads, "_build_ontology_viewer_response", broken)
        app.include_router(
            ontology_reads.create_ontology_reads_router(ApplicationSettings())
        )
        path = {
            "tags": "/api/github_ontology/tags",
            "refs": "/api/github_ontology/refs",
            "files": "/api/github_ontology/files/1.0.0",
            "viewer": "/api/github_ontology/viewer/1.0.0",
        }[action]
    with TestClient(app) as client:
        response = (
            client.post(
                path + "/import",
                json={
                    "source_branch": "proposal",
                    "import_all": True,
                },
            )
            if action == "import"
            else client.get(path)
        )
    assert response.status_code == 500
    if not upstream or action in {"branches", "import"}:
        detail = response.json()["detail"]
        assert detail["code"] == "internal_error"
        assert detail["error_id"] in caplog.text
    assert "private upstream response" not in response.text + caplog.text


@pytest.mark.parametrize("upstream", [False, True])
def test_branch_creation_preserves_502_only_for_upstream_failure(
    monkeypatch, caplog, upstream
):
    async def broken(*_args):
        raise (requests.RequestException if upstream else RuntimeError)(
            "private GitHub response"
        )

    monkeypatch.setattr(ontology_branches.branch_storage, "get_branch", broken)
    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "editor"}
    app.include_router(
        ontology_branches.create_ontology_branches_router(ApplicationSettings())
    )
    with TestClient(app) as client:
        response = client.post(
            "/api/github_ontology/branches",
            json={
                "branch_slug": "proposal",
                "version": "1.0.0",
                "ontology_files": [],
                "changelog_entry": "Create branch.",
            },
        )
    assert response.status_code == (502 if upstream else 500)
    assert "private GitHub response" not in response.text + caplog.text


@pytest.mark.parametrize("action", ["review", "reject", "delete", "accept"])
def test_ontology_review_commands_have_safe_fault_boundary(monkeypatch, caplog, action):
    async def broken(*_args):
        raise RuntimeError("private review driver response")

    monkeypatch.setattr(
        ontology_review.branch_storage, "resolve_branch_context", broken
    )
    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "editor"}
    app.dependency_overrides[get_authorized_root_user] = lambda: {"_id": "editor"}
    app.include_router(ontology_review.create_ontology_review_router())
    body = {"regest_id": "r1", "version": "1.0.0"}
    if action == "accept":
        body.update(explanation="Test", tbox="", abox="")
    with TestClient(app) as client:
        response = client.post("/api/ontology/" + action, json=body)
    assert response.status_code == 500
    assert response.json()["detail"]["code"] == "internal_error"
    assert response.json()["detail"]["error_id"] in caplog.text
    assert "private review driver response" not in response.text + caplog.text
