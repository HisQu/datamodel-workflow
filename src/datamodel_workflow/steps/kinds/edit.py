"""Edits remain immutable new results and run the result type's own checker."""

from pydantic import BaseModel, ValidationError
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.steps.models import StepResult
from datamodel_workflow.steps.registry import InputPort, ResultCodec, StepSpec
from datamodel_workflow.steps.models import StepFrame
from datamodel_workflow.steps.kinds.human import (
    EditedResult,
    RESULT_TYPES,
    human,
)


async def produce(frame: StepFrame) -> BaseModel:
    request = human(frame)
    if frame.services.result_encode is None:
        raise IntegrityViolation("editing requires the result type encoder")
    try:
        result = frame.services.result_encode(frame.inputs["target"], request.payload)
    except ValidationError:
        raise InvalidRequest(
            "Human action payload does not match its declared result",
            code="pipeline.human_payload",
        ) from None
    return EditedResult(
        target=frame.inputs["target"].reference,
        result=result,
        actor_id=request.actor_id,
        reason=request.reason,
    )


async def check(value: BaseModel, frame: StepFrame) -> StageReport:
    edited = EditedResult.model_validate(value)
    if edited.result.reference.kind != frame.inputs["target"].reference.kind:
        raise IntegrityViolation("an edit cannot change its result type")
    if frame.services.result_check is None:
        raise IntegrityViolation("editing requires the result type checker")
    return await frame.services.result_check(edited.result, frame)


def project(value: BaseModel, frame: StepFrame) -> StepResult:
    return EditedResult.model_validate(value).result


SPEC = StepSpec(
    "edit",
    "human",
    {"target": InputPort(RESULT_TYPES, True)},
    ("sources", "guidelines", "ontology", "policy"),
    ResultCodec("edit", EditedResult, "urn:dmw:EditedResult"),
    check,
    produce=produce,
    output_from="target",
    project=project,
)
