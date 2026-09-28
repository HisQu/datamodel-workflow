"""Prepared Mode A proposals through the same bounded executor as annotation.

This is a pure preparation boundary and an injected execution boundary. Application
permissions, snapshot loading, thread persistence and human acceptance remain outside.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, replace
from typing import Literal, Self

from gta.completion import CompletionService, Credentials, Message, Usage
from gta.completion.errors import RateLimitedError
from pydantic import Field, model_validator

from ..content_hash import json_sha256, utf8_sha256
from ..datamodel_snapshots.models import SnapshotManifest
from ..knowledge.config import KnowledgeConfig
from ..projects.context import DatamodelSnapshotRef, SourcePath
from ..rdf import verify_file
from ..text_references import TextSha256, require_document_text
from ..validation import RdfInput, ValidationInput
from ..validation.identity import report_identity
from .context import (
    AnnotationDraft,
    AnnotationIssue,
    CompletionSelection,
    FrozenModel,
    GenerationTurn,
    SourceSection,
    ValidationReport,
    WorkflowContextChoice,
)
from .prompts import PREPARED_CQS, PromptSet, PromptSource, PromptStage
from .examples import Example
from .execution import StageExecution, run_stage
from .engine import format_annotation_example
from .modelling_checks import CandidateCheck, check_candidate
from .pipelines import resolve_installed_pipeline
from .prompts import placeholders, prepare_prompt, render_messages
from .request_tools import RequestToolContext
from .stages.annotate import parse_annotation, validate_annotation
from .stages.modelling import (
    AssertionRef,
    CQProposal,
    ModelProposal,
    PlanProposal,
    SourceDocument,
    parse_model,
    parse_cqs,
    parse_plan,
)


class AnnotationSourceInput(FrozenModel):
    """Server-selected sections and labels for one exact source revision."""

    source_id: str = Field(pattern=r"^[a-zA-Z0-9_.-]{1,120}$")
    header: SourceSection
    subentries: tuple[SourceSection, ...] = ()
    allowed_labels: tuple[str, ...] = Field(min_length=1)
    category_names: tuple[str, ...] = ()

    @model_validator(mode="after")
    def labels(self) -> Self:
        if len(set(self.allowed_labels)) != len(self.allowed_labels) or any(
            not item.strip() or len(item) > 120 for item in self.allowed_labels
        ):
            raise ValueError("annotation labels must be unique, bounded and nonempty")
        return self


class PriorModellingProposal(FrozenModel):
    """Explicit reviewed draft reference and selected proposed interpretation."""

    artifact_ref: str = Field(min_length=1, max_length=500)
    cqs: CQProposal | None = Field(default=None, exclude_if=lambda value: value is None)
    plan: PlanProposal | None = None
    model: ModelProposal | None = None


class SelectedCQs(FrozenModel):
    """One saved decision's exact, unassessed questions selected for a new attempt."""

    thread_id: str = Field(min_length=1, max_length=120)
    decision_item_id: str = Field(min_length=1, max_length=120)
    result_sha256: TextSha256
    proposal: CQProposal

    @model_validator(mode="after")
    def exact_result(self) -> Self:
        if json_sha256(self.proposal.model_dump(mode="json")) != self.result_sha256:
            raise ValueError("selected CQ result differs from its saved decision hash")
        return self


