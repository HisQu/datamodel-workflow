"""Recorded contract identities survive engine upgrades without granting approval."""

import json
from dataclasses import replace

from datamodel_workflow.errors import IntegrityViolation
import pytest
from pydantic import TypeAdapter
from gta.completion import CompletionService, MockAdapter

from datamodel_workflow.errors import InvalidRequest
from datamodel_workflow.extraction import candidate as candidates
from datamodel_workflow.extraction.candidate import ExtractionContract
from datamodel_workflow.extraction.engine import run_extraction
from datamodel_workflow.extraction.prepared import PreparedExtractionRun, prepare_extraction
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.validation import identity
from tests.support.extraction import PROMPT, SOURCE, extraction_contract, extraction_source


def _candidate(kind: str) -> ExtractionContract:
    contract = extraction_contract()
    if kind == "mapping":
        return candidates.prepare_mapping_candidate(contract, "f" * 64)
    return candidates.prepare_candidate(prompt_source=SOURCE, prompt_text=PROMPT, contract=contract)


@pytest.mark.parametrize("kind", ["prompt", "mapping"])
def test_recorded_candidate_uses_frozen_versions_after_engine_upgrade(monkeypatch, kind: str) -> None:
    candidate = _candidate(kind)
    codec = TypeAdapter(ExtractionContract)
    recorded = codec.dump_json(candidate)
    original_hash = candidate.candidate_sha256
    assert candidate.tool_versions == identity.tool_versions()
    assert candidate.contract_sha256 == identity.report_identity(candidate.contract)[0]
    changed = {**identity.tool_versions(), "checker": "future-checker", "rdflib": "future-rdflib"}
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
    altered = replace(restored, contract=replace(restored.contract, unconstrained_terms={}))
    with pytest.raises(IntegrityViolation) as rejected:
        candidates.verify_candidate(altered)
    assert rejected.value.code == "integrity_violation"


@pytest.mark.parametrize("kind", ["prompt", "mapping"])
def test_missing_or_incomplete_candidate_versions_cannot_execute(kind: str) -> None:
    candidate = _candidate(kind)
    with pytest.raises(InvalidRequest) as missing:
        candidates.verify_candidate(replace(candidate, tool_versions=None))
    assert missing.value.code == "extraction.candidate.checker_versions_required"
    with pytest.raises(IntegrityViolation) as rejected:
        candidates.verify_candidate(replace(candidate, tool_versions={"checker": "only-one"}))
    assert rejected.value.code == "integrity_violation"


@pytest.mark.parametrize("kind", ["prompt", "mapping"])
@pytest.mark.parametrize("defect", ["manifest", "questions", "content"])
def test_frozen_candidate_rule_failure_is_an_integrity_violation(kind: str, defect: str) -> None:
    candidate = _candidate(kind)
    candidates.verify_candidate(candidate)
    changes = {
        "manifest": {"manifest_json": None},
        "questions": {"cqs": ()},
        "content": {"modules": (replace(candidate.contract.modules[0], content=b"changed"),)},
    }
    altered = replace(candidate, contract=replace(candidate.contract, **changes[defect]))
    with pytest.raises(IntegrityViolation) as rejected:
        candidates.verify_candidate(altered)
    assert rejected.value.code == "integrity_violation"
    candidates.verify_candidate(candidate)


def test_legacy_prepared_history_roundtrips_without_inventing_version_facts(monkeypatch) -> None:
    prepared = prepare_extraction(
        _candidate("prompt"), source=extraction_source(), intent="Synthetic extraction.",
        selection=CompletionSelection(provider="test", model="test"),
    )
    payload = prepared.model_dump(mode="json")
    payload["candidate"].pop("tool_versions")
    original_input_sha256 = prepared.input_sha256

    def no_current_versions():
        raise AssertionError("Historical decoding must not consult current engine versions")

    monkeypatch.setattr(identity, "tool_versions", no_current_versions)
    monkeypatch.setattr(candidates, "tool_versions", no_current_versions)
    historic = PreparedExtractionRun.model_validate_json(json.dumps(payload))
    assert historic.model_dump(mode="json") == payload
    assert historic.input_sha256 == original_input_sha256
    with pytest.raises(InvalidRequest) as missing:
        prepare_extraction(historic.candidate, source=historic.source, intent=historic.intent,
                           selection=historic.selection)
    assert missing.value.code == "extraction.candidate.checker_versions_required"


@pytest.mark.asyncio
async def test_unpinned_legacy_candidate_refuses_provider_dispatch() -> None:
    prepared = prepare_extraction(
        _candidate("prompt"), source=extraction_source(), intent="Synthetic extraction.",
        selection=CompletionSelection(provider="test", model="test"),
    )
    payload = prepared.model_dump(mode="json")
    payload["candidate"].pop("tool_versions")
    historic = PreparedExtractionRun.model_validate_json(json.dumps(payload))
    adapter = MockAdapter([])
    with pytest.raises(InvalidRequest) as missing:
        await run_extraction(historic, service=CompletionService(adapter))
    assert missing.value.code == "extraction.candidate.checker_versions_required"
    assert not adapter.requests
