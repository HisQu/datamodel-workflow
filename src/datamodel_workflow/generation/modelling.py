"""Prepared Mode A proposals through the same bounded executor as annotation.

This is a pure preparation boundary and an injected execution boundary. Application
permissions, snapshot loading, thread persistence and human acceptance remain outside.
"""

from __future__ import annotations

from datamodel_workflow.core.execution import BoundedExecutor

from dataclasses import dataclass, replace
from typing import Literal
from collections.abc import Awaitable, Callable

from gta.completion import Message
from gta.completion.errors import RateLimitedError

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    stored_data_errors,
)
from datamodel_workflow.core.content_hash import json_sha256, utf8_sha256
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.generation.context import AnnotationDraft, CompletionSelection
from datamodel_workflow.core.reports import Issue, StageReport
from datamodel_workflow.core.result_kinds import PREPARED_ANNOTATIONS, PREPARED_CQS
from datamodel_workflow.generation.prompts import (
    PromptDefinition,
    PromptSource,
    PromptStage,
)
from .execution import (
    ProviderExecution,
    RunBudget,
    StageExecution,
    ToolRuntime,
    run_stage,
)
from .limits import RunLimits
from .token_accounting import output_reservation_tokens
from .applicability import require_applicable_sources
from .engine import (
    format_annotation_example,
    parse_annotation_guidelines,
    validate_annotation_example,
    validate_reviewed_annotation_content,
)
from .examples import format_example
from .modelling_checks import CandidateCheck
from .modelling_checkpoint import (
    ModellingCheckpoint,
    expected_proposal_kind,
    make_checkpoint,
    restore_checkpoint_prefix,
)
from .modelling_results import (
    ModellingResult as ModellingResult,
    ModellingStageResult as ModellingStageResult,
)
from .modelling_evaluation import (
    StageArtifacts,
    assessment_inputs,
    evaluate_annotation,
    evaluate_provider,
    run_verification,
)
from .pipelines import resolve_installed_pipeline
from .prompts import (
    example_markers,
    expanded_stage_messages,
    prepare_prompt,
    validate_followup_messages,
    render_followup_messages,
    stage_placeholders,
    ResolvedPromptSet,
)
from .request_tools import RequestToolContext
from .search import SearchReceipt, SearchSession
from .modelling_inputs import (
    AnnotationSourceInput as AnnotationSourceInput,
    ModellingInput as ModellingInput,
    PreparedModellingRun as PreparedModellingRun,
    ResolvedModellingWorkflow,
    PriorModellingProposal as PriorModellingProposal,
    SelectedCQs as SelectedCQs,
    StageProposal as StageProposal,
    evidence_sources,
    prepared_prompt_set,
    require_prepared_identity,
)
from .modelling_render import (
    initial_modelling_artifacts,
    freeze_modelling_prompt_inputs,
    first_modelling_stage_messages as first_modelling_stage_messages,
    material_source,
    modelling_execution_units,
    remember_modelling_result,
    render_modelling_stage_messages as render_modelling_stage_messages,
    render_prepared_modelling_stage_messages,
    renderable_modelling_stage_messages as renderable_modelling_stage_messages,
)


def _rate_limited_stage(
    stage_id: str,
    messages: tuple[Message, ...],
    *,
    source_id: str | None = None,
) -> ModellingStageResult:
    return ModellingStageResult(
        stage_id=stage_id,
        proposal=None,
        report=StageReport(
            valid=False,
            issues=(
                Issue(
                    code="rate_limited",
                    location=stage_id,
                    message="provider rate limit interrupted this proposal stage",
                ),
            ),
        ),
        turns=(),
        transcript=messages,
        usage_by_call=(),
        source_id=source_id,
    )


