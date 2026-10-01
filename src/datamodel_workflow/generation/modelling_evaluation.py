"""Evaluate typed modelling outputs with the installed checkers and exact bindings."""

from __future__ import annotations

from datamodel_workflow.core.execution import BoundedExecutor

from datamodel_workflow.generation.verification import VerificationBindings

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest

import asyncio
from typing import cast

from .artifact_checks import check_artifact
from datamodel_workflow.generation.context import AnnotationDraft
from datamodel_workflow.core.reports import Issue, StageReport
from .modelling_checks import CandidateCheck, check_candidate
from .modelling_inputs import (
    AnnotationSourceInput,
    ModellingInput,
    StageProposal,
    evidence_sources,
)
from .prompts import PromptStage
from .saved_artifacts import (
    SelectedSavedArtifact,
    bound_artifact_ref,
    bound_proposal,
    matches_verification_input,
)
from .stages.annotate import parse_annotation, validate_annotation
from .stages.artifacts import (
    ABoxProposal,
    SHACLProposal,
    TBoxProposal,
    compose_model_proposal,
    parse_abox,
    parse_model_completion,
    parse_shacl,
    parse_tbox,
)
from datamodel_workflow.core.artifacts import ArtifactKind, ArtifactRef
from datamodel_workflow.generation.stages.assessments import (
    AssessedArtifact,
    parse_assessment,
    validate_assessment_citations,
)
from datamodel_workflow.generation.stages.modelling import (
    CQProposal,
    ModelProposal,
    PlanProposal,
    parse_cqs,
    parse_model,
    parse_plan,
)
from datamodel_workflow.core.source import SourceDocument
from .verification import VerificationArtifact, verify_abox

StageArtifacts = dict[str, StageProposal | list[dict[str, object]]]


async def evaluate_annotation(
    raw: str,
    sections: AnnotationSourceInput,
) -> tuple[AnnotationDraft, StageReport]:
    draft, issues = parse_annotation(raw, subentry_count=len(sections.subentries))
    return validate_annotation(
        draft,
        header_text=sections.header.text,
        subentry_texts=tuple(item.text for item in sections.subentries),
        allowed_labels=sections.allowed_labels,
        parse_issues=issues,
    )


async def run_verification(
    stage: PromptStage,
    inputs: ModellingInput,
    artifacts: StageArtifacts,
    *,
    bounded_executor: BoundedExecutor,
) -> tuple[VerificationArtifact | None, StageReport]:
    """A computed conformance failure is a valid report; execution errors are not."""
    tbox, abox, shacl = (
        artifacts[stage.inputs[port]] for port in ("tbox", "abox", "shacl")
    )
    if not (
        isinstance(tbox, TBoxProposal)
        and isinstance(abox, ABoxProposal)
        and isinstance(shacl, SHACLProposal)
    ):
        raise IntegrityViolation("verification bindings have unexpected proposal types")
    try:
        proposal = await asyncio.to_thread(
            verify_abox,
            tbox,
            abox,
            shacl,
            base=inputs.target.base,
            shape_modules=inputs.target.shape_modules,
            edit=inputs.target.edit,
            bindings=VerificationBindings(
                tbox_stage_id=stage.inputs["tbox"],
                abox_stage_id=stage.inputs["abox"],
                shacl_stage_id=stage.inputs["shacl"],
                tbox_ref=bound_artifact_ref(
                    inputs.reuse.selected_artifacts, stage.inputs["tbox"], "tbox", tbox
                ),
                abox_ref=bound_artifact_ref(
                    inputs.reuse.selected_artifacts, stage.inputs["abox"], "abox", abox
                ),
                shacl_ref=bound_artifact_ref(
                    inputs.reuse.selected_artifacts,
                    stage.inputs["shacl"],
                    "shacl",
                    shacl,
                ),
            ),
            bounded_executor=bounded_executor,
        )
    except (ValueError, InvalidRequest, TimeoutError) as error:
        return None, StageReport(
            valid=False,
            issues=(
                Issue(
                    code=(
                        error.code
                        if isinstance(error, InvalidRequest)
                        else "verification_timeout"
                        if isinstance(error, TimeoutError)
                        else "verification_failed"
                    ),
                    location=stage.id,
                    message=str(error),
                ),
            ),
        )
    return proposal, StageReport(valid=True)


