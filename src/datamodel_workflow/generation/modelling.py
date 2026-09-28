"""Prepared Mode A proposals through the same bounded executor as annotation.

This is a pure preparation boundary and an injected execution boundary. Application
permissions, snapshot loading, thread persistence and human acceptance remain outside.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from typing import Literal

from gta.completion import CompletionService, Credentials, Message, Usage
from gta.completion.errors import RateLimitedError

from ..content_hash import utf8_sha256
from .context import (
    AnnotationDraft,
    AnnotationIssue,
    CompletionSelection,
    GenerationTurn,
    ValidationReport,
)
from .prompts import PREPARED_CQS, PromptSet, PromptSource, PromptStage
from .execution import RunBudget, StageExecution, ToolRuntime, run_stage
from .engine import format_annotation_example
from .modelling_checks import CandidateCheck
from .modelling_evaluation import (
    StageArtifacts, assessment_inputs, evaluate_annotation, evaluate_provider,
    run_verification,
)
from .pipelines import resolve_installed_pipeline
from .prompts import placeholders, prepare_prompt
from .request_tools import RequestToolContext
from .stages.modelling import (
    PlanProposal,
)
from .modelling_inputs import (
    AnnotationSourceInput as AnnotationSourceInput,
    ModellingInput as ModellingInput,
    PreparedModellingRun as PreparedModellingRun,
    PriorModellingProposal as PriorModellingProposal,
    SelectedCQs as SelectedCQs,
    StageProposal as StageProposal,
)
from .modelling_render import (
    _initial_artifacts, _values,
    first_modelling_stage_messages as first_modelling_stage_messages,
    render_modelling_stage_messages as render_modelling_stage_messages,
    renderable_modelling_stage_messages as renderable_modelling_stage_messages,
)


@dataclass(frozen=True)
class ModellingStageResult:
    stage_id: str
    proposal: StageProposal | AnnotationDraft | None
    report: ValidationReport
    turns: tuple[GenerationTurn, ...]
    transcript: tuple[Message, ...]
    usage_by_call: tuple[Usage, ...]
    candidate: CandidateCheck | None = None
    source_id: str | None = None


@dataclass(frozen=True)
class ModellingResult:
    status: Literal["proposed", "needs_review"]
    stages: tuple[ModellingStageResult, ...]


def _rate_limited_stage(
    stage_id: str, messages: tuple[Message, ...], *, source_id: str | None = None,
) -> ModellingStageResult:
    return ModellingStageResult(
        stage_id=stage_id, proposal=None,
        report=ValidationReport(valid=False, issues=(AnnotationIssue(
            code="rate_limited", location=stage_id,
            message="provider rate limit interrupted this proposal stage",
        ),)),
        turns=(), transcript=messages, usage_by_call=(), source_id=source_id,
    )


def prepare_modelling(
    inputs: ModellingInput, *, prompt_yaml: str, source: PromptSource,
) -> PreparedModellingRun:
    """Freeze exact source/prompt/base bytes before a caller persists and runs them."""
    prompt_set = prepare_prompt(prompt_yaml, source)
    stages = resolve_installed_pipeline(prompt_set, "datamodel")
    _validate_selected_cqs(stages, inputs.selected_cqs)
    if any(stage.tools for stage in prompt_set.stages) and inputs.knowledge_config is None:
        raise ValueError("configured request tools require frozen knowledge configuration")
    if any(stage.parser == "annotation" for stage in prompt_set.stages) != bool(inputs.annotation_sources):
        raise ValueError("configured annotation requires exact per-source sections and labels")
    if any(
        stage.parser == "annotation" and any(
            source == "examples" for message in stage.messages
            for source, _ in placeholders(message.template)
        ) for stage in prompt_set.stages
    ):
        if inputs.examples and inputs.example_task != "annotation":
            raise ValueError("annotation examples require accepted annotation task")
        for index, example in enumerate(inputs.examples, 1):
            format_annotation_example(index, example)
    # Detach mutable mappings inside third-party dataclasses from the caller.
    frozen_inputs = ModellingInput.model_validate_json(inputs.model_dump_json())
    return PreparedModellingRun(
        inputs=frozen_inputs, input_sha256=utf8_sha256(frozen_inputs.model_dump_json()),
        prompt_source=source, prompt_yaml=prompt_yaml,
        prompt_sha256=utf8_sha256(prompt_yaml),
    )


def _validate_selected_cqs(
    stages: tuple[PromptStage, ...], selected: SelectedCQs | None,
) -> None:
    external_consumers = tuple(stage for stage in stages
                               if stage.inputs.get("cqs") == PREPARED_CQS)
    if selected is None:
        if external_consumers:
            raise ValueError("selected CQ decision is required by the saved recipe")
        return
    by_id = {stage.id: stage for stage in stages}
    pending = [stages[-1].id]
    visited: set[str] = set()
    while pending:
        stage_id = pending.pop()
        if stage_id in visited:
            continue
        visited.add(stage_id)
        pending.extend(producer for producer in by_id[stage_id].inputs.values()
                       if producer in by_id)
    if not any(stage.id in visited for stage in external_consumers):
        if stages[-1].parser == "cq":
            raise ValueError("terminal CQ must consume the selected CQ decision")
        if stages[-1].parser == "model":
            raise ValueError("terminal model's plan must consume the selected CQ decision")
        raise ValueError("terminal proposal ancestry must consume the selected CQ decision")


@dataclass(frozen=True)
class _StageCall:
    selection: CompletionSelection
    messages: tuple[Message, ...]
    feedback_limit: int
    max_output_tokens: int
    request_token_budget: int
    temperature: float | None


def _feedback(issues: tuple[AnnotationIssue, ...]) -> str:
    details = "\n".join(f"{item.location}: {item.code}: {item.message}" for item in issues)
    return "Correct the issues and return the complete JSON proposal, without approving it.\n" + details


def _stage_call(inputs: ModellingInput, messages: tuple[Message, ...]) -> _StageCall:
    return _StageCall(
        inputs.selection, messages, inputs.feedback_limit,
        inputs.max_output_tokens, inputs.request_token_budget, inputs.temperature,
    )


def _check_execution_scope(
    prepared: PreparedModellingRun, tool_context: RequestToolContext | None,
) -> tuple[PromptSet, tuple[PromptStage, ...]]:
    inputs = prepared.inputs
    if (utf8_sha256(inputs.model_dump_json()) != prepared.input_sha256
            or utf8_sha256(prepared.prompt_yaml) != prepared.prompt_sha256):
        raise ValueError("prepared modelling inputs changed after preparation")
    ModellingInput.model_validate_json(inputs.model_dump_json())
    prompt_set = prepare_prompt(prepared.prompt_yaml, prepared.prompt_source)
    stages = resolve_installed_pipeline(prompt_set, "datamodel")
    _validate_selected_cqs(stages, inputs.selected_cqs)
    if any(stage.parser == "annotation" for stage in stages) != bool(inputs.annotation_sources):
        raise ValueError("configured annotation differs from prepared source sections")
    if tool_context is not None and (
        tool_context.project_id != inputs.project_id
        or tool_context.branch != inputs.branch
        or tool_context.snapshot_sha256 != inputs.snapshot.closure_sha256
        or tool_context.index.identity_sha256 != inputs.index_identity_sha256
        or tool_context.sources != inputs.sources
        or tool_context.examples != inputs.examples
        or tool_context.example_task != inputs.example_task
    ):
        raise ValueError("request tools differ from the prepared modelling scope")
    if any(stage.tools for stage in stages) and tool_context is None:
        raise ValueError("configured request tools require their pinned scoped context")
    return prompt_set, stages


async def _run_annotations(
    stage: PromptStage, prompt_set: PromptSet, inputs: ModellingInput,
    values: dict[str, str], artifacts: StageArtifacts,
    service: CompletionService, credentials: Credentials | None, run_budget: RunBudget,
) -> tuple[tuple[ModellingStageResult, ...], list[dict[str, object]] | None]:
    results: list[ModellingStageResult] = []
    annotations: list[dict[str, object]] = []
    for source in inputs.sources:
        sections = next(item for item in inputs.annotation_sources
                        if item.source_id == source.source_id)
        call = _stage_call(inputs, render_modelling_stage_messages(
            prompt_set, stage, inputs, values, source_id=source.source_id,
            artifacts=artifacts,
        ))

        async def evaluate(raw: str, _sections: AnnotationSourceInput = sections) -> tuple[AnnotationDraft, ValidationReport]:
            return await evaluate_annotation(raw, _sections)

        try:
            execution: StageExecution[AnnotationDraft] = await run_stage(
                call, evaluate=evaluate, feedback=_feedback, service=service,
                credentials=credentials, run_budget=run_budget,
            )
        except RateLimitedError:
            results.append(_rate_limited_stage(stage.id, call.messages, source_id=source.source_id))
            return tuple(results), None
        results.append(ModellingStageResult(
            stage.id, execution.output, execution.report, execution.turns,
            execution.transcript, execution.usage_by_call, source_id=source.source_id,
        ))
        if not execution.report.valid or execution.output is None:
            return tuple(results), None
        annotations.append({
            "source_id": source.source_id,
            "document": source.document.model_dump(mode="json"),
            "annotation": execution.output.model_dump(mode="json"),
        })
    return tuple(results), annotations


async def _run_provider_stage(
    stage: PromptStage, prompt_set: PromptSet, inputs: ModellingInput,
    values: dict[str, str], artifacts: StageArtifacts,
    legacy_plan: PlanProposal | None, service: CompletionService,
    credentials: Credentials | None, tool_context: RequestToolContext | None,
    run_budget: RunBudget,
) -> ModellingStageResult:
    if stage.parser == "ai_review":
        assessment_inputs(stage, artifacts)
    call = _stage_call(inputs, render_modelling_stage_messages(
        prompt_set, stage, inputs, values, artifacts=artifacts,
    ))
    candidate: CandidateCheck | None = None

    async def evaluate(raw: str) -> tuple[StageProposal | None, ValidationReport]:
        nonlocal candidate
        proposal, report, candidate = await evaluate_provider(
            raw, stage, inputs, artifacts, legacy_plan,
        )
        return proposal, report

    tools = (
        ToolRuntime(
            replace(tool_context, enabled_tools=tuple(stage.tools)),
            max_rounds=inputs.max_tool_rounds, max_calls=inputs.max_tool_calls,
            max_provider_calls=inputs.max_provider_calls_per_stage,
            tool_mode=inputs.tool_mode,
        ) if tool_context is not None and stage.tools else None
    )
    try:
        execution: StageExecution[StageProposal] = await run_stage(
            call, evaluate=evaluate, feedback=_feedback, service=service,
            credentials=credentials, tools=tools, run_budget=run_budget,
        )
    except RateLimitedError:
        return _rate_limited_stage(stage.id, call.messages)
    return ModellingStageResult(
        stage.id, execution.output, execution.report, execution.turns,
        execution.transcript, execution.usage_by_call, candidate,
    )


async def run_modelling(
    prepared: PreparedModellingRun, *, service: CompletionService,
    credentials: Credentials | None = None,
    tool_context: RequestToolContext | None = None,
) -> ModellingResult:
    """Compute ordered typed stages with one provider loop and one run budget."""
    prompt_set, stages = _check_execution_scope(prepared, tool_context)
    inputs = prepared.inputs
    values = _values(inputs)
    run_budget = RunBudget(inputs.max_total_provider_calls, inputs.max_total_estimated_tokens)
    artifacts = _initial_artifacts(inputs)
    results: list[ModellingStageResult] = []
    legacy_plan: PlanProposal | None = None

    for stage in stages:
        output: StageProposal | AnnotationDraft | list[dict[str, object]] | None
        if stage.parser == "annotation":
            stage_results, output = await _run_annotations(
                stage, prompt_set, inputs, values, artifacts,
                service, credentials, run_budget,
            )
            results.extend(stage_results)
        elif stage.parser == "verify_abox":
            proposal, report = await run_verification(stage, inputs, artifacts)
            results.append(ModellingStageResult(stage.id, proposal, report, (), (), ()))
            output = proposal
        else:
            result = await _run_provider_stage(
                stage, prompt_set, inputs, values, artifacts, legacy_plan,
                service, credentials, tool_context, run_budget,
            )
            results.append(result)
            output = result.proposal

        if output is None or not results[-1].report.valid:
            return ModellingResult("needs_review", tuple(results))
        if isinstance(output, AnnotationDraft):
            raise RuntimeError("annotation stage must save its complete source aggregate")
        artifacts[stage.id] = output
        values[f"stage.{stage.id}.output"] = (
            json.dumps(output, ensure_ascii=False) if isinstance(output, list)
            else output.model_dump_json()
        )
        if isinstance(output, PlanProposal):
            legacy_plan = output
    return ModellingResult("proposed", tuple(results))
