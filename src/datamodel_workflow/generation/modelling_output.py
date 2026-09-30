"""Bounded JSON contract for durable, reviewable Mode A drafts."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from collections.abc import Iterable
from typing import Any, Literal

from gta.completion import Message, Usage
from ontology_merging.patch import PatchPlan
from pydantic import Field, TypeAdapter

from ..content_hash import utf8_sha256
from ..text_references import DocumentRef
from ..rdf import parse_rdf, verify_file
from ..validation.models import RdfInput, ValidationReport as ContractReport
from .candidate import CandidateArtifacts
from .context import AnnotationDraft, FrozenModel, GenerationTurn, ValidationReport
from .modelling_checks import CandidateCheck
from .modelling_inputs import (
    ModellingEvidenceRun, PreparedModellingRun, evidence_sources, prepared_prompt_set, prepared_workflow,
)
from .modelling_results import ModellingResult, ModellingStageResult
from .pipelines import (
    terminal_artifact_stage_id,
    terminal_cq_stage_id, terminal_model_stage_ids,
)
from .saved_artifacts import bound_proposal
from .search import SearchSession, parse_corpus_search_transcript
from .stages.modelling import CQProposal, ModelProposal, PlanProposal, ProposedQuestion, SourceDocument
from .stages.artifacts import ABoxProposal, SHACLProposal, TBoxProposal
from .stages.assessments import AssessedArtifact
from .verification import VerificationArtifact

MAX_DURABLE_OUTPUT_BYTES = 8_000_000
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
    proposal_kind: Literal["annotation", "cq", "plan", "model", "tbox", "abox", "shacl", "verification", "assessment"] | None
    proposal: AnnotationDraft | CQProposal | PlanProposal | ModelProposal | TBoxProposal | ABoxProposal | SHACLProposal | VerificationArtifact | AssessedArtifact | None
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
    kind: Literal["datamodel", "cqs", "tbox", "abox", "shacl", "verification", "assessment"] = "datamodel"
    schema_version: Literal[1] = 1
    status: Literal["proposed", "needs_review"]
    input_sha256: str
    prompt_sha256: str
    selected_cq_stage_id: str | None = Field(default=None, exclude_if=lambda value: value is None)
    selected_plan_stage_id: str | None = Field(default=None, exclude_if=lambda value: value is None)
    selected_model_stage_id: str | None = Field(default=None, exclude_if=lambda value: value is None)
    selected_artifact_stage_id: str | None = Field(default=None, exclude_if=lambda value: value is None)
    report: ValidationReport
    stages: tuple[DurableStage, ...]
    assistant_messages: tuple[AssistantSummary, ...]
    cq_changes: tuple[CQChange, ...] = ()


def discovered_sources(
    prepared: ModellingEvidenceRun, stages: Iterable[DurableStage],
) -> tuple[SourceDocument, ...]:
    """Recover exact extra evidence from the saved transcript, not another receipt."""
    policy = prepared.inputs.corpus_search_policy
    inputs = prepared.inputs
    session = (SearchSession(
        policy=policy, project_id=inputs.project_id,
        corpus_id=inputs.sources[0].document.corpus_id,
        prepared_sources=evidence_sources(inputs),
    ) if policy is not None else None)
    workflow = prepared.resolved_workflow
    configured = ({stage.id: stage for stage in workflow.stages}
                  if workflow is not None else None)
    for stage in stages:
        recipe = configured.get(stage.stage_id) if configured is not None else None
        if configured is not None and recipe is None:
            raise ValueError("saved search stage is absent from frozen recipe")
        parse_corpus_search_transcript(
            stage.transcript, session=session,
            # Old attempts have transcript receipts and a recorded search policy,
            # but no resolved per-stage capabilities. Do not reinterpret their YAML.
            allow_search=("corpus_search" in recipe.tools if recipe is not None
                          else policy is not None),
        )
    if session is None:
        return ()
    prepared_documents = {item.document for item in session.prepared_sources}
    return tuple(source for source in session.discovered_sources
                 if source.document not in prepared_documents)


def discovered_documents(
    prepared: ModellingEvidenceRun, stages: Iterable[DurableStage],
) -> tuple[DocumentRef, ...]:
    return tuple(source.document for source in discovered_sources(prepared, stages))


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
        raise ValueError("independent artifact output has no model proposal authority")
    plan_id, model_id = terminal_model_stage_ids(prepared_workflow(prepared))
    if ((output.selected_plan_stage_id is not None and output.selected_plan_stage_id != plan_id)
            or (output.selected_model_stage_id is not None and output.selected_model_stage_id != model_id)):
        raise ValueError("saved proposal selection differs from frozen recipe")
    model_stage = next((stage for stage in output.stages if stage.stage_id == model_id), None)
    plan = bound_model_plan(prepared, output)
    model = (model_stage.proposal if model_stage and model_stage.report.valid
             and isinstance(model_stage.proposal, ModelProposal) else None)
    return SelectedProposals(plan, model, model_stage)


def bound_model_plan(
    prepared: PreparedModellingRun, output: ModellingOutput,
) -> PlanProposal | None:
    """Resolve the terminal model's exact local or frozen external plan binding."""
    plan_id, _ = terminal_model_stage_ids(prepared_workflow(prepared))
    plan = bound_proposal(prepared.inputs.selected_artifacts, plan_id, {
        stage.stage_id: stage.proposal for stage in output.stages if stage.report.valid
    })
    return plan if isinstance(plan, PlanProposal) else None


