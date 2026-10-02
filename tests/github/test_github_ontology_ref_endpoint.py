from types import SimpleNamespace
import asyncio

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from datamodel_workflow.http_transport.auth_dependencies import (
    get_authorized_user,
    get_current_user,
)
from datamodel_workflow.ontology.ontology_defaults import (
    ONTOLOGY_TTL_PROCESSED,
    ONTOLOGY_TTL_RAW,
)
from datamodel_workflow.github_errors import MovedReleaseTagError
from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.runtime import ontology_source as ontology_routes
from datamodel_workflow.routes.ontology import create_ontology_router
from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.projects.config import DatamodelSourceConfig, ProjectConfig


def _build_test_client(settings: ApplicationSettings | None = None) -> TestClient:
    app = FastAPI()
    app.include_router(
        create_ontology_router(
            source=ontology_routes.OntologyReadSource(settings or ApplicationSettings())
        )
    )
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "user-1"}
    app.dependency_overrides[get_current_user] = lambda: {
        "_id": "user-1",
        "permission_level": 0,
    }
    return TestClient(app)


@pytest.mark.parametrize(
    "params,expected_status",
    [
        ({"ref_type": "branch", "ref_name": "main", "project_id": "other"}, 403),
        ({"ref_type": "branch", "ref_name": " "}, 422),
        ({"ref_type": "unsupported", "ref_name": "main"}, 422),
    ],
)
def test_scoped_source_route_rejects_invalid_inputs_before_fetch(
    monkeypatch, params, expected_status
):
    def unexpected_fetch(*args, **kwargs):
        pytest.fail("Invalid scope or selector reached the source adapter")

    monkeypatch.setattr(ontology_routes, "read_github_file_at_ref", unexpected_fetch)
    response = _build_test_client().get(
        "/api/github_ontology/files/by-ref", params=params
    )
    assert response.status_code == expected_status


def test_scoped_source_route_requires_authentication_before_fetch(monkeypatch):
    def unexpected_fetch(*args, **kwargs):
        pytest.fail("Anonymous request reached the source adapter")

    monkeypatch.setattr(ontology_routes, "read_github_file_at_ref", unexpected_fetch)
    client = _build_test_client()
    client.app.dependency_overrides.pop(get_current_user)
    response = client.get(
        "/api/github_ontology/files/by-ref",
        params={"ref_type": "branch", "ref_name": "main"},
    )
    assert response.status_code == 401


def test_scoped_source_route_uses_only_its_injected_settings(monkeypatch):
    observed = []

    def fetch(repo_name, path, *, ref_type, ref_name):
        observed.append((repo_name, path, ref_name))
        return "TTL", "file-commit", "blob"

    monkeypatch.setattr(ontology_routes, "read_github_file_at_ref", fetch)
    monkeypatch.setenv("DMW_PROJECT__DATAMODEL_SOURCE__REPOSITORY", "MustNotLeak")
    for repo in ("First", "Second"):
        settings = ApplicationSettings(
            project=ProjectConfig(
                datamodel_source=DatamodelSourceConfig(repository=repo)
            )
        )
        response = _build_test_client(settings).get(
            "/api/github_ontology/files/by-ref",
            params={"ref_type": "branch", "ref_name": "feature/foo"},
        )
        assert response.status_code == 200
        assert response.json()["ontology_ref"]["repo"] == f"HisQu/{repo}"
    assert [call[0] for call in observed] == ["First", "First", "Second", "Second"]


def test_get_ontology_files_by_ref_returns_explicit_ref_payload(monkeypatch):
    def _fake_get_file_from_ref(repo_name, file_path, *, ref_type, ref_name):
        assert repo_name == ontology_routes.ONTOLOGY_REPO_NAME
        assert ref_type == ("branch" if file_path == ONTOLOGY_TTL_RAW else "commit")
        assert ref_name == (
            "feature/foo" if file_path == ONTOLOGY_TTL_RAW else "a" * 40
        )
        content = "RAW_TTL" if file_path == ONTOLOGY_TTL_RAW else "PROCESSED_TTL"
        return content, "a" * 40, f"blob-{file_path}"

    monkeypatch.setattr(
        ontology_routes, "read_github_file_at_ref", _fake_get_file_from_ref
    )

    response = _build_test_client().get(
        "/api/github_ontology/files/by-ref",
        params={
            "ref_type": "branch",
            "ref_name": "feature/foo",
            "base_ref_name": "main",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["files"]["ttl_raw"]["content"] == "RAW_TTL"
    assert payload["files"]["ttl_processed"]["content"] == "PROCESSED_TTL"
    assert payload["files"]["ttl_processed"]["blob_sha"] == (
        f"blob-{ONTOLOGY_TTL_PROCESSED}"
    )
    assert payload["files"]["ttl_processed"]["ttl_sha256"] == utf8_sha256(
        "PROCESSED_TTL"
    )
    assert payload["ontology_ref"] == {
        "repo": "HisQu/Ontology-Development",
        "ref_type": "branch",
        "ref_name": "feature/foo",
        "base_ref_name": "main",
        "commit_sha": "a" * 40,
        "file_path": ONTOLOGY_TTL_PROCESSED,
        "ttl_sha256": utf8_sha256("PROCESSED_TTL"),
        "ontology_family_id": "HisQu/Ontology-Development",
    }


@pytest.mark.parametrize(
    "path,params",
    [
        (
            "/api/github_ontology/files/by-ref",
            {"ref_type": "tag", "ref_name": "main_v1.2.3"},
        ),
        ("/api/github_ontology/viewer/v1.2.3", {}),
    ],
)
def test_moved_release_tag_returns_explicit_conflict(monkeypatch, path, params):
    async def branch_context(branch):
        return SimpleNamespace(branch_slug="main")

    def moved(*args, **kwargs):
        raise MovedReleaseTagError("Release tag moved; select its recorded commit.")

    monkeypatch.setattr(
        ontology_routes.branch_storage, "resolve_branch_context", branch_context
    )
    monkeypatch.setattr(ontology_routes, "read_github_file_at_ref", moved)
    response = _build_test_client().get(path, params=params)
    assert response.status_code == 409
    assert "recorded commit" in response.json()["detail"]


def test_by_ref_route_fetches_files_off_event_loop(monkeypatch):
    def fetch(repo_name, file_path, *, ref_type, ref_name):
        with pytest.raises(RuntimeError):
            asyncio.get_running_loop()
        return "TTL", "a" * 40, "b" * 40

    monkeypatch.setattr(ontology_routes, "read_github_file_at_ref", fetch)
    response = _build_test_client().get(
        "/api/github_ontology/files/by-ref",
        params={"ref_type": "branch", "ref_name": "main"},
    )
    assert response.status_code == 200
    assert response.json()["files"]["ttl_raw"]["content"] == "TTL"