class ModellingInput(FrozenModel):
    project_id: str = Field(min_length=1)
    branch: str = Field(min_length=1)
    intent: str = Field(min_length=1, max_length=16_000)
    sources: tuple[SourceDocument, ...] = Field(min_length=1, max_length=20)
    annotation_sources: tuple[AnnotationSourceInput, ...] = ()
    examples: tuple[Example, ...] = Field(default=(), max_length=20)
    example_task: Literal["annotation"] | None = None
    knowledge_config: KnowledgeConfig | None = None
    example_selection_reason: str = Field(default="not_requested", min_length=1, max_length=500)
    context_choice: WorkflowContextChoice | None = Field(
        default=None, exclude_if=lambda value: value is None,
    )
    correction: str | None = Field(default=None, max_length=16_000)
    prior_proposal: PriorModellingProposal | None = None
    selected_cqs: SelectedCQs | None = Field(
        default=None, exclude_if=lambda value: value is None,
    )
    snapshot: DatamodelSnapshotRef
    selection: CompletionSelection
    configuration_sha256: TextSha256
    base: ValidationInput
    target_module_path: SourcePath
    target_module_id: str = Field(min_length=1)
    owned_namespaces: tuple[str, ...] = Field(min_length=1)
    shape_modules: tuple[RdfInput, ...] = ()
    target_shapes_path: SourcePath | None = None
    target_cqs_path: SourcePath | None = None
    guidelines: str = ""
    context_text: str = Field(min_length=1)
    index_identity_sha256: TextSha256
    interpretation_allowed: bool = False
    required_assertions: tuple[AssertionRef, ...] | None = None
    feedback_limit: int = Field(default=1, ge=0, le=3)
    max_output_tokens: int = Field(default=4096, gt=0)
    request_token_budget: int = Field(default=32_000, gt=0)
    temperature: float | None = None
    tool_mode: Literal["native", "emulated"] = "native"
    max_tool_rounds: int = Field(default=4, ge=1, le=8)
    max_tool_calls: int = Field(default=12, ge=1, le=32)
    max_provider_calls_per_stage: int = Field(default=12, ge=2, le=32)
    max_total_provider_calls: int = Field(default=16, ge=1, le=128)
    max_total_estimated_tokens: int = Field(default=120_000, ge=1, le=2_000_000)

    @model_validator(mode="after")
    def scoped_inputs(self) -> Self:
        if not self.intent.strip() or not self.branch.strip():
            raise ValueError("modelling needs explicit intent and branch")
        if len({item.source_id for item in self.sources}) != len(self.sources):
            raise ValueError("prepared source IDs must be unique")
        if any(item.document.project_id != self.project_id for item in self.sources):
            raise ValueError("all selected sources must belong to the authorized project")
        if len({item.document for item in self.sources}) != len(self.sources):
            raise ValueError("the same source revision cannot be selected twice")
        if sum(len(item.text) for item in self.sources) > 500_000:
            raise ValueError("selected source text exceeds 500000 characters")
        for example in self.examples:
            if (example.document.project_id != self.project_id
                    or example.snapshot_sha256 != self.snapshot.closure_sha256):
                raise ValueError("accepted example is outside prepared project or snapshot")
            require_document_text(example.document, example.source_text)
            try:
                encoded = json.dumps(example.accepted_output, ensure_ascii=False)
            except (TypeError, ValueError) as error:
                raise ValueError("accepted example output must be JSON serializable") from error
            if len(encoded.encode("utf-8")) > 100_000:
                raise ValueError("accepted example output exceeds 100000 bytes")
        if self.annotation_sources:
            if {item.source_id for item in self.annotation_sources} != {
                item.source_id for item in self.sources
            } or len(self.annotation_sources) != len(self.sources):
                raise ValueError("annotation sections must match every selected source exactly")
            for item in self.annotation_sources:
                source = next(source for source in self.sources if source.source_id == item.source_id)
                if "\n".join(section.text for section in (item.header, *item.subentries)) != source.text:
                    raise ValueError("annotation sections must recompose exact source text")
                offset = 0
                for section in (item.header, *item.subentries):
                    if section.start != offset or source.text[section.start:section.end] != section.text:
                        raise ValueError("annotation section offsets differ from exact source")
                    offset = section.end + 1
        if self.correction is not None and not self.correction.strip():
            raise ValueError("correction must contain text")
        if self.prior_proposal is not None and self.correction is None:
            raise ValueError("prior proposal requires an explicit correction")
        if self.base.closure_sha256 != self.snapshot.closure_sha256:
            raise ValueError("base artifacts differ from the selected snapshot")
        if self.base.policy.require_reviewed:
            raise ValueError("Mode A uses a draft checking policy, never release approval")
        report_identity(self.base)
        if self.base.manifest_json is None:
            raise ValueError("modelling preparation requires the verified base manifest")
        manifest = SnapshotManifest.model_validate_json(self.base.manifest_json)
        if not any(module.module_id == self.target_module_id
                   and module.tbox.path == self.target_module_path
                   for module in manifest.modules):
            raise ValueError("writable module ID/path differs from the selected closure")
        if any(not value.strip() for value in self.owned_namespaces):
            raise ValueError("owned namespaces cannot be empty")
        for shape_input in self.shape_modules:
            verify_file(shape_input)
        expected_shapes = {
            (artifact.source.path, artifact.source.sha256)
            for module in manifest.modules for artifact in module.artifacts
            if artifact.role == "shapes"
        }
        actual_shapes = {(item.path, item.sha256) for item in self.shape_modules}
        if actual_shapes != expected_shapes or len(actual_shapes) != len(self.shape_modules):
            raise ValueError("shape inputs must match every pinned shape artifact exactly")
        if self.base.shapes is not None and self.base.shapes not in self.shape_modules:
            raise ValueError("candidate must retain the pinned base shapes")
        protected_paths = {item.path for item in self.base.modules} | {
            item.path for item in self.base.cq_catalogues.values()
        }
        if self.target_shapes_path in protected_paths:
            raise ValueError("shape target must not replace an ontology or CQ catalogue")
        target = next(module for module in manifest.modules
                      if module.module_id == self.target_module_id)
        pinned_cqs = [artifact.source.path for artifact in target.artifacts
                      if artifact.role == "cqs"]
        pinned_path = pinned_cqs[0] if len(pinned_cqs) == 1 else None
        if len(pinned_cqs) > 1:
            raise ValueError("target module has multiple CQ catalogue sources")
        cq_path = self.target_cqs_path or pinned_path
        if cq_path is None:
            raise ValueError("new target CQ catalogue needs an explicit owned path")
        if pinned_path is not None:
            if cq_path != pinned_path or self.target_module_id not in self.base.cq_catalogues:
                raise ValueError("target CQ path differs from pinned catalogue")
        elif (cq_path.startswith("@") or cq_path in protected_paths
              or cq_path in {item.path for item in self.shape_modules}):
            raise ValueError("new target CQ path conflicts with pinned sources")
        if cq_path == self.target_shapes_path:
            raise ValueError("target CQ and shape paths must differ")
        return self


