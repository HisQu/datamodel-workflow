"""Shared checks and typed access, without workflow preparation or dispatch."""

from pydantic import BaseModel
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.datamodel.design.checking import EvidenceRequirements
from datamodel_workflow.corpus.sources import merge_evidence_sources
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.steps.models import StepFrame
from datamodel_workflow.steps.kinds.context import OntologyContext, SourcesContext


async def valid(value: BaseModel, frame: StepFrame) -> StageReport:
    return StageReport(valid=True)


def ontology(frame: StepFrame) -> OntologyContext:
    return frame.frozen("ontology", OntologyContext)


def sources(frame: StepFrame) -> SourcesContext:
    return frame.frozen("sources", SourcesContext)


def evidence_sources(frame: StepFrame) -> tuple[SourceDocument, ...]:
    context = sources(frame)
    return merge_evidence_sources(context.documents, context.materials)


def policy(frame: StepFrame) -> EvidenceRequirements:
    return frame.frozen("policy", EvidenceRequirements)
