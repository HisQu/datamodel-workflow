"""Owned TBox proposals reuse the existing bounded patch checker."""

from pydantic import BaseModel
from datamodel_workflow.core.reports import Issue, StageReport
from datamodel_workflow.datamodel.design.artifacts import TBoxProposal, parse_tbox
from datamodel_workflow.datamodel.design.artifact_checks import check_tbox
from datamodel_workflow.steps.registry import InputPort, ResultCodec, StepSpec
from datamodel_workflow.steps.models import StepFrame
from datamodel_workflow.steps.kinds.common import ontology


def parse(raw: str, frame: StepFrame) -> tuple[BaseModel | None, tuple[Issue, ...]]:
    return parse_tbox(raw)


async def check(value: BaseModel, frame: StepFrame) -> StageReport:
    context = ontology(frame)
    return check_tbox(
        TBoxProposal.model_validate(value),
        base=context.base,
        target_module_path=context.edit.target_module_path,
        owned_namespaces=context.edit.owned_namespaces,
        schema_term_mode=context.edit.schema_term_mode or "extend_owned",
        bounded_executor=frame.services.bounded_executor,
    )


SPEC = StepSpec(
    "tbox",
    "ai",
    {"plan": InputPort(("plan",)), "prior_model": InputPort(("model",))},
    ("sources", "ontology", "policy", "instruction", "examples", "guidelines"),
    ResultCodec("tbox", TBoxProposal, "urn:dmw:TBox"),
    check,
    parse=parse,
)