class PreparedModellingRun(FrozenModel):
    kind: Literal["datamodel"] = "datamodel"
    inputs: ModellingInput
    input_sha256: TextSha256
    prompt_source: PromptSource
    prompt_yaml: str
    prompt_sha256: TextSha256


@dataclass(frozen=True)
class ModellingStageResult:
    stage_id: str
    proposal: CQProposal | PlanProposal | ModelProposal | AnnotationDraft | None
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
    if stages[-1].parser == "cq":
        by_id = {stage.id: stage for stage in stages}
        producer = stages[-1].inputs.get("cqs")
        while producer in by_id and by_id[producer].parser == "cq":
            producer = by_id[producer].inputs.get("cqs")
        if producer != PREPARED_CQS:
            raise ValueError("terminal CQ must consume the selected CQ decision")
    else:
        terminal_plan_id = stages[-1].inputs.get("plan")
        if not any(stage.id == terminal_plan_id for stage in external_consumers):
            raise ValueError("terminal model's plan must consume the selected CQ decision")


@dataclass(frozen=True)
class _StageCall:
    selection: CompletionSelection
    messages: tuple[Message, ...]
    feedback_limit: int
    max_output_tokens: int
    request_token_budget: int
    temperature: float | None


def _values(inputs: ModellingInput) -> dict[str, str]:
    policy = (
        "Interpret only where strongly supported by these sources, and provide a rationale. "
        "Keep unresolved alternatives visible."
        if inputs.interpretation_allowed else
        "Use only explicit source statements and supplied context. Do not expand abbreviations, "
        "resolve coreference, guess identity, or add omitted entities, events or relations."
    )
    intent = inputs.intent
    if inputs.correction is not None:
        intent += "\n\nCurrent correction (takes precedence for this new attempt):\n" + inputs.correction
    if inputs.prior_proposal is not None:
        intent += "\n\nPrior draft for comparison, not an active instruction:\n" + json.dumps(
            inputs.prior_proposal.model_dump(mode="json"), ensure_ascii=False
        )
    schema_term_policy = (
        "\nExisting classes, properties and datatypes only: use declarations from the "
        "pinned base closure. Do not propose new schema terms. New source-grounded "
        "ABox individuals may still be proposed."
        if inputs.context_choice is not None
        and inputs.context_choice.schema_term_mode == "existing_only" else ""
    )
    return {
        "intent": intent,
        "sources": json.dumps([item.model_dump(mode="json") for item in inputs.sources], ensure_ascii=False),
        "guidelines": (
            f"{inputs.guidelines}\nWritable module: {inputs.target_module_path}\n"
            f"Writable shape file: {inputs.target_shapes_path or '(none)'}\n"
            f"Owned namespaces: {', '.join(inputs.owned_namespaces)}{schema_term_policy}"
        ),
        "datamodel.relevant": inputs.context_text,
        "interpretation_policy": policy,
    }


