"""Build project content (module B) from its configuration and the database connection."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, TypedDict

from dmw.content.conflicts.conflict_checker import ConflictChecker
from dmw.content.conflicts.model import conflict_rules_of
from dmw.content.corpus.import_input import ImportLimits
from dmw.content.domain.segmentation import SegmentationLimits
from dmw.content.git_host.checkpoints.service import ProjectCheckpoints
from dmw.content.git_host.host import GitRepositoryHost
from dmw.content.git_host.ref_events import RefEventLogs
from dmw.content.git_host.source_connections import SourceConnectionService
from dmw.content.git_host.source_imports import SourceImports
from dmw.content.git_host.source_versions import SourceVersionReads
from dmw.content.git_host.workspaces import WorkspaceService
from dmw.content.persistence.mongo import MongoContentRecords
from dmw.content.process.definition_files import DefinitionLimits
from dmw.content.project.item_files import ItemFileCodec
from dmw.content.project.rdf_item_files import RdfItemCodec, RdfItemLimits
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.search.mongo_corpus_search import (
    DOCUMENTS_COLLECTION,
    VERSIONS_COLLECTION,
    MongoCorpusSearch,
)
from dmw.content.search.sqlite_corpus_search import SqliteCorpusSearch
from dmw.content.search.sqlite_entry_index import SqliteEntryIndex
from dmw.content.search.sqlite_files import CorpusIndexFiles
from dmw.content.services.change_sets.change_sets import ChangeSetService
from dmw.content.services.change_sets.collection_versions import CollectionVersionService
from dmw.content.services.change_sets.instance_data import InstanceDataService
from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
from dmw.content.services.context import (
    NO_RECORDED_RESULTS,
    NO_REQUIRED_LIBRARIES,
    PACKAGED_CORES,
    ContentContext,
)
from dmw.content.services.corpus.corpora import CorpusService
from dmw.content.services.corpus.corpus_change_sets import CorpusChangeSetService
from dmw.content.services.corpus.corpus_search import CorpusSearchService
from dmw.content.services.corpus.document_attachments import DocumentAttachmentsService
from dmw.content.services.corpus.impact import FewShotDependents, ImpactReportService
from dmw.content.services.corpus.seed_sources import SeedSourceService
from dmw.content.services.corpus.source_scopes import SourceScopeService
from dmw.content.services.process.library_updates import LibraryUpdates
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
from dmw.content.services.project.example_eligibility import ExampleEligibility
from dmw.content.services.project.item_usage import ItemUsageService
from dmw.content.services.project.ontology import OntologyService
from dmw.content.services.project.ontology_releases import OntologyReleaseService
from dmw.content.services.project.project_content import ProjectContentService
from dmw.content.services.project.reference_vocabularies import ReferenceVocabularyService
from dmw.content.services.project.term_alignments import TermAlignmentService
from dmw.content.services.reviews.bulk_decisions import BulkDecisionService
from dmw.content.services.reviews.candidate_matching import CandidateMatcher
from dmw.content.services.reviews.candidates import CandidateService
from dmw.content.services.reviews.discussions import DiscussionService
from dmw.content.services.reviews.review_history import ReviewHistoryService
from dmw.content.services.reviews.review_inbox import ReviewInboxService
from dmw.content.services.reviews.review_marks import ReviewMarkService
from dmw.content.services.reviews.review_presence import ReviewPresenceService
from dmw.content.services.reviews.review_requests import ReviewRequestService
from dmw.content.services.reviews.review_subjects import ReviewSubjectService
from dmw.content.services.reviews.reviews import ReviewService
from dmw.content.services.reviews.system_changes import SystemChanges
from dmw.content.services.versions.version_labels import VersionLabelService
from dmw.content.upgrades.process_ontology_1.upgrade import ProcessOntologyUpgrade
from dmw.content.versioning.pygit2_store import CommitterIdentity, Pygit2VersionStoreProvider
from dmw.content.versioning.repository_layout import branch_reference
from dmw.kernel.config import SearchEngine
from dmw.kernel.events import ChangeSetOutcomeRecorded
from dmw.kernel.instance_iris import InstanceIris

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from dmw.content.git_host.ports import UpstreamCredentials
    from dmw.content.persistence.ports import ContentRecords
    from dmw.content.process.catalogue import StepCatalogue
    from dmw.content.search.ports import CorpusEntryIndex, CorpusSearch
    from dmw.content.services.context import (
        ModelCores,
        ProjectCurators,
        RecordedResults,
        RequiredLibraries,
    )
    from dmw.content.versioning.ports import VersionStoreProvider
    from dmw.kernel.capability_vocabulary import CapabilityVocabulary
    from dmw.kernel.checks import CheckEngine
    from dmw.kernel.config import ContentSettings
    from dmw.kernel.events import EventBus
    from dmw.kernel.persistence.ports import DatabaseConnection

_MONGO_DATETIME_MICROSECONDS_PER_MILLISECOND = 1000


@dataclass(frozen=True, slots=True)
class ContentModule:
    """The services of project content. Build it with `build_content_module`."""

    corpora: CorpusService
    corpus_search: CorpusSearchService
    """DMW's one full-text search over corpus versions (D-16)."""
    source_scopes: SourceScopeService
    """Which documents or segments of a corpus version a source scope names (V-1)."""
    seed_sources: SeedSourceService
    """Checked seed source evidence on a corpus's merges (ADR-0027 provisional)."""
    collection_versions: CollectionVersionService
    change_sets: ChangeSetService
    corpus_change_sets: CorpusChangeSetService
    project_content: ProjectContentService
    project_change_sets: ProjectChangeSetService
    process_items: ProcessItemService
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
    document_attachments: DocumentAttachmentsService
    """What is attached to documents, for the search's and the lists' filters (F88)."""
    ontology: OntologyService
    ontology_releases: OntologyReleaseService
    """An ontology module's release at a merged version: its files and their checks (V14)."""
    examples: ExampleEligibility
    """Which accepted examples still count at a version (vector-search.md V-7)."""
    instance_data: InstanceDataService
    """The gate of an extraction's instance data: model terms and shapes (K-9)."""
    term_alignments: TermAlignmentService
    reference_vocabularies: ReferenceVocabularyService
    """Search and concept reads of the vocabularies bound by role (checks.md TA-1)."""
    reviews: ReviewService
    review_history: ReviewHistoryService
    version_labels: VersionLabelService
    """Semantic version labels and the bumps DMW proposes (ADR-0033, provisional)."""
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
    """Corpora following hosted sources, and the update requests (M3-1, provisional)."""
    source_imports: SourceImports
    """Cloud and local imports: a source with its mirror and connection, all or none (D-18)."""
    source_versions: SourceVersionReads
    """Exact reads of a hosted source at one commit, for `source_version` tool inputs."""
    workspaces: WorkspaceService
    """The project workspace and the sources mounted in it (M3-11, provisional)."""
    hosting: GitRepositoryHost
    """DMW's Git host: sources, workspaces, pushes, mirrors and `ref_updated` events
    (ADR-0022, built provisionally, awaiting acceptance)."""
    checkpoints: ProjectCheckpoints
    """The project's own Git as one Git bundle to download (F6; ADR-0042, provisional)."""


