"""Prepared Mode A proposals through the same bounded executor as annotation.

This is a pure preparation boundary and an injected execution boundary. Application
permissions, snapshot loading, thread persistence and human acceptance remain outside.
"""

from __future__ import annotations

import asyncio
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
from .prompts import PREPARED_CQS, PromptSource, PromptStage
from .execution import StageExecution, run_stage
from .engine import format_annotation_example
from .modelling_checks import CandidateCheck, check_candidate
from .pipelines import resolve_installed_pipeline
from .prompts import placeholders, prepare_prompt
from .request_tools import RequestToolContext
from .stages.annotate import parse_annotation, validate_annotation
from .stages.modelling import (
    CQProposal,
    PlanProposal,
    parse_model,
    parse_cqs,
    parse_plan,
)
from .stages.artifacts import (
    ABoxProposal, SHACLProposal, TBoxProposal,
    compose_model_proposal, parse_abox, parse_model_completion, parse_shacl, parse_tbox,
)
from .artifact_checks import check_artifact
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


async def run_modelling(
    prepared: PreparedModellingRun,
    *,
    service: CompletionService,
    credentials: Credentials | None = None,
    tool_context: RequestToolContext | None = None,
) -> ModellingResult:
    """Start each stage with explicit artifacts, not the previous provider context."""
    from .execution import RunBudget, ToolRuntime

    inputs = prepared.inputs
    if (utf8_sha256(inputs.model_dump_json()) != prepared.input_sha256
            or utf8_sha256(prepared.prompt_yaml) != prepared.prompt_sha256):
        raise ValueError("prepared modelling inputs changed after preparation")
    # Recheck persisted boundaries before spending tokens.
    ModellingInput.model_validate_json(inputs.model_dump_json())
    prompt_set = prepare_prompt(prepared.prompt_yaml, prepared.prompt_source)
    stages = resolve_installed_pipeline(prompt_set, "datamodel")
    _validate_selected_cqs(stages, inputs.selected_cqs)
    if any(stage.parser == "annotation" for stage in prompt_set.stages) != bool(inputs.annotation_sources):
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
    if any(stage.tools for stage in prompt_set.stages) and tool_context is None:
        raise ValueError("configured request tools require their pinned scoped context")
    values = _values(inputs)
    run_budget = RunBudget(inputs.max_total_provider_calls, inputs.max_total_estimated_tokens)
    results: list[ModellingStageResult] = []
    plan: PlanProposal | None = None
    artifacts = _initial_artifacts(inputs)
    for stage in stages:
        if stage.parser == "annotation":
            annotations: list[dict[str, object]] = []
            for source in inputs.sources:
                sections = next(item for item in inputs.annotation_sources
                                if item.source_id == source.source_id)
                call = _StageCall(
                    inputs.selection,
                    render_modelling_stage_messages(
                        prompt_set, stage, inputs, values, source_id=source.source_id,
                        artifacts=artifacts,
                    ),
                    inputs.feedback_limit, inputs.max_output_tokens,
                    inputs.request_token_budget, inputs.temperature,
                )

                async def evaluate_annotation(
                    raw: str, _sections: AnnotationSourceInput = sections,
                ) -> tuple[AnnotationDraft, ValidationReport]:
                    draft, issues = parse_annotation(raw, subentry_count=len(_sections.subentries))
                    return validate_annotation(
                        draft, header_text=_sections.header.text,
                        subentry_texts=tuple(item.text for item in _sections.subentries),
                        allowed_labels=_sections.allowed_labels, parse_issues=issues,
                    )

                try:
                    annotation_execution = await run_stage(
                        call, evaluate=evaluate_annotation, feedback=_feedback,
                        service=service, credentials=credentials, run_budget=run_budget,
                    )
                except RateLimitedError:
                    results.append(_rate_limited_stage(stage.id, call.messages, source_id=source.source_id))
                    return ModellingResult("needs_review", tuple(results))
                results.append(ModellingStageResult(
                    stage.id, annotation_execution.output, annotation_execution.report,
                    annotation_execution.turns, annotation_execution.transcript,
                    annotation_execution.usage_by_call, source_id=source.source_id,
                ))
                if not annotation_execution.report.valid or annotation_execution.output is None:
                    return ModellingResult("needs_review", tuple(results))
                annotations.append({
                    "source_id": source.source_id,
                    "document": source.document.model_dump(mode="json"),
                    "annotation": annotation_execution.output.model_dump(mode="json"),
                })
            values[f"stage.{stage.id}.output"] = json.dumps(annotations, ensure_ascii=False)
            artifacts[stage.id] = annotations
            continue
        call = _StageCall(
            inputs.selection, render_modelling_stage_messages(
                prompt_set, stage, inputs, values, artifacts=artifacts,
            ),
            inputs.feedback_limit, inputs.max_output_tokens, inputs.request_token_budget, inputs.temperature,
        )
        candidate: CandidateCheck | None = None

        selected_cqs = artifacts.get(stage.inputs["cqs"]) if stage.parser == "plan" and "cqs" in stage.inputs else None
        selected_plan = (
            artifacts.get(stage.inputs["plan"])
            if prompt_set.schema_version == 2 and stage.parser == "model"
            else plan
        )
        component_inputs = {
            port: artifacts[stage.inputs[port]]
            for port in ("tbox", "abox", "shacl") if port in stage.inputs
        }

        async def evaluate(
            raw: str, _stage_parser: str = stage.parser,
            _plan: PlanProposal | None = selected_plan if isinstance(selected_plan, PlanProposal) else None,
            _cqs: CQProposal | None = selected_cqs if isinstance(selected_cqs, CQProposal) else None,
        ) -> tuple[StageProposal | None, ValidationReport]:
            nonlocal candidate
            candidate = None
            if _stage_parser == "cq":
                cq_proposal, issues = parse_cqs(raw)
                return cq_proposal, ValidationReport(valid=not issues, issues=issues)
            if _stage_parser == "plan":
                plan_proposal, issues = parse_plan(raw)
                if plan_proposal is not None and _cqs is not None and plan_proposal.questions != _cqs.questions:
                    issues = (*issues, AnnotationIssue(
                        code="cq_questions_changed", location="questions",
                        message="plan must preserve the bound CQ questions exactly; revise them in a CQ stage",
                    ))
                return plan_proposal, ValidationReport(valid=not issues, issues=issues)
            parsers = {"tbox": parse_tbox, "abox": parse_abox, "shacl": parse_shacl}
            if _stage_parser in parsers:
                proposal, issues = parsers[_stage_parser](raw)
                if proposal is None or issues:
                    return proposal, ValidationReport(valid=False, issues=issues)
                report = await asyncio.to_thread(
                    check_artifact, proposal, base=inputs.base, sources=inputs.sources,
                    target_module_path=inputs.target_module_path,
                    owned_namespaces=inputs.owned_namespaces,
                    shape_modules=inputs.shape_modules,
                    target_shapes_path=inputs.target_shapes_path,
                    interpretation_allowed=inputs.interpretation_allowed,
                    required_assertions=inputs.required_assertions,
                    schema_term_mode=(
                        inputs.context_choice.schema_term_mode or "extend_owned"
                        if inputs.context_choice is not None else "extend_owned"
                    ),
                )
                return proposal, report
            if component_inputs:
                completion, issues = parse_model_completion(raw)
                if completion is None or issues:
                    return None, ValidationReport(valid=False, issues=issues)
                tbox, abox, shacl = (component_inputs[port] for port in ("tbox", "abox", "shacl"))
                if not (isinstance(tbox, TBoxProposal) and isinstance(abox, ABoxProposal)
                        and isinstance(shacl, SHACLProposal)):
                    raise RuntimeError("model component bindings have unexpected proposal types")
                model = compose_model_proposal(completion, tbox=tbox, abox=abox, shacl=shacl)
            else:
                parsed_model, issues = parse_model(raw)
                if parsed_model is None or issues:
                    return parsed_model, ValidationReport(valid=False, issues=issues)
                model = parsed_model
            if model is None or issues:
                return model, ValidationReport(valid=False, issues=issues)
            if _plan is None:
                raise RuntimeError("model stage cannot run without a parsed plan")
            candidate = await asyncio.to_thread(
                check_candidate, _plan, model, base=inputs.base, sources=inputs.sources,
                target_module_path=inputs.target_module_path, target_module_id=inputs.target_module_id,
                owned_namespaces=inputs.owned_namespaces, shape_modules=inputs.shape_modules,
                target_shapes_path=inputs.target_shapes_path,
                target_cqs_path=inputs.target_cqs_path,
                interpretation_allowed=inputs.interpretation_allowed,
                required_assertions=inputs.required_assertions,
                schema_term_mode=(
                    inputs.context_choice.schema_term_mode or "extend_owned"
                    if inputs.context_choice is not None else "extend_owned"
                ),
            )
            return model, candidate.report

        tools = (
            ToolRuntime(
                replace(tool_context, enabled_tools=tuple(stage.tools)),
                max_rounds=inputs.max_tool_rounds, max_calls=inputs.max_tool_calls,
                max_provider_calls=inputs.max_provider_calls_per_stage,
                tool_mode=inputs.tool_mode,
            )
            if tool_context is not None and stage.tools else None
        )
        try:
            execution: StageExecution[StageProposal] = await run_stage(
                call, evaluate=evaluate, feedback=_feedback,
                service=service, credentials=credentials, tools=tools, run_budget=run_budget,
            )
        except RateLimitedError:
            results.append(_rate_limited_stage(stage.id, call.messages))
            return ModellingResult("needs_review", tuple(results))
        results.append(ModellingStageResult(
            stage.id, execution.output, execution.report, execution.turns,
            execution.transcript, execution.usage_by_call, candidate,
        ))
        if not execution.report.valid or execution.output is None:
            return ModellingResult("needs_review", tuple(results))
        if isinstance(execution.output, PlanProposal):
            plan = execution.output
        artifacts[stage.id] = execution.output
        values[f"stage.{stage.id}.output"] = execution.output.model_dump_json()
    return ModellingResult("proposed", tuple(results))
