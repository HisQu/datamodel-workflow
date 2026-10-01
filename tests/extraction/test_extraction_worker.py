"""Frozen extraction work survives storage and uses the existing worker executor."""

from __future__ import annotations

from copy import deepcopy

import json
from dataclasses import replace

import pytest
from datamodel_workflow.errors import IntegrityViolation

from datamodel_workflow.extraction.candidate import prepare_candidate
from datamodel_workflow.extraction.models import ExtractionResult
from datamodel_workflow.extraction.output import (
    ExtractionOutput,
    encode_extraction_result,
)
from datamodel_workflow.extraction.config import ExtractionLimits
from datamodel_workflow.extraction.prepared import prepare_extraction
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.generation.context import ValidationReport
from datamodel_workflow.runtime.generation import WorkflowExecutor
from datamodel_workflow.threads.worker import ExecutionContext
from datamodel_workflow.threads.prepared import (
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
        prompt_source=SOURCE,
        prompt_text=PROMPT,
        contract=extraction_contract(),
    )
    return prepare_extraction(
        candidate,
        source=extraction_source(),
        intent="Extract named people.",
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
    with pytest.raises(IntegrityViolation) as failure:
        prepared_run({**payload, "kind": "other"})
    assert failure.value.code == "integrity_violation"


def test_prepared_extraction_detaches_mutable_candidate_contract() -> None:
    candidate = prepare_candidate(
        prompt_source=SOURCE,
        prompt_text=PROMPT,
        contract=extraction_contract(),
    )
    prepared = prepare_extraction(
        candidate,
        source=extraction_source(),
        intent="Extract named people.",
        selection=CompletionSelection(provider="test", model="test"),
    )
    original = prepared.candidate.candidate_sha256
    candidate.contract.unconstrained_terms["https://example.test/Person"] = "changed"  # type: ignore[index]

    assert prepared.candidate.candidate_sha256 == original
    assert (
        prepared.candidate.contract.unconstrained_terms
        != candidate.contract.unconstrained_terms
    )
    assert prepared_run(prepared_payload(prepared)) == prepared
    prepared.candidate.contract.unconstrained_terms["https://example.test/Person"] = (
        "changed"  # type: ignore[index]
    )
    input_before_rejection = prepared
    before = deepcopy(input_before_rejection)
    with pytest.raises(IntegrityViolation) as rejected:
        prepared_payload(input_before_rejection)
    assert rejected.value.code == "integrity_violation"
    assert input_before_rejection == before


def test_caller_limits_survive_storage_and_bind_result_identity() -> None:
    original = _prepared()
    configured = prepare_extraction(
        original.candidate,
        source=original.source,
        intent=original.intent,
        selection=original.selection,
        limits=ExtractionLimits(
            feedback_limit=4, max_total_provider_calls=5, request_token_budget=300_000
        ),
    )
    restored = prepared_run(prepared_payload(configured))
    assert restored == configured
    assert restored.input_sha256 != original.input_sha256
    result = ExtractionResult(
        configured.candidate.candidate_sha256,
        configured.input_sha256,
        None,
        ValidationReport(valid=False, issues=()),
        None,
        (),
        False,
        (),
        (),
        (),
    )
    assert (
        encode_extraction_result(configured, result).run_input_sha256
        == configured.input_sha256
    )
    invalid_result = replace(result, run_input_sha256=original.input_sha256)
    before = deepcopy((configured, invalid_result))
    with pytest.raises(IntegrityViolation) as rejected:
        encode_extraction_result(configured, invalid_result)
    assert rejected.value.code == "integrity_violation"
    assert (configured, invalid_result) == before


@pytest.mark.asyncio
async def test_test_adapter_persists_only_invalid_review_draft() -> None:
    prepared = _prepared()
    content, valid = await WorkflowExecutor(1)(
        prepared,
        ExecutionContext("owner", "thread", "attempt", "claim", project_id="rg"),
    )
    output = ExtractionOutput.model_validate_json(json.dumps(content))
    assert output.kind == "extraction"
    assert output.status == "needs_review"
    assert not valid and not output.report.valid
    assert output.proposal is None
    assert output.candidate_sha256 == prepared.candidate.candidate_sha256
    assert len(output.turns) == 1
    assert output.turns[0].raw_response == "{}"


@pytest.mark.asyncio
async def test_mutated_frozen_contract_fails_before_dispatch() -> None:
    prepared = _prepared()
    contract = prepared.candidate.contract
    altered = prepared.model_copy(
        update={
            "candidate": replace(
                prepared.candidate,
                contract=replace(
                    contract,
                    modules=(replace(contract.modules[0], content=b"altered"),),
                ),
            )
        }
    )
    with pytest.raises(IntegrityViolation) as failure:
        await WorkflowExecutor(1)(
            altered,
            ExecutionContext("owner", "thread", "attempt", "claim", project_id="rg"),
        )
    assert failure.value.code == "integrity_violation"


@pytest.mark.asyncio
async def test_mapping_worker_needs_no_provider_or_prompt(monkeypatch) -> None:
    from datamodel_workflow.corpus.mapping import MappingField, MappingRecipe
    from datamodel_workflow.extraction.candidate import prepare_mapping_candidate
    from rdflib.namespace import RDFS

    recipe = MappingRecipe(
        recipe_id="person",
        revision="1",
        subject_namespace="urn:people/",
        class_iri="https://example.test/Person",
        class_evidence_segment_id="whole",
        class_rationale="This fixture describes a person",
        fields=(
            MappingField(
                segment_id="whole",
                predicate_iri=str(RDFS.label),
                rationale="Use the exact fixture text",
            ),
        ),
    )

    def forbidden(*_args, **_kwargs):
        raise AssertionError("Mapping must not use provider or prompt infrastructure")

    monkeypatch.setattr(WorkflowExecutor, "_completion_adapter", forbidden)
    monkeypatch.setattr(
        "datamodel_workflow.runtime.generation.require_selection_route", forbidden
    )
    monkeypatch.setattr(
        "datamodel_workflow.extraction.candidate.prepare_prompt", forbidden
    )
    monkeypatch.setattr(
        "datamodel_workflow.extraction.prepared.validate_followup_messages", forbidden
    )
    monkeypatch.setattr(
        "datamodel_workflow.extraction.engine.render_extraction_messages", forbidden
    )
    prepared = prepare_extraction(
        prepare_mapping_candidate(extraction_contract(), recipe.sha256),
        source=extraction_source(),
        intent="Apply the authored field mapping",
        selection=None,
        mapping_recipe=recipe,
        limits=ExtractionLimits(max_output_tokens=None, estimated_output_tokens=None),
    )
    restored = prepared_run(prepared_payload(prepared))
    assert restored == prepared
    assert (
        restored.max_output_tokens is None and restored.estimated_output_tokens is None
    )
    content, valid = await WorkflowExecutor(1)(
        prepared,
        ExecutionContext("alice", "mapped", "attempt", "claim", project_id="test"),
    )
    output = ExtractionOutput.model_validate_json(json.dumps(content))
    assert valid and output.report.valid and output.proposal is not None
    assert output.turns == ()
    assert output.unassessed_cqs == ("people",)
