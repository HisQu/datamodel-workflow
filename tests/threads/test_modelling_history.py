"""Archived modelling bytes remain auditable and cannot enter the live runner."""

from copy import deepcopy
import json
from pathlib import Path

import pytest
from pydantic_core import to_json

from datamodel_workflow.content_hash import utf8_sha256
from datamodel_workflow.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.threads.history import HistoricalModellingRun, audit_modelling_run
from datamodel_workflow.threads.modelling_drafts import draft_evidence_documents
from datamodel_workflow.generation.modelling_output import ModellingOutput
from datamodel_workflow.threads.prepared import prepared_run
from tests.support.modelling import source_document


def _recorded():
    path = Path(__file__).parents[1] / "fixtures/provenance/saved-workflow-v1.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_archived_input_identity_preserves_uninterpreted_unicode_numbers_and_example_evidence():
    payload = _recorded()
    recorded = payload["attempt"]["body"]["prepared"]
    example_document = source_document("old-example", "Früherer Beleg.").document
    inherited_document = source_document("old-citation", "Original cited evidence.").document
    recorded["inputs"]["examples"] = [{
        "document": example_document.model_dump(mode="json"),
        "source_text": "Früherer Beleg.", "score": 1e-7,
        "accepted_output": {"explanation": "Original résumé", "old_format": [0.000001, -0.0]},
        "evidence_documents": [inherited_document.model_dump(mode="json")],
    }]
    original_json = to_json(recorded["inputs"]).decode("utf-8")
    recorded["input_sha256"] = utf8_sha256(original_json)
    payload["draft"]["body"]["content"]["input_sha256"] = recorded["input_sha256"]
    original = deepcopy(payload)

    saved = audit_modelling_run(recorded)
    output = ModellingOutput.model_validate_json(to_json(payload["draft"]["body"]["content"]))
    assert isinstance(saved, HistoricalModellingRun)
    assert saved.original_input_json == original_json
    assert saved.input_sha256 == utf8_sha256(original_json)
    assert "Früherer Beleg." in saved.original_input_json
    assert "1e-7" in saved.original_input_json and "-0.0" in saved.original_input_json
    assert {example_document, inherited_document} <= set(draft_evidence_documents(saved, output))
    assert payload == original
    with pytest.raises(InvalidRequest) as rejection:
        prepared_run(recorded)
    assert rejection.value.code == "thread.attempt.archived_input"
    assert payload == original


def test_archived_raw_identity_is_checked_before_decoding_and_no_format_upgrade_is_silent():
    recorded = _recorded()["attempt"]["body"]["prepared"]
    recorded["inputs"]["sources"] = "not a typed source list"
    with pytest.raises(IntegrityViolation):
        audit_modelling_run(recorded)


def test_archived_example_scope_is_not_lost_in_the_read_only_view():
    payload = _recorded()
    recorded = payload["attempt"]["body"]["prepared"]
    reference = source_document("foreign", "Other project evidence.").document.model_copy(
        update={"project_id": "other-project"},
    )
    recorded["inputs"]["examples"] = [{"document": reference.model_dump(mode="json")}]
    recorded["input_sha256"] = utf8_sha256(to_json(recorded["inputs"]).decode("utf-8"))
    with pytest.raises(IntegrityViolation):
        prepared_run(recorded)
