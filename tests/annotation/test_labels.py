from types import SimpleNamespace

import requests
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from datamodel_workflow.annotation import label_selection as annotation_labels
from datamodel_workflow.runtime import annotation_labels as runtime_annotation_labels
from datamodel_workflow.datamodel.sources.defaults import (
    ANNOTATION_RELEVANT_LABELS_PATH,
)
from datamodel_workflow.runtime import github as github_io
from datamodel_workflow.http_transport.auth_dependencies import get_current_user
from datamodel_workflow.github_errors import (
    GitHubFileNotFoundError,
    MovedReleaseTagError,
)
from datamodel_workflow.routes import github_annotation
from datamodel_workflow.core.errors import IntegrityViolation


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(github_annotation.create_github_annotation_router())
    app.dependency_overrides[get_current_user] = lambda: {"_id": "reader"}
    return TestClient(app)


def test_parse_relevant_annotation_labels_splits_whitespace_and_dedupes():
    content = (
        "\ufeff# relevant labels\nPerson Ort\n\nPerson\tPatrozinium\nPfruendenvergabe"
    )
    assert annotation_labels.parse_relevant_annotation_labels(content) == [
        "Person",
        "Ort",
        "Patrozinium",
        "Pfruendenvergabe",
    ]


def test_label_source_reports_distinct_commit_and_blob(monkeypatch):
    calls = []

    def fetch(repo_name, file_path, *, ref_type, ref_name):
        calls.append((repo_name, file_path, ref_type, ref_name))
        return "Person Ort\nPatrozinium", "a" * 40, "b" * 40

    monkeypatch.setattr(github_io, "read_github_file_at_ref", fetch)
    payload = runtime_annotation_labels.get_relevant_annotation_labels_from_github(
        ref_type="tag", ref_name="other_v1.2.3"
    )
    assert payload["labels"] == ["Person", "Ort", "Patrozinium"]
    assert payload["content"] == "Person Ort\nPatrozinium"
    assert payload["source"] == {
        "repo": f"{github_io.REPO_OWNER}/{github_io.ONTOLOGY_REPO_NAME}",
        "path": ANNOTATION_RELEVANT_LABELS_PATH,
        "ref": "other_v1.2.3",
        "ref_type": "tag",
        "commit_sha": "a" * 40,
        "blob_sha": "b" * 40,
        "sha": "b" * 40,
    }
    assert calls == [
        (
            github_io.ONTOLOGY_REPO_NAME,
            ANNOTATION_RELEVANT_LABELS_PATH,
            "tag",
            "other_v1.2.3",
        )
    ]


def test_label_route_uses_review_branch_and_version(monkeypatch):
    async def resolve(branch):
        assert branch == "other"
        return SimpleNamespace(branch_slug="other", github_branch="other")

    calls = []

    def fetch(_repo_name, _file_path, *, ref_type="branch", ref_name="main"):
        calls.append((ref_type, ref_name))
        return "Person\n", "a" * 40, "b" * 40

    monkeypatch.setattr(
        github_annotation.branch_storage, "resolve_branch_context", resolve
    )
    monkeypatch.setattr(github_io, "read_github_file_at_ref", fetch)
    response = _client().get(
        "/api/github_annotation/labels",
        params={"branch": "other", "version": "1.2.3"},
    )
    assert response.status_code == 200
    assert calls == [("tag", "other_v1.2.3")]


def test_label_route_keeps_unversioned_main_compatibility(monkeypatch):
    calls = []

    def fetch(_repo_name, _file_path, *, ref_type="branch", ref_name="main"):
        calls.append((ref_type, ref_name))
        return "Person\n", "a" * 40, "b" * 40

    monkeypatch.setattr(github_io, "read_github_file_at_ref", fetch)
    response = _client().get("/api/github_annotation/labels")
    assert response.status_code == 200
    assert calls == [("branch", "main")]


