"""Declarative mapping is a computed extraction with the same result checker."""

from pydantic import BaseModel
from datamodel_workflow.corpus.mapping import MappingRecipe
from datamodel_workflow.steps.mapping import map_source
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.steps.registry import InputPort, StepSpec
from datamodel_workflow.steps.models import StepFrame
from datamodel_workflow.steps.kinds.common import sources
from datamodel_workflow.steps.kinds.extract import SPEC as EXTRACTION, check


async def produce(frame: StepFrame) -> BaseModel:
    documents = sources(frame).documents
    if len(documents) != 1:
        raise InvalidRequest(
            "mapping requires exactly one source", code="pipeline.map_source"
        )
    return map_source(frame.frozen("mapping", MappingRecipe), documents[0])


SPEC = StepSpec(
    "map",
    "computed",
    {"model": InputPort(EXTRACTION.inputs["model"].types)},
    ("sources", "ontology", "policy", "mapping"),
    EXTRACTION.output,
    check,
    produce=produce,
    execution_policy=EXTRACTION.execution_policy,
)
