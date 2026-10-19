"""Project content (module B). Spec: docs/components/content.md.

Owns everything versioned: corpus, ontology modules, shapes, competency questions, Workflow
and step definitions, prompts, label lists and examples; and the reviews, issues and
comments on them. Reads an item at a version, proposes change sets, diffs, runs checks
and the conflict check, and merges, sends back or scraps a change set.

Built in M1: Git-based versioned collections (one bare repository each), change sets
with all-or-nothing merges, and corpus import with user-defined segmentation. Built in
M2: the project content repository with ontology modules, SHACL shapes and competency
questions in canonical form, the triple-level diff, and checks on change sets through the
kernel's check contract. Built in M3: prompts, label lists, steps and Workflows as
pinned, validated definitions; ontology term and slice reads; full-text corpus search;
version-checked replacements and triple patches. Built in M5 (docs/components/reviews.md):
review decisions and the merge rule, the conflict check, comments and issues, and few-shot
examples.

Imports only the kernel. Other modules and the API use only what this package exports:
build the module with `build_content_module`, then call its services.
"""

from dmw.content.conflicts.item_usage import ItemUsage
from dmw.content.conflicts.model import (
    ConflictCheckId,
    ConflictCheckRun,
    ConflictFinding,
    ConflictLevel,
    FindingItem,
    FindingKind,
    TermChange,
    TermChangeKind,
)
from dmw.content.corpus.import_input import CorpusImportRecord, ImportMode
from dmw.content.corpus.import_planning import CorpusImportRequest
from dmw.content.discussions.model import (
    Comment,
    CommentId,
    Discussion,
    DiscussionSubject,
    Issue,
    IssueEvent,
    IssueId,
    IssueState,
    SubjectKind,
)
from dmw.content.model.change_sets import (
    CHANGE_SET_STATE_MACHINE,
    ChangeSetEvent,
    ChangeSetHistoryEntry,
    ChangeSetMergeFacts,
    ChangeSetOrigin,
    ChangeSetRecord,
    ChangeSetState,
)
from dmw.content.model.collections import (
    CollectionKind,
    CollectionRecord,
    CollectionVersion,
    CorpusImportResult,
)
from dmw.content.model.documents import (
    CorpusDocument,
    CorpusSearchHit,
    CorpusSearchResult,
    DocumentListing,
    DocumentListingEntry,
    DocumentVersion,
    Segment,
    SegmentVersion,
)
from dmw.content.model.project_items import (
    ChangeSetDiff,
    ChangeSetView,
    CheckRun,
    CheckRunId,
    CompetencyQuestionVersion,
    FewShotExampleVersion,
    FieldDiff,
    ItemDiff,
    ListedTripleDiff,
    ProcessItemVersion,
    ProjectItemEntry,
    ProjectItemListing,
    ProjectItemVersion,
    RdfItemVersion,
)
from dmw.content.model.segmentation import SEGMENTATION_FORMAT, SegmentationConfiguration, SplitRule
from dmw.content.ontology.model_graph import OntologyTerm, TermLabel
from dmw.content.ontology.reads import SliceContent
from dmw.content.ontology.term_details import (
    RestrictionAxiom,
    RestrictionConstraint,
    TermDetails,
    TermRestriction,
    TermStatement,
)
from dmw.content.process.catalogue import CatalogueTool, StepCatalogue
from dmw.content.process.definition_files import ProcessContent
from dmw.content.process.definition_values import (
    FloatingItemSelector,
    ItemSelector,
    PinnedItemSelector,
)
from dmw.content.process.label_lists import Label, LabelListContent
from dmw.content.process.prompts import (
    LiteralText,
    Placeholder,
    PromptContent,
    PromptTemplate,
    TemplatePart,
)
from dmw.content.process.selectors import (
    CompetencyQuestionsSelector,
    ExampleInclusion,
    LabelListSelector,
    OntologyTermFilter,
    OntologyTermKind,
    OntologyTermRendering,
    OntologyTermsSelector,
    SegmentTypeScope,
    Selector,
    SelectorKind,
    SubjectRendering,
    SubjectTextSelector,
)
from dmw.content.process.steps import (
    AgentStepDefinition,
    AnnotationsOutput,
    ChangeSetOutput,
    ChoiceResponse,
    CompactionMethod,
    HumanStepDefinition,
    InputSlot,
    InputSource,
    OutputPartName,
    PartKind,
    RequiredCapabilities,
    ReviewOutputResponse,
    SelectorSource,
    SessionMode,
    SessionPolicy,
    StepContent,
    StepDefinition,
    StepLimits,
    TextOutput,
    TextResponse,
    ToolPermissions,
)
from dmw.content.process.workflows import (
    InputBinding,
    SequenceStructure,
    StepStart,
    WorkflowContent,
    WorkflowStep,
)
from dmw.content.project.edit_operations import (
    CreateItem,
    ItemEdit,
    PatchRdfItem,
    RemoveItem,
    ReplaceItem,
)
from dmw.content.project.item_contents import (
    AtLeastOneSolutionExpectedResult,
    BooleanExpectedResult,
    CompetencyQuestionContent,
    FewShotExampleContent,
    ItemContent,
    OntologyModuleContent,
    ShapesContent,
    SolutionsExpectedResult,
)
from dmw.content.project.item_kinds import ItemLocation, ProjectItemKind
from dmw.content.reviews.model import (
    AcknowledgementRequest,
    ItemCoverage,
    MergeAcknowledgement,
    OpenFindings,
    ReviewDecision,
    ReviewDecisionKind,
    ReviewListEntry,
    ReviewListView,
    ReviewSummary,
    ReviewView,
)
from dmw.content.services.change_sets import ChangeSetService
from dmw.content.services.collection_versions import CollectionVersionService, ItemChange
from dmw.content.services.corpora import CorpusOverview, CorpusService, LatestDocumentVersion
from dmw.content.services.discussions import DiscussionService, review_subjects
from dmw.content.services.module import (
    ContentModule,
    build_content_module,
    build_content_module_from_parts,
)
from dmw.content.services.ontology import (
    OntologyModuleSummary,
    OntologyService,
    OntologySlice,
    OntologyTermDetails,
    OntologyTermListing,
    TermSearchResult,
)
from dmw.content.services.process_items import (
    ProcessItemService,
    WorkflowListing,
    WorkflowListingEntry,
)
from dmw.content.services.project_change_sets import ProjectChangeSetService
from dmw.content.services.project_content import ProjectContentService
from dmw.content.services.reviews import CoverageOf, ReviewService
from dmw.content.versioning.ports import (
    CommitDescription,
    FileChangeKind,
    RemoveFile,
    RepositoryPath,
    WriteFile,
)

