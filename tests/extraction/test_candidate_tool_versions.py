"""Recorded contract identities survive engine upgrades without granting approval."""

import json
from dataclasses import replace

from datamodel_workflow.core.errors import IntegrityViolation
import pytest
from pydantic import TypeAdapter, ValidationError

from datamodel_workflow.extraction import candidate as candidates
from datamodel_workflow.extraction.candidate import ExtractionContract
from datamodel_workflow.extraction.config import ExtractionLimits
from datamodel_workflow.extraction.prepared import (
    PreparedExtractionRun,
    prepare_extraction,
)
from datamodel_workflow.generation.context import CompletionSelection
import datamodel_workflow.validation.identity as identity
from tests.support.extraction import (
    PROMPT,
    SOURCE,
    extraction_contract,
    extraction_source,
)


def _candidate(kind: str) -> ExtractionContract:
    contract = extraction_contract()
    if kind == "mapping":
        return candidates.prepare_mapping_candidate(contract, "f" * 64)
    return candidates.prepare_candidate(
        prompt_source=SOURCE, prompt_text=PROMPT, contract=contract
    )


@pytest.mark.parametrize("kind", ["prompt", "mapping"])
def test_recorded_candidate_uses_frozen_versions_after_engine_upgrade(
    monkeypatch, kind: str
) -> None:
    candidate = _candidate(kind)
    codec = TypeAdapter(ExtractionContract)
    recorded = codec.dump_json(candidate)
    original_hash = candidate.candidate_sha256
    assert candidate.tool_versions == identity.tool_versions()
    assert candidate.contract_sha256 == identity.report_identity(candidate.contract)[0]
    changed = {
        **identity.tool_versions(),
        "checker": "future-checker",
        "rdflib": "future-rdflib",
    }
    monkeypatch.setattr(identity, "tool_versions", lambda: changed.copy())
    monkeypatch.setattr(candidates, "tool_versions", identity.tool_versions)
    monkeypatch.setattr(identity, "CHECKER_VERSION", "future-checker")

    restored = codec.validate_json(recorded)
    candidates.verify_candidate(restored)
    assert codec.dump_json(restored) == recorded
    assert restored.candidate_sha256 == original_hash
    assert identity.report_identity(restored.contract)[0] != restored.contract_sha256
    assert _candidate(kind).candidate_sha256 != original_hash

    # Editing the pin cannot disguise an old contract as a freshly checked one.
    with pytest.raises(IntegrityViolation) as rejected:
        candidates.verify_candidate(replace(restored, tool_versions=changed))
    assert rejected.value.code == "integrity_violation"
    altered = replace(
        restored, contract=replace(restored.contract, unconstrained_terms={})
    )
    with pytest.raises(IntegrityViolation) as rejected:
        candidates.verify_candidate(altered)
    assert rejected.value.code == "integrity_violation"


@pytest.mark.parametrize("kind", ["prompt", "mapping"])
def test_incomplete_candidate_versions_cannot_execute(kind: str) -> None:
    candidate = _candidate(kind)
    with pytest.raises(IntegrityViolation) as rejected:
        candidates.verify_candidate(
            replace(candidate, tool_versions={"checker": "only-one"})
        )
    assert rejected.value.code == "integrity_violation"


@pytest.mark.parametrize("kind", ["prompt", "mapping"])
@pytest.mark.parametrize("defect", ["manifest", "questions", "content"])
def test_frozen_candidate_rule_failure_is_an_integrity_violation(
    kind: str, defect: str
) -> None:
    candidate = _candidate(kind)
    candidates.verify_candidate(candidate)
    changes = {
        "manifest": {"manifest_json": None},
        "questions": {"cqs": ()},
        "content": {
            "modules": (replace(candidate.contract.modules[0], content=b"changed"),)
        },
    }
    altered = replace(
        candidate, contract=replace(candidate.contract, **changes[defect])
    )
    with pytest.raises(IntegrityViolation) as rejected:
        candidates.verify_candidate(altered)
    assert rejected.value.code == "integrity_violation"
    candidates.verify_candidate(candidate)


