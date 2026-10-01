"""Offline verification and cited assessment use one frozen modelling run."""

from datamodel_workflow.runtime.bounded_execution import run_bounded

from tests.support.modelling import modelling_execution, modelling_reuse
from datamodel_workflow.generation.limits import RunLimits

from datamodel_workflow.generation.execution import ProviderExecution

from datamodel_workflow.core.errors import InvalidRequest

import json
from copy import deepcopy

import pytest
import yaml
from gta.completion import (
    CompletionResponse,
    CompletionService,
    Message,
    MockAdapter,
    RetryPolicy,
    Usage,
)
from gta.completion.errors import RateLimitedError

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.generation.modelling import (
    SelectedCQs,
    prepare_modelling,
    run_modelling,
)
from datamodel_workflow.generation.modelling_output import (
    ModellingOutput,
    encode_modelling_result,
    selected_artifact_proposal,
    selected_proposals,
)
from datamodel_workflow.generation.prompts import bundled_artifact_stages_prompt
from datamodel_workflow.generation.stages.assessments import AssessedArtifact
from datamodel_workflow.generation.stages.modelling import CQProposal, PlanProposal
from datamodel_workflow.generation.verification import VerificationArtifact, verify_abox
from tests.support.modelling import (
    SOURCE,
    artifact_response,
    assessment_recipe,
    assessment_response,
    modelling_inputs,
    plan_response,
    verification_recipe,
)


def _response(value: str) -> CompletionResponse:
    return CompletionResponse(
        message=Message(role="assistant", content=value),
        usage=Usage(input_tokens=100, output_tokens=100),
    )


def _parts(*, min_count: int = 1) -> tuple[str, ...]:
    shape = json.loads(artifact_response("shacl"))
    shape["shapes"] = shape["shapes"].replace(
        "sh:minCount 1", f"sh:minCount {min_count}"
    )
    return (
        plan_response(),
        artifact_response("tbox"),
        artifact_response("abox"),
        json.dumps(shape),
    )


@pytest.mark.asyncio
async def test_verification_is_offline_reviewable_and_bound_to_exact_parts() -> None:
    prepared = prepare_modelling(
        modelling_inputs(), prompt_yaml=verification_recipe(), source=SOURCE
    )
    adapter = MockAdapter([_response(value) for value in _parts()])
    result = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(adapter)),
        bounded_executor=run_bounded,
    )
    assert result.status == "proposed", result.stages[-1].report
    assert [stage.stage_id for stage in result.stages] == [
        "plan",
        "tbox",
        "abox",
        "shacl",
        "verify_abox",
    ]
    assert len(adapter.requests) == 4
    assert result.stages[-1].turns == ()
    assert result.stages[-1].candidate is None
    output = encode_modelling_result(prepared, result)
    assert output.kind == "verification"
    assert output.selected_artifact_stage_id == "verify_abox"
    assert output.selected_model_stage_id is None
    selected = selected_artifact_proposal(prepared, output)
    assert isinstance(selected, VerificationArtifact)
    assert selected.tbox.sha256 == json_sha256(
        output.stages[1].proposal.model_dump(mode="json")
    )
    assert selected.abox.sha256 == json_sha256(
        output.stages[2].proposal.model_dump(mode="json")
    )
    assert selected.shacl.sha256 == json_sha256(
        output.stages[3].proposal.model_dump(mode="json")
    )
    assert (
        ModellingOutput.model_validate_json(output.model_dump_json())
        .stages[-1]
        .proposal
        == selected
    )
    frozen_state = output.model_dump_json()
    with pytest.raises(InvalidRequest) as failure:
        selected_proposals(prepared, output)
    assert failure.value.code == ("modelling.model_output_required")
    assert output.model_dump_json() == frozen_state


@pytest.mark.asyncio
async def test_failed_conformance_is_data_for_cited_ai_review(monkeypatch) -> None:
    prepared = prepare_modelling(
        modelling_inputs(), prompt_yaml=assessment_recipe(), source=SOURCE
    )
    check_calls = 0

    def counted_verification(*args, **kwargs):
        nonlocal check_calls
        check_calls += 1
        return verify_abox(*args, **kwargs)

    monkeypatch.setattr(
        "datamodel_workflow.generation.modelling_evaluation.verify_abox",
        counted_verification,
    )
    adapter = MockAdapter(
        [
            _response(value)
            for value in (
                *_parts(min_count=2),
                assessment_response(),
            )
        ]
    )
    result = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(adapter)),
        bounded_executor=run_bounded,
    )
    assert result.status == "proposed", result.stages[-1].report
    assert len(adapter.requests) == 5
    assert check_calls == 1
    verification = result.stages[-2]
    assert verification.report.valid
    assert isinstance(verification.proposal, VerificationArtifact)
    assert verification.proposal.status == "failed"
    assert verification.proposal.contract_report.blocking
    assert verification.candidate is None
    output = encode_modelling_result(prepared, result)
    assert output.kind == "assessment"
    assert output.selected_artifact_stage_id == "ai_review"
    selected = selected_artifact_proposal(prepared, output)
    assert isinstance(selected, AssessedArtifact)
    assert selected.target.producer_id == "abox"
    assert selected.target.sha256 == verification.proposal.abox.sha256
    assert selected.verification.producer_id == "verify_abox"
    assert selected.verification.sha256 == json_sha256(
        verification.proposal.model_dump(mode="json"),
    )
    assert "failed" in str(adapter.requests[-1].messages)
    assert (
        ModellingOutput.model_validate_json(output.model_dump_json())
        .stages[-1]
        .proposal
        == selected
    )
    frozen_state = output.model_dump_json()
    with pytest.raises(InvalidRequest) as failure:
        selected_proposals(prepared, output)
    assert failure.value.code == ("modelling.model_output_required")
    assert output.model_dump_json() == frozen_state