def selected_cq_proposal(
    prepared: PreparedModellingRun, output: ModellingOutput,
) -> CQProposal | None:
    """Read a valid independent CQ result bound to its frozen recipe."""
    if output.kind != "cqs":
        raise ValueError("saved output is not an independent CQ proposal")
    stage_id = terminal_cq_stage_id(prepared_workflow(prepared))
    if (output.selected_cq_stage_id != stage_id or output.selected_plan_stage_id is not None
            or output.selected_model_stage_id is not None
            or output.selected_artifact_stage_id is not None):
        raise ValueError("saved CQ selection differs from frozen recipe")
    stage = _valid_terminal_stage(prepared, output, stage_id)
    if stage is None:
        return None
    if not isinstance(stage.proposal, CQProposal):
        return None
    return stage.proposal


def selected_artifact_proposal(
    prepared: PreparedModellingRun, output: ModellingOutput,
) -> TBoxProposal | ABoxProposal | SHACLProposal | VerificationArtifact | AssessedArtifact | None:
    """Read a valid independent artifact bound to exact frozen inputs and recipe."""
    if output.kind not in {"tbox", "abox", "shacl", "verification", "assessment"}:
        raise ValueError("saved output is not an independent artifact proposal")
    parser_kind: Literal["tbox", "abox", "shacl", "verify_abox", "ai_review"]
    if output.kind == "verification":
        parser_kind = "verify_abox"
    elif output.kind == "assessment":
        parser_kind = "ai_review"
    elif output.kind == "tbox":
        parser_kind = "tbox"
    elif output.kind == "abox":
        parser_kind = "abox"
    else:
        parser_kind = "shacl"
    stage_id = terminal_artifact_stage_id(prepared_workflow(prepared), parser_kind)
    if (output.selected_artifact_stage_id != stage_id
            or any(value is not None for value in (
                output.selected_cq_stage_id, output.selected_plan_stage_id,
                output.selected_model_stage_id,
            ))):
        raise ValueError("saved artifact selection differs from frozen recipe")
    stage = _valid_terminal_stage(prepared, output, stage_id)
    if stage is None:
        return None
    expected = {
        "tbox": TBoxProposal, "abox": ABoxProposal, "shacl": SHACLProposal,
        "verification": VerificationArtifact, "assessment": AssessedArtifact,
    }[output.kind]
    return stage.proposal if isinstance(stage.proposal, expected) else None


def _valid_terminal_stage(
    prepared: PreparedModellingRun, output: ModellingOutput, stage_id: str,
) -> DurableStage | None:
    """Require one exact frozen, valid independent terminal before selection."""
    if (output.input_sha256 != prepared.input_sha256
            or output.prompt_sha256 != prepared.prompt_sha256):
        raise ValueError("saved output differs from frozen inputs")
    if (output.status != "proposed" or not output.report.valid or not output.stages
            or output.stages[-1].stage_id != stage_id
            or any(not stage.report.valid for stage in output.stages)):
        return None
    return output.stages[-1]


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


def durable_stage(stage: ModellingStageResult) -> DurableStage:
    """Encode one completed engine result without losing its reviewable bytes."""
    proposal = stage.proposal
    kind: Literal["annotation", "cq", "plan", "model", "tbox", "abox", "shacl", "verification", "assessment"] | None = None
    if isinstance(proposal, AnnotationDraft):
        kind = "annotation"
    elif isinstance(proposal, CQProposal):
        kind = "cq"
    elif isinstance(proposal, PlanProposal):
        kind = "plan"
    elif isinstance(proposal, ModelProposal):
        kind = "model"
    elif isinstance(proposal, TBoxProposal):
        kind = "tbox"
    elif isinstance(proposal, ABoxProposal):
        kind = "abox"
    elif isinstance(proposal, SHACLProposal):
        kind = "shacl"
    elif isinstance(proposal, VerificationArtifact):
        kind = "verification"
    elif isinstance(proposal, AssessedArtifact):
        kind = "assessment"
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


