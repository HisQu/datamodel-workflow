import pytest
from fastapi import HTTPException

from src.datamodel_workflow.api_models import OntologyReviewResponse
from src.datamodel_workflow.api_models import OntologyGenerateRequest
from src.datamodel_workflow.api_models import OntologyBranchCreateRequest
from src.datamodel_workflow.api_models import OntologyMergeDecision
from src.datamodel_workflow.api_models import OntologyMergePublishRequest
from src.datamodel_workflow.api_models import OntologyUploadRequest
from src.datamodel_workflow.api_models import E2EOntologyConfig
from src.datamodel_workflow.ontology_contracts import (
    OntologyGenerateStartResponse,
    OntologyGenerationTerminalResult,
    OntologyProgressResponse,
    build_ontology_generation_request_data,
    normalize_ontology_generation_payload,
)
from src.datamodel_workflow.ontology_file_manifest import generation_context_entry
from src.datamodel_workflow.ontology_refs import build_ontology_ref, ttl_sha256
from src.datamodel_workflow.settings import DEFAULT_ONTOLOGY_MODEL_NAME
from src.datamodel_workflow.routes.ontology import (
    _build_generated_data_from_ontology_entry,
    _load_prompts_from_debug_output,
)
import src.datamodel_workflow.routes.ontology as ontology_routes


def test_ontology_generate_request_defaults_use_only_existing_to_false():
    request = OntologyGenerateRequest(
        regest_id="10100011",
        version="1.5.8",
        annotation_version="1.5.8",
        ontology_version="1.5.8",
        user_input="Modelliere das Regest.",
    )

    assert request.use_only_existing_ontology_terms is False
    assert request.allow_text_interpretation is False
    assert request.include_annotations is True
    assert request.model_name == DEFAULT_ONTOLOGY_MODEL_NAME
    assert request.ontology_identity.branch == "main"
    assert request.ontology_identity.version == "1.5.8"
    assert request.ontology_identity.tag_name == "main_v1.5.8"


def test_ontology_generate_request_accepts_identity_without_loose_fields():
    request = OntologyGenerateRequest(
        regest_id="10100011",
        version="1.5.8",
        annotation_version="1.5.8",
        ontology_identity={"branch": "feature_foo", "version": "1.2.3"},
        user_input="Modelliere das Regest.",
    )

    assert request.branch == "feature_foo"
    assert request.ontology_version == "1.2.3"
    assert request.ontology_identity.tag_name == "feature_foo_v1.2.3"


def test_ontology_start_response_exposes_worker_timeout_to_clients():
    response = OntologyGenerateStartResponse(
        success=True,
        message="started",
        session_id="session-1",
        ontology_id="ontology-1",
        worker_timeout_seconds=10800,
        ontology_identity={"branch": "feature_foo", "version": "1.2.3"},
        include_annotations=True,
        use_only_existing_ontology_terms=True,
        allow_text_interpretation=False,
        context_mode_requested="rag",
        context_mode_effective="rag",
        context_mode_threshold_tokens=250000,
        context_mode_estimated_ontology_tokens=1000,
        context_mode_context_window_tokens=262144,
        context_mode_context_window_source="catalog",
        context_mode_token_count_source="estimate",
        context_mode_context_exceeded=False,
        context_mode_show_overflow_warning=False,
    )

    assert response.worker_timeout_seconds == 10800


def test_ontology_generate_request_rejects_conflicting_loose_identity():
    with pytest.raises(ValueError, match="conflicts"):
        OntologyGenerateRequest(
            regest_id="10100011",
            version="1.5.8",
            branch="main",
            ontology_version="1.2.3",
            ontology_identity={"branch": "feature_foo", "version": "1.2.3"},
            user_input="Modelliere das Regest.",
        )


def test_ontology_upload_request_uses_identity_as_write_target():
    request = OntologyUploadRequest(
        ontology_identity={"branch": "feature_foo", "version": "2.0.0"},
        ontology_files=[{"id": "rgo_core", "ttl_content": "ttl"}],
        changelog_entry="Release",
    )

    assert request.branch == "feature_foo"
    assert request.version == "2.0.0"


def test_ontology_merge_decision_accepts_add_target_document():
    request = OntologyMergeDecision(
        operation="add",
        source_iri="rgo:MandateFactoid",
        target_document="data/rgo_core.ttl",
    )

    assert request.target_document == "data/rgo_core.ttl"