def assessment_inputs(
    stage: PromptStage,
    artifacts: StageArtifacts,
    selected_artifacts: tuple[SelectedSavedArtifact, ...] = (),
) -> tuple[
    ArtifactRef,
    dict[str, object] | list[object],
    ArtifactRef | None,
    dict[str, object] | None,
]:
    """Bind an AI finding to one exact target and, when present, its own report."""
    target_ports: tuple[ArtifactKind, ...] = (
        "annotations",
        "cqs",
        "plan",
        "tbox",
        "abox",
        "shacl",
        "model",
    )
    targets = tuple(port for port in target_ports if port in stage.inputs)
    if len(targets) != 1:
        raise IntegrityViolation("AI assessment needs one bound typed target")
    target_kind = targets[0]
    target_id = stage.inputs[target_kind]
    target = artifacts[target_id]
    target_payload = (
        cast(list[object], target)
        if isinstance(target, list)
        else target.model_dump(mode="json")
    )
    target_ref = bound_artifact_ref(selected_artifacts, target_id, target_kind, target)
    verification_id = stage.inputs.get("verification")
    verification = artifacts[verification_id] if verification_id is not None else None
    if verification is not None and not isinstance(verification, VerificationArtifact):
        raise IntegrityViolation(
            "AI assessment verification binding has unexpected type"
        )
    verification_ref = (
        bound_artifact_ref(
            selected_artifacts, verification_id, "verification", verification
        )
        if verification_id is not None and verification is not None
        else None
    )
    if (
        isinstance(verification, VerificationArtifact)
        and target_kind in {"tbox", "abox", "shacl"}
        and verification_ref is not None
        and not matches_verification_input(
            getattr(verification, target_kind), target_ref, verification_ref
        )
    ):
        raise InvalidRequest(
            "AI assessment target differs from its bound verification input",
            code="modelling.assessment_verification_target_mismatch",
        )
    verification_payload = (
        verification.model_dump(mode="json")
        if isinstance(verification, VerificationArtifact)
        else None
    )
    return target_ref, target_payload, verification_ref, verification_payload


def _evaluate_assessment(
    raw: str,
    stage: PromptStage,
    artifacts: StageArtifacts,
    selected_artifacts: tuple[SelectedSavedArtifact, ...] = (),
) -> tuple[AssessedArtifact | None, StageReport]:
    proposal, issues = parse_assessment(raw)
    if proposal is None or issues:
        return None, StageReport(valid=False, issues=issues)
    target_ref, target_payload, verification_ref, verification_payload = (
        assessment_inputs(
            stage,
            artifacts,
            selected_artifacts,
        )
    )
    issues = validate_assessment_citations(
        proposal,
        artifact_payload=target_payload,
        verification_payload=verification_payload,
    )
    if issues:
        return None, StageReport(valid=False, issues=issues)
    return AssessedArtifact(
        target=target_ref,
        verification=verification_ref,
        assessment=proposal,
    ), StageReport(valid=True)


async def _evaluate_partial(
    raw: str,
    stage: PromptStage,
    inputs: ModellingInput,
    discovered: tuple[SourceDocument, ...] = (),
    *,
    bounded_executor: BoundedExecutor,
) -> tuple[TBoxProposal | ABoxProposal | SHACLProposal | None, StageReport]:
    parsers = {"tbox": parse_tbox, "abox": parse_abox, "shacl": parse_shacl}
    proposal, issues = parsers[stage.parser](raw)
    if proposal is None or issues:
        return proposal, StageReport(valid=False, issues=issues)
    report = await asyncio.to_thread(
        check_artifact,
        proposal,
        base=inputs.target.base,
        sources=evidence_sources(inputs, discovered),
        shape_modules=inputs.target.shape_modules,
        edit=inputs.target.edit,
        evidence_requirements=inputs.instruction.evidence,
        bounded_executor=bounded_executor,
    )
    return proposal, report


