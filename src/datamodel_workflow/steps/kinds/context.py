"""Small frozen context contracts shared by preparation and step kinds."""

from datamodel_workflow.core.models import FrozenModel
from pydantic import Field
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.ontology_design.checking import DraftEditScope
from datamodel_workflow.validation.models import RdfInput, ValidationInput
from datamodel_workflow.ontology_design.checking import EvidenceRequirements
from datamodel_workflow.corpus.mapping import MappingRecipe
from datamodel_workflow.knowledge.examples import AcceptedExampleGroup
from datamodel_workflow.knowledge.config import KnowledgeConfig
from datamodel_workflow.corpus.config import CorpusSearchPolicy


class SourcesContext(FrozenModel):
    documents: tuple[SourceDocument, ...]
    materials: tuple[SourceDocument, ...] = ()
    header_text: str = ""
    subentry_texts: tuple[str, ...] = ()


class GuidelinesContext(FrozenModel):
    allowed_labels: tuple[str, ...] = ()
    category_names: tuple[str, ...] = ()
    text: str = ""


class OntologyContext(FrozenModel):
    base: ValidationInput
    edit: DraftEditScope
    target_module_id: str
    shape_modules: tuple[RdfInput, ...] = ()
    text: str = ""
    knowledge_config: KnowledgeConfig | None = None
    corpus_search_policy: CorpusSearchPolicy | None = None
    tool_context_budget: int | None = Field(default=None, ge=1)


class InstructionContext(FrozenModel):
    intent: str
    correction: str | None = None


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