@pytest.mark.asyncio
async def test_bogus_ai_quote_uses_existing_feedback_and_budget() -> None:
    prepared = prepare_modelling(
        modelling_inputs(
            execution=modelling_execution(
                limits=RunLimits(
                    **{**modelling_execution().limits.model_dump(), "feedback_limit": 1}
                )
            )
        ),
        prompt_yaml=assessment_recipe(),
        source=SOURCE,
    )
    adapter = MockAdapter(
        [
            _response(value)
            for value in (
                *_parts(),
                assessment_response(quote="Invented quotation"),
                assessment_response(),
            )
        ]
    )
    result = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(adapter)),
        bounded_executor=run_bounded,
    )
    assert result.status == "proposed"
    assert len(adapter.requests) == 6
    assert [turn.report.valid for turn in result.stages[-1].turns] == [False, True]
    assert (
        result.stages[-1].turns[0].report.issues[0].code
        == "invalid_assessment_citation"
    )

    budgeted = prepare_modelling(
        modelling_inputs(
            execution=modelling_execution(
                limits=RunLimits(
                    **{
                        **modelling_execution().limits.model_dump(),
                        "max_total_provider_calls": 4,
                    }
                )
            )
        ),
        prompt_yaml=assessment_recipe(),
        source=SOURCE,
    )
    budget_adapter = MockAdapter([_response(value) for value in _parts()])
    budget_result = await run_modelling(
        budgeted,
        execution=ProviderExecution(CompletionService(budget_adapter)),
        bounded_executor=run_bounded,
    )
    assert budget_result.status == "needs_review"
    assert [stage.stage_id for stage in budget_result.stages][-2:] == [
        "verify_abox",
        "ai_review",
    ]
    assert budget_result.stages[-1].report.issues[0].code == "run_budget_exceeded"
    assert len(budget_adapter.requests) == 4


@pytest.mark.asyncio
async def test_selected_cq_can_be_assessed_as_frozen_data_without_approval() -> None:
    questions = PlanProposal.model_validate_json(plan_response()).questions
    cqs = CQProposal(questions=questions)
    selected = SelectedCQs(
        thread_id="thread-1",
        decision_item_id="decision-1",
        result_sha256=json_sha256(cqs.model_dump(mode="json")),
        proposal=cqs,
    )
    recipe = yaml.safe_load(bundled_artifact_stages_prompt())
    ai = next(stage for stage in recipe["stages"] if stage["id"] == "ai_review")
    ai["inputs"] = {"cqs": "prepared.cqs"}
    ai["messages"][-1]["template"] += "\nBound questions: {input.cqs}"
    recipe["stages"] = [ai]
    prepared = prepare_modelling(
        modelling_inputs(reuse=modelling_reuse(selected_cqs=selected)),
        prompt_yaml=yaml.safe_dump(recipe),
        source=SOURCE,
    )
    cited = assessment_response(
        pointer="/questions/0/question", quote="Who petitioned?"
    )
    result = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(MockAdapter([_response(cited)]))),
        bounded_executor=run_bounded,
    )
    output = encode_modelling_result(prepared, result)
    assert output.kind == "assessment"
    assert output.selected_cq_stage_id is None
    proposal = selected_artifact_proposal(prepared, output)
    assert isinstance(proposal, AssessedArtifact)
    assert proposal.target.producer_id == "prepared.cqs"
    assert proposal.target.sha256 == selected.result_sha256


def test_ai_cannot_bind_verification_of_a_different_tbox() -> None:
    recipe = yaml.safe_load(assessment_recipe())
    alternate = deepcopy(recipe["stages"][1])
    alternate["id"] = "alternate_tbox"
    recipe["stages"].insert(2, alternate)
    ai = recipe["stages"][-1]
    ai["inputs"].pop("abox")
    ai["inputs"]["tbox"] = alternate["id"]
    ai["messages"][-2]["template"] = ai["messages"][-2]["template"].replace(
        "input.abox",
        "input.tbox",
    )
    frozen_state = yaml.safe_dump(recipe, sort_keys=True)
    with pytest.raises(InvalidRequest) as failure:
        prepare_modelling(
            modelling_inputs(), prompt_yaml=yaml.safe_dump(recipe), source=SOURCE
        )
    assert failure.value.code == ("recipe.verification_target_mismatch")
    assert yaml.safe_dump(recipe, sort_keys=True) == frozen_state


@pytest.mark.asyncio
async def test_ai_provider_failure_keeps_completed_offline_report() -> None:
    prepared = prepare_modelling(
        modelling_inputs(), prompt_yaml=assessment_recipe(), source=SOURCE
    )
    adapter = MockAdapter(
        [
            *(_response(value) for value in _parts()),
            RateLimitedError(retry_after=60),
        ]
    )
    result = await run_modelling(
        prepared,
        execution=ProviderExecution(
            CompletionService(adapter, policy=RetryPolicy(max_attempts=1))
        ),
        bounded_executor=run_bounded,
    )
    assert result.status == "needs_review"
    assert isinstance(result.stages[-2].proposal, VerificationArtifact)
    assert result.stages[-1].stage_id == "ai_review"
    assert result.stages[-1].report.issues[0].code == "rate_limited"
    assert len(adapter.requests) == 5