def build_content_module(  # noqa: PLR0913 - the ports are injected by keyword
    settings: ContentSettings,
    connection: DatabaseConnection,
    *,
    check_engine: CheckEngine,
    step_catalogue: StepCatalogue,
    iri_base: str,
    project_curators: ProjectCurators,
    events: EventBus | None = None,
    upstream_credentials: UpstreamCredentials | None = None,
    required_libraries: RequiredLibraries = NO_REQUIRED_LIBRARIES,
    recorded_results: RecordedResults = NO_RECORDED_RESULTS,
) -> ContentModule:
    """The module over pygit2 repositories, MongoDB records and the configured search,
    checking change sets with `check_engine` (module D's) and definitions against
    `step_catalogue` (module C's), both injected so B imports neither. `iri_base` is
    `data.identifiers.iri_base`, the base of the IRIs the process graph writes, and
    `project_curators` (module A's) the curators it names; `upstream_credentials` (A's
    external connections) lets mirrors fetch private repositories, and `required_libraries`
    (A's) names the DMW library no project may unpin; `recorded_results` (D's) what
    knowledge data recorded on documents. Does no I/O."""
    logs = RefEventLogs(durable=settings.synchronise_writes_to_disk)
    provider = Pygit2VersionStoreProvider(
        root_directory=settings.repositories_root_directory,
        main_branch_name=settings.main_branch_name,
        committer=CommitterIdentity(name=settings.committer_name, email=settings.committer_email),
        synchronise_writes_to_disk=settings.synchronise_writes_to_disk,
        observer_factory=logs.log_for,
    )
    return build_content_module_from_parts(
        settings,
        provider=provider,
        ref_event_logs=logs,
        records=MongoContentRecords(connection),
        check_engine=check_engine,
        step_catalogue=step_catalogue,
        **search_adapters(settings, connection),
        iri_base=iri_base,
        project_curators=project_curators,
        now=_utc_now,
        events=events,
        upstream_credentials=upstream_credentials,
        required_libraries=required_libraries,
        recorded_results=recorded_results,
    )


