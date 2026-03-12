from __future__ import annotations

import tempfile
from pathlib import Path
import os

import pytest

from scripts.run_e2e_batch import _parse_ids_file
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
    assert request.annotation.top_n == 5
    assert request.annotation.example_limit == 10
    assert request.ontology.context_mode == "rag"