def test_label_route_accepts_explicit_pinned_commit(monkeypatch):
    calls = []

    def fetch(_repo_name, _file_path, *, ref_type="branch", ref_name="main"):
        calls.append((ref_type, ref_name))
        return "Person\n", ref_name, "b" * 40

    monkeypatch.setattr(github_io, "read_github_file_at_ref", fetch)
    response = _client().get(
        "/api/github_annotation/labels",
        params={"ref_type": "commit", "ref_name": "a" * 40},
    )
    assert response.status_code == 200
    assert calls == [("commit", "a" * 40)]
    assert (
        _client()
        .get(
            "/api/github_annotation/labels",
            params={"version": "1.2.3", "ref_type": "commit", "ref_name": "a" * 40},
        )
        .status_code
        == 400
    )


def test_missing_versioned_label_file_does_not_fallback_to_main(monkeypatch):
    async def resolve(_branch):
        return SimpleNamespace(branch_slug="other", github_branch="other")

    calls = []
    missing = requests.Response()
    missing.status_code = 404

    def fetch(*, ref_type="branch", ref_name="main"):
        calls.append((ref_type, ref_name))
        raise requests.HTTPError("missing at selected tag", response=missing)

    monkeypatch.setattr(
        github_annotation.branch_storage, "resolve_branch_context", resolve
    )
    monkeypatch.setattr(
        github_annotation, "get_relevant_annotation_labels_from_github", fetch
    )
    response = _client().get(
        "/api/github_annotation/labels",
        params={"branch": "other", "version": "1.2.3"},
        headers={"Accept-Language": "en"},
    )
    assert response.status_code == 404
    assert "other_v1.2.3" in response.json()["detail"]
    assert "no annotation label list" in response.json()["detail"]
    assert calls == [("tag", "other_v1.2.3")]


def test_historical_label_display_reports_absence_without_using_current_policy(
    monkeypatch,
):
    async def resolve(_branch):
        return SimpleNamespace(branch_slug="other", github_branch="other")

    calls = []

    def fetch(*, ref_type, ref_name):
        calls.append((ref_type, ref_name))
        raise GitHubFileNotFoundError("No file at selected revision")

    monkeypatch.setattr(
        github_annotation.branch_storage, "resolve_branch_context", resolve
    )
    monkeypatch.setattr(
        github_annotation, "get_relevant_annotation_labels_from_github", fetch
    )
    response = _client().get(
        "/api/github_annotation/labels",
        params={"branch": "other", "ontology_version": "1.2.3"},
    )
    assert response.status_code == 200
    assert response.json()["available"] is False
    assert response.json()["labels"] == []
    assert response.json()["source"]["ref"] == "other_v1.2.3"
    assert "commit_sha" not in response.json()["source"]
    assert calls == [("tag", "other_v1.2.3")]


def test_historical_label_display_keeps_pinned_identity_and_rejects_mixed_refs(
    monkeypatch,
):
    async def resolve(_branch):
        return SimpleNamespace(branch_slug="other", github_branch="other")

    calls = []

    def fetch(_repo_name, _file_path, *, ref_type, ref_name):
        calls.append((ref_type, ref_name))
        return "Person\n", "a" * 40, "b" * 40

    monkeypatch.setattr(
        github_annotation.branch_storage, "resolve_branch_context", resolve
    )
    monkeypatch.setattr(github_io, "read_github_file_at_ref", fetch)
    client = _client()
    response = client.get(
        "/api/github_annotation/labels",
        params={"branch": "other", "ontology_version": "1.2.3"},
    )
    assert response.status_code == 200
    assert response.json()["available"] is True
    assert response.json()["source"]["commit_sha"] == "a" * 40
    assert response.json()["source"]["blob_sha"] == "b" * 40
    assert (
        client.get(
            "/api/github_annotation/labels",
            params={
                "ontology_version": "1.2.3",
                "version": "1.2.3",
            },
        ).status_code
        == 400
    )
    assert (
        client.get(
            "/api/github_annotation/labels",
            params={
                "ontology_version": "1.2.3",
                "ref_type": "commit",
                "ref_name": "a" * 40,
            },
        ).status_code
        == 400
    )
    assert calls == [("tag", "other_v1.2.3")]


