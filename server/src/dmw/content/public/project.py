"""A project's content: item kinds, contents and edits, change-set views and diffs, ontology terms
and RDF terms (public, Q-132)."""

from dmw.content.domain.item_values import ITEM_NAME_MAXIMUM_LENGTH, fitted_name
from dmw.content.domain.project_items import (
    ChangeSetDiff,
    ChangeSetView,
    CheckRun,
    CheckRunId,
    CompetencyQuestionVersion,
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
from dmw.content.ontology.model_graph import OntologyTerm, TermLabel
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
    RestrictionAxiom,
    RestrictionConstraint,
    TermDetails,
    TermRestriction,
    TermStatement,
)
from dmw.content.ontology_releases.release_documents import ReleaseRecord
from dmw.content.ontology_releases.release_files import (
    PUBLICATION_TARGET_ROLE,
    PUBLICATION_TARGET_SCHEMA,
    PublicationTarget,
    ReleaseArtefact,
    ReleaseFile,
)
from dmw.content.ontology_releases.release_header import ReleaseHeader
from dmw.content.process.artifacts import annotation_set_basis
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
)
from dmw.content.project.item_contents import (
    AtLeastOneSolutionExpectedResult,
    BooleanExpectedResult,
    CheckedGraph,
    CompetencyQuestionContent,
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
from dmw.content.rdf.terms import BlankNode, RdfTriple
from dmw.content.rdf.terms import Literal as RdfLiteral
from dmw.content.services.project.ontology_releases import PreparedRelease

__all__ = [
    "CURATABLE_ITEM_KINDS",
    "ITEM_KIND_LAYOUTS",
    "ITEM_NAME_MAXIMUM_LENGTH",
    "PUBLICATION_TARGET_ROLE",
    "PUBLICATION_TARGET_SCHEMA",
    "AnnotationEvidence",
    "AtLeastOneSolutionExpectedResult",
    "BlankNode",
    "BooleanExpectedResult",
    "CarriedCopy",
    "CarryCopies",
    "ChangeSetDiff",
    "ChangeSetView",
    "CheckRun",
    "CheckRunId",
    "CheckedGraph",
    "CompetencyQuestionContent",
    "CompetencyQuestionVersion",
    "CreateItem",
    "DeriveItem",
    "Direction",
    "Edge",
    "ExampleEvidence",
    "ExpectedViolation",
    "FewShotExampleContent",
    "FewShotExampleVersion",
    "FieldDiff",
    "ItemContent",
    "ItemDiff",
    "ItemEdit",
    "ItemFile",
    "ItemLocation",
    "ListedTripleDiff",
    "NothingToChange",
    "OntologyModuleContent",
    "OntologyTerm",
    "PatchRdfItem",
    "PreparedRelease",
    "ProcessItemVersion",
    "ProjectEdit",
    "ProjectItemEntry",
    "ProjectItemKind",
    "ProjectItemListing",
    "ProjectItemVersion",
    "PublicationTarget",
    "RdfItemVersion",
    "RdfLiteral",
    "RdfTriple",
    "Relation",
    "ReleaseArtefact",
    "ReleaseFile",
    "ReleaseHeader",
    "ReleaseRecord",
    "RemoveItem",
    "ReplaceItem",
    "RestrictionAxiom",
    "RestrictionConstraint",
    "SelectedSlice",
    "ShapesContent",
    "SliceContent",
    "SliceRequest",
    "SliceWalk",
    "SolutionsExpectedResult",
    "TermDetails",
    "TermLabel",
    "TermRestriction",
    "TermStatement",
    "TextUnit",
    "annotation_set_basis",
    "fitted_name",
    "read_item_file",
]