def test_current_prepared_history_preserves_exact_facts_without_current_prompt_parsers(
    monkeypatch,
) -> None:
    prepared = prepare_extraction(
        _candidate("prompt"),
        source=extraction_source(),
        intent="Synthetic extraction.",
        selection=CompletionSelection(provider="test", model="test"),
    )
    payload = prepared.model_dump(mode="json")
    original_input_sha256 = prepared.input_sha256

    def no_current_versions():
        raise AssertionError(
            "Frozen decoding must not consult current engine versions or prompt parsers"
        )

    monkeypatch.setattr(identity, "tool_versions", no_current_versions)
    monkeypatch.setattr(candidates, "tool_versions", no_current_versions)
    monkeypatch.setattr(candidates, "prepare_prompt", no_current_versions)
    monkeypatch.setattr(candidates, "parse_prompt_set", no_current_versions)
    monkeypatch.setattr(candidates, "resolve_installed_pipeline", no_current_versions)
    restored = PreparedExtractionRun.model_validate_json(json.dumps(payload))
    candidates.verify_candidate(restored.candidate)
    assert restored.model_dump(mode="json") == payload
    assert restored.input_sha256 == original_input_sha256
    assert (
        restored.candidate.resolved_prompt_sha256
        == prepared.candidate.resolved_prompt_sha256
    )


@pytest.mark.parametrize("field", ["tool_versions", "resolved_prompt_sha256"])
def test_prepared_candidate_requires_recorded_identity_fields(field: str) -> None:
    prepared = prepare_extraction(
        _candidate("prompt"),
        source=extraction_source(),
        intent="Synthetic extraction.",
        selection=CompletionSelection(provider="test", model="test"),
    )
    payload = prepared.model_dump(mode="json")
    payload["candidate"].pop(field)
    with pytest.raises(ValidationError) as rejected:
        PreparedExtractionRun.model_validate_json(json.dumps(payload))
    assert any(
        error["type"] == "missing" and error["loc"][-1] == field
        for error in rejected.value.errors()
    )
    assert (
        PreparedExtractionRun.model_validate_json(prepared.model_dump_json())
        == prepared
    )


def test_prompt_prepared_candidate_requires_exact_frozen_messages() -> None:
    prepared = prepare_extraction(
        _candidate("prompt"),
        source=extraction_source(),
        intent="Synthetic extraction.",
        selection=CompletionSelection(provider="test", model="test"),
    )
    payload = prepared.model_dump(mode="json")
    for field in ("messages", "messages_sha256", "messages_input_sha256"):
        payload.pop(field)
    with pytest.raises(IntegrityViolation) as rejected:
        PreparedExtractionRun.model_validate_json(json.dumps(payload))
    assert rejected.value.code == "integrity_violation"
    assert (
        PreparedExtractionRun.model_validate_json(prepared.model_dump_json())
        == prepared
    )


def test_managed_output_preparation_requires_its_recorded_estimate() -> None:
    prepared = prepare_extraction(
        _candidate("prompt"),
        source=extraction_source(),
        intent="Synthetic extraction.",
        selection=CompletionSelection(provider="test", model="test"),
        limits=ExtractionLimits(max_output_tokens=None, estimated_output_tokens=2000),
    )
    payload = prepared.model_dump(mode="json")
    payload.pop("estimated_output_tokens")
    with pytest.raises(ValidationError) as rejected:
        PreparedExtractionRun.model_validate_json(json.dumps(payload))
    assert [(error["loc"], error["type"]) for error in rejected.value.errors()] == [
        ((), "value_error"),
    ]
    restored = PreparedExtractionRun.model_validate_json(prepared.model_dump_json())
    assert restored.estimated_output_tokens == 2000
    assert restored.input_sha256 == prepared.input_sha256
