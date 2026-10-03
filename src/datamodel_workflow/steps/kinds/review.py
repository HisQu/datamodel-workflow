"""Human review records a decision without accepting the target."""

from pydantic import BaseModel
from datamodel_workflow.projects.permissions import Permission
from datamodel_workflow.steps.registry import InputPort, ResultCodec, StepSpec
from datamodel_workflow.steps.models import StepFrame
from datamodel_workflow.steps.kinds.common import valid
from datamodel_workflow.steps.kinds.human import (
    Decision,
    RESULT_TYPES,
    human,
    parse_human_payload,
)


async def produce(frame: StepFrame) -> BaseModel:
    request = human(frame)
    return parse_human_payload(
        frame,
        Decision,
        fields={
            "target": frame.inputs["target"].reference.model_dump(mode="json"),
            "actor_id": request.actor_id,
            "reason": request.reason,
        },
    )


SPEC = StepSpec(
    "review",
    "human",
    {"target": InputPort(RESULT_TYPES, True)},
    (),
    ResultCodec("decision", Decision, "urn:dmw:Decision"),
    valid,
    produce=produce,
    task_permission=Permission.RESULT_REVIEW,
    terminal=True,
)
