"""Publication cannot expose a release from an unverified branch head."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import FastAPI, HTTPException, Request
from fastapi.testclient import TestClient
from datamodel_workflow.runtime import ontology_source

from datamodel_workflow.runtime import github as github_io
from datamodel_workflow.http_transport.request_payloads import OntologyUploadRequest
from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.http_transport.auth_dependencies import get_authorized_user
from datamodel_workflow.datamodel.snapshots.ports import ResolvedRef
from datamodel_workflow.datamodel.snapshots.errors import StaleSnapshotError
from datamodel_workflow.datamodel.sources.file_manifest import ontology_file_manifest
from datamodel_workflow.routes import ontology_publication as ontology
from datamodel_workflow.routes import ontology_branches
from datamodel_workflow.routes.ontology import create_ontology_router
from tests.support.snapshots import catalog


HEAD = "a" * 40
CREATED = "c" * 40
TTL = (
    "<https://example.org/Person> a <http://www.w3.org/2002/07/owl#Class> ; "
    '<http://www.w3.org/2000/01/rdf-schema#label> "Person"@en .'
)


def uploads():
    return [{"id": entry.id, "ttl_content": TTL} for entry in ontology_file_manifest()]


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["resolve", "recheck", None])
async def test_publish_requires_verified_head_before_branch_advance(
    monkeypatch, failure
):
    base = ResolvedRef("HisQu/Ontology-Development", "branch", "main", HEAD, "verified")
    resolve = Mock(
        side_effect=[
            StaleSnapshotError("fixture", code="snapshot.source.freshness_unverified")
            if failure == "resolve"
            else base,
            StaleSnapshotError("fixture", code="snapshot.source.freshness_unverified")
            if failure == "recheck"
            else base,
        ]
    )
    monkeypatch.setattr(
        github_io, "get_snapshot_source", lambda: SimpleNamespace(resolve_ref=resolve)
    )
    reads = []

    def read(repo, path, *, ref_type, ref_name):
        reads.append((ref_type, ref_name))
        return "Previous changelog", ref_name, "b" * 40

    monkeypatch.setattr(ontology_source, "read_github_file_at_ref", read)
    monkeypatch.setattr(ontology, "get_tag_ref_sha", lambda *_: None)
    monkeypatch.setattr(
        ontology_source, "git_request", Mock(return_value={"tree": {"sha": "tree"}})
    )
    commit = Mock(return_value=CREATED)
    advance = Mock()
    tag = Mock()
    metadata = AsyncMock()
    monkeypatch.setattr(ontology_source, "commit_files", commit)
    monkeypatch.setattr(ontology_source, "advance_branch", advance)
    monkeypatch.setattr(ontology, "create_tag_ref", tag)
    monkeypatch.setattr(
        ontology.branch_storage, "update_branch_latest_version", metadata
    )
    payload = OntologyUploadRequest.model_validate(
        {
            "version": "9.9.9",
            "branch": "main",
            "changelog_entry": "fixture",
            "ontology_files": uploads(),
            "annotation_labels": ["Person"],
        }
    )

    async def publish():
        return await ontology._upload_ontology_files_to_github(
            payload=payload,
            http_request=Request({"type": "http", "headers": []}),
            current_user={"_id": "fixture"},
            branch_context=ontology.branch_storage.build_branch_context("main"),
        )

    if failure:
        with pytest.raises(HTTPException) as caught:
            await publish()
        assert caught.value.status_code == 409
        advance.assert_not_called()
        tag.assert_not_called()
        metadata.assert_not_awaited()
    else:
        response, _ = await publish()
        assert response["commit"] == CREATED
        advance.assert_called_once_with(ontology.ONTOLOGY_REPO_NAME, "main", CREATED)
        tag.assert_called_once_with(ontology.ONTOLOGY_REPO_NAME, "main_v9.9.9", CREATED)
        metadata.assert_awaited_once_with("main", "9.9.9")
    assert commit.call_count == (0 if failure == "resolve" else 1)
    assert reads == ([] if failure == "resolve" else [("commit", HEAD)])
    if commit.called:
        assert commit.call_args.kwargs["parent_commit"] == HEAD
        assert len(commit.call_args.args[1]) == 16


@pytest.mark.parametrize(
    "configuration", ["publication_repository", "snapshot_catalog"]
)
@pytest.mark.parametrize(
    "path",
    [
        "/api/github_ontology/upload",
        "/api/github_ontology/branches",
        "/api/ontology/merge-publish",
    ],
)
def test_thread_publication_configuration_closes_legacy_bypasses(
    monkeypatch, path, configuration
):
    settings = (
        ApplicationSettings(snapshot_catalog=catalog())
        if configuration == "snapshot_catalog"
        else ApplicationSettings(workflow={"publication_repository": "HisQu/fixture"})
    )
    # An unconfigured legacy adapter is still available; this is a settings guard.
    ontology.require_legacy_publication(
        ontology_source.legacy_ontology_publication_allowed(ApplicationSettings())
    )
    payload = {
        "ontology_files": uploads(),
        "annotation_labels": ["Person"],
        "changelog_entry": "fixture",
    }
    if path.endswith("branches"):
        payload.update({"branch_slug": "draft"})
    elif path.endswith("merge-publish"):
        payload.update(
            {
                "regest_id": "1",
                "version": "0.1.0",
                "ontology_identity": {"branch": "main", "version": "1.0.0"},
                "tbox": TTL,
                "abox": TTL,
            }
        )
    else:
        payload.update({"version": "1.0.0"})
    app = FastAPI()
    app.include_router(
        create_ontology_router(
            legacy_publication=ontology_source.legacy_ontology_publication_allowed(
                settings
            ),
            source=ontology_source.OntologyReadSource(settings),
        )
    )
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "reviewer"}
    write = Mock(
        side_effect=AssertionError("legacy publication bypassed release review")
    )
    for symbol in ("commit_files", "advance_branch"):
        monkeypatch.setattr(ontology_source, symbol, write)
    monkeypatch.setattr(ontology, "create_tag_ref", write)
    monkeypatch.setattr(ontology_branches, "create_branch_at_commit", write)
    with TestClient(app) as client:
        response = client.post(path, json=payload)
    assert response.status_code == 409, response.text
    assert "reviewed thread publication" in response.json()["detail"]
    write.assert_not_called()