def _validate_prepared_examples(
    prompt_set: PromptDefinition, inputs: ModellingInput
) -> None:
    """Match frozen example counts to markers, then validate each task's rendered examples."""
    markers = example_markers(prompt_set)
    tool_examples = any(
        "similar_examples" in stage.tools for stage in prompt_set.stages
    )
    groups = {group.task: group for group in inputs.reuse.example_groups}
    expected_tasks = set(markers)
    if tool_examples and groups and not expected_tasks:
        expected_tasks.add("annotation")
    required_tasks = {
        task
        for task, counts in markers.items()
        if any(count is not None for count in counts)
    }
    if not required_tasks <= groups.keys() or not groups.keys() <= expected_tasks:
        raise InvalidRequest(
            "frozen accepted example groups differ from recipe markers",
            code="modelling.example_groups_mismatch",
        )
    for task, counts in markers.items():
        if task not in groups:
            continue
        explicit = max((count for count in counts if count is not None), default=0)
        requested = groups[task].requested_count
        if (
            (requested is None and explicit)
            or (requested is not None and requested < explicit)
            or (None not in counts and requested != explicit)
        ):
            raise InvalidRequest(
                "prepared example count differs from recipe markers",
                code="modelling.example_count_mismatch",
            )
    if markers or (tool_examples and inputs.reuse.example_groups):
        validation_groups = inputs.reuse.example_groups
        allowed_labels = (
            parse_annotation_guidelines(inputs.context.guidelines)[0]
            if any(
                group.task == "annotation" and group.examples
                for group in validation_groups
            )
            else ()
        )
        for group in validation_groups:
            for index, example in enumerate(group.examples, 1):
                if group.task == "annotation":
                    format_annotation_example(index, example)
                    validate_annotation_example(example, allowed_labels)
                else:
                    format_example(group.task, index, example)


def prepare_modelling(
    inputs: ModellingInput,
    *,
    prompt_yaml: str,
    source: PromptSource,
    reader: Callable[[PromptSource], str] | None = None,
) -> PreparedModellingRun:
    """Freeze exact source/prompt/base bytes before a caller persists and runs them."""
    prompt_set = prepare_prompt(prompt_yaml, source, reader=reader)
    require_applicable_sources(
        prompt_set.applicability, (item.document for item in inputs.evidence.sources)
    )
    for stage in prompt_set.stages:
        markers = {name for name, _ in stage_placeholders(prompt_set, stage.id)}
        if "interpretation_policy" in markers:
            raise InvalidRequest(
                "This recipe uses legacy interpretation instructions. Edit its versioned rules to use workflow_context and save a new revision before running.",
                code="recipe.legacy_interpretation_policy",
            )
        needs_context = stage.parser not in {"verify_abox", "annotation"} or (
            stage.parser == "annotation"
            and (
                inputs.instruction.correction is not None
                or inputs.instruction.prior_proposal is not None
            )
        )
        if needs_context and "workflow_context" not in markers:
            raise InvalidRequest(
                "This recipe needs workflow_context to include the selected policy and corrections. Edit the recipe and save a new revision before running.",
                code="recipe.workflow_context_required",
            )
    validate_followup_messages(
        prompt_set, feedback_limit=inputs.execution.limits.feedback_limit
    )
    stages = resolve_installed_pipeline(prompt_set, "datamodel")
    uses_search = any("corpus_search" in stage.tools for stage in stages)
    if uses_search != (inputs.evidence.corpus_search_policy is not None):
        raise InvalidRequest(
            "corpus search policy must match the frozen recipe",
            code="modelling.search_policy_mismatch",
        )
    _validate_selected_cqs(stages, inputs.reuse.selected_cqs)
    _validate_selected_annotations(stages, inputs)
    _validate_selected_artifacts(prompt_set, inputs)
    if (
        any(stage.tools for stage in prompt_set.stages)
        and inputs.context.knowledge_config is None
    ):
        raise InvalidRequest(
            "configured request tools require frozen knowledge configuration",
            code="modelling.knowledge_config_required",
        )
    for alias in prompt_set.materials:
        if not any(
            item.document == prompt_set.materials[alias]
            for item in evidence_sources(inputs)
        ):
            raise InvalidRequest(
                f"prompt material {alias} lacks its exact prepared revision",
                code="modelling.material_revision_required",
            )
    if any(stage.parser == "annotation" for stage in prompt_set.stages) != bool(
        inputs.evidence.annotation_sources
    ):
        raise InvalidRequest(
            "configured annotation requires exact per-source sections and labels",
            code="modelling.annotation_sections_required",
        )
    _validate_prepared_examples(prompt_set, inputs)
    output_reservation_tokens(
        inputs.execution.limits.max_output_tokens,
        inputs.execution.limits.estimated_output_tokens,
    )
    # Detach mutable mappings inside third-party dataclasses from the caller.
    frozen_inputs = ModellingInput.model_validate_json(inputs.model_dump_json())
    frozen_inputs = frozen_inputs.model_copy(
        update={
            "execution": frozen_inputs.execution.model_copy(
                update={
                    "limits": frozen_inputs.execution.limits.model_copy(
                        update={
                            "estimated_output_tokens": (
                                inputs.execution.limits.estimated_output_tokens
                                if inputs.execution.limits.max_output_tokens is None
                                else None
                            ),
                        }
                    ),
                }
            ),
        }
    )
    workflow = ResolvedModellingWorkflow(
        prompt_sha256=utf8_sha256(prompt_yaml),
        prompt_source_sha256=json_sha256(source.model_dump(mode="json")),
        input_sha256=utf8_sha256(frozen_inputs.model_dump_json()),
        prompt_set=ResolvedPromptSet.model_validate_json(
            prompt_set.model_copy(
                update={
                    "blocks": {},
                    "stages": tuple(
                        stage.model_copy(
                            update={
                                "messages": expanded_stage_messages(
                                    prompt_set, stage.id
                                ),
                                "feedback": expanded_stage_messages(
                                    prompt_set, stage.id, kind="feedback"
                                ),
                                "finish": expanded_stage_messages(
                                    prompt_set, stage.id, kind="finish"
                                ),
                            }
                        )
                        for stage in stages
                    ),
                }
            ).model_dump_json()
        ),
        execution_units=tuple(
            (stage.id, source_id)
            for stage in stages
            for source_id in (
                tuple(item.source_id for item in frozen_inputs.evidence.sources)
                if stage.parser == "annotation"
                else (None,)
            )
        ),
        proposal_kinds={stage.id: expected_proposal_kind(stage) for stage in stages},
        rendered_inputs=freeze_modelling_prompt_inputs(prompt_set, frozen_inputs),
    )
    workflow = ResolvedModellingWorkflow.model_validate_json(workflow.model_dump_json())
    return PreparedModellingRun(
        inputs=frozen_inputs,
        input_sha256=utf8_sha256(frozen_inputs.model_dump_json()),
        prompt_source=source,
        prompt_yaml=prompt_yaml,
        prompt_sha256=utf8_sha256(prompt_yaml),
        resolved_workflow=workflow,
        resolved_workflow_sha256=json_sha256(workflow.model_dump(mode="json")),
    )


