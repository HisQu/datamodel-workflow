"""Build project content (module B) from its configuration and the database connection."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from dmw.content.conflicts.conflict_checker import ConflictChecker
from dmw.content.conflicts.model import conflict_rules_of
from dmw.content.corpus.import_input import ImportLimits
from dmw.content.domain.segmentation import SegmentationLimits
from dmw.content.git_host.checkpoints.service import ProjectCheckpoints
from dmw.content.git_host.host import GitRepositoryHost
from dmw.content.git_host.mirror_jobs import MirrorJobs
from dmw.content.git_host.ref_events import RefEventLogs
from dmw.content.git_host.source_connections import SourceConnectionService
from dmw.content.git_host.source_imports import SourceImports
from dmw.content.git_host.source_versions import SourceVersionReads
from dmw.content.git_host.upload_admission import UploadLimits
from dmw.content.git_host.upstream_git import FetchLimits
from dmw.content.git_host.upstream_reads import UpstreamReads
from dmw.content.git_host.workspaces import WorkspaceService
from dmw.content.persistence.mongo import MongoContentRecords
from dmw.content.process.definition_files import DefinitionLimits
from dmw.content.project.item_files import ItemFileCodec
from dmw.content.project.rdf_item_files import RdfItemCodec, RdfItemLimits
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.search.adapters import SearchAdapters, light_search_adapters
from dmw.content.search.mongo_corpus_search import (
    DOCUMENTS_COLLECTION,
    VERSIONS_COLLECTION,
    MongoCorpusSearch,
)
from dmw.content.services.change_sets.change_sets import ChangeSetService
from dmw.content.services.change_sets.collection_versions import CollectionVersionService
from dmw.content.services.change_sets.data_model_readiness import (
    DataModelReadinessService,
    QuoteAnchoring,
)
from dmw.content.services.change_sets.document_view_admission import DocumentViewAdmission
from dmw.content.services.change_sets.instance_data import InstanceDataService
from dmw.content.services.change_sets.merge_admissions import all_admissions
from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
from dmw.content.services.change_sets.run_proposal_erasure import RunProposalErasure
from dmw.content.services.change_sets.workflow_name_admission import WorkflowNameAdmission
from dmw.content.services.content_module import ContentModule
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
from dmw.content.services.project.upstream_proposals import UpstreamProposals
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
    from dmw.kernel.checks import CheckEngine
    from dmw.kernel.config import ContentSettings
    from dmw.kernel.events import EventBus
    from dmw.kernel.persistence.ports import DatabaseConnection

_MONGO_DATETIME_MICROSECONDS_PER_MILLISECOND = 1000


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
    quote_anchoring: QuoteAnchoring | None = None,
) -> ContentModule:
    """The module over pygit2 repositories, MongoDB records and the configured search,
    checking change sets with `check_engine` (module D's) and definitions against
    `step_catalogue` (module C's), both injected so B imports neither. `iri_base` is
    `data.identifiers.iri_base`, the base of the IRIs the process graph writes, and
    `project_curators` (module A's) the curators it names; `upstream_credentials` (A's
    external connections) lets mirrors fetch private repositories, and `required_libraries`
    (A's) names the DMW library no project may unpin; `recorded_results` (D's) what
    knowledge data recorded on documents; `quote_anchoring` (C's) anchors an example's quote
    as a submission's evidence is, for readiness (ADR-0045). Does no I/O."""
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
        quote_anchoring=quote_anchoring,
    )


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
    quote_anchoring: QuoteAnchoring | None = None,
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
        search_preparation=SearchPreparation(
            corpus_search, provider.open, records, branch_reference(settings.main_branch_name)
        ),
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
    instance_data = InstanceDataService(context, ontology)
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
    maintained_items = MaintainedItemService(
        context,
        process_items=process_items,
        ontology=ontology,
        libraries=project_libraries,
        change_sets=project_change_sets,
    )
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
    fetch_limits = FetchLimits(
        git_executable=settings.hosting.git_executable,
        deadline_seconds=settings.hosting.mirror_fetch_deadline_seconds,
        stall_seconds=settings.hosting.mirror_fetch_stall_seconds,
    )
    upstream_reads = UpstreamReads(
        repositories_root=settings.repositories_root_directory,
        limits=fetch_limits,
        credentials=upstream_credentials,
        maximum_file_bytes=settings.maximum_item_bytes,
        allow_local=settings.hosting.allow_local_mirrors,
    )
    hosting = GitRepositoryHost(
        provider=provider,
        records=records,
        logs=ref_event_logs or RefEventLogs(durable=settings.synchronise_writes_to_disk),
        root_directory=settings.repositories_root_directory,
        main_branch_name=settings.main_branch_name,
        now=now,
        fetch_limits=fetch_limits,
        allow_local_mirrors=settings.hosting.allow_local_mirrors,
        upstream_credentials=upstream_credentials,
    )
    corpora = CorpusService(context)
    document_annotations = DocumentAnnotationSets(context, project_content)
    document_attachments = DocumentAttachmentsService(
        context, document_annotations, process_items, corpora, project_content
    )
    seed_sources = SeedSourceService(context, corpora, corpus_change_sets, project_content, hosting)
    # A finished fetch job asks the connections it carried for their heads; the lambda binds
    # `source_connections`, which needs the jobs, once it is built.
    mirror_jobs = MirrorJobs(
        hosting,
        now,
        lambda source, asked: source_connections.answer_fetched(source, asked),  # noqa: PLW0108
    )
    source_connections = SourceConnectionService(
        hosting, mirror_jobs, seed_baseline=seed_sources.baseline
    )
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
    document_views = DocumentViewAdmission(context, process_items, ontology)
    change_sets.admit_merges_with(
        all_admissions(
            process_ontology.require_mergeable,
            maintained_items.require_mergeable,
            WorkflowNameAdmission(context).require_mergeable,
            document_views.require_mergeable,
        )
    )
    if events is not None:
        events.subscribe(ChangeSetOutcomeRecorded, process_ontology.after_outcome)
    return ContentModule(
        process_ontology=process_ontology,
        review_history=ReviewHistoryService(context, project_change_sets),
        version_labels=version_labels,
        corpora=corpora,
        corpus_search=CorpusSearchService(context, document_attachments),
        search_preparation=context.search_preparation,
        seed_sources=seed_sources,
        source_scopes=SourceScopeService(context),
        collection_versions=CollectionVersionService(context, project_libraries),
        change_sets=change_sets,
        corpus_change_sets=corpus_change_sets,
        project_content=project_content,
        project_change_sets=project_change_sets,
        process_items=process_items,
        maintained_items=maintained_items,
        document_views=document_views,
        maintain_offers=MaintainOfferService(
            context,
            maintained=maintained_items,
            process_items=process_items,
            libraries=project_libraries,
            change_sets=project_change_sets,
        ),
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
        document_questions=DocumentQuestions(project_content),
        document_attachments=document_attachments,
        ontology=ontology,
        ontology_releases=OntologyReleaseService(
            context, project_content, project_change_sets, process_items
        ),
        examples=ExampleEligibility(
            context, ontology, version_labels, project_content, process_items
        ),
        instance_data=instance_data,
        data_model_readiness=DataModelReadinessService(
            context, ontology, instance_data, corpora, quote_anchoring
        ),
        term_alignments=TermAlignmentService(context, project_change_sets),
        reference_vocabularies=ReferenceVocabularyService(context),
        reviews=reviews,
        discussions=discussions,
        candidates=candidates,
        review_marks=review_marks,
        review_requests=review_requests,
        review_subjects=ReviewSubjectService(context),
        run_proposal_erasure=RunProposalErasure(context),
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
        source_imports=SourceImports(
            hosting,
            source_connections,
            upload_limits=UploadLimits(
                maximum_bytes=settings.hosting.maximum_upload_bytes,
                staging_bytes=settings.hosting.upload_staging_bytes,
                maximum_active=settings.hosting.maximum_active_uploads,
                receive_deadline_seconds=settings.hosting.upload_receive_deadline_seconds,
                minimum_free_disk_bytes=settings.hosting.minimum_free_disk_bytes,
                maximum_folders=settings.hosting.maximum_upload_folders,
                maximum_path_segments=settings.hosting.maximum_upload_path_segments,
            ),
        ),
        source_versions=SourceVersionReads(
            hosting, maximum_selected_bytes=settings.hosting.maximum_source_version_bytes
        ),
        upstream_imports=UpstreamImports(context, upstream_reads, project_change_sets, corpora),
        upstream_proposals=UpstreamProposals(context, upstream_reads, project_change_sets),
        workspaces=WorkspaceService(hosting),
        hosting=hosting,
        mirror_jobs=mirror_jobs,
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