def render_modelling_stage_messages(
    prompt_set: PromptSet, stage: PromptStage, inputs: ModellingInput,
    values: dict[str, str], *, source_id: str | None = None,
    artifacts: dict[str, CQProposal | PlanProposal | ModelProposal | list[dict[str, object]]] | None = None,
) -> tuple[Message, ...]:
    """Render one executable stage from its exact frozen inputs and prior outputs."""
    selected = dict(values)
    if prompt_set.schema_version == 2:
        for port, producer_id in stage.inputs.items():
            if artifacts is None or producer_id not in artifacts:
                raise ValueError(f"stage input {port} lacks output from {producer_id}")
            artifact = artifacts[producer_id]
            selected[f"input.{port}"] = (
                artifact.model_dump_json() if isinstance(artifact, (CQProposal, PlanProposal, ModelProposal))
                else json.dumps(artifact, ensure_ascii=False)
            )
    if stage.parser == "annotation":
        if source_id is None:
            raise ValueError("annotation stage needs one selected source")
        sections = next((item for item in inputs.annotation_sources
                         if item.source_id == source_id), None)
        if sections is None:
            raise ValueError("annotation sections are missing for the selected source")
        selected.update({
            "allowed_labels": ", ".join(sections.allowed_labels),
            "category_names": ", ".join(sections.category_names) or "(none)",
            "document.header": sections.header.text,
            "document.subentries": "\n".join(
                f'Subentry {index}: "{item.text}"'
                for index, item in enumerate(sections.subentries, 1)
            ) or "(No subentries)",
            "datamodel.relevant": inputs.context_text,
        })
    else:
        if stage.parser == "cq":
            schema = CQProposal.model_json_schema()
        elif stage.parser == "plan":
            schema = PlanProposal.model_json_schema()
        else:
            schema = ModelProposal.model_json_schema()
        selected["proposal_schema"] = json.dumps(schema, ensure_ascii=False)
    examples = (
        tuple(format_annotation_example(index, example) for index, example in enumerate(inputs.examples, 1))
        if stage.parser == "annotation" and inputs.example_task == "annotation"
        else ()
    )
    rendered = render_messages(prompt_set, stage.id, selected, examples=examples)
    return tuple(Message(role=role, content=content) for role, content in rendered)


def _initial_artifacts(
    inputs: ModellingInput,
) -> dict[str, CQProposal | PlanProposal | ModelProposal | list[dict[str, object]]]:
    """Seed the selected saved questions for preview and execution alike."""
    artifacts: dict[str, CQProposal | PlanProposal | ModelProposal | list[dict[str, object]]] = {}
    if inputs.selected_cqs is not None:
        artifacts[PREPARED_CQS] = inputs.selected_cqs.proposal
    return artifacts


def first_modelling_stage_messages(
    prepared: PreparedModellingRun,
) -> tuple[tuple[str | None, tuple[Message, ...]], ...]:
    """Preview only stage inputs available before any provider output exists."""
    prompt_set = prepare_prompt(prepared.prompt_yaml, prepared.prompt_source)
    first = resolve_installed_pipeline(prompt_set, "datamodel")[0]
    values = _values(prepared.inputs)
    artifacts = _initial_artifacts(prepared.inputs)
    source_ids = (tuple(source.source_id for source in prepared.inputs.sources)
                  if first.parser == "annotation" else (None,))
    return tuple((source_id, render_modelling_stage_messages(
        prompt_set, first, prepared.inputs, values, source_id=source_id,
        artifacts=artifacts,
    )) for source_id in source_ids)


def renderable_modelling_stage_messages(
    prepared: PreparedModellingRun,
) -> tuple[tuple[str, str | None, tuple[Message, ...]], ...]:
    """Preview every stage whose typed inputs need no provider output yet."""
    prompt_set = prepare_prompt(prepared.prompt_yaml, prepared.prompt_source)
    stages = resolve_installed_pipeline(prompt_set, "datamodel")
    selected = stages if prompt_set.schema_version == 2 else stages[:1]
    values = _values(prepared.inputs)
    artifacts = _initial_artifacts(prepared.inputs)
    result: list[tuple[str, str | None, tuple[Message, ...]]] = []
    for stage in selected:
        if any(producer not in artifacts for producer in stage.inputs.values()):
            continue
        source_ids = (tuple(source.source_id for source in prepared.inputs.sources)
                      if stage.parser == "annotation" else (None,))
        for source_id in source_ids:
            result.append((stage.id, source_id, render_modelling_stage_messages(
                prompt_set, stage, prepared.inputs, values, source_id=source_id,
                artifacts=artifacts,
            )))
    return tuple(result)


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

        async def evaluate(
            raw: str, _stage_parser: str = stage.parser,
            _plan: PlanProposal | None = selected_plan if isinstance(selected_plan, PlanProposal) else None,
            _cqs: CQProposal | None = selected_cqs if isinstance(selected_cqs, CQProposal) else None,
        ) -> tuple[CQProposal | PlanProposal | ModelProposal | None, ValidationReport]:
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
            model, issues = parse_model(raw)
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
            execution: StageExecution[CQProposal | PlanProposal | ModelProposal] = await run_stage(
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