def _validate_selected_cqs(
    stages: tuple[PromptStage, ...],
    selected: SelectedCQs | None,
) -> None:
    external_consumers = tuple(
        stage for stage in stages if stage.inputs.get("cqs") == PREPARED_CQS
    )
    if selected is None:
        if external_consumers:
            raise InvalidRequest(
                "selected CQ decision is required by the saved recipe",
                code="modelling.selected_cqs_required",
            )
        return
    by_id = {stage.id: stage for stage in stages}
    pending = [stages[-1].id]
    visited: set[str] = set()
    while pending:
        stage_id = pending.pop()
        if stage_id in visited:
            continue
        visited.add(stage_id)
        pending.extend(
            producer
            for producer in by_id[stage_id].inputs.values()
            if producer in by_id
        )
    if not any(stage.id in visited for stage in external_consumers):
        if stages[-1].parser == "cq":
            raise InvalidRequest(
                "terminal CQ must consume the selected CQ decision",
                code="modelling.terminal_cq_selection_unconsumed",
            )
        if stages[-1].parser == "model":
            raise InvalidRequest(
                "terminal model's plan must consume the selected CQ decision",
                code="modelling.terminal_model_cqs_unconsumed",
            )
        raise InvalidRequest(
            "terminal proposal ancestry must consume the selected CQ decision",
            code="modelling.terminal_selection_unconsumed",
        )


def _validate_selected_annotations(
    stages: tuple[PromptStage, ...],
    inputs: ModellingInput,
) -> None:
    bound = any(
        stage.inputs.get("annotations") == PREPARED_ANNOTATIONS for stage in stages
    )
    if bound != bool(inputs.reuse.selected_annotations):
        raise InvalidRequest(
            "selected source annotations must match the frozen recipe",
            code="modelling.selected_annotations_mismatch",
        )
    if bound:
        labels, _ = parse_annotation_guidelines(inputs.context.guidelines)
        for source, item in zip(
            inputs.evidence.sources, inputs.reuse.selected_annotations, strict=True
        ):
            validate_reviewed_annotation_content(
                source.text,
                {
                    "draft": item.draft.model_dump(mode="json"),
                    "report": item.report.model_dump(mode="json"),
                    "section_spans": [list(span) for span in item.section_spans],
                },
                labels,
            )


