"""Frozen extraction work survives storage and uses the existing worker executor."""

from __future__ import annotations

import json

import pytest

from src.datamodel_workflow.extraction.candidate import prepare_candidate
from src.datamodel_workflow.extraction.output import ExtractionOutput
from src.datamodel_workflow.extraction.prepared import prepare_extraction
from src.datamodel_workflow.generation.context import CompletionSelection
from src.datamodel_workflow.generation_runtime import WorkflowExecutor
from src.datamodel_workflow.threads.prepared import (
    make_attempt,
    prepared_documents,
    prepared_payload,
    prepared_run,
)
from tests.support.extraction import (
    PROMPT,
    SOURCE,
    extraction_contract,
    extraction_source,
)


def _prepared():
    candidate = prepare_candidate(
        prompt_source=SOURCE, prompt_text=PROMPT, contract=extraction_contract(),
    )
    return prepare_extraction(
        candidate, source=extraction_source(), intent="Extract named people.",
        selection=CompletionSelection(provider="test", model="test"),
    )


def test_extraction_work_roundtrip_and_attempt_pin_exact_inputs() -> None:
    prepared = _prepared()
    payload = prepared_payload(prepared)
    restored = prepared_run(payload)
    assert restored == prepared
    assert prepared_documents(restored) == (prepared.source.document,)
    attempt = make_attempt(restored, ("intent-1",))
    assert attempt.documents == (prepared.source.document,)
    assert attempt.snapshot.closure_sha256 == prepared.candidate.contract.closure_sha256
    assert attempt.prompt.revision == prepared.candidate.prompt_sha256
    assert {item.artifact_id for item in attempt.cqs} == {"cqs.json"}
    assert {item.artifact_id for item in attempt.shapes} == {"shapes.ttl"}
    assert attempt.context_identity_sha256 is None
    with pytest.raises(ValueError, match="unsupported prepared workflow kind"):
        prepared_run({**payload, "kind": "other"})


def test_prepared_extraction_detaches_mutable_candidate_contract() -> None:
    candidate = prepare_candidate(
        prompt_source=SOURCE, prompt_text=PROMPT, contract=extraction_contract(),
    )
    prepared = prepare_extraction(
        candidate, source=extraction_source(), intent="Extract named people.",
        selection=CompletionSelection(provider="test", model="test"),
    )
    original = prepared.candidate.candidate_sha256
    candidate.contract.unconstrained_terms["https://example.test/Person"] = "changed"  # type: ignore[index]

    assert prepared.candidate.candidate_sha256 == original
    assert prepared.candidate.contract.unconstrained_terms != candidate.contract.unconstrained_terms
    assert prepared_run(prepared_payload(prepared)) == prepared
    prepared.candidate.contract.unconstrained_terms["https://example.test/Person"] = "changed"  # type: ignore[index]
    with pytest.raises(ValueError, match="inputs changed"):
        prepared_payload(prepared)


@pytest.mark.asyncio
async def test_test_adapter_persists_only_invalid_review_draft() -> None:
    prepared = _prepared()
    content, valid = await WorkflowExecutor(1)(prepared_payload(prepared))
    output = ExtractionOutput.model_validate_json(json.dumps(content))
    assert output.kind == "extraction"
    assert output.status == "needs_review"
    assert not valid and not output.report.valid
    assert output.proposal is None
    assert output.candidate_sha256 == prepared.candidate.candidate_sha256
    assert len(output.turns) == 1
    assert output.turns[0].raw_response == "{}"


@pytest.mark.asyncio
async def test_mutated_frozen_contract_fails_before_credentials() -> None:
    payload = prepared_payload(_prepared())
    payload["candidate"]["contract"]["modules"][0]["content"] = "altered"
    called = False

    def credentials():
        nonlocal called
        called = True
        return {}

    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        await WorkflowExecutor(1, credentials_provider=credentials)(payload)
    assert not called