def test_ontology_merge_publish_request_accepts_file_set():
    request = OntologyMergePublishRequest(
        regest_id="10100011",
        version="1.5.8",
        branch="feature_foo",
        ontology_identity={"branch": "feature_foo", "version": "1.5.9"},
        ontology_files=[
            {"id": "rgo_core", "ttl_content": "@prefix : <https://hisqu.de/rgo#> ."}
        ],
        changelog_entry="Merge review",
        tbox="@prefix : <https://hisqu.de/rgo#> .",
        abox="@prefix : <https://hisqu.de/rgo#> .",
    )

    assert request.ontology_files[0].id == "rgo_core"
    assert request.ttl_content is None



def test_branch_create_request_keeps_canonical_default_version():
    request = OntologyBranchCreateRequest(
        branch_slug="feature_foo",
        ontology_files=[{"id": "rgo_core", "ttl_content": "ttl"}],
        changelog_entry="Initial branch",
    )

    assert request.ontology_identity.branch == "feature_foo"
    assert request.ontology_identity.version == "0.1.0"


def test_e2e_ontology_config_uses_shared_default_ontology_model_name():
    config = E2EOntologyConfig(
        version="1.5.8",
        ontology_version="1.5.8",
        user_input="Modelliere das Regest.",
    )
    assert config.model_name == DEFAULT_ONTOLOGY_MODEL_NAME


def test_build_generation_request_data_includes_toggle_true():
    payload = build_ontology_generation_request_data(
        user_id="u1",
        regest_id="10100011",
        user_input="Modelliere das Regest.",
        min_example_version="0.0.0",
        ttl_content="ttl",
        context_mode="rag",
        use_only_existing_ontology_terms=True,
        allow_text_interpretation=True,
        include_annotations=True,
    )

    assert payload["use_only_existing_ontology_terms"] is True
    assert payload["allow_text_interpretation"] is True
    assert payload["include_annotations"] is True
    assert payload["context_mode"] == "rag"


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


def test_build_generation_request_data_includes_ontology_ref():
    ontology_ref = build_ontology_ref(
        ref_type="branch",
        ref_name="feature/foo",
        ttl_content="ttl",
        base_ref_name="main",
    )
    payload = build_ontology_generation_request_data(
        user_id="u1",
        regest_id="10100011",
        user_input="Modelliere das Regest.",
        min_example_version="0.0.0",
        ttl_content="ttl",
        context_mode="rag",
        use_only_existing_ontology_terms=True,
        allow_text_interpretation=True,
        include_annotations=True,
        ontology_ref=ontology_ref,
    )

    assert payload["ontology_ref"]["ref_type"] == "branch"
    assert payload["ontology_ref"]["ref_name"] == "feature/foo"
    assert payload["ontology_ref"]["ttl_sha256"] == ttl_sha256("ttl")


def test_build_generation_request_data_includes_stage1_prompt_assembly():
    payload = build_ontology_generation_request_data(
        user_id="u1",
        regest_id="10100011",
        user_input="Modelliere das Regest.",
        min_example_version="0.0.0",
        ttl_content="ttl",
        context_mode="rag",
        use_only_existing_ontology_terms=True,
        allow_text_interpretation=True,
        include_annotations=True,
        stage1_prompt_assembly={
            "system_prompt": "SYS",
            "instruction_prompt": "INSTR",
        },
    )

    assert payload["stage1_prompt_assembly"] == {
        "system_prompt": "SYS",
        "instruction_prompt": "INSTR",
    }


def test_build_generation_request_data_defaults_toggle_to_false_for_none():
    payload = build_ontology_generation_request_data(
        user_id="u1",
        regest_id="10100011",
        user_input="Modelliere das Regest.",
        min_example_version="0.0.0",
        ttl_content="ttl",
        context_mode="rag",
        use_only_existing_ontology_terms=None,
        allow_text_interpretation=None,
        include_annotations=None,
    )

    assert payload["use_only_existing_ontology_terms"] is False
    assert payload["allow_text_interpretation"] is False
    assert payload["include_annotations"] is True


def test_build_generation_request_data_respects_include_annotations_false():
    payload = build_ontology_generation_request_data(
        user_id="u1",
        regest_id="10100011",
        user_input="Modelliere das Regest.",
        min_example_version="0.0.0",
        ttl_content="ttl",
        context_mode="rag",
        use_only_existing_ontology_terms=False,
        allow_text_interpretation=False,
        include_annotations=False,
    )

    assert payload["include_annotations"] is False