def _validate_selected_artifacts(
    prompt_set: PromptDefinition, inputs: ModellingInput
) -> None:
    selected = {item.alias: item.kind for item in inputs.reuse.selected_artifacts}
    if selected != prompt_set.external_inputs:
        raise InvalidRequest(
            "selected saved artifacts must match the frozen recipe aliases and kinds",
            code="recipe.saved_artifact_bindings_mismatch",
        )
    artifacts = initial_modelling_artifacts(inputs)
    for stage in prompt_set.stages:
        if stage.parser == "ai_review" and all(
            producer in artifacts for producer in stage.inputs.values()
        ):
            assessment_inputs(stage, artifacts, inputs.reuse.selected_artifacts)


@dataclass(frozen=True)
class _StageCall:
    selection: CompletionSelection
    messages: tuple[Message, ...]
    run_limits: RunLimits
    temperature: float | None


def _followup_messages(
    prompt_set: PromptDefinition,
    stage: PromptStage,
    *,
    kind: Literal["feedback", "finish"],
    issues: tuple[Issue, ...] = (),
) -> tuple[Message, ...]:
    frozen_stage = prompt_set.model_copy(update={"stages": (stage,)})
    return tuple(
        Message(role=role, content=content)
        for role, content in render_followup_messages(
            expanded_stage_messages(frozen_stage, stage.id, kind=kind),
            issues,
        )
    )


def _stage_call(
    inputs: ModellingInput, messages: tuple[Message, ...], limits: RunLimits
) -> _StageCall:
    return _StageCall(
        inputs.execution.selection,
        messages,
        limits,
        inputs.execution.temperature,
    )


def _resolved_recipe(
    prepared: PreparedModellingRun,
) -> tuple[PromptDefinition, tuple[PromptStage, ...]]:
    inputs = prepared.inputs
    require_prepared_identity(prepared)
    with stored_data_errors():
        ModellingInput.model_validate_json(inputs.model_dump_json())
    prompt_set = prepared_prompt_set(prepared)
    validate_followup_messages(
        prompt_set, feedback_limit=inputs.execution.limits.feedback_limit
    )
    stages = prompt_set.stages
    uses_search = any("corpus_search" in stage.tools for stage in stages)
    if uses_search != (inputs.evidence.corpus_search_policy is not None):
        raise IntegrityViolation("corpus search policy differs from the frozen recipe")
    with stored_data_errors():
        for alias in prompt_set.materials:
            material_source(inputs, prompt_set, alias)
        _validate_selected_cqs(stages, inputs.reuse.selected_cqs)
        _validate_selected_annotations(stages, inputs)
        _validate_selected_artifacts(prompt_set, inputs)
    if any(stage.parser == "annotation" for stage in stages) != bool(
        inputs.evidence.annotation_sources
    ):
        raise IntegrityViolation(
            "configured annotation differs from prepared source sections"
        )
    return prompt_set, stages


def _check_execution_scope(
    prepared: PreparedModellingRun,
    tool_context: RequestToolContext | None,
) -> tuple[PromptDefinition, tuple[PromptStage, ...]]:
    prompt_set, stages = _resolved_recipe(prepared)
    inputs = prepared.inputs
    if tool_context is not None and (
        tool_context.project_id != inputs.scope.project_id
        or tool_context.branch != inputs.scope.branch
        or tool_context.snapshot_sha256 != inputs.scope.snapshot.closure_sha256
        or tool_context.index.identity_sha256 != inputs.context.index_identity_sha256
        or tool_context.sources != evidence_sources(inputs)
        or tool_context.example_groups != inputs.reuse.example_groups
    ):
        raise IntegrityViolation(
            "request tools differ from the prepared modelling scope"
        )
    if any(stage.tools for stage in stages) and tool_context is None:
        raise IntegrityViolation(
            "configured request tools require their pinned scoped context"
        )
    return prompt_set, stages


def remaining_modelling_requires_provider(
    prepared: PreparedModellingRun,
    *,
    resume: tuple[ModellingCheckpoint, ...] = (),
) -> bool:
    """Tell the runtime whether this frozen suffix needs a provider connection."""
    _, stages = _resolved_recipe(prepared)
    units = modelling_execution_units(prepared, stages)
    if len(resume) > len(units):
        raise IntegrityViolation("checkpoint has more results than the frozen recipe")
    return any(stage.parser != "verify_abox" for stage, _ in units[len(resume) :])


