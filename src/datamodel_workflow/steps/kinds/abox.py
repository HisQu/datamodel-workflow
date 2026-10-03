"""Exact ABox evidence uses the shared source and interpretation checks."""

from pydantic import BaseModel
from datamodel_workflow.core.reports import Issue, StageReport
from datamodel_workflow.datamodel.design.artifacts import ABoxProposal, parse_abox
from datamodel_workflow.datamodel.design.artifact_checks import check_abox
from datamodel_workflow.steps.registry import InputPort, ResultCodec, StepSpec
from datamodel_workflow.steps.models import StepFrame
from datamodel_workflow.steps.kinds.common import ontology, evidence_sources, policy


def parse(raw: str, frame: StepFrame) -> tuple[BaseModel | None, tuple[Issue, ...]]:
    return parse_abox(raw)


async def check(value: BaseModel, frame: StepFrame) -> StageReport:
    evidence = policy(frame)
    return check_abox(
        ABoxProposal.model_validate(value),
        base=ontology(frame).base,
        sources=evidence_sources(frame),
        interpretation_allowed=evidence.interpretation_allowed,
        required_assertions=evidence.required_assertions,
        bounded_executor=frame.services.bounded_executor,
    )


SPEC = StepSpec(
    "abox",
    "ai",
    {
        "plan": InputPort(("plan",)),
        "tbox": InputPort(("tbox",)),
        "prior_model": InputPort(("model",)),
    },
    ("sources", "ontology", "policy", "instruction", "examples", "guidelines"),
    ResultCodec("abox", ABoxProposal, "urn:dmw:ABox"),
    check,
    parse=parse,
)