def _restore_rdf_file(value: DurableRdfFile) -> RdfInput:
    rdf = RdfInput(
        path=value.path, format=value.format, sha256=value.sha256,
        content=value.content.encode("utf-8"),
    )
    verify_file(rdf)
    return rdf


def _restore_patch(value: DurablePatch, *, max_triples: int) -> PatchPlan:
    def triples(content: str) -> set[tuple[object, object, object]]:
        if not content:
            return set()
        patch = RdfInput(
            path="@checkpoint/patch.nt", content=content.encode("utf-8"),
            sha256=utf8_sha256(content), format="nt",
        )
        return set(parse_rdf(patch, max_triples=max_triples))

    return PatchPlan(
        staged_additions=triples(value.additions_nt),
        staged_removals=triples(value.removals_nt),
    )


def _restore_candidate(
    value: DurableCandidate | None, report: ValidationReport, *, max_triples: int,
) -> CandidateCheck | None:
    if value is None:
        return None
    artifacts: CandidateArtifacts | None = None
    if value.tbox_patch is not None and value.shape_patch is not None:
        artifacts = CandidateArtifacts(
            modules=tuple(_restore_rdf_file(item) for item in value.modules),
            shape_modules=tuple(_restore_rdf_file(item) for item in value.shape_modules),
            shapes=_restore_rdf_file(value.shapes) if value.shapes else None,
            tbox_patch=_restore_patch(value.tbox_patch, max_triples=max_triples),
            shape_patch=_restore_patch(value.shape_patch, max_triples=max_triples),
            tbox_additions_nt=value.tbox_patch.additions_nt,
            tbox_removals_nt=value.tbox_patch.removals_nt,
            shape_additions_nt=value.shape_patch.additions_nt,
            shape_removals_nt=value.shape_patch.removals_nt,
        )
    elif value.tbox_patch is not None or value.shape_patch is not None:
        raise ValueError("saved candidate has an incomplete patch pair")
    contracts = (TypeAdapter(ContractReport).validate_python(value.contract_report)
                 if value.contract_report is not None else None)
    return CandidateCheck(
        artifacts=artifacts, contracts=contracts, report=report,
        evidence_coverage_assessed=value.evidence_coverage_assessed,
        warnings=value.warnings,
    )


def _restore_turns(stage: DurableStage) -> tuple[GenerationTurn, ...]:
    assistant_indices = tuple(index for index, message in enumerate(stage.transcript)
                              if message.role == "assistant")
    if len(assistant_indices) != len(stage.usage_by_call):
        raise ValueError("saved transcript and provider usage counts differ")
    turns: list[GenerationTurn] = []
    previous_index = -1
    for item in stage.rounds:
        index = item.response_index
        if index <= previous_index or index not in assistant_indices:
            raise ValueError("saved round does not identify an ordered assistant response")
        message = stage.transcript[index]
        turns.append(GenerationTurn(
            messages=stage.transcript[:index], raw_response=message.content or "",
            assistant_message=message,
            usage=stage.usage_by_call[assistant_indices.index(index)],
            report=item.report,
        ))
        previous_index = index
    return tuple(turns)


def restore_durable_stage(
    stage: DurableStage, *, max_triples: int,
) -> ModellingStageResult:
    """Rehydrate a frozen successful stage without calling the provider or checker."""
    result = ModellingStageResult(
        stage_id=stage.stage_id, source_id=stage.source_id,
        proposal=stage.proposal, report=stage.report,
        turns=_restore_turns(stage), transcript=stage.transcript,
        usage_by_call=stage.usage_by_call,
        candidate=_restore_candidate(stage.candidate, stage.report, max_triples=max_triples),
    )
    if durable_stage(result).model_dump(mode="json") != stage.model_dump(mode="json"):
        raise ValueError("saved stage cannot be restored exactly")
    return result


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
    elif isinstance(stage.proposal, (PlanProposal, ModelProposal, TBoxProposal, ABoxProposal, SHACLProposal)):
        text = stage.proposal.summary
        origin = "proposal_summary"
    elif isinstance(stage.proposal, AssessedArtifact):
        text = stage.proposal.assessment.summary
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


