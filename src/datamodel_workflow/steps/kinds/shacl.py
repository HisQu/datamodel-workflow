"""Shape proposals reuse the existing ownership and syntax checks."""

from pydantic import BaseModel
from datamodel_workflow.core.reports import Issue, StageReport
from datamodel_workflow.datamodel.design.artifacts import SHACLProposal, parse_shacl
from datamodel_workflow.datamodel.design.artifact_checks import check_shacl_proposal
from datamodel_workflow.steps.registry import InputPort, ResultCodec, StepSpec
from datamodel_workflow.steps.models import StepFrame
from datamodel_workflow.steps.kinds.common import ontology


def parse(raw: str, frame: StepFrame) -> tuple[BaseModel | None, tuple[Issue, ...]]:
    return parse_shacl(raw)


async def check(value: BaseModel, frame: StepFrame) -> StageReport:
    context = ontology(frame)
    return check_shacl_proposal(
        SHACLProposal.model_validate(value),
        base=context.base,
        shape_modules=context.shape_modules,
        target_shapes_path=context.edit.target_shapes_path,
        owned_namespaces=context.edit.owned_namespaces,
        bounded_executor=frame.services.bounded_executor,
    )


SPEC = StepSpec(
    "shacl",
    "ai",
    {
        "plan": InputPort(("plan",)),
        "tbox": InputPort(("tbox",)),
        "abox": InputPort(("abox",)),
        "prior_model": InputPort(("model",)),
    },
    ("sources", "ontology", "policy", "instruction", "examples", "guidelines"),
    ResultCodec("shacl", SHACLProposal, "urn:dmw:Shapes"),
    check,
    parse=parse,
)
