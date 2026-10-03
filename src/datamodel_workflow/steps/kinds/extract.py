"""Extraction checks exact source evidence against the frozen model contract."""

from dataclasses import replace
from pydantic import BaseModel
from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.reports import Issue, StageReport
from datamodel_workflow.extraction.models import ExtractionProposal
from datamodel_workflow.extraction.release import ExtractionRelease, verify_release
from datamodel_workflow.datamodel.design.candidate import candidate_artifacts
from datamodel_workflow.datamodel.design.model_checks import (
    CandidateSourceTree,
    candidate_validation_input,
    current_cqs_for_proposed_abox,
)
from datamodel_workflow.datamodel.design.proposals import ModelProposal
from datamodel_workflow.extraction.precheck import precheck_proposal
from datamodel_workflow.datamodel.design.proposals import parse_proposal
from datamodel_workflow.datamodel.design.checks import contract_issues
from datamodel_workflow.datamodel.validation.checker import run_check
from datamodel_workflow.datamodel.validation.models import RdfInput, ValidationInput
from datamodel_workflow.datamodel.validation.check_outcome import (
    CheckEvidence,
    CheckOutcome,
)
from datamodel_workflow.steps.registry import InputPort, ResultCodec, StepSpec
from datamodel_workflow.steps.models import StepFrame
from datamodel_workflow.steps.kinds.common import (
    ontology,
    sources,
    evidence_sources,
    policy,
)


def parse(raw: str, frame: StepFrame) -> tuple[BaseModel | None, tuple[Issue, ...]]:
    return parse_proposal(raw, "extract", ExtractionProposal)


def model_contract(frame: StepFrame, port: str = "model") -> ValidationInput:
    """Use the bound authority's exact bytes, never an unrelated context model."""
    if frame.inputs[port].reference.kind == "release":
        release = frame.value(port, ExtractionRelease)
        verify_release(release)
        return release.candidate.contract
    context = ontology(frame)
    base = context.base
    artifacts = frame.services.bounded_executor(
        candidate_artifacts,
        (frame.value(port, ModelProposal),),
        seconds=base.policy.max_seconds,
        label="bound extraction model",
        kwargs={
            "base_modules": base.modules,
            "target_module_path": context.edit.target_module_path,
            "owned_namespaces": context.edit.owned_namespaces,
            "shape_modules": context.shape_modules,
            "target_shapes_path": context.edit.target_shapes_path,
            "schema_term_mode": context.edit.schema_term_mode or "extend_owned",
            "max_triples": base.policy.max_triples,
        },
    )
    owned: tuple[str, ...] = (context.edit.target_module_path,)
    if context.edit.target_shapes_path is not None:
        owned += (context.edit.target_shapes_path,)
    return candidate_validation_input(
        base,
        CandidateSourceTree(
            artifacts.modules, artifacts.shape_modules, base.cq_catalogues, owned
        ),
        abox=base.abox,
        shapes=artifacts.shapes,
        cqs=current_cqs_for_proposed_abox(base),
        shapes_origin="draft-extraction",
    )


async def check(value: BaseModel, frame: StepFrame) -> StageReport:
    proposal = ExtractionProposal.model_validate(value)
    base = model_contract(frame) if "model" in frame.inputs else ontology(frame).base
    documents = sources(frame).documents
    if len(documents) != 1:
        return StageReport(
            valid=False,
            issues=(
                Issue(
                    code="pipeline.extract_source",
                    location="sources",
                    message="extraction requires exactly one source",
                ),
            ),
        )
    issues = list(
        frame.services.bounded_executor(
            precheck_proposal,
            (proposal, documents[0], base.modules, base.policy.max_triples),
            seconds=base.policy.max_seconds,
            label="extraction source evidence",
            kwargs={
                "additional_sources": tuple(
                    source
                    for source in evidence_sources(frame)
                    if source.document != documents[0].document
                )
            },
        )
    )
    if not policy(frame).interpretation_allowed and any(
        item.basis == "interpretation" for item in proposal.evidence
    ):
        issues.append(
            Issue(
                code="interpretation_disabled",
                location="evidence",
                message="this run permits only explicit source evidence",
            )
        )
    report = None
    if not issues:
        checked = replace(
            base,
            abox=RdfInput(
                "extracted-record.ttl",
                proposal.abox.encode("utf-8"),
                utf8_sha256(proposal.abox),
            ),
        )
        report = run_check(
            checked,
            bounded_executor=frame.services.bounded_executor,
            store_selection=frame.services.store_selection,
        )
        issues.extend(contract_issues(report))
        if report.shape_syntax.status != "passed" or report.shacl.status != "passed":
            issues.append(
                Issue(
                    code="pipeline.extraction_unassessed",
                    location="shacl",
                    message="extraction requires assessed shape syntax and SHACL checks",
                )
            )
    return CheckOutcome(
        valid=not issues,
        issues=tuple(issues),
        check_evidence=CheckEvidence(
            dataset_report=report,
            interpretation_present=any(
                item.basis == "interpretation" for item in proposal.evidence
            ),
        ),
    )


SPEC = StepSpec(
    "extract",
    "ai",
    {"model": InputPort(("model", "release"), True)},
    ("sources", "ontology", "policy", "instruction", "examples", "guidelines"),
    ResultCodec("extraction", ExtractionProposal, "urn:dmw:Extraction"),
    check,
    parse=parse,
    execution_policy="extraction",
)