@pytest.mark.parametrize(
    "error,status,code",
    [
        (
            github_annotation.branch_storage.BranchValidationError,
            422,
            "ontology.branch.invalid",
        ),
        (github_annotation.branch_storage.BranchNotFoundError, 404, "not_found"),
    ],
)
def test_historical_label_branch_errors_use_domain_contract(
    monkeypatch, error, status, code
):
    async def resolve(_branch):
        raise error("private branch lookup")

    monkeypatch.setattr(
        github_annotation.branch_storage, "resolve_branch_context", resolve
    )
    response = _client().get(
        "/api/github_annotation/labels",
        params={
            "branch": "unavailable",
            "ontology_version": "1.2.3",
        },
    )
    assert response.status_code == status
    assert response.json()["detail"]["code"] == code
    assert "private branch lookup" not in response.text


def test_guideline_route_reports_commit_not_blob(monkeypatch):
    async def resolve(_branch):
        return SimpleNamespace(branch_slug="other")

    def fetch(_repo, _path, *, ref_type, ref_name):
        assert (ref_type, ref_name) == ("tag", "other_v1.2.3")
        return "Guidelines", "a" * 40, "b" * 40

    monkeypatch.setattr(
        github_annotation.branch_storage, "resolve_branch_context", resolve
    )
    monkeypatch.setattr(github_io, "read_github_file_at_ref", fetch)
    monkeypatch.setattr(github_io, "get_changelog_entry_for_tag", lambda *_: "")
    response = _client().get(
        "/api/github_annotation/file/1.2.3", params={"branch": "other"}
    )
    assert response.status_code == 200
    assert response.json()["commit_sha"] == "a" * 40
    assert response.json()["blob_sha"] == "b" * 40


def test_moved_release_tag_is_a_conflict_for_labels_and_guidelines(monkeypatch):
    async def resolve(_branch):
        return SimpleNamespace(branch_slug="other", github_branch="other")

    def moved(*args, **kwargs):
        raise MovedReleaseTagError("Release tag moved; select its recorded commit.")

    monkeypatch.setattr(
        github_annotation.branch_storage, "resolve_branch_context", resolve
    )
    monkeypatch.setattr(
        github_annotation, "get_relevant_annotation_labels_from_github", moved
    )
    monkeypatch.setattr(github_io, "read_github_file_at_ref", moved)
    client = _client()
    labels = client.get(
        "/api/github_annotation/labels", params={"branch": "other", "version": "1.2.3"}
    )
    guidelines = client.get(
        "/api/github_annotation/file/1.2.3", params={"branch": "other"}
    )
    assert labels.status_code == guidelines.status_code == 409
    assert "recorded commit" in labels.json()["detail"]
    assert "recorded commit" in guidelines.json()["detail"]


@pytest.mark.parametrize(
    "failure, status, code",
    [
        (ValueError("private driver value"), 500, "internal_error"),
        (IntegrityViolation("private stored labels"), 500, "integrity_violation"),
        (
            requests.ConnectionError("https://private-token@host"),
            502,
            "github_source_unavailable",
        ),
    ],
)
def test_label_failures_do_not_expose_exception_text(
    monkeypatch, caplog, failure, status, code
):
    def fetch(**_kwargs):
        raise failure

    monkeypatch.setattr(
        github_annotation, "get_relevant_annotation_labels_from_github", fetch
    )
    response = _client().get("/api/github_annotation/labels")
    assert response.status_code == status
    assert response.json()["detail"]["code"] == code
    assert str(failure) not in response.text
    assert str(failure) not in caplog.text
    if status == 500:
        assert response.json()["detail"]["error_id"] in caplog.text


def test_guideline_driver_value_error_is_a_fault_not_invalid_request(
    monkeypatch, caplog
):
    async def resolve(_branch):
        return SimpleNamespace(branch_slug="other")

    def fetch(*_args, **_kwargs):
        raise ValueError("private Git response")

    monkeypatch.setattr(
        github_annotation.branch_storage, "resolve_branch_context", resolve
    )
    monkeypatch.setattr(github_io, "read_github_file_at_ref", fetch)
    response = _client().get(
        "/api/github_annotation/file/1.2.3", params={"branch": "other"}
    )
    assert response.status_code == 500
    assert response.json()["detail"]["code"] == "internal_error"
    assert "private Git response" not in response.text + caplog.text
