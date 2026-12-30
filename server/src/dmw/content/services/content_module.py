"""What project content (module B) offers the rest of DMW: its services, as one value.
`module.py` builds it from the configuration and the database connection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.services.project_reads import ProjectReads

if TYPE_CHECKING:
    from dmw.content.git_host.checkpoints.service import ProjectCheckpoints
    from dmw.content.git_host.host import GitRepositoryHost
    from dmw.content.git_host.mirror_jobs import MirrorJobs
    from dmw.content.git_host.source_connections import SourceConnectionService
    from dmw.content.git_host.source_imports import SourceImports
    from dmw.content.git_host.source_versions import SourceVersionReads
    from dmw.content.git_host.workspaces import WorkspaceService
    from dmw.content.services.change_sets.change_sets import ChangeSetService
    from dmw.content.services.change_sets.collection_versions import CollectionVersionService
    from dmw.content.services.change_sets.data_model_readiness import (
        DataModelReadinessService,
    )
    from dmw.content.services.change_sets.document_view_admission import DocumentViewAdmission
    from dmw.content.services.change_sets.instance_data import InstanceDataService
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.change_sets.run_proposal_erasure import RunProposalErasure
    from dmw.content.services.corpus.corpora import CorpusService
    from dmw.content.services.corpus.corpus_change_sets import CorpusChangeSetService
    from dmw.content.services.corpus.corpus_search import CorpusSearchService
    from dmw.content.services.corpus.document_attachments import DocumentAttachmentsService
    from dmw.content.services.corpus.impact import ImpactReportService
    from dmw.content.services.corpus.seed_sources import SeedSourceService
    from dmw.content.services.corpus.source_scopes import SourceScopeService
    from dmw.content.services.corpus.version_preparation import SearchPreparation
    from dmw.content.services.process.library_updates import LibraryUpdates
    from dmw.content.services.process.maintain_offers import MaintainOfferService
    from dmw.content.services.process.maintained_items import MaintainedItemService
    from dmw.content.services.process.model_closure import ModelClosureService
    from dmw.content.services.process.process_contracts import ProcessContractService
    from dmw.content.services.process.process_discovery import ProcessDiscoveryService
    from dmw.content.services.process.process_graphs import ProcessGraphService
    from dmw.content.services.process.process_items import ProcessItemService
    from dmw.content.services.process.process_lifecycles import ProcessLifecycleService
    from dmw.content.services.process.project_libraries import ProjectLibraryService
    from dmw.content.services.process.project_starts import ProjectStartService
    from dmw.content.services.process.type_contracts import TypeContractService
    from dmw.content.services.project.document_annotations import DocumentAnnotationSets
    from dmw.content.services.project.document_questions import DocumentQuestions
    from dmw.content.services.project.example_eligibility import ExampleEligibility
    from dmw.content.services.project.item_usage import ItemUsageService
    from dmw.content.services.project.ontology import OntologyService
    from dmw.content.services.project.ontology_releases import OntologyReleaseService
    from dmw.content.services.project.project_content import ProjectContentService
    from dmw.content.services.project.reference_vocabularies import ReferenceVocabularyService
    from dmw.content.services.project.term_alignments import TermAlignmentService
    from dmw.content.services.project.upstream_imports import UpstreamImports
    from dmw.content.services.project.upstream_previews import UpstreamPreviews
    from dmw.content.services.project.upstream_proposals import UpstreamProposals
    from dmw.content.services.reviews.bulk_decisions import BulkDecisionService
    from dmw.content.services.reviews.candidates import CandidateService
    from dmw.content.services.reviews.discussions import DiscussionService
    from dmw.content.services.reviews.review_history import ReviewHistoryService
    from dmw.content.services.reviews.review_inbox import ReviewInboxService
    from dmw.content.services.reviews.review_marks import ReviewMarkService
    from dmw.content.services.reviews.review_presence import ReviewPresenceService
    from dmw.content.services.reviews.review_requests import ReviewRequestService
    from dmw.content.services.reviews.review_subjects import ReviewSubjectService
    from dmw.content.services.reviews.reviews import ReviewService
    from dmw.content.services.versions.version_labels import VersionLabelService
    from dmw.content.upgrades.process_ontology_1.upgrade import ProcessOntologyUpgrade
    from dmw.kernel.capability_vocabulary import CapabilityVocabulary
    from dmw.kernel.ids import ProjectId


@dataclass(frozen=True, slots=True)
class ContentModule:
    """The services of project content. Build it with `build_content_module`."""

    corpora: CorpusService
    corpus_search: CorpusSearchService
    """DMW's one full-text search over corpus versions (D-16)."""
    search_preparation: SearchPreparation
    """Prepares corpus versions' search in the background; the server starts it with
    `request_latest` and waits for it, bounded, at shutdown."""
    source_scopes: SourceScopeService
    """Which documents or segments of a corpus version a source scope names (V-1)."""
    seed_sources: SeedSourceService
    """Checked seed source evidence on a corpus's merges (ADR-0027)."""
    collection_versions: CollectionVersionService
    change_sets: ChangeSetService
    corpus_change_sets: CorpusChangeSetService
    project_content: ProjectContentService
    project_change_sets: ProjectChangeSetService
    process_items: ProcessItemService
    maintained_items: MaintainedItemService
    maintain_offers: MaintainOfferService
    """Items a tool step keeps up to date, their rebuilds and merge gate (ADR-0044)."""
    document_views: DocumentViewAdmission
    """The merge admission of the bound document view (DV-3), which the review shows too."""
    process_contracts: ProcessContractService
    """What steps and Workflows take and give, and which fit (ADR-0032 D7)."""
    type_contracts: TypeContractService
    """One data type as a pinned closure has it (ADR-0032 D9)."""
    model_closures: ModelClosureService
    """A content version's data model: its one pinned closure (AR-04)."""
    process_ontology: ProcessOntologyUpgrade
    """The move to the DMW process ontology 1.0.0, and the projects it holds (V21)."""
    process_discovery: ProcessDiscoveryService
    process_graphs: ProcessGraphService
    process_lifecycles: ProcessLifecycleService
    project_libraries: ProjectLibraryService
    """A project's bindings and the library versions it pins (PG-5)."""
    project_starts: ProjectStartService
    """A new project's first content: the libraries it pins and their starters (F16)."""
    library_updates: LibraryUpdates
    """A project's pin of the DMW library, kept at the version a release ships (ADR-0037 D3)."""
    item_usage: ItemUsageService
    document_annotations: DocumentAnnotationSets
    document_questions: DocumentQuestions
    """The competency questions connected to a document through their example (document-view.md)."""
    document_attachments: DocumentAttachmentsService
    """What is attached to documents, for the search's and the lists' filters (F88)."""
    ontology: OntologyService
    ontology_releases: OntologyReleaseService
    """An ontology module's release at a merged version: its files and their checks (V14)."""
    examples: ExampleEligibility
    """Which accepted examples still count at a version (vector-search.md V-7)."""
    instance_data: InstanceDataService
    """The gate of an extraction's instance data: model terms and shapes (K-9)."""
    data_model_readiness: DataModelReadinessService
    """Whether a merged data model version is ready for its reviewed examples (I-216)."""
    term_alignments: TermAlignmentService
    reference_vocabularies: ReferenceVocabularyService
    """Search and concept reads of the vocabularies bound by role (checks.md TA-1)."""
    reviews: ReviewService
    review_history: ReviewHistoryService
    version_labels: VersionLabelService
    """Semantic version labels and the bumps DMW proposes (ADR-0033)."""
    """Seeds' historical review evidence, apart from local decisions (ADR-0027)."""
    discussions: DiscussionService
    candidates: CandidateService
    """Possible duplicates of new terms, and their resolutions (curation-ui.md CU-6)."""
    review_marks: ReviewMarkService
    """Review units and per-unit marks (curation-ui.md CU-2, CU-5)."""
    review_requests: ReviewRequestService
    """Asking a named person to look at a change set (curation-ui.md CU-10)."""
    review_subjects: ReviewSubjectService
    """Which Thread step decides each change set (ADR-0026-D3)."""
    run_proposal_erasure: RunProposalErasure
    """The change sets of Runs being erased, and the erasure of their scrapped proposals."""
    review_inbox: ReviewInboxService
    """What waits for a person in review (curation-ui.md CU-10, Q-124)."""
    review_presence: ReviewPresenceService
    """Who has a review open; in memory, never stored (curation-ui.md CU-10)."""
    bulk_decisions: BulkDecisionService
    """Bulk decisions, only where safe (curation-ui.md CU-9)."""
    capability_vocabulary: CapabilityVocabulary
    """The capability keys steps may require and overrides may assert (CAP-5)."""
    impact: ImpactReportService
    """What rests on the documents a corpus change set changes (M3-3, Q-115 (b))."""
    source_connections: SourceConnectionService
    """Corpora following hosted sources, and the update requests (M3-1)."""
    source_imports: SourceImports
    """Cloud and local imports: a source with its mirror and connection, all or none (D-18)."""
    source_versions: SourceVersionReads
    """Exact reads of a hosted source at one commit, for `source_version` tool inputs."""
    upstream_imports: UpstreamImports
    """A newer upstream version of the pinned modules, read without a clone (E3)."""
    upstream_previews: UpstreamPreviews
    """What an import would do, before it starts: its changes, breaks and refusals (#289)."""
    upstream_proposals: UpstreamProposals
    """A reviewed change to pinned modules, prepared as a draft pull request upstream (M6)."""
    workspaces: WorkspaceService
    """The project workspace and the sources mounted in it (M3-11)."""
    hosting: GitRepositoryHost
    """DMW's Git host: sources, workspaces, pushes, mirrors and `ref_updated` events
    (ADR-0022)."""
    mirror_jobs: MirrorJobs
    """The fetch jobs of the sources that follow an upstream, run by the mirror loop."""
    checkpoints: ProjectCheckpoints
    """The project's own Git as one Git bundle to download (F6; ADR-0042)."""

    def reads_for(self, project_id: ProjectId) -> ProjectReads:
        """What `project_id` may open of the references that reach DMW from outside this
        module: each is asked of the project in the call that opens it."""
        return ProjectReads(self, project_id)
