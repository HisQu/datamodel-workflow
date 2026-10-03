"""Computed verification reuses draft composition or the frozen extraction checker."""

from dataclasses import replace
from typing import Literal
from pydantic import BaseModel
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.reports import Issue, StageReport
from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.datamodel.design.artifacts import (
    TBoxProposal,
    ABoxProposal,
    SHACLProposal,
)
from datamodel_workflow.datamodel.design.verification import (
    verify_abox,
    VerificationBindings,
)
from datamodel_workflow.extraction.models import ExtractionProposal
from datamodel_workflow.extraction.release import AUTHORITY_KINDS
from datamodel_workflow.datamodel.validation.checker import run_check
from datamodel_workflow.datamodel.validation.models import DatasetCheckReport, RdfInput
from datamodel_workflow.datamodel.validation.check_outcome import (
    CheckEvidence,
    CheckOutcome,
)
from datamodel_workflow.steps.registry import InputPort, ResultCodec, StepSpec
from datamodel_workflow.steps.models import StepFrame
from datamodel_workflow.steps.kinds.common import ontology
from datamodel_workflow.steps.kinds.extract import model_contract


class VerificationResult(FrozenModel):
    status: Literal["passed", "failed", "unassessed"]
    tbox: ArtifactRef
    abox: ArtifactRef
    shacl: ArtifactRef
    contract_report: DatasetCheckReport


async def produce(frame: StepFrame) -> BaseModel:
    abox_result = frame.inputs["abox"]
    if abox_result.reference.kind == "extraction":
        if frame.inputs["tbox"].reference != frame.inputs[
            "shacl"
        ].reference or frame.inputs["tbox"].reference.kind not in (
            "model",
            *AUTHORITY_KINDS,
        ):
            raise InvalidRequest(
                "extraction verification needs the same exact model for TBox and shapes",
                code="pipeline.verification_model",
            )
        abox = frame.value("abox", ExtractionProposal)
        checked = replace(
            model_contract(frame, "tbox"),
            abox=RdfInput(
                "extracted-record.ttl",
                abox.abox.encode("utf-8"),
                utf8_sha256(abox.abox),
            ),
        )
        report = run_check(
            checked,
            bounded_executor=frame.services.bounded_executor,
            store_selection=frame.services.store_selection,
        )
        status: Literal["passed", "failed", "unassessed"] = (
            "failed" if report.blocking else "passed"
        )
        if not report.blocking and (
            report.shape_syntax.status != "passed" or report.shacl.status != "passed"
        ):
            status = "unassessed"
        return VerificationResult(
            status=status,
            tbox=frame.inputs["tbox"].reference,
            abox=abox_result.reference,
            shacl=frame.inputs["shacl"].reference,
            contract_report=report,
        )
    context = ontology(frame)
    result = verify_abox(
        frame.value("tbox", TBoxProposal),
        frame.value("abox", ABoxProposal),
        frame.value("shacl", SHACLProposal),
        bindings=VerificationBindings(
            tbox_stage_id=frame.inputs["tbox"].reference.producer_id,
            abox_stage_id=abox_result.reference.producer_id,
            shacl_stage_id=frame.inputs["shacl"].reference.producer_id,
            tbox_ref=frame.inputs["tbox"].reference,
            abox_ref=abox_result.reference,
            shacl_ref=frame.inputs["shacl"].reference,
        ),
        base=context.base,
        edit=context.edit,
        shape_modules=context.shape_modules,
        bounded_executor=frame.services.bounded_executor,
        store_selection=frame.services.store_selection,
    )

    return VerificationResult(
        status=result.status,
        tbox=result.tbox,
        abox=result.abox,
        shacl=result.shacl,
        contract_report=result.contract_report,
    )


async def check(value: BaseModel, frame: StepFrame) -> StageReport:
    verification = VerificationResult.model_validate(value)
    passed = (
        verification.status == "passed" and not verification.contract_report.blocking
    )
    passed = (
        passed
        and verification.contract_report.shape_syntax.status == "passed"
        and verification.contract_report.shacl.status == "passed"
    )
    return CheckOutcome(
        check_evidence=CheckEvidence(dataset_report=verification.contract_report),
        valid=passed,
        issues=()
        if passed
        else (
            Issue(
                code="pipeline.verification_not_passed",
                location="status",
                message="failed or unassessed verification cannot pass technical validation",
            ),
        ),
    )


SPEC = StepSpec(
    "verify_abox",
    "computed",
    {
        "tbox": InputPort(("tbox", "model", *AUTHORITY_KINDS), True),
        "abox": InputPort(("abox", "extraction"), True),
        "shacl": InputPort(("shacl", "model", *AUTHORITY_KINDS), True),
    },
    ("ontology",),
    ResultCodec("verification", VerificationResult, "urn:dmw:Verification"),
    check,
    produce=produce,
)