def test_normalize_payload_keeps_nested_prompts_for_result_shape():
    generated_data, error = normalize_ontology_generation_payload(
        {
            "result": {
                "explanation": "exp",
                "tbox": "tbox",
                "abox": "abox",
                "prompts": {
                    "system": "nested sys",
                    "user": "nested user",
                },
                "ontologyContext": {
                    "workspace": "canonical",
                    "synced": False,
                    "ontology_ref": {"ref_name": "feature/foo"},
                },
                "ontologyRef": {
                    "repo": "HisQu/Ontology-Development",
                    "ref_type": "branch",
                    "ref_name": "feature/foo",
                    "file_path": generation_context_entry().processed_path,
                    "ttl_sha256": ttl_sha256("ttl"),
                    "ontology_family_id": "HisQu/Ontology-Development",
                },
            },
        }
    )

    assert error is None
    assert generated_data is not None
    assert generated_data.prompts.system == "nested sys"
    assert generated_data.prompts.user == "nested user"
    assert generated_data.ontology_ref is not None
    assert generated_data.ontology_ref.ref_name == "feature/foo"
    assert generated_data.ontology_context["workspace"] == "canonical"
    assert generated_data.ontology_context["ontology_ref"]["ref_name"] == "feature/foo"


def test_normalize_payload_supports_legacy_flat_shape():
    generated_data, error = normalize_ontology_generation_payload(
        {
            "explanation": "exp",
            "tbox": "tbox",
            "abox": "abox",
            "prompts": {
                "system": "legacy sys",
                "user": "legacy user",
            },
        }
    )

    assert error is None
    assert generated_data is not None
    assert generated_data.explanation == "exp"
    assert generated_data.prompts.system == "legacy sys"


def test_normalize_payload_returns_error_for_unexpected_shape():
    generated_data, error = normalize_ontology_generation_payload({"foo": "bar"})
    assert generated_data is None
    assert error is not None
    assert "unexpected response format" in error.lower()


def test_progress_contract_keeps_terminal_payload_shape():
    response = OntologyProgressResponse(
        success=True,
        step="Complete",
        percent=1.0,
        result=OntologyGenerationTerminalResult(
            success=True,
            message="done",
            data={
                "explanation": "exp",
                "tbox": "tbox",
                "abox": "abox",
                "prompts": {"system": "sys", "user": "usr"},
                "ontologyContext": {"workspace": "canonical"},
            },
            ontology_id="oid-1",
        ),
    )

    payload = response.model_dump()
    assert payload["result"]["ontology_id"] == "oid-1"
    assert payload["result"]["data"]["prompts"]["system"] == "sys"
    assert payload["result"]["data"]["ontology_context"]["workspace"] == "canonical"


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
        ontology_ref = {
            "repo": "HisQu/Ontology-Development",
            "ref_type": "tag",
            "ref_name": "main_v1.0.0",
            "file_path": generation_context_entry().processed_path,
            "ttl_sha256": ttl_sha256("ttl"),
            "ontology_family_id": "HisQu/Ontology-Development",
        }
        ontology_context = {"workspace": "canonical"}

    payload = _build_generated_data_from_ontology_entry(_Entry())

    assert payload.explanation == "exp"
    assert payload.prompts.system == "sys prompt"
    assert payload.prompts.user == "usr prompt"
    assert payload.ontology_ref is not None
    assert payload.ontology_ref.ref_name == "main_v1.0.0"
    assert payload.ontology_context["workspace"] == "canonical"


def test_build_generated_data_from_entry_normalizes_prompt_cr_artifacts():
    class _Entry:
        explanation = "exp"
        tbox = "tbox"
        abox = "abox"
        prompts = {
            "system": "line1\\r\\nline2\r\nline3",
            "user": "u1\\ru2\ru3",
        }

    payload = _build_generated_data_from_ontology_entry(_Entry())

    assert payload.prompts.system == "line1\nline2\nline3"
    assert payload.prompts.user == "u1\nu2\nu3"


def test_build_generated_data_uses_debug_output_when_prompts_empty(monkeypatch):
    class _Entry:
        explanation = "exp"
        tbox = "tbox"
        abox = "abox"
        prompts = {}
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

    payload = _build_generated_data_from_ontology_entry(_Entry())

    assert payload.explanation == "exp"
    assert payload.prompts.system == "debug sys"
    assert payload.prompts.user == "debug usr"


def test_load_prompts_from_debug_output_returns_empty_for_missing_file():
    prompts = _load_prompts_from_debug_output("missing-regest", "0.0.0")
    assert prompts == {}
