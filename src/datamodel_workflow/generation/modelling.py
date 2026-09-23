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
from pydantic import Field, model_validator

from ..content_hash import utf8_sha256
from ..datamodel_snapshots.models import SnapshotManifest
from ..projects.context import DatamodelSnapshotRef
from ..projects.config import SourcePath
from ..text_references import TextSha256
from ..validation import RdfInput, ValidationInput
from ..validation.identity import report_identity, verify_file
from .context import (
    AnnotationIssue, CompletionSelection, FrozenModel, GenerationTurn,
    PromptSource, ValidationReport,
)
from .execution import StageExecution, run_stage
from .modelling_checks import CandidateCheck, check_candidate
from .prompts import PromptSet, placeholders, prepare_prompt, render_messages
from .request_tools import RequestToolContext, tool_definitions
from .stages.modelling import (
    AssertionRef, ModelProposal, PlanProposal, SourceDocument, parse_model, parse_plan,
)


class ModellingInput(FrozenModel):
    project_id: str = Field(min_length=1)
    branch: str = Field(min_length=1)
    intent: str = Field(min_length=1, max_length=16_000)
    sources: tuple[SourceDocument, ...] = Field(min_length=1, max_length=20)
    snapshot: DatamodelSnapshotRef
    selection: CompletionSelection
    configuration_sha256: TextSha256
    base: ValidationInput
    target_module_path: SourcePath
    target_module_id: str = Field(min_length=1)
    owned_namespaces: tuple[str, ...] = Field(min_length=1)
    shape_modules: tuple[RdfInput, ...] = ()
    target_shapes_path: SourcePath | None = None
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
        for item in self.shape_modules:
            verify_file(item)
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
        return self


class PreparedModellingRun(FrozenModel):
    inputs: ModellingInput
    input_sha256: TextSha256
    prompt_source: PromptSource
    prompt_yaml: str
    prompt_sha256: TextSha256


@dataclass(frozen=True)
class ModellingStageResult:
    stage_id: str
    proposal: PlanProposal | ModelProposal | None
    report: ValidationReport
    turns: tuple[GenerationTurn, ...]
    transcript: tuple[Message, ...]
    usage_by_call: tuple[Usage, ...]
    candidate: CandidateCheck | None = None


@dataclass(frozen=True)
class ModellingResult:
    status: Literal["proposed", "needs_review"]
    stages: tuple[ModellingStageResult, ...]


def _installed_stages(prompt_set: PromptSet) -> None:
    if not 2 <= len(prompt_set.stages) <= 4:
        raise ValueError("modelling needs one plan and one to three model stages")
    first, *models = prompt_set.stages
    if first.parser != "plan" or first.depends_on:
        raise ValueError("the first modelling stage must plan from the user's intent")
    for stage in models:
        if stage.parser != "model" or first.id not in stage.depends_on:
            raise ValueError("every model stage must depend on the proposed plan")
        references = {
            source for message in stage.messages
            for source, _ in placeholders(message.template)
        }
        if f"stage.{first.id}.output" not in references:
            raise ValueError("model stages must consume their proposed questions")
    for stage in prompt_set.stages:
        tool_definitions(tuple(stage.tools))
        markers = {source for message in stage.messages for source, _ in placeholders(message.template)}
        if not {"intent", "sources", "guidelines", "datamodel.relevant",
                "interpretation_policy", "proposal_schema"} <= markers:
            raise ValueError("modelling prompts must include intent, sources, model, guidelines, policy and output schema")


