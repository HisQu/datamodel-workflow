"""Independent question proposals never imply reviewed expectations."""

from pydantic import BaseModel
from datamodel_workflow.core.reports import Issue
from datamodel_workflow.generation.stages.modelling import CQProposal, parse_cqs
from ..registry import InputPort, ResultCodec, StepFrame, StepSpec
from .common import valid


def parse(raw: str, frame: StepFrame) -> tuple[BaseModel | None, tuple[Issue, ...]]:
    return parse_cqs(raw)


SPEC = StepSpec(
    "cq",
    "ai",
    {"cqs": InputPort(("cqs",)), "prior_model": InputPort(("model",))},
    ("sources", "ontology", "policy", "instruction", "examples", "guidelines"),
    ResultCodec("cqs", CQProposal, "urn:dmw:CQs"),
    valid,
    parse=parse,
)
