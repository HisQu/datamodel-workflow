"""Publication never starts from an unavailable or changed branch head."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import HTTPException, Request

from datamodel_workflow.api_models import OntologyUploadRequest
from datamodel_workflow.datamodel_snapshots.source import ResolvedRef, StaleSnapshotError
from datamodel_workflow.routes import ontology_publication as ontology
from datamodel_workflow.routes import ontology_branches
from datamodel_workflow.routes.ontology import create_ontology_router


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["resolve", "recheck"])
async def test_publish_rejects_unverified_head_before_any_write(monkeypatch, failure):
    base = ResolvedRef("HisQu/Ontology-Development", "branch", "main", "a" * 40, "verified")
    resolve = Mock(return_value=base)
    recheck = Mock()
    (resolve if failure == "resolve" else recheck).side_effect = StaleSnapshotError("fixture")
    source = SimpleNamespace(resolve_ref=resolve, require_fresh_for_publish=recheck)
    monkeypatch.setattr(ontology, "get_snapshot_source", lambda: source)
    monkeypatch.setattr(ontology, "process_ttl_content", lambda content: content)
    monkeypatch.setattr(ontology, "generate_annotation_guidelines", lambda *args: "guidelines")
    reads = []

    def read(repo, path, *, ref_type, ref_name):
        reads.append((ref_type, ref_name))
        return "Person", ref_name, "b" * 40

    monkeypatch.setattr(ontology, "_get_file_from_ref", read)
    write = Mock(side_effect=AssertionError("Unverified publication attempted a write"))
    monkeypatch.setattr(ontology, "_put_github_file", write)
    payload = OntologyUploadRequest(
        version="9.9.9", branch="main", changelog_entry="fixture",
        ttl_content="<https://example.org/Person> a <http://www.w3.org/2002/07/owl#Class> .",
    )
    with pytest.raises(HTTPException) as caught:
        await ontology._upload_ontology_files_to_github(
            payload=payload, http_request=Request({"type": "http", "headers": []}),
            current_user={"_id": "fixture"},
            branch_context=SimpleNamespace(branch_slug="main", github_branch="main"),
        )
    assert caught.value.status_code == 409
    write.assert_not_called()
    assert reads == ([] if failure == "resolve" else [("commit", "a" * 40)])


@pytest.mark.parametrize("path,payload", [
    ("/api/github_ontology/upload", {"version": "1.0.0", "ttl_content": "fixture", "changelog_entry": "fixture"}),
    ("/api/github_ontology/branches", {"branch_slug": "draft", "ttl_content": "fixture", "changelog_entry": "fixture"}),
    ("/api/ontology/merge-publish", {"regest_id": "1", "version": "1.0.0", "ontology_identity": {"branch": "main", "version": "1.0.0"}, "ttl_content": "fixture", "changelog_entry": "fixture", "tbox": "fixture", "abox": "fixture"}),
])
def test_thread_publication_configuration_closes_legacy_bypasses(monkeypatch, path, payload):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from datamodel_workflow.auth import get_authorized_user
    from datamodel_workflow.application_settings import ApplicationSettings
    settings = ApplicationSettings(workflow={"publication_repository": "HisQu/fixture"})
    app = FastAPI()
    app.include_router(create_ontology_router(settings=settings))
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "reviewer"}
    write = Mock(side_effect=AssertionError("legacy publication bypassed release review"))
    for owner in (ontology, ontology_branches):
        monkeypatch.setattr(owner, "_put_github_file", write)
        monkeypatch.setattr(owner, "create_tag_ref", write)
    monkeypatch.setattr(ontology_branches, "create_branch_ref", write)
    with TestClient(app) as client:
        response = client.post(path, json=payload)
    assert response.status_code == 409, response.text
    assert "reviewed thread publication" in response.json()["detail"]
    write.assert_not_called()
