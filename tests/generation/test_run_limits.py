"""Configured limits reach execution unchanged, without changing the flat wire."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

from tests.support.modelling import modelling_execution

from datamodel_workflow.generation.execution import ProviderExecution

import pytest
from gta.completion import CompletionService, MockAdapter
from pydantic import ValidationError

from datamodel_workflow.extraction.config import ExtractionLimits
from datamodel_workflow.generation import modelling
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.generation.execution import (
    RunBudget,
    StageExecution,
    ToolRuntime,
)
from datamodel_workflow.generation.limits import RunLimits
from datamodel_workflow.generation.modelling_inputs import (
    ModellingExecution,
    ModellingInput,
)
from datamodel_workflow.runtime.modelling import rebuild_modelling_tool_context
from datamodel_workflow.threads.config import WorkflowConfig
from tests.support.knowledge import request_tool_context
from tests.support.modelling import modelling_inputs, search_prepared


@pytest.mark.parametrize(
    "values",
    [
        {"max_total_provider_calls": 129},
        {"max_total_provider_calls": True},
        {"max_total_estimated_tokens": 10_000_001},
        {"deadline_seconds": float("inf")},
        {"deadline_seconds": 86_401.0},
        {"feedback_limit": 9, "max_total_provider_calls": 10},
    ],
)
def test_extraction_rejects_engine_impossible_configuration_before_preparation(
    values,
) -> None:
    with pytest.raises(ValidationError):
        ExtractionLimits.model_validate(values)
    with pytest.raises(ValidationError):
        RunLimits.model_validate(values)


def test_workflow_policy_remains_narrower_than_engine() -> None:
    assert (
        RunLimits(feedback_limit=4, max_total_estimated_tokens=3_000_000).feedback_limit
        == 4
    )
    with pytest.raises(ValidationError):
        WorkflowConfig(feedback_limit=4)
    with pytest.raises(ValidationError):
        modelling_inputs(
            execution=modelling_execution(
                limits=RunLimits(
                    **{
                        **modelling_execution().limits.model_dump(),
                        "max_total_estimated_tokens": 2_000_001,
                    }
                )
            )
        )


def test_runtime_counters_and_tools_share_frozen_chosen_limits() -> None:
    limits = RunLimits(
        max_total_provider_calls=2,
        max_total_estimated_tokens=10,
        max_tool_calls=3,
        max_tool_rounds=2,
    )
    budget = RunBudget(limits)
    tools = ToolRuntime(request_tool_context(), limits=limits)
    assert budget.limits is tools.limits is limits
    assert tools.max_calls == 3 and tools.max_rounds == 2
    assert budget.reserve(4) and budget.reserve(6)
    assert not budget.reserve(1)
    assert budget.calls_used == 2 and budget.estimated_tokens_used == 10
    with pytest.raises(ValidationError):
        limits.max_total_provider_calls = 3


@pytest.mark.asyncio
async def test_modelling_dispatch_passes_one_chosen_model_to_stage_tools_and_budget(
    monkeypatch,
) -> None:
    original = search_prepared()
    values = {
        name: getattr(original.inputs, name) for name in ModellingInput.model_fields
    }
    chosen = original.inputs.execution
    values["execution"] = ModellingExecution(
        selection=chosen.selection,
        temperature=chosen.temperature,
        tool_mode=chosen.tool_mode,
        limits=RunLimits(
            **{
                **chosen.limits.model_dump(),
                "max_tool_rounds": 2,
                "max_tool_calls": 3,
                "max_provider_calls_per_stage": 5,
                "max_total_provider_calls": 7,
                "max_total_estimated_tokens": 70_000,
            }
        ),
    )
    inputs = ModellingInput.model_validate(values)
    prepared = modelling.prepare_modelling(
        inputs, prompt_yaml=original.prompt_yaml, source=original.prompt_source
    )
    before = prepared.inputs.model_dump_json()
    captured = []

    async def inspect(call, *, tools, run_budget, **_kwargs):
        assert call.run_limits is tools.limits is run_budget.limits
        captured.append(call.run_limits)
        return StageExecution(None, StageReport(valid=False), ())

    async def no_search(_query, _limit):
        raise AssertionError("dispatch inspection must not execute a search")

    monkeypatch.setattr(modelling, "run_stage", inspect)
    await modelling.run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(MockAdapter([]))),
        tool_context=rebuild_modelling_tool_context(prepared),
        corpus_search=no_search,
        bounded_executor=run_bounded,
    )
    assert len(captured) == 1
    assert captured[0].max_tool_calls == 3
    assert captured[0].max_provider_calls_per_stage == 5
    assert captured[0].max_total_provider_calls == 7
    assert captured[0].max_total_estimated_tokens == 70_000
    assert prepared.inputs.model_dump_json() == before
    assert "run_limits" not in prepared.inputs.model_dump(mode="json")
