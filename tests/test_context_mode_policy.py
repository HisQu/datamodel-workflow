import src.datamodel_workflow.app as app_module


def test_context_mode_policy_keeps_rag_when_requested():
    policy = app_module._resolve_context_mode_policy(
        requested_context_mode="rag",
        model_name="gpt-4o",
        ttl_content="x" * 400_000,
        context_window_override=128_000,
    )

    assert policy["requested_context_mode"] == "rag"
    assert policy["effective_context_mode"] == "rag"
    assert policy["threshold_tokens"] == 64_000
    assert policy["context_window_source"] == "assumed"
    assert policy["token_count_source"] == "estimated"
    assert policy["show_overflow_warning"] is False


def test_context_mode_policy_allows_full_ontology_below_threshold():
    policy = app_module._resolve_context_mode_policy(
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
    policy = app_module._resolve_context_mode_policy(
        requested_context_mode="full_ontology",
        model_name="gpt-4o",
        ttl_content="x" * 600_000,
        context_window_override=128_000,
    )

    assert policy["requested_context_mode"] == "full_ontology"
    assert policy["effective_context_mode"] == "full_ontology"
    assert policy["can_use_full_ontology"] is False
    assert policy["context_exceeded"] is True
    assert policy["show_overflow_warning"] is False


def test_context_mode_policy_uses_fallback_threshold_for_unknown_model():
    policy = app_module._resolve_context_mode_policy(
        requested_context_mode="full_ontology",
        model_name="unknown-model",
        ttl_content="x" * 1_200_000,
    )

    assert policy["context_window_tokens"] is None
    assert policy["context_window_source"] == "unknown"
    assert policy["threshold_tokens"] == 250_000
    assert policy["effective_context_mode"] == "full_ontology"
