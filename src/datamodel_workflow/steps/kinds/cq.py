"""Independent question proposals never imply reviewed expectations."""

from pydantic import BaseModel
from datamodel_workflow.knowledge.examples import format_cq_example
from datamodel_workflow.core.reports import Issue
from datamodel_workflow.datamodel.design.proposals import CQProposal, parse_cqs
from datamodel_workflow.steps.registry import InputPort, ResultCodec, StepSpec
from datamodel_workflow.steps.models import StepFrame
from datamodel_workflow.steps.kinds.common import valid


def parse(raw: str, frame: StepFrame) -> tuple[BaseModel | None, tuple[Issue, ...]]:
    return parse_cqs(raw)


SPEC = StepSpec(
    "cq",
    "ai",
    {"cqs": InputPort(("cqs",)), "prior_model": InputPort(("model",))},
    ("sources", "ontology", "policy", "instruction", "examples", "guidelines"),
    ResultCodec(
        "cqs",
        CQProposal,
        "urn:dmw:CQs",
        example_formatter=format_cq_example,
    ),
    valid,
    parse=parse,
)
