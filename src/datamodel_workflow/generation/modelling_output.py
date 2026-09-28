"""Bounded JSON contract for durable, reviewable Mode A drafts."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from typing import Any, Literal

from gta.completion import Message, Usage
from pydantic import Field

from ..validation.models import RdfInput
from .context import AnnotationDraft, FrozenModel, ValidationReport
from .modelling import ModellingResult, ModellingStageResult, PreparedModellingRun
from .pipelines import terminal_cq_stage_id, terminal_model_stage_ids
from .prompts import parse_prompt_set
from .stages.modelling import CQProposal, ModelProposal, PlanProposal, ProposedQuestion

_MAX_OUTPUT_BYTES = 8_000_000
_MAX_CHAT_TEXT = 20_000


class DurableRdfFile(FrozenModel):
    path: str
    format: Literal["turtle", "nt"]
    sha256: str
    content: str


class DurablePatch(FrozenModel):
    additions_nt: str
    removals_nt: str


class DurableCandidate(FrozenModel):
    modules: tuple[DurableRdfFile, ...]
    shape_modules: tuple[DurableRdfFile, ...]
    shapes: DurableRdfFile | None
    tbox_patch: DurablePatch | None
    shape_patch: DurablePatch | None
    contract_report: dict[str, Any] | None
    evidence_coverage_assessed: bool
    warnings: tuple[str, ...]


class DurableRound(FrozenModel):
    response_index: int
    report: ValidationReport


class DurableStage(FrozenModel):
    stage_id: str
    source_id: str | None
    proposal_kind: Literal["annotation", "cq", "plan", "model"] | None
    proposal: AnnotationDraft | CQProposal | PlanProposal | ModelProposal | None
    report: ValidationReport
    transcript: tuple[Message, ...]
    usage_by_call: tuple[Usage, ...]
    rounds: tuple[DurableRound, ...]
    candidate: DurableCandidate | None


class AssistantSummary(FrozenModel):
    stage_id: str
    source_id: str | None
    provider: str
    model: str
    text: str
    text_origin: Literal["proposal_summary", "raw_response"]
    truncated: bool = False


class CQChange(FrozenModel):
    kind: Literal["added", "revised", "dropped"]
    question_id: str
    previous: ProposedQuestion | None = None
    current: ProposedQuestion | None = None
    rationale: str | None = None
    rationale_source: Literal["proposal", "none"] = "none"


class ModellingOutput(FrozenModel):
    kind: Literal["datamodel", "cqs"] = "datamodel"
    schema_version: Literal[1] = 1
    status: Literal["proposed", "needs_review"]
    input_sha256: str
    prompt_sha256: str
    selected_cq_stage_id: str | None = Field(default=None, exclude_if=lambda value: value is None)
    selected_plan_stage_id: str | None = Field(default=None, exclude_if=lambda value: value is None)
    selected_model_stage_id: str | None = Field(default=None, exclude_if=lambda value: value is None)
    report: ValidationReport
    stages: tuple[DurableStage, ...]
    assistant_messages: tuple[AssistantSummary, ...]
    cq_changes: tuple[CQChange, ...] = ()


@dataclass(frozen=True)
class SelectedProposals:
    plan: PlanProposal | None
    model: ModelProposal | None
    model_stage: DurableStage | None


def selected_proposals(
    prepared: PreparedModellingRun, output: ModellingOutput,
) -> SelectedProposals:
    """Select proposals through the terminal model's frozen recipe bindings."""
    if output.kind != "datamodel":
        raise ValueError("CQ-only output has no model proposal authority")
    plan_id, model_id = terminal_model_stage_ids(prepared.prompt_yaml)
    if ((output.selected_plan_stage_id is not None and output.selected_plan_stage_id != plan_id)
            or (output.selected_model_stage_id is not None and output.selected_model_stage_id != model_id)):
        raise ValueError("saved proposal selection differs from frozen recipe")
    plan_stage = next((stage for stage in output.stages if stage.stage_id == plan_id), None)
    model_stage = next((stage for stage in output.stages if stage.stage_id == model_id), None)
    plan = (plan_stage.proposal if plan_stage and plan_stage.report.valid
            and isinstance(plan_stage.proposal, PlanProposal) else None)
    model = (model_stage.proposal if model_stage and model_stage.report.valid
             and isinstance(model_stage.proposal, ModelProposal) else None)
    return SelectedProposals(plan, model, model_stage)


