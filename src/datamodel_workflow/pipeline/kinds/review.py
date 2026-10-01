"""Human review records a decision without accepting the target."""

from pydantic import BaseModel
from ..registry import InputPort, ResultCodec, StepFrame, StepSpec
from .common import valid
from .human import Decision, RESULT_TYPES, human, parse_human_payload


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
    terminal=True,
)