def prepare_modelling(
    inputs: ModellingInput, *, prompt_yaml: str, source: PromptSource,
) -> PreparedModellingRun:
    """Freeze exact source/prompt/base bytes before a caller persists and runs them."""
    _installed_stages(prepare_prompt(prompt_yaml, source))
    # Detach mutable mappings inside third-party dataclasses from the caller.
    frozen_inputs = ModellingInput.model_validate_json(inputs.model_dump_json())
    return PreparedModellingRun(
        inputs=frozen_inputs, input_sha256=utf8_sha256(frozen_inputs.model_dump_json()),
        prompt_source=source, prompt_yaml=prompt_yaml,
        prompt_sha256=utf8_sha256(prompt_yaml),
    )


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
    return {
        "intent": inputs.intent,
        "sources": json.dumps([item.model_dump(mode="json") for item in inputs.sources], ensure_ascii=False),
        "guidelines": (
            f"{inputs.guidelines}\nWritable module: {inputs.target_module_path}\n"
            f"Writable shape file: {inputs.target_shapes_path or '(none)'}\n"
            f"Owned namespaces: {', '.join(inputs.owned_namespaces)}"
        ),
        "datamodel.relevant": inputs.context_text,
        "interpretation_policy": policy,
    }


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
    _installed_stages(prompt_set)
    if tool_context is not None and (
        tool_context.project_id != inputs.project_id
        or tool_context.branch != inputs.branch
        or tool_context.snapshot_sha256 != inputs.snapshot.closure_sha256
        or tool_context.index.identity_sha256 != inputs.index_identity_sha256
        or tool_context.sources != inputs.sources
    ):
        raise ValueError("request tools differ from the prepared modelling scope")
    if any(stage.tools for stage in prompt_set.stages) and tool_context is None:
        raise ValueError("configured request tools require their pinned scoped context")
    values = _values(inputs)
    run_budget = RunBudget(inputs.max_total_provider_calls, inputs.max_total_estimated_tokens)
    results: list[ModellingStageResult] = []
    plan: PlanProposal | None = None
    for stage in prompt_set.stages:
        schema = PlanProposal if stage.parser == "plan" else ModelProposal
        values["proposal_schema"] = json.dumps(schema.model_json_schema(), ensure_ascii=False)
        rendered = render_messages(prompt_set, stage.id, values)
        call = _StageCall(
            inputs.selection, tuple(Message(role=role, content=content) for role, content in rendered),
            inputs.feedback_limit, inputs.max_output_tokens, inputs.request_token_budget, inputs.temperature,
        )
        candidate: CandidateCheck | None = None

        async def evaluate(raw: str) -> tuple[PlanProposal | ModelProposal | None, ValidationReport]:
            nonlocal candidate
            candidate = None
            if stage.parser == "plan":
                proposal, issues = parse_plan(raw)
                return proposal, ValidationReport(valid=not issues, issues=issues)
            model, issues = parse_model(raw)
            if model is None or issues:
                return model, ValidationReport(valid=False, issues=issues)
            if plan is None:
                raise RuntimeError("model stage cannot run without a parsed plan")
            candidate = await asyncio.to_thread(
                check_candidate, plan, model, base=inputs.base, sources=inputs.sources,
                target_module_path=inputs.target_module_path, target_module_id=inputs.target_module_id,
                owned_namespaces=inputs.owned_namespaces, shape_modules=inputs.shape_modules,
                target_shapes_path=inputs.target_shapes_path,
                interpretation_allowed=inputs.interpretation_allowed,
                required_assertions=inputs.required_assertions,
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
        execution: StageExecution[PlanProposal | ModelProposal] = await run_stage(
            call, evaluate=evaluate, feedback=_feedback,
            service=service, credentials=credentials, tools=tools, run_budget=run_budget,
        )
        results.append(ModellingStageResult(
            stage.id, execution.output, execution.report, execution.turns,
            execution.transcript, execution.usage_by_call, candidate,
        ))
        if not execution.report.valid or execution.output is None:
            return ModellingResult("needs_review", tuple(results))
        if isinstance(execution.output, PlanProposal):
            plan = execution.output
        values[f"stage.{stage.id}.output"] = execution.output.model_dump_json()
    return ModellingResult("proposed", tuple(results))