__all__ = [
    "CHANGE_SET_STATE_MACHINE",
    "SEGMENTATION_FORMAT",
    "AcknowledgementRequest",
    "AgentStepDefinition",
    "AnnotationsOutput",
    "AtLeastOneSolutionExpectedResult",
    "BooleanExpectedResult",
    "CatalogueTool",
    "ChangeSetDiff",
    "ChangeSetEvent",
    "ChangeSetHistoryEntry",
    "ChangeSetMergeFacts",
    "ChangeSetOrigin",
    "ChangeSetOutput",
    "ChangeSetRecord",
    "ChangeSetService",
    "ChangeSetState",
    "ChangeSetView",
    "CheckRun",
    "CheckRunId",
    "ChoiceResponse",
    "CollectionKind",
    "CollectionRecord",
    "CollectionVersion",
    "CollectionVersionService",
    "Comment",
    "CommentId",
    "CommitDescription",
    "CompactionMethod",
    "CompetencyQuestionContent",
    "CompetencyQuestionVersion",
    "CompetencyQuestionsSelector",
    "ConflictCheckId",
    "ConflictCheckRun",
    "ConflictFinding",
    "ConflictLevel",
    "ContentModule",
    "CorpusDocument",
    "CorpusImportRecord",
    "CorpusImportRequest",
    "CorpusImportResult",
    "CorpusOverview",
    "CorpusSearchHit",
    "CorpusSearchResult",
    "CorpusService",
    "CoverageOf",
    "CreateItem",
    "Discussion",
    "DiscussionService",
    "DiscussionSubject",
    "DocumentListing",
    "DocumentListingEntry",
    "DocumentVersion",
    "ExampleInclusion",
    "FewShotExampleContent",
    "FewShotExampleVersion",
    "FieldDiff",
    "FileChangeKind",
    "FindingItem",
    "FindingKind",
    "FloatingItemSelector",
    "HumanStepDefinition",
    "ImportMode",
    "InputBinding",
    "InputSlot",
    "InputSource",
    "Issue",
    "IssueEvent",
    "IssueId",
    "IssueState",
    "ItemChange",
    "ItemContent",
    "ItemCoverage",
    "ItemDiff",
    "ItemEdit",
    "ItemLocation",
    "ItemSelector",
    "ItemUsage",
    "Label",
    "LabelListContent",
    "LabelListSelector",
    "LatestDocumentVersion",
    "ListedTripleDiff",
    "LiteralText",
    "MergeAcknowledgement",
    "OntologyModuleContent",
    "OntologyModuleSummary",
    "OntologyService",
    "OntologySlice",
    "OntologyTerm",
    "OntologyTermDetails",
    "OntologyTermFilter",
    "OntologyTermKind",
    "OntologyTermListing",
    "OntologyTermRendering",
    "OntologyTermsSelector",
    "OpenFindings",
    "OutputPartName",
    "PartKind",
    "PatchRdfItem",
    "PinnedItemSelector",
    "Placeholder",
    "ProcessContent",
    "ProcessItemService",
    "ProcessItemVersion",
    "ProjectChangeSetService",
    "ProjectContentService",
    "ProjectItemEntry",
    "ProjectItemKind",
    "ProjectItemListing",
    "ProjectItemVersion",
    "PromptContent",
    "PromptTemplate",
    "RdfItemVersion",
    "RemoveFile",
    "RemoveItem",
    "ReplaceItem",
    "RepositoryPath",
    "RequiredCapabilities",
    "RestrictionAxiom",
    "RestrictionConstraint",
    "ReviewDecision",
    "ReviewDecisionKind",
    "ReviewListEntry",
    "ReviewListView",
    "ReviewOutputResponse",
    "ReviewService",
    "ReviewSummary",
    "ReviewView",
    "Segment",
    "SegmentTypeScope",
    "SegmentVersion",
    "SegmentationConfiguration",
    "Selector",
    "SelectorKind",
    "SelectorSource",
    "SequenceStructure",
    "SessionMode",
    "SessionPolicy",
    "ShapesContent",
    "SliceContent",
    "SolutionsExpectedResult",
    "SplitRule",
    "StepCatalogue",
    "StepContent",
    "StepDefinition",
    "StepLimits",
    "StepStart",
    "SubjectKind",
    "SubjectRendering",
    "SubjectTextSelector",
    "TemplatePart",
    "TermChange",
    "TermChangeKind",
    "TermDetails",
    "TermLabel",
    "TermRestriction",
    "TermSearchResult",
    "TermStatement",
    "TextOutput",
    "TextResponse",
    "ToolPermissions",
    "WorkflowContent",
    "WorkflowListing",
    "WorkflowListingEntry",
    "WorkflowStep",
    "WriteFile",
    "build_content_module",
    "build_content_module_from_parts",
    "review_subjects",
]
