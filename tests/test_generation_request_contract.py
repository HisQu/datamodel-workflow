import src.datamodel_workflow.app as app_module


def test_ontology_generate_request_defaults_use_only_existing_to_false():
    request = app_module.OntologyGenerateRequest(
        regest_id="10100011",
        version="1.5.8",
        annotation_version="1.5.8",
        ontology_version="1.5.8",
        user_input="Modelliere das Regest.",
    )

    assert request.use_only_existing_ontology_terms is False


def test_build_generation_request_data_includes_toggle_true():
    payload = app_module._build_ontology_generation_request_data(
        user_id="u1",
        regest_id="10100011",
        user_input="Modelliere das Regest.",
        min_example_version="0.0.0",
        ttl_content="ttl",
        context_mode="rag",
        use_only_existing_ontology_terms=True,
    )

    assert payload["use_only_existing_ontology_terms"] is True
    assert payload["context_mode"] == "rag"


def test_build_generation_request_data_defaults_toggle_to_false_for_none():
    payload = app_module._build_ontology_generation_request_data(
        user_id="u1",
        regest_id="10100011",
        user_input="Modelliere das Regest.",
        min_example_version="0.0.0",
        ttl_content="ttl",
        context_mode="rag",
        use_only_existing_ontology_terms=None,
    )

    assert payload["use_only_existing_ontology_terms"] is False


def test_normalize_payload_keeps_nested_prompts_for_result_shape():
    generated_data, error = app_module._normalize_ontology_generation_payload(
        {
            "result": {
                "explanation": "exp",
                "tbox": "tbox",
                "abox": "abox",
                "prompts": {
                    "system": "nested sys",
                    "user": "nested user",
                },
            },
        }
    )

    assert error is None
    assert generated_data is not None
    assert generated_data["prompts"] == {
        "system": "nested sys",
        "user": "nested user",
    }
