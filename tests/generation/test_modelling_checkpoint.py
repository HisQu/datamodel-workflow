"""Frozen stage leaves restore exact requests, candidates and aggregate spend."""

from __future__ import annotations

from datamodel_workflow.generation.execution import ProviderExecution

import json
from dataclasses import dataclass, field

import pytest
from pydantic import ValidationError
from gta.completion import (
    CompletionResponse,
    CompletionService,
    Message,
    MockAdapter,
    ToolCall,
    Usage,
)

from datamodel_workflow.content_hash import json_sha256
from datamodel_workflow.errors import IntegrityViolation
from datamodel_workflow.generation.context import (
    AnnotationIssue,
    CompletionSelection,
    GenerationTurn,
    ValidationReport,
)
from datamodel_workflow.generation.limits import RunLimits
from datamodel_workflow.generation.execution import (
    RunBudget,
    ToolRuntime,
    reserved_request_tokens,
    run_stage,
)
from datamodel_workflow.generation.modelling import prepare_modelling
from datamodel_workflow.generation.modelling_checkpoint import (
    ModellingCheckpoint,
    _stage_reservations,
    make_checkpoint,
    restore_checkpoint_prefix,
)
from datamodel_workflow.generation.modelling_output import (
    durable_stage,
    restore_durable_stage,
)
from datamodel_workflow.generation.modelling_render import (
    initial_modelling_artifacts,
    _values,
    render_modelling_stage_messages,
)
from datamodel_workflow.generation.modelling_results import ModellingStageResult
from datamodel_workflow.generation.pipelines import resolve_installed_pipeline
from datamodel_workflow.generation.prompts import (
    PromptMessage,
    PromptSet,
    PromptStage,
    bundled_cq_prompt,
    bundled_modelling_prompt,
    parse_prompt_set,
)
from datamodel_workflow.generation.stages.modelling import CQProposal
from tests.support.prompts import FINISH_MESSAGES
from tests.support.knowledge import EX, request_tool_context
from tests.support.modelling import SOURCE, cq_response, modelling_inputs


def _single_cq() -> tuple:
    prepared = prepare_modelling(
        modelling_inputs(),
        prompt_yaml=bundled_cq_prompt(),
        source=SOURCE,
    )
    prompt_set = parse_prompt_set(prepared.prompt_yaml)
    stages = resolve_installed_pipeline(prompt_set, "datamodel")
    messages = render_modelling_stage_messages(
        prompt_set,
        stages[0],
        prepared.inputs,
        _values(prepared.inputs),
        artifacts=initial_modelling_artifacts(prepared.inputs),
    )
    response = Message(role="assistant", content=cq_response())
    usage = Usage(input_tokens=13, output_tokens=17)
    report = ValidationReport(valid=True)
    result = ModellingStageResult(
        stage_id=stages[0].id,
        proposal=CQProposal.model_validate_json(cq_response()),
        report=report,
        turns=(
            GenerationTurn(
                messages=messages,
                raw_response=cq_response(),
                assistant_message=response,
                usage=usage,
                report=report,
            ),
        ),
        transcript=(*messages, response),
        usage_by_call=(usage,),
    )
    budget = RunBudget(prepared.inputs.execution.limits)
    assert budget.reserve(
        reserved_request_tokens(
            messages,
            (),
            prepared.inputs.execution.limits.max_output_tokens,
        )
    )
    leaf = make_checkpoint(
        prepared,
        run_id="attempt-1",
        previous=None,
        stage=stages[0],
        result=result,
        artifacts_before=initial_modelling_artifacts(prepared.inputs),
        rendered_messages=messages,
        run_budget=budget,
    )
    return prepared, prompt_set, stages, result, leaf


def _resign(leaf: ModellingCheckpoint, **changes: object) -> ModellingCheckpoint:
    payload = leaf.model_dump(mode="json", exclude={"checkpoint_sha256"})
    payload.update(changes)
    return ModellingCheckpoint.model_validate_json(
        json.dumps(
            {
                **payload,
                "checkpoint_sha256": json_sha256(payload),
            }
        )
    )


def test_checkpoint_roundtrip_identity_and_budget_guard() -> None:
    prepared, prompt_set, stages, result, leaf = _single_cq()
    restored = ModellingCheckpoint.model_validate_json(leaf.model_dump_json())
    state = restore_checkpoint_prefix(
        prepared,
        prompt_set,
        stages,
        run_id="attempt-1",
        leaves=(restored,),
    )
    assert state.results == (result,)
    assert state.run_budget.calls_used == 1
    assert state.run_budget.estimated_tokens_used == leaf.estimated_tokens_used
    assert state.artifacts[stages[0].id] == result.proposal
    assert "review_after" not in stages[0].model_dump(mode="json")
    frozen_state = (state.run_budget.calls_used, state.run_budget.estimated_tokens_used)
    with pytest.raises(IntegrityViolation) as failure:
        state.run_budget.restore_usage(0, 0)
    assert failure.value.code == ("integrity_violation")
    assert (
        state.run_budget.calls_used,
        state.run_budget.estimated_tokens_used,
    ) == frozen_state
    budget = RunBudget(
        RunLimits(max_total_provider_calls=1, max_total_estimated_tokens=100)
    )
    with pytest.raises(IntegrityViolation) as failure:
        budget.restore_usage(2, 20)
    assert failure.value.code == ("integrity_violation")
    assert (budget.calls_used, budget.estimated_tokens_used) == (0, 0)
    budget.restore_usage(1, 20)
    assert (budget.calls_used, budget.estimated_tokens_used) == (1, 20)