def selected_cq_proposal(
    prepared: PreparedModellingRun, output: ModellingOutput,
) -> CQProposal | None:
    """Read a valid independent CQ result bound to its frozen recipe."""
    if output.kind != "cqs":
        raise ValueError("saved output is not an independent CQ proposal")
    stage_id = terminal_cq_stage_id(prepared.prompt_yaml)
    if (output.selected_cq_stage_id != stage_id or output.selected_plan_stage_id is not None
            or output.selected_model_stage_id is not None):
        raise ValueError("saved CQ selection differs from frozen recipe")
    if (output.input_sha256 != prepared.input_sha256
            or output.prompt_sha256 != prepared.prompt_sha256):
        raise ValueError("saved CQ output differs from frozen inputs")
    stage = next((item for item in output.stages if item.stage_id == stage_id), None)
    if (stage is None or not output.stages or output.stages[-1].stage_id != stage_id
            or not stage.report.valid or output.status != "proposed"
            or not output.report.valid or any(not item.report.valid for item in output.stages)):
        return None
    if not isinstance(stage.proposal, CQProposal):
        return None
    return stage.proposal


def _rdf_file(value: RdfInput) -> DurableRdfFile:
    return DurableRdfFile(
        path=value.path, format=value.format, sha256=value.sha256,
        content=value.content.decode("utf-8"),
    )


def _candidate(stage: ModellingStageResult) -> DurableCandidate | None:
    checked = stage.candidate
    if checked is None:
        return None
    artifacts = checked.artifacts
    return DurableCandidate(
        modules=tuple(_rdf_file(item) for item in artifacts.modules) if artifacts else (),
        shape_modules=tuple(_rdf_file(item) for item in artifacts.shape_modules) if artifacts else (),
        shapes=_rdf_file(artifacts.shapes) if artifacts and artifacts.shapes else None,
        tbox_patch=DurablePatch(
            additions_nt=artifacts.tbox_additions_nt,
            removals_nt=artifacts.tbox_removals_nt,
        ) if artifacts else None,
        shape_patch=DurablePatch(
            additions_nt=artifacts.shape_additions_nt,
            removals_nt=artifacts.shape_removals_nt,
        ) if artifacts else None,
        contract_report=asdict(checked.contracts) if checked.contracts else None,
        evidence_coverage_assessed=checked.evidence_coverage_assessed,
        warnings=checked.warnings,
    )


def _stage(stage: ModellingStageResult) -> DurableStage:
    proposal = stage.proposal
    kind: Literal["annotation", "cq", "plan", "model"] | None = None
    if isinstance(proposal, AnnotationDraft):
        kind = "annotation"
    elif isinstance(proposal, CQProposal):
        kind = "cq"
    elif isinstance(proposal, PlanProposal):
        kind = "plan"
    elif isinstance(proposal, ModelProposal):
        kind = "model"
    rounds = tuple(DurableRound(
        response_index=next(
            (index for index, message in enumerate(stage.transcript)
             if message is turn.assistant_message),
            -1,
        ),
        report=turn.report,
    ) for turn in stage.turns)
    return DurableStage(
        stage_id=stage.stage_id, source_id=stage.source_id,
        proposal_kind=kind, proposal=proposal, report=stage.report,
        transcript=stage.transcript, usage_by_call=stage.usage_by_call,
        rounds=rounds, candidate=_candidate(stage),
    )