class SearchAdapters(TypedDict):
    corpus_search: CorpusSearch
    corpus_entry_index: CorpusEntryIndex


def search_adapters(settings: ContentSettings, connection: DatabaseConnection) -> SearchAdapters:
    """The engine `content.search_engine` names, and the entry index, which is SQLite in
    both modes (D-16)."""
    light = light_search_adapters(settings.search_index_directory)
    if settings.search_engine is SearchEngine.SQLITE_FTS5:
        return light
    return {
        "corpus_search": MongoCorpusSearch(
            connection.document_collection(DOCUMENTS_COLLECTION),
            connection.document_collection(VERSIONS_COLLECTION),
            ready_timeout_seconds=settings.search_ready_timeout_seconds,
        ),
        "corpus_entry_index": light["corpus_entry_index"],
    }


def light_search_adapters(index_directory: Path) -> SearchAdapters:
    """Light mode: SQLite FTS5 and the entry index, in one file per corpus."""
    files = CorpusIndexFiles(index_directory)
    return {
        "corpus_search": SqliteCorpusSearch(files),
        "corpus_entry_index": SqliteEntryIndex(files),
    }


def build_content_module_from_parts(  # noqa: PLR0913 - every port is injected by keyword
    settings: ContentSettings,
    *,
    provider: VersionStoreProvider,
    records: ContentRecords,
    check_engine: CheckEngine,
    step_catalogue: StepCatalogue,
    corpus_search: CorpusSearch,
    corpus_entry_index: CorpusEntryIndex,
    iri_base: str,
    project_curators: ProjectCurators,
    now: Callable[[], datetime],
    ref_event_logs: RefEventLogs | None = None,
    events: EventBus | None = None,
    upstream_credentials: UpstreamCredentials | None = None,
    required_libraries: RequiredLibraries = NO_REQUIRED_LIBRARIES,
    recorded_results: RecordedResults = NO_RECORDED_RESULTS,
    model_cores: ModelCores = PACKAGED_CORES,
) -> ContentModule:
    """The module over any adapters, for tests and other compositions. `ref_event_logs`
    are the ones the provider's stores write to; without them the host rebuilds events
    from the refs. `model_cores` chooses each closure's core (M-3, F73)."""
    context = ContentContext(
        provider=provider,
        records=records,
        main_branch_name=settings.main_branch_name,
        main_branch=branch_reference(settings.main_branch_name),
        import_limits=ImportLimits(
            maximum_import_bytes=settings.maximum_import_bytes,
            maximum_documents_per_import=settings.maximum_documents_per_import,
            maximum_document_characters=settings.maximum_document_characters,
        ),
        segmentation_limits=SegmentationLimits(
            maximum_segment_depth=settings.maximum_segment_depth,
            maximum_boundary_pattern_length=settings.maximum_boundary_pattern_length,
        ),
        item_files=ItemFileCodec(
            rdf=RdfItemCodec(
                syntax=OxigraphRdfSyntax(),
                limits=RdfItemLimits(
                    maximum_item_bytes=settings.maximum_item_bytes,
                    maximum_item_triples=settings.maximum_item_triples,
                ),
            ),
            definition_limits=DefinitionLimits(
                maximum_item_bytes=settings.maximum_item_bytes,
                maximum_prompt_characters=settings.maximum_prompt_characters,
                maximum_labels_per_list=settings.maximum_labels_per_list,
                maximum_workflow_steps=settings.maximum_workflow_steps,
                maximum_workflow_depth=settings.maximum_workflow_depth,
                maximum_tool_file_bytes=settings.maximum_tool_file_bytes,
                maximum_skill_description_characters=(
                    settings.maximum_skill_description_characters
                ),
            ),
            capability_vocabulary=settings.vocabulary(),
        ),
        check_engine=check_engine,
        step_catalogue=step_catalogue,
        corpus_search=corpus_search,
        corpus_entry_index=corpus_entry_index,
        maximum_search_query_characters=settings.maximum_search_query_characters,
        maximum_listed_items=settings.maximum_listed_items,
        maximum_edits_per_commit=settings.maximum_edits_per_commit,
        maximum_listed_diff_triples=settings.maximum_listed_diff_triples,
        conflict_rules=conflict_rules_of(settings.conflict_rules),
        maximum_listed_conflict_findings=settings.maximum_listed_conflict_findings,
        possible_duplicate_similarity=settings.possible_duplicate_similarity,
        maximum_comment_characters=settings.maximum_comment_characters,
        maximum_listed_discussion_entries=settings.maximum_listed_discussion_entries,
        candidates=settings.candidates,
        instance_iris=InstanceIris(iri_base),
        project_curators=project_curators,
        now=now,
        events=events,
        required_libraries=required_libraries,
        recorded_results=recorded_results,
        model_cores=model_cores,
    )
    change_sets = ChangeSetService(context)
    project_content = ProjectContentService(context)
    ontology = OntologyService(context)
    project_libraries = ProjectLibraryService(context)
    project_change_sets = ProjectChangeSetService(
        context,
        change_sets=change_sets,
        project_content=project_content,
        conflicts=ConflictChecker(context, ontology),
        libraries=project_libraries,
        candidates=CandidateMatcher(context, ontology),
    )
    discussions = DiscussionService(context)
    process_items = ProcessItemService(context, project_content, project_libraries)
    review_requests = ReviewRequestService(context, change_sets=change_sets)
    version_labels = VersionLabelService(context, process_items)
    reviews = ReviewService(
        context,
        change_sets=change_sets,
        project_change_sets=project_change_sets,
        review_requests=review_requests,
        version_labels=version_labels,
    )
    candidates = CandidateService(
        context, ontology=ontology, project_change_sets=project_change_sets
    )
    review_marks = ReviewMarkService(
        context,
        ontology=ontology,
        project_change_sets=project_change_sets,
        discussions=discussions,
        review_requests=review_requests,
    )
    corpus_change_sets = CorpusChangeSetService(context, change_sets)
    impact = ImpactReportService(context, corpus_change_sets)
    impact.add_source(FewShotDependents(project_content, project_change_sets, records.change_sets))
    corpus_change_sets.check_impact_on_merge(impact.check_merge)
    hosting = GitRepositoryHost(
        provider=provider,
        records=records,
        logs=ref_event_logs or RefEventLogs(durable=settings.synchronise_writes_to_disk),
        root_directory=settings.repositories_root_directory,
        main_branch_name=settings.main_branch_name,
        now=now,
        allow_local_mirrors=settings.hosting.allow_local_mirrors,
        upstream_credentials=upstream_credentials,
    )
    corpora = CorpusService(context)
    document_annotations = DocumentAnnotationSets(context, project_content)
    document_attachments = DocumentAttachmentsService(
        context, document_annotations, process_items, corpora, project_content
    )
    seed_sources = SeedSourceService(context, corpora, corpus_change_sets, project_content, hosting)
    source_connections = SourceConnectionService(hosting, seed_baseline=seed_sources.baseline)
    corpus_change_sets.on_source_imported(source_connections.imported_into)
    process_lifecycles = ProcessLifecycleService(context, project_content, process_items)
    process_contracts = ProcessContractService(context, project_libraries, process_lifecycles)
    system_changes = SystemChanges(project_change_sets=project_change_sets, reviews=reviews)
    project_starts = ProjectStartService(context, project_content, project_libraries)
    process_ontology = ProcessOntologyUpgrade(
        context,
        project_content=project_content,
        libraries=project_libraries,
        project_change_sets=project_change_sets,
        change_sets=change_sets,
        system_changes=system_changes,
    )
    change_sets.admit_merges_with(process_ontology.require_mergeable)
    if events is not None:
        events.subscribe(ChangeSetOutcomeRecorded, process_ontology.after_outcome)
    return ContentModule(
        process_ontology=process_ontology,
        review_history=ReviewHistoryService(context, project_change_sets),
        version_labels=version_labels,
        corpora=corpora,
        corpus_search=CorpusSearchService(context, document_attachments),
        seed_sources=seed_sources,
        source_scopes=SourceScopeService(context),
        collection_versions=CollectionVersionService(context, project_libraries),
        change_sets=change_sets,
        corpus_change_sets=corpus_change_sets,
        project_content=project_content,
        project_change_sets=project_change_sets,
        process_items=process_items,
        process_contracts=process_contracts,
        type_contracts=TypeContractService(context, process_contracts),
        model_closures=ModelClosureService(context),
        process_discovery=ProcessDiscoveryService(context),
        process_graphs=ProcessGraphService(context),
        process_lifecycles=process_lifecycles,
        project_libraries=project_libraries,
        project_starts=project_starts,
        library_updates=LibraryUpdates(
            context,
            project_content=project_content,
            project_change_sets=project_change_sets,
            project_starts=project_starts,
            libraries=project_libraries,
            system_changes=system_changes,
            version_labels=version_labels,
        ),
        item_usage=ItemUsageService(context, project_content, process_items),
        document_annotations=document_annotations,
        document_attachments=document_attachments,
        ontology=ontology,
        ontology_releases=OntologyReleaseService(
            context, project_content, project_change_sets, process_items
        ),
        examples=ExampleEligibility(context, ontology, version_labels),
        instance_data=InstanceDataService(context, ontology),
        term_alignments=TermAlignmentService(context, project_change_sets),
        reference_vocabularies=ReferenceVocabularyService(context),
        reviews=reviews,
        discussions=discussions,
        candidates=candidates,
        review_marks=review_marks,
        review_requests=review_requests,
        review_subjects=ReviewSubjectService(context),
        review_inbox=ReviewInboxService(
            context,
            reviews=reviews,
            review_requests=review_requests,
            project_change_sets=project_change_sets,
        ),
        review_presence=ReviewPresenceService(context, project_change_sets=project_change_sets),
        bulk_decisions=BulkDecisionService(
            context, candidates=candidates, review_marks=review_marks
        ),
        capability_vocabulary=context.item_files.capability_vocabulary,
        impact=impact,
        source_connections=source_connections,
        source_imports=SourceImports(hosting, source_connections),
        source_versions=SourceVersionReads(
            hosting, maximum_selected_bytes=settings.hosting.maximum_source_version_bytes
        ),
        workspaces=WorkspaceService(hosting),
        hosting=hosting,
        checkpoints=ProjectCheckpoints(
            hosting,
            git_executable=settings.hosting.git_executable,
            timeout_seconds=settings.hosting.request_timeout_seconds,
            committer=CommitterIdentity(
                name=settings.committer_name, email=settings.committer_email
            ),
            now=now,
        ),
    )


def _utc_now() -> datetime:
    """Now, at the millisecond precision MongoDB stores, so stored and returned times match."""
    now = datetime.now(UTC)
    return now.replace(
        microsecond=now.microsecond
        // _MONGO_DATETIME_MICROSECONDS_PER_MILLISECOND
        * _MONGO_DATETIME_MICROSECONDS_PER_MILLISECOND
    )
