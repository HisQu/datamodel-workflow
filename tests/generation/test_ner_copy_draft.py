from datetime import datetime, UTC
from types import SimpleNamespace
import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from datamodel_workflow import branch_storage
from datamodel_workflow.auth import get_authorized_user
from datamodel_workflow.generation_placeholders import (
    GENERATION_PLACEHOLDER_TYPE,
    GENERATION_PLACEHOLDER_VALUE,
)
from datamodel_workflow.routes import ner as ner_module
from datamodel_workflow.routes.ner import create_ner_router


def _build_test_client() -> TestClient:
    app = FastAPI()
    app.include_router(create_ner_router())
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "user-1"}
    return TestClient(app)


def _annotation(version: str, *, placeholder: bool = False) -> SimpleNamespace:
    return SimpleNamespace(
        regest_id="10206519",
        version=version,
        header_entities=[{"type": "Person", "value": "Abardus", "start": 0, "end": 7}],
        subentry_entities=[
            {
                "type": "Ort",
                "value": "Rom",
                "subentry_index": 0,
                "start": 13,
                "end": 16,
            }
        ],
        type=GENERATION_PLACEHOLDER_TYPE if placeholder else None,
        value=GENERATION_PLACEHOLDER_VALUE if placeholder else None,
        dependency={"ner_commit": "source-commit"},
        created_at=datetime(2026, 8, 31, tzinfo=UTC),
    )


def test_list_copy_sources_excludes_target_version_and_placeholders(monkeypatch):
    async def _fake_resolve_branch(_branch):
        return branch_storage.build_branch_context("main")

    async def _fake_get_annotations(_branch_context, _regest_id):
        return [
            _annotation("1.5.9"),
            _annotation("1.6.0"),
            _annotation("1.5.8", placeholder=True),
        ]

    monkeypatch.setattr(
        ner_module.branch_storage,
        "resolve_branch_context",
        _fake_resolve_branch,
    )
    monkeypatch.setattr(
        ner_module.branch_storage,
        "get_annotated_regests_by_regest_id",
        _fake_get_annotations,
    )

    response = _build_test_client().get(
        "/api/ner/copy-sources/10206519",
        params={"branch": "main", "target_version": "v1.6.0"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["data"]["versions"] == [
        {
            "version": "1.5.9",
            "created_at": "2026-08-31T00:00:00+00:00",
            "header_entity_count": 1,
            "subentry_entity_count": 1,
        }
    ]


def test_list_ner_versions_includes_existing_placeholders(monkeypatch):
    async def _fake_resolve_branch(_branch):
        return branch_storage.build_branch_context("main")

    async def _fake_get_annotations(_branch_context, _regest_id):
        return [
            _annotation("1.5.9"),
            _annotation("1.6.0", placeholder=True),
        ]

    monkeypatch.setattr(
        ner_module.branch_storage,
        "resolve_branch_context",
        _fake_resolve_branch,
    )
    monkeypatch.setattr(
        ner_module.branch_storage,
        "get_annotated_regests_by_regest_id",
        _fake_get_annotations,
    )

    response = _build_test_client().get(
        "/api/ner/versions/10206519",
        params={"branch": "main"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["data"]["versions"] == [
        {"version": "1.6.0", "generation_placeholder": True},
        {"version": "1.5.9", "generation_placeholder": False},
    ]


def test_create_copy_draft_writes_copied_entities_for_target_version(
    monkeypatch,
):
    created_annotations = []
    source_annotation = _annotation("1.5.9")

    async def _fake_resolve_branch(_branch):
        return branch_storage.build_branch_context("main")

    async def _fake_get_annotation(_branch_context, _regest_id, version):
        if version == "1.5.9":
            return source_annotation
        return None

    async def _fake_add_annotation(_branch_context, annotation_data):
        created_annotations.append(annotation_data)
        return "copied-annotation-id"

    monkeypatch.setattr(
        ner_module.branch_storage,
        "resolve_branch_context",
        _fake_resolve_branch,
    )
    monkeypatch.setattr(
        ner_module.branch_storage,
        "get_annotated_regest_by_id_and_version",
        _fake_get_annotation,
    )
    monkeypatch.setattr(
        ner_module.branch_storage,
        "add_annotated_regest",
        _fake_add_annotation,
    )

    response = _build_test_client().post(
        "/api/ner/copy-draft",
        json={
            "regest_id": "10206519",
            "source_version": "v1.5.9",
            "target_version": "v1.6.0",
            "branch": "main",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["data"]["version"] == "1.6.0"
    assert payload["data"]["source_version"] == "1.5.9"
    assert payload["data"]["header_entities"] == source_annotation.header_entities
    assert payload["data"]["subentry_entities"] == source_annotation.subentry_entities
    assert payload["data"]["generation_placeholder"] is True

    assert len(created_annotations) == 1
    copied_annotation = created_annotations[0]
    assert copied_annotation.regest_id == "10206519"
    assert copied_annotation.version == "1.6.0"
    assert [
        entity.model_dump(exclude_none=True)
        for entity in copied_annotation.header_entities
    ] == source_annotation.header_entities
    assert [
        entity.model_dump(exclude_none=True)
        for entity in copied_annotation.subentry_entities
    ] == source_annotation.subentry_entities
    assert copied_annotation.type == GENERATION_PLACEHOLDER_TYPE
    assert copied_annotation.value == GENERATION_PLACEHOLDER_VALUE
    assert copied_annotation.dependency.model_dump(exclude_none=True) == {
        "ner_commit": "source-commit"
    }


@pytest.mark.parametrize("duplicate", [True, False])
def test_copy_draft_distinguishes_conflict_from_internal_failure(
    monkeypatch, caplog, duplicate
):
    async def resolve(_branch):
        return branch_storage.build_branch_context("main")

    async def read(_context, _record_id, version):
        return _annotation("1.5.9") if version == "1.5.9" else None

    async def write(_context, _data):
        if duplicate:
            raise branch_storage.AnnotationAlreadyExists
        raise ValueError("private vendor detail and source text")

    monkeypatch.setattr(branch_storage, "resolve_branch_context", resolve)
    monkeypatch.setattr(branch_storage, "get_annotated_regest_by_id_and_version", read)
    monkeypatch.setattr(branch_storage, "add_annotated_regest", write)
    response = _build_test_client().post(
        "/api/ner/copy-draft",
        json={
            "regest_id": "10206519",
            "source_version": "1.5.9",
            "target_version": "1.6.0",
            "branch": "main",
        },
    )
    assert response.status_code == (409 if duplicate else 500)
    if not duplicate:
        detail = response.json()["detail"]
        assert detail["code"] == "internal_error" and detail["error_id"]
    assert "private vendor" not in response.text + caplog.text
