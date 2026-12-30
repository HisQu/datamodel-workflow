"""A project's content: item kinds, contents and edits, change-set views and diffs, ontology terms
and RDF terms (public, Q-132)."""

from dmw.content.domain.item_values import ITEM_NAME_MAXIMUM_LENGTH, fitted_name
from dmw.content.domain.project_items import (
    ChangeSetDiff,
    ChangeSetView,
    CheckRun,
    CheckRunId,
    CompetencyQuestionVersion,
    DerivationRuleVersion,
    FewShotExampleVersion,
    FieldDiff,
    ItemDiff,
    ListedTripleDiff,
    NothingToChange,
    ProcessItemVersion,
    ProjectItemEntry,
    ProjectItemListing,
    ProjectItemVersion,
    RdfItemVersion,
)
from dmw.content.ontology.class_expressions import (
    ClassAxiom,
    ClassDefinition,
    ClassExpression,
    DefinitionChange,
    ExpressionKind,
)
from dmw.content.ontology.model_graph import (
    ModelGraph,
    ModuleGraph,
    OntologyHeader,
    OntologyTerm,
    TermLabel,
    model_graph,
)
from dmw.content.ontology.reads import SliceContent, SliceWalk
from dmw.content.ontology.schema_graph import Direction, Edge, Relation
from dmw.content.ontology.slice.model import (
    AnnotationEvidence,
    ExampleEvidence,
    SelectedSlice,
    SliceRequest,
)
from dmw.content.ontology.slice.surfaces import TextUnit
from dmw.content.ontology.term_details import (
    RestrictionConstraint,
    TermDetails,
    TermRestriction,
    TermStatement,
)
from dmw.content.ontology.term_lookup import MatchedField, TermHit
from dmw.content.ontology_releases.release_documents import ReleaseRecord
from dmw.content.ontology_releases.release_files import (
    PUBLICATION_TARGET_ROLE,
    PUBLICATION_TARGET_SCHEMA,
    PublicationTarget,
    ReleaseArtefact,
    ReleaseFile,
)
from dmw.content.ontology_releases.release_header import ReleaseHeader
from dmw.content.process.artifacts import AnnotationSetFit, annotation_set_basis
from dmw.content.process.declarations.item_references import picked_annotation_set
from dmw.content.process.graph.outcome_triples import CHECK_OUTCOMES
from dmw.content.process.lifecycle import ItemLifecycle
from dmw.content.process.staged_change_sets import StagedChangeSetValue, output_value_problems
from dmw.content.process.vocabulary_types import ClassParents, ancestors, class_parents
from dmw.content.project.edit_bodies import (
    CarriedCopyBody,
    CarryCopiesBody,
    ChangeSetEditBody,
    CreateItemBody,
    DeriveItemBody,
    ItemEditBody,
    PatchRdfItemBody,
    RemoveItemBody,
    ReplaceItemBody,
)
from dmw.content.project.edit_operations import (
    CarriedCopy,
    CarryCopies,
    CreateItem,
    DeriveItem,
    ItemEdit,
    PatchRdfItem,
    ProjectEdit,
    RemoveItem,
    ReplaceItem,
    SaveIntent,
)
from dmw.content.project.item_contents import (
    AtLeastOneSolutionExpectedResult,
    BooleanExpectedResult,
    CheckedGraph,
    CompetencyQuestionContent,
    DerivationRuleContent,
    ExpectedViolation,
    FewShotExampleContent,
    ItemContent,
    OntologyModuleContent,
    ShapesContent,
    SolutionsExpectedResult,
)
from dmw.content.project.item_files import ItemFile, read_item_file
from dmw.content.project.item_kinds import (
    CURATABLE_ITEM_KINDS,
    ITEM_KIND_LAYOUTS,
    ItemLocation,
    ProjectItemKind,
)
from dmw.content.project.question_folds import QuestionFold
from dmw.content.project.rdf_item_files import RdfItemCodec, RdfItemLimits
from dmw.content.rdf.canonical_graphs import CanonicalGraph, canonical_graph
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.rdf.terms import SKOS_NAMESPACE, BlankNode, RdfTriple, n_triples_line
from dmw.content.rdf.terms import Iri as RdfIri
from dmw.content.rdf.terms import Literal as RdfLiteral
from dmw.content.services.change_sets.check_runs import ProcessChecks
from dmw.content.services.change_sets.head_checks import CheckStart, requested_run
from dmw.content.services.project.example_eligibility import AnnotationSetChoice
from dmw.content.services.project.ontology_releases import PreparedRelease
from dmw.content.term_alignment.upstream_proposals import PreparedUpstreamChange

