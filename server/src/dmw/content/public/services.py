"""The use cases of project content and the views they return (public, Q-132)."""

from dmw.content.services.candidates import (
    CandidateListing,
    CandidateService,
    CandidateView,
    ModuleSummary,
    TermSummary,
)
from dmw.content.services.change_sets import ChangeSetService
from dmw.content.services.collection_versions import CollectionVersionService, ItemChange
from dmw.content.services.context import ProjectCurators
from dmw.content.services.corpora import CorpusOverview, CorpusService, LatestDocumentVersion
from dmw.content.services.corpus_change_set_reads import (
    CorpusDocumentChange,
    CorpusTextDiffPage,
    DocumentChangeKind,
)
from dmw.content.services.corpus_change_sets import (
    CorpusChangeSetService,
    CorpusChangeSetView,
    CorpusSegmentPage,
)
from dmw.content.services.discussions import DiscussionService, review_subjects
from dmw.content.services.impact import (
    Dependent,
    DependentSource,
    ImpactFinding,
    ImpactReport,
    ImpactReportService,
)
from dmw.content.services.instance_data import (
    CheckedInstanceData,
    InstanceDataService,
    InstanceProblem,
)
from dmw.content.services.item_usage import ItemUsageReport, ItemUsageService, ItemVersionOrigin
from dmw.content.services.item_usage_reads import ItemRead, ItemReader, ItemReadKind
from dmw.content.services.ontology import (
    OntologyModuleSummary,
    OntologyService,
    OntologySlice,
    OntologyTermDetails,
    OntologyTermListing,
    TermSearchResult,
)
from dmw.content.services.process_items import (
    ItemReview,
    ProcessItemService,
    StoredCapabilityOverrides,
    WorkflowListing,
    WorkflowListingEntry,
)
from dmw.content.services.process_lifecycles import RunScope
from dmw.content.services.project_change_sets import ProjectChangeSetService
from dmw.content.services.project_content import ProjectContentService
from dmw.content.services.project_libraries import pinned_projects
from dmw.content.services.reference_vocabularies import (
    BoundVocabularies,
    BoundVocabularySummary,
    ReferenceConceptResult,
    ReferenceSearchResult,
    ReferenceVocabularyService,
)
from dmw.content.services.review_marks import ReviewMarkService, ReviewUnitsState, UnitsAndMarks
from dmw.content.services.review_presence import PresenceView
from dmw.content.services.reviews import CoverageOf, ReviewService
from dmw.content.services.term_alignments import ChangeSetAlignments, TermAlignmentService

__all__ = [
    "BoundVocabularies",
    "BoundVocabularySummary",
    "CandidateListing",
    "CandidateService",
    "CandidateView",
    "ChangeSetAlignments",
    "ChangeSetService",
    "CheckedInstanceData",
    "CollectionVersionService",
    "CorpusChangeSetService",
    "CorpusChangeSetView",
    "CorpusDocumentChange",
    "CorpusOverview",
    "CorpusSegmentPage",
    "CorpusService",
    "CorpusTextDiffPage",
    "CoverageOf",
    "Dependent",
    "DependentSource",
    "DiscussionService",
    "DocumentChangeKind",
    "ImpactFinding",
    "ImpactReport",
    "ImpactReportService",
    "InstanceDataService",
    "InstanceProblem",
    "ItemChange",
    "ItemRead",
    "ItemReadKind",
    "ItemReader",
    "ItemReview",
    "ItemUsageReport",
    "ItemUsageService",
    "ItemVersionOrigin",
    "LatestDocumentVersion",
    "ModuleSummary",
    "OntologyModuleSummary",
    "OntologyService",
    "OntologySlice",
    "OntologyTermDetails",
    "OntologyTermListing",
    "PresenceView",
    "ProcessItemService",
    "ProjectChangeSetService",
    "ProjectContentService",
    "ProjectCurators",
    "ReferenceConceptResult",
    "ReferenceSearchResult",
    "ReferenceVocabularyService",
    "ReviewMarkService",
    "ReviewService",
    "ReviewUnitsState",
    "RunScope",
    "StoredCapabilityOverrides",
    "TermAlignmentService",
    "TermSearchResult",
    "TermSummary",
    "UnitsAndMarks",
    "WorkflowListing",
    "WorkflowListingEntry",
    "pinned_projects",
    "review_subjects",
]