def _bound_question_stage(
    prepared: PreparedModellingRun,
) -> tuple[str, type[CQProposal] | type[PlanProposal]] | None:
    """Find the nearest question output in the frozen terminal's typed ancestry."""
    prompt_set = prepared_prompt_set(prepared)
    terminal = prompt_set.stages[-1]
    if prompt_set.schema_version != 2 or terminal.parser == "model":
        return terminal_model_stage_ids(prepared_workflow(prepared))[0], PlanProposal
    if terminal.parser == "cq":
        return terminal_cq_stage_id(prepared_workflow(prepared)), CQProposal
    by_id = {stage.id: stage for stage in prompt_set.stages}
    frontier = [terminal.id]
    seen: set[str] = set()
    while frontier:
        choices = [by_id[stage_id] for stage_id in frontier
                   if by_id[stage_id].parser in {"plan", "cq"}]
        if len(choices) == 1:
            selected = choices[0]
            return selected.id, PlanProposal if selected.parser == "plan" else CQProposal
        if len(choices) > 1:
            return None
        seen.update(frontier)
        frontier = list(dict.fromkeys(
            producer for stage_id in frontier
            for producer in by_id[stage_id].inputs.values()
            if producer in by_id and producer not in seen
        ))
    return None


def _cq_changes(prepared: PreparedModellingRun, result: ModellingResult) -> tuple[CQChange, ...]:
    prior = prepared.inputs.prior_proposal
    prior_questions = prior.cqs if prior and prior.cqs is not None else prior.plan if prior else None
    if prior_questions is None:
        return ()
    selected = _bound_question_stage(prepared)
    if selected is None:
        return ()
    selected_stage_id, proposal_type = selected
    current = next((stage.proposal for stage in result.stages
                    if stage.stage_id == selected_stage_id and isinstance(stage.proposal, proposal_type)), None)
    if current is None:
        saved = bound_proposal(prepared.inputs.selected_artifacts, selected_stage_id, {})
        if isinstance(saved, proposal_type):
            current = saved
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
    if result.status == "paused":
        raise ValueError("a paused run has no terminal modelling output")
    stages = tuple(durable_stage(stage) for stage in result.stages)
    assistants = tuple(item for stage in result.stages
                       if (item := _assistant(stage, prepared)) is not None)
    report = result.stages[-1].report if result.stages else ValidationReport(valid=False)
    prompt_set = prepared_prompt_set(prepared)
    terminal_kind = prompt_set.stages[-1].parser
    cq_only = prompt_set.schema_version == 2 and terminal_kind == "cq"
    artifact_kind: Literal["tbox", "abox", "shacl", "verification", "assessment"] | None = None
    artifact_parser: Literal["tbox", "abox", "shacl", "verify_abox", "ai_review"] | None = None
    if prompt_set.schema_version == 2:
        if terminal_kind == "tbox":
            artifact_kind = "tbox"
            artifact_parser = "tbox"
        elif terminal_kind == "abox":
            artifact_kind = "abox"
            artifact_parser = "abox"
        elif terminal_kind == "shacl":
            artifact_kind = "shacl"
            artifact_parser = "shacl"
        elif terminal_kind == "verify_abox":
            artifact_kind = "verification"
            artifact_parser = "verify_abox"
        elif terminal_kind == "ai_review":
            artifact_kind = "assessment"
            artifact_parser = "ai_review"
    artifact_only = artifact_kind is not None
    cq_id = terminal_cq_stage_id(prepared_workflow(prepared)) if cq_only else None
    artifact_id = (terminal_artifact_stage_id(prepared_workflow(prepared), artifact_parser)
                   if artifact_parser is not None else None)
    plan_id, model_id = ((None, None) if cq_only or artifact_only
                         else terminal_model_stage_ids(prepared_workflow(prepared)))
    output = ModellingOutput(
        kind="cqs" if cq_only else artifact_kind if artifact_kind is not None else "datamodel",
        status=result.status, input_sha256=prepared.input_sha256,
        prompt_sha256=prepared.prompt_sha256,
        selected_cq_stage_id=cq_id,
        selected_plan_stage_id=plan_id, selected_model_stage_id=model_id,
        selected_artifact_stage_id=artifact_id,
        report=report, stages=stages,
        assistant_messages=assistants, cq_changes=_cq_changes(prepared, result),
    )
    encoded = json.dumps(output.model_dump(mode="json"), ensure_ascii=False)
    if len(encoded.encode("utf-8")) > MAX_DURABLE_OUTPUT_BYTES:
        raise ValueError("durable modelling output exceeds 8 MB")
    return output
