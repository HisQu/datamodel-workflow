from __future__ import annotations

import tempfile
from pathlib import Path
import os
from argparse import Namespace

import pytest

from src.datamodel_workflow.e2e_batch_runner import _parse_ids_file
from src.datamodel_workflow.e2e_batch_runner import _build_request_payload, build_arg_parser
from src.datamodel_workflow.api_models import E2ERunRequest


def _write_temp_ids_file(content: str) -> str:
    fd, path = tempfile.mkstemp(suffix=".txt")
    os.close(fd)
    Path(path).write_text(content, encoding="utf-8")
    return path


def test_parse_ids_file_supports_single_values_and_ranges():
    path = _write_temp_ids_file(
        """
        10300567-10300569
        10500837
        10900001-10900002
        """
    )
    try:
        parsed = _parse_ids_file(path)
    finally:
        Path(path).unlink(missing_ok=True)

    assert parsed == [
        "10300567",
        "10300568",
        "10300569",
        "10500837",
        "10900001",
        "10900002",
    ]


def test_parse_ids_file_rejects_non_numeric_lines():
    path = _write_temp_ids_file("abc123\n")
    try:
        with pytest.raises(ValueError):
            _parse_ids_file(path)
    finally:
        Path(path).unlink(missing_ok=True)


def test_parse_ids_file_rejects_descending_ranges():
    path = _write_temp_ids_file("10300010-10300001\n")
    try:
        with pytest.raises(ValueError):
            _parse_ids_file(path)
    finally:
        Path(path).unlink(missing_ok=True)


def test_e2e_request_contract_defaults_persist_debug_output_true():
    request = E2ERunRequest.model_validate(
        {
            "regest_id": "10100003",
            "annotation": {
                "model": "gemini-2.5-pro",
                "provider": "google",
                "guideline_version": "1.5.8",
            },
            "ontology": {
                "version": "1.5.8",
                "ontology_version": "1.5.8",
                "user_input": "Modelliere das Regest.",
            },
        }
    )

    assert request.persist_debug_output is True
    assert request.existing_data_policy == "reuse"
    assert request.annotation.top_n == 5
    assert request.annotation.example_limit == 10
    assert request.ontology.context_mode == "rag"
    assert request.ontology.include_annotations is True
    assert request.ontology.allow_text_interpretation is False


def test_build_request_payload_sets_include_annotations_true_by_default():
    args = Namespace(
        annotation_model="gemini-2.5-pro",
        annotation_provider="google",
        annotation_guideline_version="1.5.8",
        annotation_min_version=None,
        annotation_top_n=5,
        annotation_example_limit=10,
        ontology_version="1.5.8",
        ontology_context_version="1.5.8",
        ontology_user_input="Modelliere.",
        ontology_min_example_version="1.0.0",
        ontology_model_name="gemini-2.5-pro",
        ontology_provider="google",
        ontology_context_mode="rag",
        use_only_existing_ontology_terms=False,
        allow_text_interpretation=False,
        include_annotations=True,
        persist_debug_output=False,
        existing_data_policy="reuse",
    )

    payload = _build_request_payload(args, "10100003")
    assert payload["annotation"]["provider"] == "google"
    assert payload["ontology"]["provider"] == "google"
    assert payload["ontology"]["include_annotations"] is True
    assert payload["ontology"]["allow_text_interpretation"] is False
    assert payload["existing_data_policy"] == "reuse"


def test_build_request_payload_sets_include_annotations_false_when_toggled_off():
    args = Namespace(
        annotation_model="gemini-2.5-pro",
        annotation_provider="google",
        annotation_guideline_version="1.5.8",
        annotation_min_version=None,
        annotation_top_n=5,
        annotation_example_limit=10,
        ontology_version="1.5.8",
        ontology_context_version="1.5.8",
        ontology_user_input="Modelliere.",
        ontology_min_example_version="1.0.0",
        ontology_model_name="gemini-2.5-pro",
        ontology_provider="google",
        ontology_context_mode="rag",
        use_only_existing_ontology_terms=False,
        allow_text_interpretation=True,
        include_annotations=False,
        persist_debug_output=False,
        existing_data_policy="reuse",
    )

    payload = _build_request_payload(args, "10100003")
    assert payload["annotation"]["provider"] == "google"
    assert payload["ontology"]["provider"] == "google"
    assert payload["ontology"]["include_annotations"] is False
    assert payload["ontology"]["allow_text_interpretation"] is True
    assert payload["existing_data_policy"] == "reuse"


def test_batch_payload_rejects_nondefault_model_without_explicit_provider():
    args = build_arg_parser().parse_args([
        "--login", "reader", "--ids-file", "ids.txt", "--output-file", "out.json",
        "--ontology-version", "1.0.0", "--ontology-context-version", "1.0.0",
        "--ontology-user-input", "Extract", "--annotation-model", "shared-id",
    ])
    with pytest.raises(ValueError, match="provider"):
        _build_request_payload(args, "10100003")