def test_oversized_checkpoint_is_rejected_before_stage_restore() -> None:
    _, _, _, _, leaf = _single_cq()
    payload = leaf.model_dump(mode="json", exclude={"checkpoint_sha256"})
    payload["stage"]["transcript"].append(
        {
            "role": "user",
            "content": "x" * 8_000_000,
        }
    )
    with pytest.raises(ValidationError) as failure:
        ModellingCheckpoint.model_validate_json(
            json.dumps(
                {
                    **payload,
                    "checkpoint_sha256": json_sha256(payload),
                }
            )
        )
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }


def test_same_prompt_bytes_from_different_git_revision_cannot_resume() -> None:
    prepared, prompt_set, stages, _, leaf = _single_cq()
    different_source = prepared.prompt_source.model_copy(
        update={
            "commit_sha": "0" * 40,
        }
    )
    changed = prepared.model_copy(update={"prompt_source": different_source})
    assert changed.prompt_yaml == prepared.prompt_yaml
    assert changed.prompt_sha256 == prepared.prompt_sha256
    with pytest.raises(IntegrityViolation) as failure:
        restore_checkpoint_prefix(
            changed,
            prompt_set,
            stages,
            run_id="attempt-1",
            leaves=(leaf,),
        )
    assert failure.value.code == "integrity_violation"


@pytest.mark.parametrize(
    "change",
    [
        {"run_id": "other-attempt"},
        {"bound_inputs_sha256": "0" * 64},
        {"rendered_messages_sha256": "0" * 64},
        {"resolved_workflow_sha256": "0" * 64},
        {"calls_used": 0},
        {"estimated_tokens_used": 0},
        {"ordinal": 1},
    ],
)
def test_resigned_checkpoint_mutations_fail_before_resume(
    change: dict[str, object],
) -> None:
    prepared, prompt_set, stages, _, leaf = _single_cq()
    altered = _resign(leaf, **change)
    frozen_state = (prepared.model_dump_json(), leaf.model_dump_json())
    with pytest.raises(IntegrityViolation) as failure:
        restore_checkpoint_prefix(
            prepared,
            prompt_set,
            stages,
            run_id="attempt-1",
            leaves=(altered,),
        )
    assert failure.value.code == ("integrity_violation")
    assert (prepared.model_dump_json(), leaf.model_dump_json()) == frozen_state


def test_review_flag_defaults_omit_it_and_v1_authoring_is_rejected() -> None:
    recipe = parse_prompt_set(bundled_modelling_prompt())
    assert all(
        "review_after" not in stage.model_dump(mode="json") for stage in recipe.stages
    )
    gated = recipe.model_copy(
        update={
            "stages": (
                recipe.stages[0].model_copy(update={"review_after": True}),
                *recipe.stages[1:],
            ),
        }
    ).model_dump(mode="json")
    assert PromptSet.model_validate(gated).stages[0].review_after
    with pytest.raises(ValidationError) as failure:
        PromptSet.model_validate({**gated, "schema_version": 1})
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("literal_error", ("schema_version",))
    }


@dataclass(frozen=True)
class _Call:
    selection: CompletionSelection = field(
        default_factory=lambda: CompletionSelection(provider="test", model="test"),
    )
    messages: tuple[Message, ...] = (
        Message(role="user", content="Check the petition"),
    )
    feedback_limit: int = 1
    max_output_tokens: int = 32
    request_token_budget: int = 100_000
    temperature: float | None = None

    @property
    def run_limits(self) -> RunLimits:
        return RunLimits(
            feedback_limit=self.feedback_limit,
            max_output_tokens=self.max_output_tokens,
            request_token_budget=self.request_token_budget,
        )


async def _evaluate(raw: str) -> tuple[str, ValidationReport]:
    return raw, ValidationReport(
        valid=raw == "final",
        issues=()
        if raw == "final"
        else (
            AnnotationIssue(
                code="invalid",
                location="draft",
                message="revise",
            ),
        ),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("tool_mode", ["native", "emulated"])
async def test_tool_and_feedback_reservations_match_live_budget(tool_mode: str) -> None:
    context = request_tool_context()
    tool_call = ToolCall(
        id="lookup",
        name="term_details",
        arguments={"iri": str(EX.Petition)},
    )
    responses = [
        CompletionResponse(
            message=Message(role="assistant", content=body, tool_calls=calls),
            usage=Usage(input_tokens=7, output_tokens=4),
        )
        for body, calls in ((None, (tool_call,)), ("invalid", ()), ("final", ()))
    ]
    budget = RunBudget(
        RunLimits(max_total_provider_calls=10, max_total_estimated_tokens=100_000)
    )
    execution = await run_stage(
        _Call(),
        evaluate=_evaluate,
        feedback=lambda _issues: "Correct the draft",
        finish=FINISH_MESSAGES,
        execution=ProviderExecution(CompletionService(MockAdapter(responses))),
        tools=ToolRuntime(context, tool_mode=tool_mode),
        run_budget=budget,
    )
    stage = PromptStage(
        id="cqs",
        parser="cq",
        validator="cq",
        tools=context.enabled_tools,
        messages=(PromptMessage(role="user", template="Check the petition"),),
    )
    report = ValidationReport(valid=True)
    result = ModellingStageResult(
        stage_id="cqs",
        proposal=CQProposal.model_validate_json(cq_response()),
        report=report,
        turns=execution.turns,
        transcript=execution.transcript,
        usage_by_call=execution.usage_by_call,
    )
    saved = durable_stage(result)
    assert restore_durable_stage(saved, max_triples=2_000) == result
    assert len(saved.rounds) == 2
    assert len(saved.usage_by_call) == budget.calls_used
    assert budget.calls_used == (3 if tool_mode == "native" else 2)
    assert _stage_reservations(saved, stage, _Call.max_output_tokens) == (
        budget.calls_used,
        budget.estimated_tokens_used,
    )
