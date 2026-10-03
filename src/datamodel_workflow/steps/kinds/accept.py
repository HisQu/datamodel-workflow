"""Acceptance delegates to the sole persistence policy after a passing result check."""

from pydantic import BaseModel
from datamodel_workflow.projects.permissions import Permission
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.steps.registry import InputPort, ResultCodec, StepSpec
from datamodel_workflow.steps.models import StepFrame
from datamodel_workflow.steps.kinds.human import (
    AcceptedRecord,
    Decision,
    RESULT_TYPES,
    human,
)
from datamodel_workflow.steps.kinds.verify_abox import (
    VerificationResult,
    check as check_verification,
)


async def produce(frame: StepFrame) -> BaseModel:
    request = human(frame)
    target = frame.inputs["target"]
    review = frame.inputs.get("review")
    if review is not None:
        decision = frame.value("review", Decision)
        if decision.target != target.reference or decision.decision != "accept":
            raise InvalidRequest(
                "acceptance requires review of this exact result",
                code="pipeline.accept_review",
            )
    if not target.report.valid:
        raise InvalidRequest(
            "cannot accept an invalid result", code="pipeline.accept_invalid"
        )
    if "verification" in frame.inputs:
        verification = frame.value("verification", VerificationResult)
        if (
            not (await check_verification(verification, frame)).valid
            or verification.abox != target.reference
        ):
            raise InvalidRequest(
                "acceptance requires passing verification of this result",
                code="pipeline.accept_verification",
            )
    if frame.services.accept is None:
        raise IntegrityViolation("acceptance requires the result policy service")
    operation = request.payload.get("operation_id")
    if not isinstance(operation, str) or not operation.strip():
        raise InvalidRequest(
            "acceptance needs an operation ID", code="pipeline.accept_operation"
        )
    accepted = await frame.services.accept(target, request.actor_id, operation)
    return AcceptedRecord.model_validate_json(accepted.model_dump_json())


async def check(value: BaseModel, frame: StepFrame) -> StageReport:
    accepted = AcceptedRecord.model_validate(value)
    request = human(frame)
    return StageReport(
        valid=(
            accepted.target == frame.inputs["target"].reference
            and accepted.actor_id == request.actor_id
            and accepted.operation_id == request.payload.get("operation_id")
        )
    )


SPEC = StepSpec(
    "accept",
    "human",
    {
        "target": InputPort(RESULT_TYPES, True),
        "review": InputPort(("decision",)),
        "verification": InputPort(("verification",)),
    },
    (),
    ResultCodec("accepted", AcceptedRecord, "urn:dmw:AcceptedRecord"),
    check,
    produce=produce,
    task_permission=Permission.RESULT_ACCEPT,
    terminal=True,
    accepts_automatically=True,
)