__all__ = [
    "CHECK_OUTCOMES",
    "CURATABLE_ITEM_KINDS",
    "ITEM_KIND_LAYOUTS",
    "ITEM_NAME_MAXIMUM_LENGTH",
    "PUBLICATION_TARGET_ROLE",
    "PUBLICATION_TARGET_SCHEMA",
    "SKOS_NAMESPACE",
    "AnnotationEvidence",
    "AnnotationSetChoice",
    "AnnotationSetFit",
    "AtLeastOneSolutionExpectedResult",
    "BlankNode",
    "BooleanExpectedResult",
    "CanonicalGraph",
    "CarriedCopy",
    "CarriedCopyBody",
    "CarryCopies",
    "CarryCopiesBody",
    "ChangeSetDiff",
    "ChangeSetEditBody",
    "ChangeSetView",
    "CheckRun",
    "CheckRunId",
    "CheckStart",
    "CheckedGraph",
    "ClassAxiom",
    "ClassDefinition",
    "ClassExpression",
    "ClassParents",
    "CompetencyQuestionContent",
    "CompetencyQuestionVersion",
    "CreateItem",
    "CreateItemBody",
    "DefinitionChange",
    "DerivationRuleContent",
    "DerivationRuleVersion",
    "DeriveItem",
    "DeriveItemBody",
    "Direction",
    "Edge",
    "ExampleEvidence",
    "ExpectedViolation",
    "ExpressionKind",
    "FewShotExampleContent",
    "FewShotExampleVersion",
    "FieldDiff",
    "ItemContent",
    "ItemDiff",
    "ItemEdit",
    "ItemEditBody",
    "ItemFile",
    "ItemLifecycle",
    "ItemLocation",
    "ListedTripleDiff",
    "MatchedField",
    "ModelGraph",
    "ModuleGraph",
    "NothingToChange",
    "OntologyHeader",
    "OntologyModuleContent",
    "OntologyTerm",
    "OxigraphRdfSyntax",
    "PatchRdfItem",
    "PatchRdfItemBody",
    "PreparedRelease",
    "PreparedUpstreamChange",
    "ProcessChecks",
    "ProcessItemVersion",
    "ProjectEdit",
    "ProjectItemEntry",
    "ProjectItemKind",
    "ProjectItemListing",
    "ProjectItemVersion",
    "PublicationTarget",
    "QuestionFold",
    "RdfIri",
    "RdfItemCodec",
    "RdfItemLimits",
    "RdfItemVersion",
    "RdfLiteral",
    "RdfTriple",
    "Relation",
    "ReleaseArtefact",
    "ReleaseFile",
    "ReleaseHeader",
    "ReleaseRecord",
    "RemoveItem",
    "RemoveItemBody",
    "ReplaceItem",
    "ReplaceItemBody",
    "RestrictionConstraint",
    "SaveIntent",
    "SelectedSlice",
    "ShapesContent",
    "SliceContent",
    "SliceRequest",
    "SliceWalk",
    "SolutionsExpectedResult",
    "StagedChangeSetValue",
    "TermDetails",
    "TermHit",
    "TermLabel",
    "TermRestriction",
    "TermStatement",
    "TextUnit",
    "ancestors",
    "annotation_set_basis",
    "canonical_graph",
    "class_parents",
    "fitted_name",
    "model_graph",
    "n_triples_line",
    "output_value_problems",
    "picked_annotation_set",
    "read_item_file",
    "requested_run",
]
