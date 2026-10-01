"""Complete ontology files yield options without conferring annotation selection."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from datamodel_workflow.application_settings import ApplicationSettings
from datamodel_workflow.auth import get_authorized_user, get_current_user
from datamodel_workflow.ontology_defaults import (
    ANNOTATION_GUIDELINES_PATH,
    ANNOTATION_RELEVANT_LABELS_PATH,
)
from datamodel_workflow.ontology_file_manifest import ontology_file_manifest
from datamodel_workflow.routes import ontology_branches, ontology_publication


HEAD = "a" * 40


def _uploads():
    return [
        {
            "id": entry.id,
            "ttl_content": (
                "@prefix : <https://example.org/ontology/> . "
                "@prefix owl: <http://www.w3.org/2002/07/owl#> . "
                "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
                f':Class{index} a owl:Class ; rdfs:label "Class{index}"@en .'
            ),
        }
        for index, entry in enumerate(ontology_file_manifest())
    ]


def _client():
    app = FastAPI()
    app.include_router(
        ontology_branches.create_ontology_branches_router(ApplicationSettings())
    )
    app.include_router(
        ontology_publication.create_ontology_publication_router(ApplicationSettings())
    )
    app.dependency_overrides[get_current_user] = lambda: {"_id": "reader"}
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "editor"}
    return TestClient(app)


@pytest.mark.parametrize(
    "existing, selected",
    [
        (None, []),
        (
            "Class4 Missing Class0",
            [
                "https://example.org/ontology/Class4",
                "https://example.org/ontology/Class0",
            ],
        ),
        (
            "https://example.org/ontology/Class4",
            ["https://example.org/ontology/Class4"],
        ),
    ],
)
def test_label_options_read_only_authored_selection_at_pinned_head(
    monkeypatch, existing, selected
):
    async def resolve(_branch):
        return ontology_branches.branch_storage.build_branch_context("proposal")

    reads = []

    def read(path, head):
        reads.append((path, head))
        return existing

    monkeypatch.setattr(
        ontology_branches.branch_storage, "resolve_branch_context", resolve
    )
    monkeypatch.setattr(ontology_branches, "get_head_commit_sha", lambda *_: HEAD)
    monkeypatch.setattr(ontology_branches, "read_optional_release_file", read)
    response = _client().post(
        "/api/github_ontology/annotation-label-options",
        json={
            "branch": "proposal",
            "ontology_files": _uploads(),
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert [option["id"] for option in payload["options"]] == [
        f"https://example.org/ontology/Class{i}" for i in range(6)
    ]
    assert payload["selected_labels"] == selected
    assert payload["source"]["commit_sha"] == HEAD
    assert reads == [(ANNOTATION_RELEVANT_LABELS_PATH, HEAD)]


@pytest.mark.parametrize("path", ["annotation-label-options", "upload"])
@pytest.mark.parametrize(
    "invalid",
    [
        "missing",
        "duplicate",
        "unknown",
        "malformed",
        "truncated_predicate",
        "truncated_list",
    ],
)
def test_complete_file_contract_rejects_invalid_options_before_reading_policy(
    monkeypatch, invalid, path
):
    async def resolve(_branch):
        return ontology_branches.branch_storage.build_branch_context("proposal")

    monkeypatch.setattr(
        ontology_branches.branch_storage, "resolve_branch_context", resolve
    )
    reads = []
    monkeypatch.setattr(
        ontology_branches, "get_head_commit_sha", lambda *_: reads.append("read")
    )
    monkeypatch.setattr(ontology_publication, "get_head_commit_sha", lambda *_: HEAD)
    monkeypatch.setattr(
        ontology_publication,
        "commit_files",
        lambda *_args, **_kwargs: pytest.fail("Invalid input attempted a Git commit"),
    )
    uploads = _uploads()
    if invalid == "missing":
        uploads.pop()
    elif invalid == "duplicate":
        uploads.append(uploads[0])
    elif invalid == "unknown":
        uploads[0]["id"] = "not-a-module"
    elif invalid == "malformed":
        uploads[0]["ttl_content"] = "not valid Turtle"
    else:
        uploads[0]["ttl_content"] = "@prefix : <https://example.org/> . :s :p" + (
            " (" if invalid == "truncated_list" else ""
        )
    response = _client().post(
        f"/api/github_ontology/{path}",
        json={
            "version": "1.0.0",
            "changelog_entry": "Changes",
            "ontology_files": uploads,
        },
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == (
        "ontology.manifest.file_ids_duplicate"
        if invalid == "duplicate"
        else "ontology.manifest.file_ids_missing"
        if invalid == "missing"
        else "ontology.manifest.file_ids_unknown"
        if invalid == "unknown"
        else "ontology.publication.turtle_syntax"
    )
    assert reads == []


@pytest.mark.parametrize(
    "labels",
    [
        ["Class0", "Class4"],
        ["https://example.org/ontology/Class0", "https://example.org/ontology/Class4"],
        None,
    ],
)
def test_branch_creation_prepares_selected_policy_before_creating_pinned_branch(
    monkeypatch, labels
):
    effects = []

    async def absent(_branch):
        raise ontology_branches.branch_storage.BranchNotFoundError("Missing")

    def read(_repo, path, *, ref_type, ref_name):
        assert (path, ref_type, ref_name) == (
            ANNOTATION_RELEVANT_LABELS_PATH,
            "commit",
            HEAD,
        )
        return "Class0 Class4", HEAD, "b" * 40

    async def publish(**kwargs):
        effects.append("publish")
        publication = kwargs["publication"]
        prepared = publication.prepared_release
        assert len(prepared.files) == 14
        assert prepared.annotation_labels == (
            "https://example.org/ontology/Class0",
            "https://example.org/ontology/Class4",
        )
        assert (
            prepared.files[ANNOTATION_RELEVANT_LABELS_PATH]
            == "https://example.org/ontology/Class0\nhttps://example.org/ontology/Class4\n"
        )
        assert "#### Label: Class0" in prepared.files[ANNOTATION_GUIDELINES_PATH]
        assert "#### Label: Class1" not in prepared.files[ANNOTATION_GUIDELINES_PATH]
        assert publication.expected_head == HEAD
        assert publication.purpose == "branch_creation"
        identity = publication.version_identity
        return {
            "success": True,
            "annotation_labels": list(prepared.annotation_labels),
            "commit": "c" * 40,
            "version": identity.version,
            "tag": identity.tag_name,
            "files": {},
            "message": "Published",
        }, publication.branch_context

    async def record(**kwargs):
        effects.append("record")
        assert kwargs["latest_version"] == "0.1.0"
        context = ontology_branches.branch_storage.build_branch_context("proposal")
        return ontology_branches.branch_storage.OntologyBranchInDB(
            branch_slug="proposal",
            branch_name="Proposal",
            github_branch=context.github_branch,
            annotation_collection=context.annotation_collection,
            ontology_collection=context.ontology_collection,
        )

    monkeypatch.setattr(ontology_branches.branch_storage, "get_branch", absent)
    monkeypatch.setattr(ontology_branches, "get_tag_ref_sha", lambda *_: None)
    monkeypatch.setattr(
        ontology_branches.branch_storage, "create_branch_record", record
    )
    monkeypatch.setattr(ontology_branches, "get_head_commit_sha", lambda *_: HEAD)
    monkeypatch.setattr(ontology_publication, "read_github_file_at_ref", read)
    monkeypatch.setattr(
        ontology_branches,
        "create_branch_at_commit",
        lambda repo, branch, head: effects.append((branch, head)),
    )
    monkeypatch.setattr(ontology_branches, "publish_ontology_file_release", publish)
    response = _client().post(
        "/api/github_ontology/branches",
        json={
            "branch_slug": "proposal",
            "ontology_files": _uploads(),
            "annotation_labels": labels,
            "changelog_entry": "Initial branch",
        },
    )
    assert response.status_code == 200
    assert response.json()["annotation_labels"] == [
        "https://example.org/ontology/Class0",
        "https://example.org/ontology/Class4",
    ]
    assert effects == [("proposal", HEAD), "publish", "record"]


@pytest.mark.parametrize(
    "labels,code",
    [
        ([], "annotation.labels.empty_selection"),
        (["Missing"], "annotation.labels.unknown_identifier"),
        (None, "annotation.labels.selection_required"),
    ],
)
def test_invalid_or_absent_branch_label_policy_has_no_git_effect(
    monkeypatch, labels, code
):
    async def absent(_branch):
        raise ontology_branches.branch_storage.BranchNotFoundError("Missing")

    effects = []
    monkeypatch.setattr(ontology_branches.branch_storage, "get_branch", absent)
    monkeypatch.setattr(ontology_branches, "get_tag_ref_sha", lambda *_: None)
    monkeypatch.setattr(ontology_branches, "get_head_commit_sha", lambda *_: HEAD)
    monkeypatch.setattr(
        ontology_publication, "read_optional_release_file", lambda *_: None
    )
    monkeypatch.setattr(
        ontology_branches,
        "create_branch_at_commit",
        lambda *_: effects.append("create"),
    )
    response = _client().post(
        "/api/github_ontology/branches",
        json={
            "branch_slug": "proposal",
            "ontology_files": _uploads(),
            "annotation_labels": labels,
            "changelog_entry": "Initial branch",
        },
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == code
    assert effects == []


def test_existing_release_tag_prevents_branch_creation_without_reading_or_writing_files(
    monkeypatch,
):
    async def absent(_branch):
        raise ontology_branches.branch_storage.BranchNotFoundError("Missing")

    effects = []
    monkeypatch.setattr(ontology_branches.branch_storage, "get_branch", absent)
    monkeypatch.setattr(ontology_branches, "get_tag_ref_sha", lambda *_: "c" * 40)
    monkeypatch.setattr(
        ontology_branches, "get_head_commit_sha", lambda *_: effects.append("read")
    )
    monkeypatch.setattr(
        ontology_branches,
        "create_branch_at_commit",
        lambda *_: effects.append("create"),
    )
    response = _client().post(
        "/api/github_ontology/branches",
        json={
            "branch_slug": "proposal",
            "ontology_files": _uploads(),
            "annotation_labels": ["Class0"],
            "changelog_entry": "Initial branch",
        },
    )
    assert response.status_code == 409
    assert effects == []


@pytest.mark.parametrize(
    "error,status,code",
    [
        (
            ontology_branches.branch_storage.BranchValidationError,
            422,
            "ontology.branch.invalid",
        ),
        (ontology_branches.branch_storage.BranchNotFoundError, 404, "not_found"),
    ],
)
def test_option_branch_rejections_are_domain_contracts_with_positive_control(
    monkeypatch, error, status, code
):
    async def resolve(branch):
        if branch == "unavailable":
            raise error("private branch details")
        return ontology_branches.branch_storage.build_branch_context(branch)

    monkeypatch.setattr(
        ontology_branches.branch_storage, "resolve_branch_context", resolve
    )
    monkeypatch.setattr(ontology_branches, "get_head_commit_sha", lambda *_: HEAD)
    monkeypatch.setattr(
        ontology_branches, "read_optional_release_file", lambda *_: None
    )
    client = _client()
    response = client.post(
        "/api/github_ontology/annotation-label-options",
        json={
            "branch": "unavailable",
            "ontology_files": _uploads(),
        },
    )
    assert response.status_code == status
    assert response.json()["detail"]["code"] == code
    assert "private branch details" not in response.text
    assert (
        client.post(
            "/api/github_ontology/annotation-label-options",
            json={
                "branch": "proposal",
                "ontology_files": _uploads(),
            },
        ).status_code
        == 200
    )