@dataclass(frozen=True)
class CheckpointPersistence:
    """One exact replay prefix and its durable append callback."""

    run_id: str | None = None
    resume: tuple[ModellingCheckpoint, ...] = ()
    on_checkpoint: Callable[[ModellingCheckpoint, bool], Awaitable[None]] | None = None


async def _run_annotation_source(
    stage: PromptStage,
    prompt_set: PromptDefinition,
    prepared: PreparedModellingRun,
    artifacts: StageArtifacts,
    source_id: str | None,
    execution: ProviderExecution,
    run_budget: RunBudget,
) -> tuple[ModellingStageResult, tuple[Message, ...]]:
    if source_id is None:
        raise IntegrityViolation("annotation execution unit lacks a source")
    inputs = prepared.inputs
    sections = next(
        item
        for item in inputs.evidence.annotation_sources
        if item.source_id == source_id
    )
    call = _stage_call(
        inputs,
        render_prepared_modelling_stage_messages(
            prepared,
            stage,
            source_id=source_id,
            artifacts=artifacts,
        ),
        run_budget.limits,
    )

    async def evaluate(raw: str) -> tuple[AnnotationDraft, StageReport]:
        return await evaluate_annotation(raw, sections)

    try:
        stage_execution: StageExecution[AnnotationDraft] = await run_stage(
            call,
            evaluate=evaluate,
            feedback=lambda issues: _followup_messages(
                prompt_set,
                stage,
                kind="feedback",
                issues=issues,
            ),
            finish=_followup_messages(prompt_set, stage, kind="finish"),
            execution=execution,
            run_budget=run_budget,
        )
    except RateLimitedError:
        return _rate_limited_stage(
            stage.id, call.messages, source_id=source_id
        ), call.messages
    return ModellingStageResult(
        stage.id,
        stage_execution.output,
        stage_execution.report,
        stage_execution.turns,
        stage_execution.transcript,
        stage_execution.usage_by_call,
        source_id=source_id,
    ), call.messages


async def _run_provider_stage(
    stage: PromptStage,
    prompt_set: PromptDefinition,
    prepared: PreparedModellingRun,
    artifacts: StageArtifacts,
    execution: ProviderExecution,
    tools: ToolRuntime | None,
    run_budget: RunBudget,
    search_session: SearchSession | None,
    *,
    bounded_executor: BoundedExecutor,
) -> tuple[ModellingStageResult, tuple[Message, ...]]:
    inputs = prepared.inputs
    if stage.parser == "ai_review":
        assessment_inputs(stage, artifacts, inputs.reuse.selected_artifacts)
    call = _stage_call(
        inputs,
        render_prepared_modelling_stage_messages(
            prepared,
            stage,
            artifacts=artifacts,
        ),
        run_budget.limits,
    )
    candidate: CandidateCheck | None = None

    async def evaluate(raw: str) -> tuple[StageProposal | None, StageReport]:
        nonlocal candidate
        proposal, report, candidate = await evaluate_provider(
            raw,
            stage,
            inputs,
            artifacts,
            search_session.discovered_sources if search_session else (),
            bounded_executor=bounded_executor,
        )
        return proposal, report

    try:
        stage_execution: StageExecution[StageProposal] = await run_stage(
            call,
            evaluate=evaluate,
            feedback=lambda issues: _followup_messages(
                prompt_set,
                stage,
                kind="feedback",
                issues=issues,
            ),
            finish=_followup_messages(prompt_set, stage, kind="finish"),
            execution=execution,
            tools=tools,
            run_budget=run_budget,
        )
    except RateLimitedError:
        return _rate_limited_stage(stage.id, call.messages), call.messages
    return ModellingStageResult(
        stage.id,
        stage_execution.output,
        stage_execution.report,
        stage_execution.turns,
        stage_execution.transcript,
        stage_execution.usage_by_call,
        candidate,
    ), call.messages


def _require_checkpoint_persistence(
    stages: tuple[PromptStage, ...],
    run_id: str | None,
    resume: tuple[ModellingCheckpoint, ...],
    on_checkpoint: Callable[[ModellingCheckpoint, bool], Awaitable[None]] | None,
) -> None:
    """A restored or review-gated recipe must persist its exact checkpoint chain."""
    if (resume or on_checkpoint is not None) and not run_id:
        raise IntegrityViolation("checkpointed modelling needs an exact run ID")
    if resume and on_checkpoint is None:
        raise IntegrityViolation(
            "resumed modelling needs a checkpoint persistence callback"
        )
    if any(stage.review_after for stage in stages) and on_checkpoint is None:
        raise IntegrityViolation(
            "review-gated modelling needs a checkpoint persistence callback"
        )


