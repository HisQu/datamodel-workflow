import os

import src.datamodel_workflow.ontology_helpers as helper_module


def test_context_mode_policy_keeps_rag_when_requested():
    policy = helper_module._resolve_context_mode_policy(
        requested_context_mode="rag",
        model_name="gpt-4o",
        ttl_content="x" * 400_000,
        context_window_override=128_000,
    )

    assert policy["requested_context_mode"] == "rag"
    assert policy["effective_context_mode"] == "rag"
    assert policy["threshold_tokens"] == 64_000
    assert policy["context_window_source"] == "unknown"
    assert policy["token_count_source"] == "estimated"
    assert policy["show_overflow_warning"] is False


def test_context_mode_policy_allows_full_ontology_below_threshold():
    policy = helper_module._resolve_context_mode_policy(
        requested_context_mode="full_ontology",
        model_name="gpt-4o",
        ttl_content="x" * 120_000,
        context_window_override=128_000,
    )

    assert policy["requested_context_mode"] == "full_ontology"
    assert policy["effective_context_mode"] == "full_ontology"
    assert policy["can_use_full_ontology"] is True
    assert policy["show_overflow_warning"] is False


def test_context_mode_policy_does_not_force_rag_when_full_ontology_exceeds_threshold():
    policy = helper_module._resolve_context_mode_policy(
        requested_context_mode="full_ontology",
        model_name="gpt-4o",
        ttl_content="x" * 600_000,
        context_window_override=128_000,
    )

    assert policy["requested_context_mode"] == "full_ontology"
    assert policy["effective_context_mode"] == "full_ontology"
    assert policy["can_use_full_ontology"] is False
    assert policy["context_exceeded"] is True
    assert policy["show_overflow_warning"] is True
    assert "Estimated" in policy["overflow_warning_message"]


def test_context_mode_policy_preserves_unknown_capacity_and_explicit_user_choice():
    policy = helper_module._resolve_context_mode_policy(
        requested_context_mode="full_ontology",
        model_name="unknown-model",
        ttl_content="x" * 1_200_000,
    )

    assert policy["context_window_tokens"] is None
    assert policy["context_window_source"] == "unknown"
    assert policy["threshold_tokens"] is None
    assert policy["can_use_full_ontology"] is None
    assert policy["show_overflow_warning"] is True
    assert "unknown" in policy["overflow_warning_message"]
    assert policy["effective_context_mode"] == "full_ontology"


def test_token_estimate_is_char_based_heuristic():
    chars = 659_453
    estimated_tokens = helper_module._estimate_token_count("x" * chars)
    assert estimated_tokens == chars // 4
    assert estimated_tokens == 164_863


def test_ensure_opa_limit_not_changed_for_rag(monkeypatch):
    monkeypatch.setenv("OPA_FULL_ONTOLOGY_MAX_CHARS", "500000")
    adjustment = helper_module._ensure_opa_full_ontology_char_limit(
        requested_context_mode="rag",
        ontology_chars=659_453,
    )

    assert adjustment["auto_raised"] is False
    assert adjustment["limit_before"] == 500000
    assert adjustment["limit_after"] == 500000
    assert os.getenv("OPA_FULL_ONTOLOGY_MAX_CHARS") == "500000"


def test_ensure_opa_limit_auto_raised_for_full_ontology(monkeypatch):
    monkeypatch.setenv("OPA_FULL_ONTOLOGY_MAX_CHARS", "500000")
    adjustment = helper_module._ensure_opa_full_ontology_char_limit(
        requested_context_mode="full_ontology",
        ontology_chars=659_453,
    )

    assert adjustment["auto_raised"] is True
    assert adjustment["limit_before"] == 500000
    assert adjustment["limit_after"] > 659_453
    assert os.getenv("OPA_FULL_ONTOLOGY_MAX_CHARS") == str(adjustment["limit_after"])
