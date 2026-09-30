"""Single-document extraction stays a sourced, checked ABox draft."""

from __future__ import annotations

from copy import deepcopy

import json
from dataclasses import replace

import pytest
from gta.completion import CompletionResponse, CompletionService, Message, MockAdapter, Usage

from datamodel_workflow.extraction.candidate import prepare_candidate
from datamodel_workflow.extraction.engine import run_extraction
from datamodel_workflow.extraction.config import ExtractionLimits
from datamodel_workflow.extraction.prepared import prepare_extraction
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.generation.checks import contract_issues
from datamodel_workflow.generation.execution import RunBudget
from datamodel_workflow.validation.models import ExpectedAnswer, RegressionResult, SectionResult
from tests.support.extraction import PROMPT, SOURCE, extraction_contract, extraction_source

EX = "https://example.test/"
SELECTION = CompletionSelection(provider="test", model="test")




def _output(**changes: object) -> str:
    value: dict[str, object] = {
        "summary": "Alice is identified as a person.",
        "abox": f"<{EX}alice> a <{EX}Person> .",
        "evidence": [{
            "subject_iri": EX + "alice",
            "predicate_iri": "http://www.w3.org/1999/02/22-rdf-syntax-ns#type",
            "object": {"kind": "uri", "value": EX + "Person"},
            "source_id": "record-1", "segment_id": "whole",
            "start": 0, "end": 5, "quote": "Alice", "basis": "explicit",
        }],
    }
    value.update(changes)
    return json.dumps(value)


def _service(output: str) -> tuple[CompletionService, MockAdapter]:
    adapter = MockAdapter([CompletionResponse(
        message=Message(role="assistant", content=output),
        usage=Usage(input_tokens=100, output_tokens=100),
    )])
    return CompletionService(adapter), adapter


async def _run(output: str):
    candidate = prepare_candidate(prompt_source=SOURCE, prompt_text=PROMPT, contract=extraction_contract())
    service, adapter = _service(output)
    prepared = prepare_extraction(
        candidate, source=extraction_source(), intent="Extract named people.",
        selection=SELECTION,
    )
    result = await run_extraction(prepared, service=service)
    return candidate, result, adapter


@pytest.mark.asyncio
async def test_one_record_preview_uses_frozen_contract_and_source_proof() -> None:
    candidate, result, adapter = await _run(_output())
    assert result.report.valid, result.report.issues
    assert result.proposal is not None
    assert result.checker_report is not None and not result.checker_report.blocking
    assert result.unassessed_cqs == ("people",)
    assert not result.interpretation_present
    assert result.candidate_sha256 == candidate.candidate_sha256
    assert len(result.run_input_sha256) == 64
    assert len(adapter.requests) == 1
    prompt = "\n".join(message.content or "" for message in adapter.requests[0].messages)
    assert "Alice is a person." in prompt
    assert "https://example.test/Person" in prompt
    assert "ASK { ?s a <https://example.test/Person> }" in prompt
    assert "NodeShape" in prompt
    assert result.proposal.model_dump_json().find("reviewed_revision") == -1
    assert candidate.contract.abox.content == b""


@pytest.mark.asyncio
async def test_whole_json_fence_retains_raw_output_and_validates_extraction() -> None:
    raw = f"```json\n{_output()}\n```"
    _candidate, result, _adapter = await _run(raw)
    assert result.report.valid, result.report.issues
    assert result.proposal is not None
    assert result.turns[0].raw_response == raw


@pytest.mark.asyncio
@pytest.mark.parametrize("abox, code", [
    (f"<{EX}alice> a <{EX}InventedClass> .", "unknown_class"),
    (f"<{EX}alice> <{EX}inventedProperty> <{EX}bob> .", "unknown_property"),
    (f"<{EX}InventedClass> a <http://www.w3.org/2002/07/owl#Class> .", "unknown_class"),
    (f"<{EX}Person> <http://www.w3.org/2000/01/rdf-schema#subClassOf> <{EX}Other> .",
     "schema_or_unnamed_assertion"),
    (f"<{EX}newClass> <http://www.w3.org/2000/01/rdf-schema#subClassOf> <{EX}Person> .",
     "schema_axiom"),
])
async def test_schema_changes_and_unknown_terms_are_rejected(abox: str, code: str) -> None:
    _, result, _ = await _run(_output(abox=abox))
    assert not result.report.valid
    assert code in {issue.code for issue in result.report.issues}
    assert result.checker_report is None


@pytest.mark.asyncio
@pytest.mark.parametrize("change, code", [
    ({"quote": "wrong"}, "invalid_source_span"),
    ({"source_id": "other"}, "unknown_source"),
])
async def test_wrong_span_or_source_fails_before_contract_check(
    change: dict[str, object], code: str,
) -> None:
    evidence = json.loads(_output())["evidence"][0]
    _, result, _ = await _run(_output(evidence=[{**evidence, **change}]))
    assert not result.report.valid
    assert code in {issue.code for issue in result.report.issues}
    assert "evidence_missing" in {issue.code for issue in result.report.issues}
    assert result.checker_report is None


@pytest.mark.asyncio
async def test_missing_proof_and_extra_authority_are_rejected() -> None:
    _, missing, _ = await _run(_output(evidence=[]))
    assert not missing.report.valid
    assert missing.report.issues[0].code == "evidence_missing"
    _, forged, _ = await _run(_output(approved=True))
    assert not forged.report.valid
    assert forged.report.issues[0].code == "invalid_proposal"