async def run_modelling(
    prepared: PreparedModellingRun,
    *,
    execution: ProviderExecution,
    tool_context: RequestToolContext | None = None,
    checkpoint: CheckpointPersistence = CheckpointPersistence(),
    corpus_search: Callable[[str, int], Awaitable[SearchReceipt]] | None = None,
    on_discovered: Callable[[tuple[DocumentRef, ...]], None] | None = None,
    bounded_executor: BoundedExecutor,
) -> ModellingResult:
    """Compute ordered typed stages with one provider loop and one run budget."""
    run_id, resume, on_checkpoint = (
        checkpoint.run_id,
        checkpoint.resume,
        checkpoint.on_checkpoint,
    )
    prompt_set, stages = _check_execution_scope(prepared, tool_context)
    _require_checkpoint_persistence(stages, run_id, resume, on_checkpoint)
    if execution.service is None and remaining_modelling_requires_provider(
        prepared, resume=resume
    ):
        raise IntegrityViolation(
            "remaining modelling stages require a provider service"
        )
    inputs = prepared.inputs
    search_session = (
        SearchSession(
            policy=inputs.evidence.corpus_search_policy,
            project_id=inputs.scope.project_id,
            corpus_id=inputs.evidence.sources[0].document.corpus_id,
            prepared_sources=evidence_sources(inputs),
            on_discovered=on_discovered,
        )
        if inputs.evidence.corpus_search_policy is not None
        else None
    )
    if resume:
        assert run_id is not None
        restored = restore_checkpoint_prefix(
            prepared,
            prompt_set,
            stages,
            run_id=run_id,
            leaves=resume,
            search_session=search_session,
        )
        if execution.before_sensitive_use is not None:
            await execution.before_sensitive_use()
        run_budget = restored.run_budget
        artifacts = restored.artifacts
        results = list(restored.results)
    else:
        run_budget = RunBudget(inputs.execution.limits)
        artifacts = initial_modelling_artifacts(inputs)
        results = []
    completed = {(result.stage_id, result.source_id) for result in results}
    previous = resume[-1] if resume else None

    last_source_id = inputs.evidence.sources[-1].source_id
    for stage, source_id in modelling_execution_units(prepared, stages):
        if (stage.id, source_id) in completed:
            continue
        if stage.parser == "annotation":
            result, messages = await _run_annotation_source(
                stage,
                prompt_set,
                prepared,
                artifacts,
                source_id,
                execution,
                run_budget,
            )
        elif stage.parser == "verify_abox":
            proposal, report = await run_verification(
                stage, inputs, artifacts, bounded_executor=bounded_executor
            )
            result = ModellingStageResult(stage.id, proposal, report, (), (), ())
            messages = ()
        else:
            tools = (
                ToolRuntime(
                    replace(tool_context, enabled_tools=tuple(stage.tools)),
                    search_session=search_session,
                    corpus_search=corpus_search,
                    limits=run_budget.limits,
                    tool_mode=inputs.execution.tool_mode,
                )
                if tool_context is not None and stage.tools
                else None
            )
            result, messages = await _run_provider_stage(
                stage,
                prompt_set,
                prepared,
                artifacts,
                execution,
                tools,
                run_budget,
                search_session,
                bounded_executor=bounded_executor,
            )

        if result.proposal is None or not result.report.valid:
            results.append(result)
            return ModellingResult("needs_review", tuple(results))
        artifacts_before = dict(artifacts)
        remember_modelling_result(prepared, stage, result, results, artifacts)
        pause_after = stage.review_after and (
            stage.parser != "annotation" or source_id == last_source_id
        )
        if on_checkpoint is not None:
            assert run_id is not None
            previous = make_checkpoint(
                prepared,
                run_id=run_id,
                previous=previous,
                stage=stage,
                result=result,
                artifacts_before=artifacts_before,
                rendered_messages=messages,
                run_budget=run_budget,
            )
            await on_checkpoint(previous, pause_after)
        if pause_after:
            return ModellingResult("paused", tuple(results))
    return ModellingResult("proposed", tuple(results))
