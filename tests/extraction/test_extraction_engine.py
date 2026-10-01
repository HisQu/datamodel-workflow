"""Single-document extraction stays a sourced, checked ABox draft."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

from copy import deepcopy

import json
from dataclasses import asdict, replace

from datamodel_workflow.core.errors import IntegrityViolation
import pytest
from gta.completion import (
    CompletionResponse,
    CompletionService,
    Message,
    MockAdapter,
    Usage,
)

from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.datamodel_snapshots.models import SnapshotManifest, git_blob_sha
from datamodel_workflow.extraction.candidate import prepare_candidate
from datamodel_workflow.extraction.engine import (
    check_extraction_proposal,
    run_extraction,
)
from datamodel_workflow.extraction.config import ExtractionLimits
from datamodel_workflow.extraction.prepared import prepare_extraction
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.generation.checks import contract_issues
from datamodel_workflow.generation.execution import RunBudget
from datamodel_workflow.validation.models import (
    ContentInput,
    ExpectedAnswer,
    RegressionResult,
    SectionResult,
)
from tests.support.extraction import (
    PROMPT,
    SOURCE,
    extraction_contract,
    extraction_source,
)

EX = "https://example.test/"
SELECTION = CompletionSelection(provider="test", model="test")


def _output(**changes: object) -> str:
    value: dict[str, object] = {
        "summary": "Alice is identified as a person.",
        "abox": f"<{EX}alice> a <{EX}Person> .",
        "evidence": [
            {
                "subject_iri": EX + "alice",
                "predicate_iri": "http://www.w3.org/1999/02/22-rdf-syntax-ns#type",
                "object": {"kind": "uri", "value": EX + "Person"},
                "source_id": "record-1",
                "segment_id": "whole",
                "start": 0,
                "end": 5,
                "quote": "Alice",
                "basis": "explicit",
            }
        ],
    }
    value.update(changes)
    return json.dumps(value)


def _service(output: str) -> tuple[CompletionService, MockAdapter]:
    adapter = MockAdapter(
        [
            CompletionResponse(
                message=Message(role="assistant", content=output),
                usage=Usage(input_tokens=100, output_tokens=100),
            )
        ]
    )
    return CompletionService(adapter), adapter


async def _run(output: str):
    candidate = prepare_candidate(
        prompt_source=SOURCE, prompt_text=PROMPT, contract=extraction_contract()
    )
    service, adapter = _service(output)
    prepared = prepare_extraction(
        candidate,
        source=extraction_source(),
        intent="Extract named people.",
        selection=SELECTION,
    )
    result = await run_extraction(
        prepared, service=service, bounded_executor=run_bounded
    )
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
    prompt = "\n".join(
        message.content or "" for message in adapter.requests[0].messages
    )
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
async def test_invalid_generated_rdf_can_be_corrected_in_next_turn() -> None:
    candidate = prepare_candidate(
        prompt_source=SOURCE, prompt_text=PROMPT, contract=extraction_contract()
    )
    prepared = prepare_extraction(
        candidate,
        source=extraction_source(),
        intent="Extract named people.",
        selection=SELECTION,
        limits=ExtractionLimits(feedback_limit=1, max_total_provider_calls=2),
    )
    invalid, corrected = _output(abox="not Turtle!!!"), _output()
    adapter = MockAdapter(
        [
            CompletionResponse(message=Message(role="assistant", content=raw))
            for raw in (invalid, corrected)
        ]
    )
    result = await run_extraction(
        prepared, service=CompletionService(adapter), bounded_executor=run_bounded
    )
    assert result.report.valid, result.report.issues
    assert len(adapter.requests) == 2
    assert [turn.raw_response for turn in result.turns] == [invalid, corrected]
    assert "invalid_abox" in {issue.code for issue in result.turns[0].report.issues}
    assert result.checker_report is not None and not result.checker_report.blocking


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "abox, code",
    [
        (f"<{EX}alice> a <{EX}InventedClass> .", "unknown_class"),
        (f"<{EX}alice> <{EX}inventedProperty> <{EX}bob> .", "unknown_property"),
        (
            f"<{EX}InventedClass> a <http://www.w3.org/2002/07/owl#Class> .",
            "unknown_class",
        ),
        (
            f"<{EX}Person> <http://www.w3.org/2000/01/rdf-schema#subClassOf> <{EX}Other> .",
            "schema_or_unnamed_assertion",
        ),
        (
            f"<{EX}newClass> <http://www.w3.org/2000/01/rdf-schema#subClassOf> <{EX}Person> .",
            "schema_axiom",
        ),
    ],
)
async def test_schema_changes_and_unknown_terms_are_rejected(
    abox: str, code: str
) -> None:
    _, result, _ = await _run(_output(abox=abox))
    assert not result.report.valid
    assert code in {issue.code for issue in result.report.issues}
    assert result.checker_report is None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "change, code",
    [
        ({"quote": "wrong"}, "invalid_source_span"),
        ({"source_id": "other"}, "unknown_source"),
    ],
)
async def test_wrong_span_or_source_fails_before_contract_check(
    change: dict[str, object],
    code: str,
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
    _, result, _ = await _run(
        _output(
            evidence=[
                {
                    **evidence,
                    "basis": "interpretation",
                    "rationale": "The phrase implies a person.",
                }
            ]
        )
    )
    assert result.report.valid
    assert result.interpretation_present
    assert result.unassessed_cqs == ("people",)


@pytest.mark.asyncio
async def test_new_record_does_not_inherit_catalogue_expected_absence() -> None:
    candidate = prepare_candidate(
        prompt_source=SOURCE,
        prompt_text=PROMPT,
        contract=extraction_contract(expected=ExpectedAnswer("review:1", ask=False)),
    )
    service, _ = _service(_output())
    prepared = prepare_extraction(
        candidate,
        source=extraction_source(),
        intent="Extract named people.",
        selection=SELECTION,
    )
    result = await run_extraction(
        prepared, service=service, bounded_executor=run_bounded
    )
    assert result.report.valid, result.report.issues
    assert result.checker_report is not None
    assert result.checker_report.cqs[0].observed_ask is True
    assert result.checker_report.cqs[0].comparison.status == "skipped"
    assert result.unassessed_cqs == ("people",)
    assert candidate.contract.cqs[0].expected == ExpectedAnswer("review:1", ask=False)
    assert candidate.contract.current_sample_expectations is None
    assert result.proposal is not None
    assessed = await check_extraction_proposal(
        prepared,
        result.proposal,
        current_sample_expectations={
            "people": ExpectedAnswer("current-record:1", ask=True)
        },
        bounded_executor=run_bounded,
    )
    assert assessed.checker_report is not None
    assert assessed.checker_report.cqs[0].comparison.status == "passed"
    assert assessed.unassessed_cqs == ()
    wrong = await check_extraction_proposal(
        prepared,
        result.proposal,
        current_sample_expectations={
            "people": ExpectedAnswer("current-record:1", ask=False)
        },
        bounded_executor=run_bounded,
    )
    assert wrong.checker_report is not None
    assert wrong.checker_report.cqs[0].comparison.status == "failed"
    assert not wrong.report.valid


@pytest.mark.asyncio
async def test_fixed_instance_annotations_are_allowed() -> None:
    output = json.loads(_output())
    claim = output["evidence"][0]
    output["abox"] += (
        f'\n<{EX}alice> <http://www.w3.org/2000/01/rdf-schema#label> "Alice" .'
        f"\n<{EX}alice> <http://www.w3.org/2002/07/owl#sameAs> <{EX}person-a> ."
    )
    output["evidence"].extend(
        [
            {
                **claim,
                "predicate_iri": "http://www.w3.org/2000/01/rdf-schema#label",
                "object": {"kind": "literal", "value": "Alice"},
            },
            {
                **claim,
                "predicate_iri": "http://www.w3.org/2002/07/owl#sameAs",
                "object": {"kind": "uri", "value": EX + "person-a"},
            },
        ]
    )
    _, result, _ = await _run(json.dumps(output))
    assert result.report.valid, result.report.issues


@pytest.mark.asyncio
async def test_meta_class_declaration_cannot_be_disguised_as_instance_data() -> None:
    candidate = prepare_candidate(
        prompt_source=SOURCE,
        prompt_text=PROMPT,
        contract=extraction_contract(declare_meta_class=True),
    )
    service, _ = _service(
        _output(abox=(f"<{EX}InventedClass> a <http://www.w3.org/2002/07/owl#Class> ."))
    )
    prepared = prepare_extraction(
        candidate,
        source=extraction_source(),
        intent="Extract named people.",
        selection=SELECTION,
    )
    result = await run_extraction(
        prepared, service=service, bounded_executor=run_bounded
    )
    assert not result.report.valid
    assert "unknown_class" in {issue.code for issue in result.report.issues}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "limits",
    [
        {"max_total_estimated_tokens": 1},
        {"deadline_seconds": 1e-12},
    ],
)
async def test_aggregate_budget_stops_before_provider_call(
    limits: dict[str, object],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if "deadline_seconds" in limits:
        monkeypatch.setattr(RunBudget, "remaining_seconds", lambda _self: -1.0)
    candidate = prepare_candidate(
        prompt_source=SOURCE, prompt_text=PROMPT, contract=extraction_contract()
    )
    service, adapter = _service(_output())
    prepared = prepare_extraction(
        candidate,
        source=extraction_source(),
        intent="Extract named people.",
        selection=SELECTION,
        limits=ExtractionLimits.model_validate(limits),
    )
    result = await run_extraction(
        prepared, service=service, bounded_executor=run_bounded
    )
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
        regressions=(
            RegressionResult(
                "accepted",
                SectionResult("passed", "checked"),
                (replace(cq, execution=unavailable),),
            ),
        ),
    )
    assert {issue.location for issue in contract_issues(report)} == {
        "vocabulary",
        "cq.people.comparison",
        "regression.accepted.people.execution",
    }


@pytest.mark.asyncio
async def test_mutated_candidate_is_rejected_before_provider_call() -> None:
    candidate = prepare_candidate(
        prompt_source=SOURCE, prompt_text=PROMPT, contract=extraction_contract()
    )
    prepared = prepare_extraction(
        candidate,
        source=extraction_source(),
        intent="Extract named people.",
        selection=SELECTION,
    )
    prepared.candidate.contract.unconstrained_terms[EX + "Person"] = "changed"  # type: ignore[index]
    service, adapter = _service(_output())
    with pytest.raises(IntegrityViolation) as rejected:
        await run_extraction(prepared, service=service, bounded_executor=run_bounded)
    assert rejected.value.code == "integrity_violation"
    assert not adapter.requests
    invalid_candidate = replace(candidate, prompt_text=PROMPT + "\n# changed")
    before = deepcopy(invalid_candidate)
    with pytest.raises(IntegrityViolation) as rejected:
        prepare_extraction(
            invalid_candidate,
            source=extraction_source(),
            intent="Extract named people.",
            selection=SELECTION,
        )
    assert rejected.value.code == "integrity_violation"
    assert invalid_candidate == before


@pytest.mark.asyncio
async def test_document_assessment_requires_only_applicable_document_questions() -> (
    None
):
    base = extraction_contract()
    question = replace(base.cqs[0], reviewed_revision="catalogue:1")
    corpus_question = replace(question, cq_id="people-in-corpus", scope="corpus")
    inapplicable = replace(
        question,
        cq_id="retired",
        not_applicable_reason="Retired for this scope",
        applicability_review_revision="scope:1",
    )
    questions = (question, corpus_question, inapplicable)
    data = json.dumps(
        {
            "schema_version": 1,
            "module_id": "core",
            "cqs": [asdict(cq) for cq in questions],
        }
    ).encode()
    catalogue = ContentInput("cqs.json", data, utf8_sha256(data.decode()))
    manifest = json.loads(base.manifest_json)
    artifact = next(
        item for item in manifest["modules"][0]["artifacts"] if item["role"] == "cqs"
    )
    artifact["source"].update(sha256=catalogue.sha256, blob_sha=git_blob_sha(data))
    manifest = SnapshotManifest.model_validate_json(json.dumps(manifest))
    contract = replace(
        base,
        cqs=questions,
        cq_catalogues={"core": catalogue},
        closure_sha256=manifest.closure_sha256,
        manifest_json=manifest.model_dump_json().encode(),
        shapes_origin="synthetic-team",
        shapes_review_revision="shapes:1",
        owned_terms=(EX + "Person",),
    )
    candidate = prepare_candidate(
        prompt_source=SOURCE, prompt_text=PROMPT, contract=contract
    )
    prepared = prepare_extraction(
        candidate,
        source=extraction_source(),
        intent="Extract the current record.",
        selection=SELECTION,
    )
    service, _adapter = _service(_output())
    result = await run_extraction(
        prepared, service=service, bounded_executor=run_bounded
    )
    assert result.report.valid, result.report.issues
    assert result.unassessed_cqs == ("people",)
    assert result.proposal is not None
    assert result.checker_report.cqs[1].execution.status == "skipped"
    assessed = await check_extraction_proposal(
        prepared,
        result.proposal,
        current_sample_expectations={"people": ExpectedAnswer("current:1", ask=True)},
        bounded_executor=run_bounded,
    )
    assert assessed.report.valid, assessed.report.issues
    assert assessed.unassessed_cqs == ()
    assert assessed.checker_report.cqs[0].comparison.status == "passed"
    assert assessed.checker_report.cqs[1].comparison.status == "skipped"
    missing = await check_extraction_proposal(
        prepared,
        result.proposal,
        current_sample_expectations={},
        bounded_executor=run_bounded,
    )
    assert not missing.report.valid
    assert (
        "people: missing reviewed current-sample outcome"
        in missing.checker_report.catalogue.issues
    )
    assert missing.checker_report.cqs[0].comparison.status == "failed"
    assert missing.checker_report.cqs[1].comparison.status == "skipped"