@pytest.mark.asyncio
async def test_interpretation_stays_visible_in_draft_result() -> None:
    evidence = json.loads(_output())["evidence"][0]
    _, result, _ = await _run(_output(evidence=[{
        **evidence, "basis": "interpretation", "rationale": "The phrase implies a person.",
    }]))
    assert result.report.valid
    assert result.interpretation_present
    assert result.unassessed_cqs == ("people",)


@pytest.mark.asyncio
async def test_empty_record_passes_reviewed_expected_absence() -> None:
    candidate = prepare_candidate(
        prompt_source=SOURCE, prompt_text=PROMPT,
        contract=extraction_contract(expected=ExpectedAnswer("review:1", ask=False)),
    )
    service, _ = _service(_output(abox="", evidence=[]))
    prepared = prepare_extraction(
        candidate, source=extraction_source(), intent="Extract named people.",
        selection=SELECTION,
    )
    result = await run_extraction(prepared, service=service)
    assert result.report.valid, result.report.issues
    assert result.checker_report is not None
    assert result.checker_report.cqs[0].comparison.status == "passed"
    assert result.unassessed_cqs == ()


@pytest.mark.asyncio
async def test_fixed_instance_annotations_are_allowed() -> None:
    output = json.loads(_output())
    claim = output["evidence"][0]
    output["abox"] += (
        f'\n<{EX}alice> <http://www.w3.org/2000/01/rdf-schema#label> "Alice" .'
        f'\n<{EX}alice> <http://www.w3.org/2002/07/owl#sameAs> <{EX}person-a> .'
    )
    output["evidence"].extend([
        {**claim, "predicate_iri": "http://www.w3.org/2000/01/rdf-schema#label",
         "object": {"kind": "literal", "value": "Alice"}},
        {**claim, "predicate_iri": "http://www.w3.org/2002/07/owl#sameAs",
         "object": {"kind": "uri", "value": EX + "person-a"}},
    ])
    _, result, _ = await _run(json.dumps(output))
    assert result.report.valid, result.report.issues


@pytest.mark.asyncio
async def test_meta_class_declaration_cannot_be_disguised_as_instance_data() -> None:
    candidate = prepare_candidate(
        prompt_source=SOURCE, prompt_text=PROMPT,
        contract=extraction_contract(declare_meta_class=True),
    )
    service, _ = _service(_output(abox=(
        f"<{EX}InventedClass> a <http://www.w3.org/2002/07/owl#Class> ."
    )))
    prepared = prepare_extraction(
        candidate, source=extraction_source(), intent="Extract named people.",
        selection=SELECTION,
    )
    result = await run_extraction(prepared, service=service)
    assert not result.report.valid
    assert "unknown_class" in {issue.code for issue in result.report.issues}


@pytest.mark.asyncio
@pytest.mark.parametrize("limits", [
    {"max_total_estimated_tokens": 1},
    {"deadline_seconds": 1e-12},
])
async def test_aggregate_budget_stops_before_provider_call(
    limits: dict[str, object], monkeypatch: pytest.MonkeyPatch,
) -> None:
    if "deadline_seconds" in limits:
        monkeypatch.setattr(RunBudget, "remaining_seconds", lambda _self: -1.0)
    candidate = prepare_candidate(prompt_source=SOURCE, prompt_text=PROMPT, contract=extraction_contract())
    service, adapter = _service(_output())
    prepared = prepare_extraction(
        candidate, source=extraction_source(), intent="Extract named people.",
        selection=SELECTION, limits=ExtractionLimits.model_validate(limits),
    )
    result = await run_extraction(prepared, service=service)
    assert not result.report.valid
    assert not adapter.requests


@pytest.mark.asyncio
async def test_shared_contract_feedback_rejects_unavailable_sections_and_cqs() -> None:
    _, result, _ = await _run(_output())
    assert result.checker_report is not None
    cq = result.checker_report.cqs[0]
    unavailable = SectionResult("unavailable", "checker could not assess this input")
    report = replace(
        result.checker_report,
        vocabulary=unavailable,
        cqs=(replace(cq, comparison=unavailable),),
        regressions=(RegressionResult(
            "accepted", SectionResult("passed", "checked"),
            (replace(cq, execution=unavailable),),
        ),),
    )
    assert {issue.location for issue in contract_issues(report)} == {
        "vocabulary", "cq.people.comparison", "regression.accepted.people.execution",
    }


@pytest.mark.asyncio
async def test_mutated_candidate_is_rejected_before_provider_call() -> None:
    candidate = prepare_candidate(prompt_source=SOURCE, prompt_text=PROMPT, contract=extraction_contract())
    prepared = prepare_extraction(
        candidate, source=extraction_source(), intent="Extract named people.",
        selection=SELECTION,
    )
    prepared.candidate.contract.unconstrained_terms[EX + "Person"] = "changed"  # type: ignore[index]
    service, adapter = _service(_output())
    with pytest.raises(ValueError):
        await run_extraction(prepared, service=service)
    assert not adapter.requests
    invalid_candidate = replace(candidate, prompt_text=PROMPT + "\n# changed")
    before = deepcopy(invalid_candidate)
    with pytest.raises(ValueError):
        prepare_extraction(
            invalid_candidate,
            source=extraction_source(), intent="Extract named people.",
            selection=SELECTION,
        )
    assert invalid_candidate == before
