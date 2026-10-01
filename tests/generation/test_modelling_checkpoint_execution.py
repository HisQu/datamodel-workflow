"""A human gate preserves completed work within one frozen attempt across restarts."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

from tests.support.modelling import (
    modelling_evidence,
    modelling_execution,
    modelling_reuse,
    modelling_target,
)
from datamodel_workflow.generation.limits import RunLimits

from datamodel_workflow.generation.execution import ProviderExecution
from datamodel_workflow.generation.modelling import CheckpointPersistence

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest

import json
from dataclasses import replace

import pytest
import yaml
from gta.completion import (
    CompletionResponse,
    CompletionService,
    Message,
    MockAdapter,
    Usage,
)

from datamodel_workflow.generation.modelling import (
    prepare_modelling,
    remaining_modelling_requires_provider,
    run_modelling,
)
from datamodel_workflow.generation.modelling import AnnotationSourceInput, SelectedCQs
from datamodel_workflow.generation.modelling_checkpoint import ModellingCheckpoint
from datamodel_workflow.generation.modelling_output import (
    durable_stage,
    encode_modelling_result,
    restore_durable_stage,
)
from datamodel_workflow.generation.context import SourceSection
from datamodel_workflow.generation.prompts import (
    bundled_annotation_prompt,
    bundled_modelling_prompt,
)
from datamodel_workflow.generation.stages.modelling import CQProposal, PlanProposal
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.validation.models import ValidationPolicy
from tests.support.modelling import (
    SOURCE,
    artifact_response,
    model_response,
    modelling_base,
    modelling_inputs,
    plan_response,
    verification_recipe,
)


def _response(value: str) -> CompletionResponse:
    return CompletionResponse(
        message=Message(role="assistant", content=value),
        usage=Usage(input_tokens=100, output_tokens=100),
    )


def _gated_recipe() -> str:
    recipe = yaml.safe_load(bundled_modelling_prompt())
    plan, model = recipe["stages"]
    plan["review_after"] = True
    model["inputs"] = {"plan": plan["id"]}
    model["review_after"] = True
    return yaml.safe_dump(recipe, sort_keys=False)


@pytest.mark.asyncio
@pytest.mark.parametrize("cap, estimate", [(4096, None), (None, 2000)])
async def test_plan_and_terminal_model_gates_resume_without_replay(
    monkeypatch, cap, estimate
) -> None:
    prepared = prepare_modelling(
        modelling_inputs(
            execution=modelling_execution(
                limits=RunLimits(
                    **{
                        **modelling_execution().limits.model_dump(),
                        "max_output_tokens": cap,
                        "estimated_output_tokens": estimate,
                    }
                )
            )
        ),
        prompt_yaml=_gated_recipe(),
        source=SOURCE,
    )
    leaves: list[ModellingCheckpoint] = []
    pauses: list[bool] = []

    async def save(leaf: ModellingCheckpoint, pause_after: bool) -> None:
        leaves.append(ModellingCheckpoint.model_validate_json(leaf.model_dump_json()))
        pauses.append(pause_after)

    first_adapter = MockAdapter([_response(plan_response())])
    first = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(first_adapter)),
        checkpoint=CheckpointPersistence(run_id="attempt-1", on_checkpoint=save),
        bounded_executor=run_bounded,
    )
    assert first.status == "paused"
    assert len(first_adapter.requests) == 1
    assert pauses == [True]
    assert [leaf.stage.stage_id for leaf in leaves] == ["plan"]
    assert leaves[0].resolved_workflow_sha256 == prepared.resolved_workflow_sha256
    from datamodel_workflow.generation import modelling, modelling_render

    def no_current_builder(*args, **kwargs):
        pytest.fail("resume rebuilt frozen prompt facts")

    for name in ("_values", "_stage_values", "_example_values"):
        monkeypatch.setattr(modelling_render, name, no_current_builder)
    monkeypatch.setattr(modelling, "prepare_prompt", no_current_builder)
    monkeypatch.setattr(modelling, "resolve_installed_pipeline", no_current_builder)
    assert remaining_modelling_requires_provider(prepared, resume=tuple(leaves))
    frozen_state = (first, tuple(leaves))
    with pytest.raises(InvalidRequest) as failure:
        encode_modelling_result(prepared, first)
    assert failure.value.code == ("modelling.paused_output_unavailable")
    assert (first, tuple(leaves)) == frozen_state
    frozen_state = (first, tuple(leaves))
    with pytest.raises(IntegrityViolation) as failure:
        await run_modelling(
            prepared,
            execution=ProviderExecution(None),
            checkpoint=CheckpointPersistence(
                run_id="attempt-1", resume=tuple(leaves), on_checkpoint=save
            ),
            bounded_executor=run_bounded,
        )
    assert failure.value.code == ("integrity_violation")
    assert (first, tuple(leaves)) == frozen_state

    second_adapter = MockAdapter([_response(model_response())])
    second = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(second_adapter)),
        checkpoint=CheckpointPersistence(
            run_id="attempt-1", resume=tuple(leaves), on_checkpoint=save
        ),
        bounded_executor=run_bounded,
    )
    assert second.status == "paused"
    assert len(second_adapter.requests) == 1
    assert [leaf.stage.stage_id for leaf in leaves] == ["plan", "turtle"]
    assert leaves[-1].previous_checkpoint_sha256 == leaves[0].checkpoint_sha256
    assert second.stages[0] == first.stages[0]
    assert durable_stage(
        restore_durable_stage(
            leaves[-1].stage,
            max_triples=prepared.inputs.target.base.policy.max_triples,
        )
    ).model_dump(mode="json") == (leaves[-1].stage.model_dump(mode="json"))

    reversed_adapter = MockAdapter([])
    with pytest.raises(IntegrityViolation) as failure:
        await run_modelling(
            prepared,
            execution=ProviderExecution(CompletionService(reversed_adapter)),
            checkpoint=CheckpointPersistence(
                run_id="attempt-1", resume=tuple(reversed(leaves)), on_checkpoint=save
            ),
            bounded_executor=run_bounded,
        )
    assert failure.value.code == ("integrity_violation")
    assert not reversed_adapter.requests

    assert not remaining_modelling_requires_provider(prepared, resume=tuple(leaves))
    final = await run_modelling(
        prepared,
        execution=ProviderExecution(None),
        checkpoint=CheckpointPersistence(
            run_id="attempt-1", resume=tuple(leaves), on_checkpoint=save
        ),
        bounded_executor=run_bounded,
    )
    assert final.status == "proposed"
    assert pauses == [True, True]
    output = encode_modelling_result(prepared, final)
    assert output.selected_plan_stage_id == "plan"
    assert output.selected_model_stage_id == "turtle"
    assert output.stages[-1].candidate is not None
    assert json.loads(output.model_dump_json()) == json.loads(
        encode_modelling_result(
            prepared, replace(second, status="proposed")
        ).model_dump_json()
    )


@pytest.mark.asyncio
async def test_review_gate_without_persistence_fails_before_provider_call() -> None:
    prepared = prepare_modelling(
        modelling_inputs(),
        prompt_yaml=_gated_recipe(),
        source=SOURCE,
    )
    adapter = MockAdapter([_response(plan_response())])
    with pytest.raises(IntegrityViolation) as failure:
        await run_modelling(
            prepared,
            execution=ProviderExecution(CompletionService(adapter)),
            bounded_executor=run_bounded,
        )
    assert failure.value.code == ("integrity_violation")
    assert not adapter.requests


def _annotation_gated_recipe() -> str:
    recipe = yaml.safe_load(_gated_recipe())
    annotation = yaml.safe_load(bundled_annotation_prompt())["stages"][0]
    annotation["review_after"] = True
    plan, model = recipe["stages"]
    plan["review_after"] = False
    model["review_after"] = False
    plan["inputs"] = {"annotations": annotation["id"]}
    plan["messages"][-1]["template"] += "\nSource annotations: {input.annotations}"
    recipe["stages"] = [annotation, plan, model]
    return yaml.safe_dump(recipe, sort_keys=False)


@pytest.mark.asyncio
async def test_interrupted_annotation_source_resumes_aggregate_before_plan() -> None:
    inputs = modelling_inputs()
    sections = tuple(
        AnnotationSourceInput(
            source_id=source.source_id,
            header=SourceSection(text=source.text, start=0, end=len(source.text)),
            allowed_labels=("Person",),
        )
        for source in inputs.evidence.sources
    )
    prepared = prepare_modelling(
        modelling_inputs(evidence=modelling_evidence(annotation_sources=sections)),
        prompt_yaml=_annotation_gated_recipe(),
        source=SOURCE,
    )
    leaves: list[ModellingCheckpoint] = []
    pauses: list[bool] = []
    interruption = RuntimeError("worker stopped after saving first source")

    async def interrupted_save(leaf: ModellingCheckpoint, pause_after: bool) -> None:
        leaves.append(ModellingCheckpoint.model_validate_json(leaf.model_dump_json()))
        pauses.append(pause_after)
        raise interruption

    first_adapter = MockAdapter(
        [_response('Header:\nEntities: [Person: "Alice"]\nSubentries:\n')]
    )
    with pytest.raises(RuntimeError) as failure:
        await run_modelling(
            prepared,
            execution=ProviderExecution(CompletionService(first_adapter)),
            checkpoint=CheckpointPersistence(
                run_id="attempt-annotations", on_checkpoint=interrupted_save
            ),
            bounded_executor=run_bounded,
        )
    assert failure.value is interruption
    assert len(first_adapter.requests) == 1
    assert [leaf.stage.source_id for leaf in leaves] == ["s1"]
    assert pauses == [False]

    async def save(leaf: ModellingCheckpoint, pause_after: bool) -> None:
        leaves.append(ModellingCheckpoint.model_validate_json(leaf.model_dump_json()))
        pauses.append(pause_after)

    second_adapter = MockAdapter(
        [_response('Header:\nEntities: [Person: "Bob"]\nSubentries:\n')]
    )
    second = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(second_adapter)),
        checkpoint=CheckpointPersistence(
            run_id="attempt-annotations", resume=tuple(leaves), on_checkpoint=save
        ),
        bounded_executor=run_bounded,
    )
    assert second.status == "paused"
    assert len(second_adapter.requests) == 1
    assert [leaf.stage.source_id for leaf in leaves] == ["s1", "s2"]
    assert pauses == [False, True]

    final_adapter = MockAdapter(
        [_response(plan_response()), _response(model_response())]
    )
    final = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(final_adapter)),
        checkpoint=CheckpointPersistence(
            run_id="attempt-annotations", resume=tuple(leaves), on_checkpoint=save
        ),
        bounded_executor=run_bounded,
    )
    assert final.status == "proposed"
    assert len(final_adapter.requests) == 2
    assert "Alice" in (final_adapter.requests[0].messages[-1].content or "")
    assert "Bob" in (final_adapter.requests[0].messages[-1].content or "")
    assert [stage.source_id for stage in final.stages[:2]] == ["s1", "s2"]


@pytest.mark.asyncio
async def test_failed_suffix_does_not_checkpoint_or_replay_completed_plan() -> None:
    prepared = prepare_modelling(
        modelling_inputs(),
        prompt_yaml=_gated_recipe(),
        source=SOURCE,
    )
    leaves: list[ModellingCheckpoint] = []

    async def save(leaf: ModellingCheckpoint, _pause_after: bool) -> None:
        leaves.append(leaf)

    await run_modelling(
        prepared,
        execution=ProviderExecution(
            CompletionService(MockAdapter([_response(plan_response())]))
        ),
        checkpoint=CheckpointPersistence(run_id="attempt-failed", on_checkpoint=save),
        bounded_executor=run_bounded,
    )
    adapter = MockAdapter([_response("{}")])
    result = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(adapter)),
        checkpoint=CheckpointPersistence(
            run_id="attempt-failed", resume=tuple(leaves), on_checkpoint=save
        ),
        bounded_executor=run_bounded,
    )
    assert result.status == "needs_review"
    assert len(adapter.requests) == 1
    assert [leaf.stage.stage_id for leaf in leaves] == ["plan"]
    assert [stage.stage_id for stage in result.stages] == ["plan", "turtle"]


@pytest.mark.asyncio
async def test_feedback_rounds_and_reserved_budget_survive_reload() -> None:
    prepared = prepare_modelling(
        modelling_inputs(
            execution=modelling_execution(
                limits=RunLimits(
                    **{**modelling_execution().limits.model_dump(), "feedback_limit": 1}
                )
            )
        ),
        prompt_yaml=_gated_recipe(),
        source=SOURCE,
    )
    leaves: list[ModellingCheckpoint] = []

    async def save(leaf: ModellingCheckpoint, _pause_after: bool) -> None:
        leaves.append(ModellingCheckpoint.model_validate_json(leaf.model_dump_json()))

    adapter = MockAdapter([_response("{}"), _response(plan_response())])
    paused = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(adapter)),
        checkpoint=CheckpointPersistence(run_id="attempt-feedback", on_checkpoint=save),
        bounded_executor=run_bounded,
    )
    assert paused.status == "paused"
    assert len(adapter.requests) == 2
    assert leaves[0].calls_used == 2
    assert leaves[0].estimated_tokens_used > 0
    restored = restore_durable_stage(
        leaves[0].stage,
        max_triples=prepared.inputs.target.base.policy.max_triples,
    )
    assert [turn.raw_response for turn in restored.turns] == ["{}", plan_response()]
    assert "Correct the issues" in (restored.turns[1].messages[-1].content or "")


@pytest.mark.asyncio
async def test_saved_cq_decision_remains_bound_after_plan_gate() -> None:
    recipe = yaml.safe_load(_gated_recipe())
    recipe["stages"][0]["inputs"] = {"cqs": "prepared.cqs"}
    recipe["stages"][0]["messages"][-1]["template"] += (
        "\nSaved CQ decision: {input.cqs}"
    )
    proposal = CQProposal(
        questions=PlanProposal.model_validate_json(plan_response()).questions,
    )
    selected = SelectedCQs(
        thread_id="thread-1",
        decision_item_id="decision-1",
        result_sha256=json_sha256(proposal.model_dump(mode="json")),
        proposal=proposal,
    )
    prepared = prepare_modelling(
        modelling_inputs(reuse=modelling_reuse(selected_cqs=selected)),
        prompt_yaml=yaml.safe_dump(recipe, sort_keys=False),
        source=SOURCE,
    )
    leaves: list[ModellingCheckpoint] = []

    async def save(leaf: ModellingCheckpoint, _pause_after: bool) -> None:
        leaves.append(ModellingCheckpoint.model_validate_json(leaf.model_dump_json()))

    first_adapter = MockAdapter([_response(plan_response())])
    paused = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(first_adapter)),
        checkpoint=CheckpointPersistence(
            run_id="attempt-selected-cqs", on_checkpoint=save
        ),
        bounded_executor=run_bounded,
    )
    assert paused.status == "paused"
    assert "Saved CQ decision" in (first_adapter.requests[0].messages[-1].content or "")
    second_adapter = MockAdapter([_response(model_response())])
    final_pause = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(second_adapter)),
        checkpoint=CheckpointPersistence(
            run_id="attempt-selected-cqs", resume=tuple(leaves), on_checkpoint=save
        ),
        bounded_executor=run_bounded,
    )
    assert final_pause.status == "paused"
    assert len(second_adapter.requests) == 1
    assert final_pause.stages[0].proposal == paused.stages[0].proposal


@pytest.mark.asyncio
async def test_deterministic_verification_suffix_needs_no_provider_service(
    monkeypatch,
) -> None:
    recipe = yaml.safe_load(verification_recipe())
    recipe["stages"][-2]["review_after"] = True
    prepared = prepare_modelling(
        modelling_inputs(),
        prompt_yaml=yaml.safe_dump(recipe, sort_keys=False),
        source=SOURCE,
    )
    leaves: list[ModellingCheckpoint] = []

    async def save(leaf: ModellingCheckpoint, _pause_after: bool) -> None:
        leaves.append(ModellingCheckpoint.model_validate_json(leaf.model_dump_json()))

    adapter = MockAdapter(
        [
            _response(value)
            for value in (
                plan_response(),
                artifact_response("tbox"),
                artifact_response("abox"),
                artifact_response("shacl"),
            )
        ]
    )
    paused = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(adapter)),
        checkpoint=CheckpointPersistence(run_id="attempt-offline", on_checkpoint=save),
        bounded_executor=run_bounded,
    )
    assert paused.status == "paused"
    assert len(adapter.requests) == 4
    assert [leaf.stage.stage_id for leaf in leaves] == [
        "plan",
        "tbox",
        "abox",
        "shacl",
    ]
    assert not remaining_modelling_requires_provider(prepared, resume=tuple(leaves))
    completed = await run_modelling(
        prepared,
        execution=ProviderExecution(None),
        checkpoint=CheckpointPersistence(
            run_id="attempt-offline", resume=tuple(leaves), on_checkpoint=save
        ),
        bounded_executor=run_bounded,
    )
    assert completed.status == "proposed"
    assert len(completed.stages) == 5
    assert completed.stages[-1].stage_id == "verify_abox"
    assert completed.stages[-1].turns == ()
    from datamodel_workflow.runtime import generation as runtime
    from datamodel_workflow.threads.worker import ExecutionContext

    def reject_current_parser(*_args, **_kwargs):
        raise AssertionError(
            "Recorded execution must not consult today's recipe parser"
        )

    monkeypatch.setattr(
        "datamodel_workflow.generation.prompts.parse_prompt_set", reject_current_parser
    )
    output = await runtime.WorkflowExecutor(1)(
        prepared,
        ExecutionContext(
            owner_id="reviewer",
            thread_id="thread",
            attempt_id="attempt-offline",
            claim_token="claim",
            resume=tuple(leaves),
            on_checkpoint=save,
            project_id="rg",
        ),
    )
    assert isinstance(output, tuple)
    assert output[0]["stages"][-1]["stage_id"] == "verify_abox"


@pytest.mark.asyncio
async def test_candidate_decoder_uses_frozen_nondefault_triple_limit(
    monkeypatch,
) -> None:
    import datamodel_workflow.generation.modelling_output as output_codec

    base = replace(
        modelling_base(), policy=ValidationPolicy(max_seconds=20, max_triples=2_000)
    )
    prepared = prepare_modelling(
        modelling_inputs(target=modelling_target(base=base)),
        prompt_yaml=_gated_recipe(),
        source=SOURCE,
    )
    leaves: list[ModellingCheckpoint] = []

    async def save(leaf: ModellingCheckpoint, _pause_after: bool) -> None:
        leaves.append(ModellingCheckpoint.model_validate_json(leaf.model_dump_json()))

    await run_modelling(
        prepared,
        execution=ProviderExecution(
            CompletionService(MockAdapter([_response(plan_response())]))
        ),
        checkpoint=CheckpointPersistence(run_id="attempt-policy", on_checkpoint=save),
        bounded_executor=run_bounded,
    )
    await run_modelling(
        prepared,
        execution=ProviderExecution(
            CompletionService(MockAdapter([_response(model_response())]))
        ),
        checkpoint=CheckpointPersistence(
            run_id="attempt-policy", resume=tuple(leaves), on_checkpoint=save
        ),
        bounded_executor=run_bounded,
    )
    observed_limits: list[int] = []
    original_parse = output_codec.parse_rdf

    def observed_parse(value, max_triples, **kwargs):
        observed_limits.append(max_triples)
        return original_parse(value, max_triples, **kwargs)

    monkeypatch.setattr(output_codec, "parse_rdf", observed_parse)
    completed = await run_modelling(
        prepared,
        execution=ProviderExecution(None),
        checkpoint=CheckpointPersistence(
            run_id="attempt-policy", resume=tuple(leaves), on_checkpoint=save
        ),
        bounded_executor=run_bounded,
    )
    assert completed.status == "proposed"
    assert observed_limits and set(observed_limits) == {2_000}
