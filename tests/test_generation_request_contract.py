import pytest

from src.datamodel_workflow.api_models import OntologyReviewResponse
from src.datamodel_workflow.api_models import OntologyGenerateRequest
from src.datamodel_workflow.api_models import OntologyBranchCreateRequest
from src.datamodel_workflow.api_models import OntologyUploadRequest
from src.datamodel_workflow.api_models import E2EOntologyConfig
from src.datamodel_workflow.ontology_contracts import (
    OntologyGenerateStartResponse,
    OntologyGeneratedData,
    OntologyGenerationTerminalResult,
    OntologyProgressResponse,
    build_ontology_generation_request_data,
    normalize_ontology_generation_payload,
)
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
    assert request.ontology_example_limit is None
    assert request.max_output_tokens is None
    assert request.output_safety_margin_tokens == 4_096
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
        ttl_content="ttl",
        changelog_entry="Release",
    )

    assert request.branch == "feature_foo"
    assert request.version == "2.0.0"


def test_legacy_branch_create_request_keeps_canonical_default_version():
    request = OntologyBranchCreateRequest(
        branch_slug="feature_foo",
        ttl_content="ttl",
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
        annotation_override={
            "header_entities": [{"type": "PER", "value": "Otto"}],
            "subentry_entities": [],
        },
        ontology_example_limit=1,
        max_output_tokens=20_000,
        output_safety_margin_tokens=4_096,
        require_exact_prompt_tokens=True,
    )

    assert payload["use_only_existing_ontology_terms"] is True
    assert payload["allow_text_interpretation"] is True
    assert payload["include_annotations"] is True
    assert payload["context_mode"] == "rag"
    assert payload["annotation_override"]["header_entities"] == [
        {"type": "PER", "value": "Otto"}
    ]
    assert payload["ontology_example_limit"] == 1
    assert payload["max_output_tokens"] == 20_000
    assert payload["output_safety_margin_tokens"] == 4_096
    assert payload["require_exact_prompt_tokens"] is True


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


def test_normalize_failure_prefers_specific_error_over_generic_message():
    outcome = normalize_ontology_generation_payload(
        {
            "status": "error",
            "message": "Ontology generation failed.",
            "error": "Stage 1 reached the provider output length limit.",
        }
    )

    assert outcome.error == "Stage 1 reached the provider output length limit."


def test_normalize_payload_keeps_nested_prompts_for_result_shape():
    outcome = normalize_ontology_generation_payload(
        {
            "result": {
                "explanation": "exp",
                "tbox": "tbox",
                "abox": "abox",
                "rawTtlOutput": "# --- TBOX ---\n:t a owl:Class .",
                "timingScopes": {
                    "stage1_pipeline": {
                        "duration_seconds": 3.5,
                        "timing_source": "opa_server_wall_clock",
                    }
                },
                "prompts": {
                    "system": "nested sys",
                    "user": "nested user",
                },
                "ontologyContext": {
                    "workspace": "canonical",
                    "synced": False,
                    "ontology_ref": {"ref_name": "feature/foo"},
                },
                "promptTokenReport": {"stage1": {"total_tokens": 242_274}},
                "providerRunMetadata": {
                    "stage1": {
                        "completion_params": {"max_tokens": 18_975},
                        "context_window_adjustment": {
                            "requested_max_tokens": 20_000,
                            "effective_max_tokens": 18_975,
                        },
                    }
                },
                "annotationOverrideUsed": True,
                "examples_used": 0,
                "ontologyRef": {
                    "repo": "HisQu/Ontology-Development",
                    "ref_type": "branch",
                    "ref_name": "feature/foo",
                    "file_path": "files/processed/rg_ontology.ttl",
                    "ttl_sha256": ttl_sha256("ttl"),
                    "ontology_family_id": "HisQu/Ontology-Development",
                },
            },
        }
    )

    assert outcome.error is None
    assert outcome.data is not None
    generated_data = outcome.data
    assert generated_data.prompts.system == "nested sys"
    assert generated_data.prompts.user == "nested user"
    assert generated_data.raw_ttl_output == "# --- TBOX ---\n:t a owl:Class ."
    assert generated_data.timing_scopes["stage1_pipeline"]["duration_seconds"] == 3.5
    assert generated_data.ontology_ref is not None
    assert generated_data.ontology_ref.ref_name == "feature/foo"
    assert generated_data.ontology_context["workspace"] == "canonical"
    assert generated_data.ontology_context["ontology_ref"]["ref_name"] == "feature/foo"
    assert generated_data.prompt_token_report["stage1"]["total_tokens"] == 242_274
    assert generated_data.annotation_override_used is True
    assert generated_data.examples_used == 0
    assert (
        generated_data.provider_run_metadata["stage1"]["context_window_adjustment"][
            "effective_max_tokens"
        ]
        == 18_975
    )


def test_normalize_payload_supports_legacy_flat_shape():
    outcome = normalize_ontology_generation_payload(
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

    assert outcome.error is None
    assert outcome.data is not None
    generated_data = outcome.data
    assert generated_data.explanation == "exp"
    assert generated_data.prompts.system == "legacy sys"


def test_generated_data_preserves_alias_fields_across_worker_round_trip():
    generated_data = OntologyGeneratedData(
        explanation="exp",
        rawTtlOutput="# --- TBOX ---\n:t a owl:Class .",
        timingScopes={"stage2_pipeline": {"duration_seconds": 2.25}},
        promptTokenReport={"stage1": {"total_tokens": 242_274}},
        providerRunMetadata={"stage1": {"completion_params": {"max_tokens": 18_975}}},
        annotationOverrideUsed=True,
        examples_used=0,
    )

    restored = OntologyGeneratedData.model_validate(generated_data.model_dump())

    assert restored.prompt_token_report["stage1"]["total_tokens"] == 242_274
    assert (
        restored.provider_run_metadata["stage1"]["completion_params"]["max_tokens"]
        == 18_975
    )
    assert restored.annotation_override_used is True
    assert restored.raw_ttl_output == "# --- TBOX ---\n:t a owl:Class ."
    assert restored.timing_scopes["stage2_pipeline"]["duration_seconds"] == 2.25
    assert restored.examples_used == 0


def test_normalize_payload_returns_error_for_unexpected_shape():
    outcome = normalize_ontology_generation_payload({"foo": "bar"})
    assert outcome.data is None
    assert outcome.error is not None
    assert "unexpected response format" in outcome.error.lower()


def test_normalize_payload_retains_invalid_stage2_output_in_diagnostics():
    outcome = normalize_ontology_generation_payload(
        {
            "error": "The AI produced invalid Turtle format.",
            "designerResponse": "# Ontology design\n\nRetain this exact plan.",
            "rawTtlOutput": "```ttl\ninvalid\n```",
            "rawTtlOutputObserved": True,
            "timingScopes": {"opa_total": {"duration_seconds": 1.2}},
            "stagePrompts": {"stage2": {"system": "sys", "user": "usr"}},
        }
    )

    assert outcome.data is None
    assert outcome.error == "The AI produced invalid Turtle format."
    assert outcome.diagnostics["designerResponse"] == (
        "# Ontology design\n\nRetain this exact plan."
    )
    assert outcome.diagnostics["rawTtlOutput"] == "```ttl\ninvalid\n```"
    assert outcome.diagnostics["stagePrompts"]["stage2"]["user"] == "usr"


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
            "file_path": "files/processed/rg_ontology.ttl",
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
