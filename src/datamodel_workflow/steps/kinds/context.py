"""Small frozen context contracts shared by preparation and step kinds."""

from datamodel_workflow.core.models import FrozenModel
from pydantic import Field
from typing import Literal
from datamodel_workflow.annotation.guidelines import (
    GuidelinesContext as GuidelinesContext,
)
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.datamodel.design.checking import DraftEditScope
from datamodel_workflow.datamodel.validation.models import RdfInput, ValidationInput
from datamodel_workflow.datamodel.design.checking import EvidenceRequirements
from datamodel_workflow.corpus.mapping import MappingRecipe
from datamodel_workflow.knowledge.examples import AcceptedExampleGroup
from datamodel_workflow.knowledge.selection import ResolvedOntologyPart
from datamodel_workflow.knowledge.config import KnowledgeConfig
from datamodel_workflow.corpus.config import CorpusSearchPolicy
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.steps.models import HumanInput, StepResult


class SourcesContext(FrozenModel):
    documents: tuple[SourceDocument, ...]
    materials: tuple[SourceDocument, ...] = ()
    header_text: str = ""
    subentry_texts: tuple[str, ...] = ()


class OntologyContext(FrozenModel):
    base: ValidationInput
    edit: DraftEditScope
    target_module_id: str
    shape_modules: tuple[RdfInput, ...] = ()
    text: str = ""
    knowledge_config: KnowledgeConfig | None = None
    knowledge_mode: Literal["full", "ranked"] = "full"
    corpus_search_policy: CorpusSearchPolicy | None = None
    tool_context_budget: int | None = Field(default=None, ge=1)
    parts: dict[str, ResolvedOntologyPart] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )


class InstructionContext(FrozenModel):
    intent: str
    correction: str | None = None
    previous_results: dict[str, StepResult] = Field(default_factory=dict)
    previous_reports: dict[str, StageReport] = Field(default_factory=dict)
    previous_decisions: tuple[HumanInput, ...] = ()


class ExamplesContext(FrozenModel):
    groups: tuple[AcceptedExampleGroup, ...] = ()


CONTEXT_SCHEMAS: dict[str, type] = {
    "sources": SourcesContext,
    "guidelines": GuidelinesContext,
    "ontology": OntologyContext,
    "policy": EvidenceRequirements,
    "mapping": MappingRecipe,
    "instruction": InstructionContext,
    "examples": ExamplesContext,
}
