from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.datamodel_workflow.auth import get_authorized_user
from src.datamodel_workflow.github_io import ONTOLOGY_TTL_PROCESSED, ONTOLOGY_TTL_RAW
from src.datamodel_workflow.ontology_refs import ttl_sha256
from src.datamodel_workflow.routes import ontology as ontology_routes
from src.datamodel_workflow.routes.ontology import create_ontology_router


def _build_test_client() -> TestClient:
    app = FastAPI()
    app.include_router(create_ontology_router(schedule_progress_update=lambda *_: None))
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "user-1"}
    return TestClient(app)


def test_get_ontology_files_by_ref_returns_explicit_ref_payload(monkeypatch):
    def _fake_get_file_from_ref(repo_name, file_path, *, ref_type, ref_name):
        assert repo_name == ontology_routes.ONTOLOGY_REPO_NAME
        assert ref_type == "branch"
        assert ref_name == "feature/foo"
        content = "RAW_TTL" if file_path == ONTOLOGY_TTL_RAW else "PROCESSED_TTL"
        return content, f"commit-{file_path}", f"blob-{file_path}"

    monkeypatch.setattr(
        ontology_routes, "_get_file_from_ref", _fake_get_file_from_ref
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
    assert payload["files"]["ttl_processed"]["ttl_sha256"] == ttl_sha256(
        "PROCESSED_TTL"
    )
    assert payload["ontology_ref"] == {
        "repo": "HisQu/Ontology-Development",
        "ref_type": "branch",
        "ref_name": "feature/foo",
        "base_ref_name": "main",
        "commit_sha": f"commit-{ONTOLOGY_TTL_PROCESSED}",
        "file_path": ONTOLOGY_TTL_PROCESSED,
        "ttl_sha256": ttl_sha256("PROCESSED_TTL"),
        "ontology_family_id": "HisQu/Ontology-Development",
    }
