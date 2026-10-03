"""An AI assessment cites actual input content and carries no approval."""

from pydantic import BaseModel
from datamodel_workflow.core.reports import Issue, StageReport
from datamodel_workflow.datamodel.design.assessments import (
    AssessmentProposal,
    parse_assessment,
    validate_assessment_citations,
)
from datamodel_workflow.steps.registry import InputPort, ResultCodec, StepSpec
from datamodel_workflow.steps.models import StepFrame


def parse(raw: str, frame: StepFrame) -> tuple[BaseModel | None, tuple[Issue, ...]]:
    return parse_assessment(raw)


async def check(value: BaseModel, frame: StepFrame) -> StageReport:
    target = frame.inputs["target"]
    verification = frame.inputs.get("verification")
    issues = validate_assessment_citations(
        AssessmentProposal.model_validate(value),
        artifact_payload=dict(target.payload),
        verification_payload=dict(verification.payload) if verification else None,
    )
    return StageReport(valid=not issues, issues=issues)


SPEC = StepSpec(
    "ai_review",
    "ai",
    {
        "target": InputPort(("*",), True),
        "verification": InputPort(("verification",)),
    },
    ("sources", "ontology", "policy", "instruction", "examples", "guidelines"),
    ResultCodec("assessment", AssessmentProposal, "urn:dmw:Assessment"),
    check,
    parse=parse,
)