async def _evaluate_model(
    raw: str,
    stage: PromptStage,
    inputs: ModellingInput,
    artifacts: StageArtifacts,
    discovered: tuple[SourceDocument, ...] = (),
    *,
    bounded_executor: BoundedExecutor,
) -> tuple[ModelProposal | None, StageReport, CandidateCheck | None]:
    if {"tbox", "abox", "shacl"} <= stage.inputs.keys():
        completion, issues = parse_model_completion(raw)
        if completion is None or issues:
            return None, StageReport(valid=False, issues=issues), None
        tbox, abox, shacl = (
            artifacts[stage.inputs[port]] for port in ("tbox", "abox", "shacl")
        )
        if not (
            isinstance(tbox, TBoxProposal)
            and isinstance(abox, ABoxProposal)
            and isinstance(shacl, SHACLProposal)
        ):
            raise IntegrityViolation(
                "model component bindings have unexpected proposal types"
            )
        model = compose_model_proposal(completion, tbox=tbox, abox=abox, shacl=shacl)
    else:
        parsed_model, issues = parse_model(raw)
        if parsed_model is None or issues:
            return parsed_model, StageReport(valid=False, issues=issues), None
        model = parsed_model
    bound_plan = bound_proposal(
        inputs.reuse.selected_artifacts, stage.inputs["plan"], artifacts
    )
    if not isinstance(bound_plan, PlanProposal):
        raise IntegrityViolation("model stage cannot run without a parsed plan")
    candidate = await asyncio.to_thread(
        check_candidate,
        bound_plan,
        model,
        base=inputs.target.base,
        sources=evidence_sources(inputs, discovered),
        target_module_id=inputs.target.target_module_id,
        shape_modules=inputs.target.shape_modules,
        edit=inputs.target.edit,
        evidence_requirements=inputs.instruction.evidence,
        bounded_executor=bounded_executor,
    )
    return model, candidate.report, candidate


async def evaluate_provider(
    raw: str,
    stage: PromptStage,
    inputs: ModellingInput,
    artifacts: StageArtifacts,
    discovered: tuple[SourceDocument, ...] = (),
    *,
    bounded_executor: BoundedExecutor,
) -> tuple[StageProposal | None, StageReport, CandidateCheck | None]:
    """Parse one provider response and check only the contract for that stage."""
    if stage.parser == "cq":
        cq_proposal, issues = parse_cqs(raw)
        return cq_proposal, StageReport(valid=not issues, issues=issues), None
    if stage.parser == "plan":
        plan_proposal, issues = parse_plan(raw)
        selected = artifacts.get(stage.inputs["cqs"]) if "cqs" in stage.inputs else None
        if (
            plan_proposal is not None
            and isinstance(selected, CQProposal)
            and plan_proposal.questions != selected.questions
        ):
            issues = (
                *issues,
                Issue(
                    code="cq_questions_changed",
                    location="questions",
                    message="plan must preserve the bound CQ questions exactly; revise them in a CQ stage",
                ),
            )
        return plan_proposal, StageReport(valid=not issues, issues=issues), None
    if stage.parser in {"tbox", "abox", "shacl"}:
        partial, report = await _evaluate_partial(
            raw, stage, inputs, discovered, bounded_executor=bounded_executor
        )
        return partial, report, None
    if stage.parser == "ai_review":
        assessment, report = _evaluate_assessment(
            raw, stage, artifacts, inputs.reuse.selected_artifacts
        )
        return assessment, report, None
    if stage.parser == "model":
        return await _evaluate_model(
            raw, stage, inputs, artifacts, discovered, bounded_executor=bounded_executor
        )
    raise IntegrityViolation(f"unsupported provider stage: {stage.parser}")
