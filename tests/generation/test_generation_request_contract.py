from typing import ClassVar

from datamodel_workflow.api_models import OntologyReviewResponse
from datamodel_workflow.api_models import OntologyBranchCreateRequest
from datamodel_workflow.api_models import OntologyUploadRequest
from datamodel_workflow.api_models import (
    OntologyMergeDecision,
    OntologyMergePublishRequest,
)
import pytest
from pydantic import ValidationError
from datamodel_workflow.ontology_refs import build_ontology_ref, ttl_sha256
from datamodel_workflow.routes.ontology_review import (
    build_generated_data_from_ontology_entry,
    _load_prompts_from_debug_output,
)
import datamodel_workflow.routes.ontology_review as ontology_routes


def test_ontology_upload_request_uses_identity_as_write_target():
    request = OntologyUploadRequest(
        ontology_identity={"branch": "feature_foo", "version": "2.0.0"},
        ontology_files=[{"id": "rgo_core", "ttl_content": "ttl"}],
        annotation_labels=["Person"],
        changelog_entry="Release",
    )

    assert request.branch == "feature_foo"
    assert request.version == "2.0.0"
    assert request.annotation_labels == ["Person"]


def test_legacy_branch_create_request_keeps_canonical_default_version():
    request = OntologyBranchCreateRequest(
        branch_slug="feature_foo",
        ontology_files=[{"id": "rgo_core", "ttl_content": "ttl"}],
        changelog_entry="Initial branch",
    )

    assert request.ontology_identity.branch == "feature_foo"
    assert request.ontology_identity.version == "0.1.0"
    assert request.annotation_labels is None


@pytest.mark.parametrize("operation", ["merge", "reject"])
def test_merge_document_choice_belongs_only_to_add_decisions(operation):
    with pytest.raises(ValidationError) as failure:
        OntologyMergeDecision(
            operation=operation,
            source_iri="https://example.org/Source",
            target_iri="https://example.org/Target" if operation == "merge" else None,
            target_document="data/rgo_core.ttl",
        )
    assert failure.value.errors()[0]["type"] == "value_error"
    assert (
        OntologyMergeDecision(
            operation="add",
            source_iri="https://example.org/Source",
            target_document="data/rgo_core.ttl",
        ).target_document
        == "data/rgo_core.ttl"
    )


def test_merge_publish_separates_source_version_from_target_release_and_file_set():
    request = OntologyMergePublishRequest(
        regest_id="r1",
        version="1.5.8",
        branch="feature_foo",
        ontology_identity={"branch": "feature_foo", "version": "1.5.9"},
        ontology_files=[{"id": "rgo_core", "ttl_content": "ttl"}],
        annotation_labels=["Person"],
        changelog_entry="Merge review",
        tbox="",
        abox="",
    )
    assert request.version == "1.5.8"
    assert request.ontology_identity.version == "1.5.9"
    assert request.ontology_files[0].id == "rgo_core"
    assert request.annotation_labels == ["Person"]
    assert request.ttl_content is None


def test_ttl_sha256_is_stable_for_exact_payload():
    assert ttl_sha256("@prefix : <x> .\n") == ttl_sha256("@prefix : <x> .\n")
    assert ttl_sha256("@prefix : <x> .\n") != ttl_sha256("@prefix : <y> .\n")


def test_build_ontology_ref_normalizes_repo_and_hashes_ttl():
    ref = build_ontology_ref(
        ref_type="tag",
        ref_name="feature_x_v1.2.3",
        base_ref_name="feature_x",
        ttl_content="ttl payload",
        repo_name="Ontology-Development",
    )

    assert ref.repo == "HisQu/Ontology-Development"
    assert ref.ref_type == "tag"
    assert ref.ref_name == "feature_x_v1.2.3"
    assert ref.base_ref_name == "feature_x"
    assert ref.ttl_sha256 == ttl_sha256("ttl payload")


def test_review_contract_defaults_prompts_when_missing():
    response = OntologyReviewResponse.model_validate(
        {
            "success": True,
            "data": {
                "explanation": "exp",
                "tbox": "tbox",
                "abox": "abox",
            },
        }
    )

    assert response.data.prompts.system == ""
    assert response.data.prompts.user == ""


def test_build_generated_data_from_entry_parses_stringified_prompts():
    class _Entry:
        explanation = "exp"
        tbox = "tbox"
        abox = "abox"
        prompts = '{"system": "sys prompt", "user": "usr prompt"}'
        ontology_ref: ClassVar[dict[str, str]] = {
            "repo": "HisQu/Ontology-Development",
            "ref_type": "tag",
            "ref_name": "main_v1.0.0",
            "file_path": "files/processed/rg_ontology.ttl",
            "ttl_sha256": ttl_sha256("ttl"),
            "ontology_family_id": "HisQu/Ontology-Development",
        }
        ontology_context: ClassVar[dict[str, str]] = {"workspace": "canonical"}
        private_metadata: ClassVar[dict[str, str]] = {
            "private": "archived internal blob"
        }

    payload = build_generated_data_from_ontology_entry(_Entry())

    assert payload.explanation == "exp"
    assert payload.prompts.system == "sys prompt"
    assert payload.prompts.user == "usr prompt"
    assert payload.ontology_ref is not None
    assert payload.ontology_ref.ref_name == "main_v1.0.0"
    assert payload.tbox == "tbox"
    assert payload.abox == "abox"
    public = payload.model_dump(by_alias=True)
    assert {"ontology_context", "ontologyContext", "private_metadata"}.isdisjoint(
        public
    )


def test_build_generated_data_from_entry_normalizes_prompt_cr_artifacts():
    class _Entry:
        explanation = "exp"
        tbox = "tbox"
        abox = "abox"
        prompts: ClassVar[dict[str, str]] = {
            "system": "line1\\r\\nline2\r\nline3",
            "user": "u1\\ru2\ru3",
        }

    payload = build_generated_data_from_ontology_entry(_Entry())

    assert payload.prompts.system == "line1\nline2\nline3"
    assert payload.prompts.user == "u1\nu2\nu3"


def test_build_generated_data_uses_debug_output_when_prompts_empty(monkeypatch):
    class _Entry:
        explanation = "exp"
        tbox = "tbox"
        abox = "abox"
        prompts: ClassVar[dict[str, str]] = {}
        regest_id = "reg-legacy"
        version = "1.0.0"

    def _fake_load_prompts(regest_id: str, version: str):
        assert regest_id == "reg-legacy"
        assert version == "1.0.0"
        return {"system": "debug sys", "user": "debug usr"}

    monkeypatch.setattr(
        ontology_routes,
        "_load_prompts_from_debug_output",
        _fake_load_prompts,
    )

    payload = build_generated_data_from_ontology_entry(_Entry())

    assert payload.explanation == "exp"
    assert payload.prompts.system == "debug sys"
    assert payload.prompts.user == "debug usr"


def test_load_prompts_from_debug_output_returns_empty_for_missing_file():
    prompts = _load_prompts_from_debug_output("missing-regest", "0.0.0")
    assert prompts == {}