def _assistant(stage: ModellingStageResult, prepared: PreparedModellingRun) -> AssistantSummary | None:
    if not stage.turns:
        return None
    if isinstance(stage.proposal, CQProposal):
        text = "Proposed questions:\n" + "\n".join(
            f"- {question.question}" for question in stage.proposal.questions
        )
        if stage.proposal.unresolved:
            text += "\nUnresolved:\n" + "\n".join(
                f"- {item}" for item in stage.proposal.unresolved
            )
        origin: Literal["proposal_summary", "raw_response"] = "proposal_summary"
    elif isinstance(stage.proposal, (PlanProposal, ModelProposal)):
        text = stage.proposal.summary
        origin = "proposal_summary"
    else:
        text = stage.turns[-1].raw_response
        origin = "raw_response"
    return AssistantSummary(
        stage_id=stage.stage_id, source_id=stage.source_id,
        provider=prepared.inputs.selection.provider,
        model=prepared.inputs.selection.model,
        text=text[:_MAX_CHAT_TEXT], text_origin=origin,
        truncated=len(text) > _MAX_CHAT_TEXT,
    )


def _cq_changes(prepared: PreparedModellingRun, result: ModellingResult) -> tuple[CQChange, ...]:
    prior = prepared.inputs.prior_proposal
    prior_questions = prior.cqs if prior and prior.cqs is not None else prior.plan if prior else None
    if prior_questions is None:
        return ()
    prompt_set = parse_prompt_set(prepared.prompt_yaml)
    proposal_type: type[CQProposal] | type[PlanProposal]
    if prompt_set.schema_version == 2 and prompt_set.stages[-1].parser == "cq":
        selected_stage_id = terminal_cq_stage_id(prepared.prompt_yaml)
        proposal_type = CQProposal
    else:
        selected_stage_id, _ = terminal_model_stage_ids(prepared.prompt_yaml)
        proposal_type = PlanProposal
    current = next((stage.proposal for stage in result.stages
                    if stage.stage_id == selected_stage_id and isinstance(stage.proposal, proposal_type)), None)
    if current is None:
        if result.status == "proposed":
            raise ValueError("selected question proposal is absent from the result")
        return ()
    before = {question.id: question for question in prior_questions.questions}
    after = {question.id: question for question in current.questions}
    changes: list[CQChange] = []
    for question_id in sorted(before.keys() | after.keys()):
        previous, proposed = before.get(question_id), after.get(question_id)
        if previous == proposed:
            continue
        changes.append(CQChange(
            kind="added" if previous is None else "dropped" if proposed is None else "revised",
            question_id=question_id, previous=previous, current=proposed,
            rationale=proposed.rationale if proposed else None,
            rationale_source="proposal" if proposed else "none",
        ))
    return tuple(changes)


def encode_modelling_result(prepared: PreparedModellingRun, result: ModellingResult) -> ModellingOutput:
    """Convert exact engine output to bounded JSON without raw RDF/PatchPlan objects."""
    stages = tuple(_stage(stage) for stage in result.stages)
    assistants = tuple(item for stage in result.stages
                       if (item := _assistant(stage, prepared)) is not None)
    report = result.stages[-1].report if result.stages else ValidationReport(valid=False)
    prompt_set = parse_prompt_set(prepared.prompt_yaml)
    cq_only = prompt_set.schema_version == 2 and prompt_set.stages[-1].parser == "cq"
    cq_id = terminal_cq_stage_id(prepared.prompt_yaml) if cq_only else None
    plan_id, model_id = (None, None) if cq_only else terminal_model_stage_ids(prepared.prompt_yaml)
    output = ModellingOutput(
        kind="cqs" if cq_only else "datamodel",
        status=result.status, input_sha256=prepared.input_sha256,
        prompt_sha256=prepared.prompt_sha256,
        selected_cq_stage_id=cq_id,
        selected_plan_stage_id=plan_id, selected_model_stage_id=model_id,
        report=report, stages=stages,
        assistant_messages=assistants, cq_changes=_cq_changes(prepared, result),
    )
    encoded = json.dumps(output.model_dump(mode="json"), ensure_ascii=False)
    if len(encoded.encode("utf-8")) > _MAX_OUTPUT_BYTES:
        raise ValueError("durable modelling output exceeds 8 MB")
    return output
