"""Runtime assembly for annotation, modelling, and extraction workers."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

from datamodel_workflow.generation.execution import ProviderExecution
from datamodel_workflow.generation.modelling import CheckpointPersistence

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import AsyncExitStack
from pymongo.asynchronous.database import AsyncDatabase

from fastapi import HTTPException
from gta.completion import (
    CompletionLimiter,
    CompletionRequest,
    CompletionResponse,
    CompletionService,
    Credentials,
    Message,
    RetryPolicy,
)
from gta.completion.mock import MockAdapter
from gta.completion.providers import (
    AnthropicAdapter,
    GeminiAdapter,
    KISSKIAdapter,
    OpenAIAdapter,
)
from gta.completion.service import CompletionAdapter

from ..connections.models import ConnectionUnavailable, Provider
from ..corpus.models import CorpusReadAccessDenied
from ..connections.service import ConnectionService
from ..connections.usage import ConnectionUsageService, MeteredAdapter
from ..connections.usage_models import UsageContext
from ..projects.config import ProjectConfig
from ..runners.dispatch import DispatchStore, RemoteCompletionAdapter, RunnerNotReady
from ..application_settings import ApplicationSettings, load_database_settings
from datamodel_workflow.core.content_hash import utf8_sha256
from ..datamodel_snapshots.resolver import SnapshotResolver
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    stored_data_errors,
)
from ..extraction.engine import run_extraction, check_extraction_proposal
from ..corpus.mapping import map_source
from ..extraction.output import encode_extraction_result
from ..extraction.prepared import PreparedExtractionRun
from ..generation.connection_policy import require_selection_route
from ..generation.context import (
    AnnotationInput,
    CompletionSelection,
    PreparedRun,
    SourceSection,
    WorkflowContextChoice,
)
from ..generation.examples import ExampleSelection
from ..generation.limits import resolve_output_choice
from ..generation.engine import (
    parse_annotation_guidelines,
    prepare_annotation,
    run_annotation,
    validate_annotation_example,
)
from ..generation.modelling import (
    PreparedModellingRun,
    remaining_modelling_requires_provider,
    run_modelling,
)
from ..generation.modelling_output import encode_modelling_result
from ..generation.modelling_inputs import prepared_workflow
from ..generation.search import SearchHit, SearchReceipt
from ..runtime.prompt_repository import read_pinned_prompt
from ..generation.prompts import selected_prompt_source
from ..knowledge.loading import full_context_from_snapshot
from .modelling import rebuild_modelling_tool_context
from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.core.text_references import DocumentRef
from ..threads.commands import StartAnnotation
from .snapshots import get_snapshot_source
from ..threads.acceptance import AcceptanceService
from datamodel_workflow.core.scopes import ThreadScope
from ..threads.prepared import PreparedWork, prepared_evidence_documents
from ..threads.repository import MongoDocument, ThreadRepository
from ..threads.service import ThreadService
from ..threads.worker import ExecutionContext, PausedRun
from .inputs import (
    CurrentCorpusAccess,
    WorkflowExampleRequest,
    load_thread_document,
    load_workflow_examples,
    source_document,
)
from .extraction import extraction_reasons, saved_extraction_reasons


async def thread_service(
    settings: ApplicationSettings,
    *,
    database: AsyncDatabase[MongoDocument] | None = None,
) -> ThreadService:
    from MongoDBAPI.database_connector import get_db

    if database is None:
        database = await get_db(load_database_settings().name)
    corpus_access = CurrentCorpusAccess(settings, database)

    async def check_sources(
        _repository: ThreadRepository,
        scope: ThreadScope,
        references: tuple[DocumentRef, ...],
    ) -> None:
        await corpus_access.require_frozen_sources(scope.owner_id, references)

    return ThreadService(
        ThreadRepository(database),
        AcceptanceService(
            database, check_sources=check_sources, bounded_executor=run_bounded
        ),
        policy=settings.workflow.worker,
    )


async def check_branch(branch: str) -> None:
    from ..branch_storage import resolve_branch_context

    await resolve_branch_context(branch)


def thread_capabilities(settings: ApplicationSettings) -> dict[str, object]:
    """Cheap configuration preflight; preparation still verifies pinned source closure."""
    reasons: list[str] = []
    if settings.snapshot_catalog is None:
        reasons.append("core_snapshot_unconfigured")
    prompt = settings.workflow.prompt_source
    if prompt is None or prompt.ref_type != "commit":
        reasons.append("annotation_prompt_unconfigured")
    if settings.workflow.knowledge is None:
        reasons.append("knowledge_ownership_unconfigured")
    ready = not reasons
    modelling_reasons: list[str] = []
    if settings.snapshot_catalog is None:
        modelling_reasons.append("core_snapshot_unconfigured")
    if settings.workflow.knowledge is None:
        modelling_reasons.append("knowledge_ownership_unconfigured")
    modelling = settings.workflow.modelling
    if modelling is None:
        modelling_reasons.append("modelling_unconfigured")
    else:
        if modelling.prompt_source.ref_type != "commit":
            modelling_reasons.append("modelling_prompt_unpinned")
        catalog = settings.snapshot_catalog
        knowledge = settings.workflow.knowledge
        target = (
            next(
                (
                    item
                    for item in catalog.modules
                    if item.module_id == modelling.target_module_id
                ),
                None,
            )
            if catalog is not None
            else None
        )
        owner = (
            next(
                (
                    item
                    for item in knowledge.modules
                    if item.module_id == modelling.target_module_id
                ),
                None,
            )
            if knowledge is not None
            else None
        )
        if (
            target is None
            or owner is None
            or (target.ontology_iri, target.tbox.repository, target.tbox.path)
            != (owner.ontology_iri, owner.repository, owner.path)
        ):
            modelling_reasons.append("modelling_target_unconfigured")
    modelling_ready = not modelling_reasons
    pilot_reasons = extraction_reasons(settings)
    saved_reasons = saved_extraction_reasons(settings)
    return {
        "can_save_intent": True,
        "max_batch_documents": settings.workflow.max_batch_documents,
        "connection_routes": sorted(settings.project.connection_policy.allowed_routes),
        "annotation_ready": ready,
        "datamodel_generation_ready": modelling_ready,
        "datamodel_reasons": modelling_reasons,
        "extraction_ready": not pilot_reasons,
        "extraction_reasons": pilot_reasons,
        "saved_extraction_ready": not saved_reasons,
        "saved_extraction_reasons": saved_reasons,
        "publication_ready": settings.workflow.publication_repository is not None,
        "publication_reason": (
            None
            if settings.workflow.publication_repository is not None
            else "publication_repository_unconfigured"
        ),
        "reasons": reasons,
        "stages": {
            "intent": True,
            "annotation": ready,
            "datamodel": modelling_ready,
            "extraction": not pilot_reasons,
        },
        "context_options": {
            "knowledge_modes": ["full", "ranked"],
            "default_knowledge_mode": "full",
            "max_example_count": settings.workflow.max_examples,
            "default_example_count": None,
            "interpretation_allowed": bool(
                modelling and modelling.interpretation_allowed
            ),
            "default_interpretation_allowed": bool(
                modelling and modelling.interpretation_allowed
            ),
            "schema_term_modes": ["extend_owned", "existing_only"],
            "default_schema_term_mode": "extend_owned",
        },
    }


class AccessCheckedAdapter:
    """Authorize each actual provider dispatch, including GTA retries."""

    def __init__(
        self,
        adapter: CompletionAdapter,
        before_sensitive_use: Callable[[], Awaitable[None]],
    ) -> None:
        self.adapter = adapter
        self.before_sensitive_use = before_sensitive_use

    async def complete(
        self,
        request: CompletionRequest,
        credentials: Credentials | None = None,
    ) -> CompletionResponse:
        await self.before_sensitive_use()
        return await self.adapter.complete(request, credentials)

    async def close(self) -> None:
        await self.adapter.close()


async def _annotation_examples(
    document: DocumentRef,
    text: str,
    body: StartAnnotation,
    scope: ThreadScope,
    settings: ApplicationSettings,
    snapshot_sha256: str,
    allowed_labels: tuple[str, ...],
    context_choice: WorkflowContextChoice | None,
) -> ExampleSelection:
    """Honor the selected example count and retain the accepted-example receipt."""
    if context_choice is not None and context_choice.example_count == 0:
        return ExampleSelection((), "disabled_by_context_choice")
    return (
        await load_workflow_examples(
            queries=((document, text),),
            branch=body.branch,
            snapshot_sha256=snapshot_sha256,
            scope=scope,
            settings=settings,
            requests=(
                WorkflowExampleRequest(
                    "annotation",
                    context_choice.example_count
                    if context_choice and context_choice.example_count is not None
                    else settings.workflow.max_examples,
                    lambda example: validate_annotation_example(
                        example, allowed_labels
                    ),
                ),
            ),
        )
    )["annotation"]


async def prepare_request(
    body: StartAnnotation,
    scope: ThreadScope,
    settings: ApplicationSettings,
    context_choice: WorkflowContextChoice | None = None,
) -> PreparedRun:
    """Only server-loaded documents, prompt bytes and complete configured snapshots enter a run."""
    require_selection_route(body.selection, settings.project.connection_policy)
    output = resolve_output_choice(
        body.output_choice,
        max_output_tokens=settings.workflow.max_output_tokens,
        estimated_output_tokens=settings.workflow.estimated_output_tokens,
    )
    catalog = settings.snapshot_catalog
    prompt = settings.workflow.prompt_source
    if catalog is None:
        raise HTTPException(
            409,
            "Configure the complete Core snapshot before starting new annotation work.",
        )
    if prompt is None or prompt.ref_type != "commit":
        raise HTTPException(
            409, "Configure an annotation prompt at an exact Git commit."
        )
    if settings.workflow.knowledge is None:
        raise HTTPException(
            409, "Configure knowledge module ownership before new annotation work."
        )
    if context_choice is not None:
        if context_choice.interpretation_allowed is not None:
            raise InvalidRequest(
                "annotation has no interpretation policy choice",
                code="annotation.interpretation_policy_missing",
            )
        if context_choice.schema_term_mode is not None:
            raise InvalidRequest(
                "annotation has no schema term policy choice",
                code="annotation.schema_policy_missing",
            )
        if (
            context_choice.example_count is not None
            and context_choice.example_count > settings.workflow.max_examples
        ):
            raise InvalidRequest(
                "example count exceeds installed workflow limit",
                code="annotation.examples.limit",
            )
    document, texts = await load_thread_document(body.document_id, scope, settings)
    text = "\n".join(texts)
    sections: list[SourceSection] = []
    offset = 0
    for part in texts:
        sections.append(SourceSection(text=part, start=offset, end=offset + len(part)))
        offset += len(part) + 1
    resolver = SnapshotResolver(get_snapshot_source(), bounded_executor=run_bounded)
    resolution = await asyncio.to_thread(
        resolver.resolve,
        root_module_ids=catalog.root_module_ids,
        modules=catalog.modules,
        import_map=catalog.import_map,
        linked_data_policy=catalog.linked_data,
    )
    build = resolution.build
    guidelines: list[str] = []
    for module in build.manifest.modules:
        for artifact in module.artifacts:
            if artifact.role == "guidelines":
                source = artifact.source
                content = await asyncio.to_thread(resolver.read_manifest_source, source)
                guidelines.append(content.decode("utf-8"))
    if not guidelines:
        raise HTTPException(
            409,
            "The selected snapshot needs annotation guidelines with explicit labels.",
        )
    prompt_source = selected_prompt_source(prompt, body.personal_prompt)
    prompt_yaml = await asyncio.to_thread(read_pinned_prompt, prompt_source)
    root = next(
        module
        for module in build.manifest.modules
        if module.module_id == catalog.root_module_ids[0]
    )
    context = await asyncio.to_thread(
        full_context_from_snapshot,
        resolver,
        build,
        settings.workflow.knowledge,
        token_budget=settings.workflow.context_token_budget,
        mode=context_choice.knowledge_mode if context_choice else "full",
        query_text=(body.intent + "\n" + text)
        if context_choice and context_choice.knowledge_mode == "ranked"
        else "",
    )
    with stored_data_errors():
        allowed_labels, _categories = parse_annotation_guidelines(
            "\n\n".join(guidelines)
        )
    examples = await _annotation_examples(
        document,
        text,
        body,
        scope,
        settings,
        build.closure_sha256,
        allowed_labels,
        context_choice,
    )
    inputs = AnnotationInput(
        document=document,
        document_text=text,
        intent=body.intent,
        header=sections[0],
        subentries=tuple(sections[1:]),
        snapshot=DatamodelSnapshotRef(
            commit_sha=root.tbox.commit_sha, closure_sha256=build.closure_sha256
        ),
        selection=body.selection,
        configuration_sha256=utf8_sha256(settings.model_dump_json()),
        guidelines="\n\n".join(guidelines),
        context_text=context.text,
        context_identity_sha256=context.identity_sha256,
        examples=examples.examples,
        example_requested_count=examples.requested_count,
        example_selection_warnings=examples.warnings or None,
        example_selection_reason=examples.reason,
        context_choice=context_choice,
        request_token_budget=settings.workflow.request_token_budget,
        feedback_limit=settings.workflow.feedback_limit,
        max_output_tokens=output.max_output_tokens,
        estimated_output_tokens=output.estimated_output_tokens,
    )
    return prepare_annotation(
        inputs, prompt_yaml=prompt_yaml, source=prompt_source, reader=read_pinned_prompt
    )


def _mock_completion_adapter(prepared: PreparedWork) -> MockAdapter:
    """Supply deterministic persistence-test replies without a provider call."""
    if isinstance(prepared, PreparedModellingRun):
        output, responses = "{}", prepared.inputs.execution.limits.feedback_limit + 1
    elif isinstance(prepared, PreparedExtractionRun):
        output, responses = "{}", prepared.feedback_limit + 1
    else:
        output = "Header:\nEntities:\nSubentries:\n" + "\n".join(
            f"Subentry {number}:\nEntities:"
            for number in range(1, len(prepared.subentries) + 1)
        )
        responses = 1
    return MockAdapter(
        [
            CompletionResponse(message=Message(role="assistant", content=output))
            for _ in range(responses)
        ]
    )


class WorkflowExecutor:
    """One limiter shared by all worker tasks. GTA owns provider SDKs and transport retries."""

    def __init__(
        self,
        concurrency: int,
        *,
        connections: ConnectionService | None = None,
        connection_usage: ConnectionUsageService | None = None,
        runner_dispatch: DispatchStore | None = None,
        corpus_access: CurrentCorpusAccess | None = None,
        project: ProjectConfig | None = None,
        installation_credentials: dict[Provider, Credentials] | None = None,
    ) -> None:
        self.limiter = CompletionLimiter(concurrency)
        self.connections = connections
        self.connection_usage = connection_usage
        self.runner_dispatch = runner_dispatch
        self.corpus_access = corpus_access
        self.project = project or ProjectConfig()
        self.installation_credentials = installation_credentials or {}

    async def _completion_adapter(
        self,
        prepared: PreparedWork,
        context: ExecutionContext,
    ) -> tuple[CompletionAdapter, Credentials | None, RetryPolicy]:
        """Resolve one explicitly permitted route and meter every actual transport."""
        selection = (
            prepared.inputs.execution.selection
            if isinstance(prepared, PreparedModellingRun)
            else prepared.selection
        )
        if selection is None:
            raise InvalidRequest(
                "Deterministic mapping does not select a provider.",
                code="extraction.mapping.provider_forbidden",
            )
        if selection.completion_mode == "mock":
            return _mock_completion_adapter(prepared), None, RetryPolicy()
        route = require_selection_route(selection, self.project.connection_policy)
        if context.project_id != self.project.project_id:
            raise ConnectionUnavailable(
                "connection_route_not_permitted", code="connection.route.not_permitted"
            )
        if self.connection_usage is None:
            raise IntegrityViolation("connection_usage_unavailable")
        if route == "local":
            if self.runner_dispatch is None:
                raise RunnerNotReady("runner_dispatch_unavailable")
            adapter: CompletionAdapter = RemoteCompletionAdapter(
                self.runner_dispatch,
                context=context,
                device_id=selection.connection_id,
            )
            credentials = None
            retry = RetryPolicy(
                max_attempts=1,
                timeout_seconds=self.runner_dispatch.policy.completion_deadline_seconds,
            )
        else:
            adapter, credentials = await self._api_adapter(selection, context)
            retry = RetryPolicy()
        return (
            MeteredAdapter(
                adapter,
                self.connection_usage,
                context.owner_id,
                selection.connection_id,
                estimated_output_tokens=(
                    prepared.inputs.execution.limits.estimated_output_tokens
                    if isinstance(prepared, PreparedModellingRun)
                    else prepared.estimated_output_tokens
                ),
                context=UsageContext(
                    project_id=context.project_id,
                    thread_id=context.thread_id,
                    batch_id=context.batch_id,
                    attempt_id=context.attempt_id,
                    batch_work=context.batch_work,
                ),
            ),
            credentials,
            retry,
        )

    async def _api_adapter(
        self,
        selection: CompletionSelection,
        context: ExecutionContext,
    ) -> tuple[CompletionAdapter, Credentials]:
        factories: dict[Provider, Callable[[], CompletionAdapter]] = {
            "openai": OpenAIAdapter,
            "google": GeminiAdapter,
            "kisski": KISSKIAdapter,
            "anthropic": AnthropicAdapter,
        }
        configured = next(
            (
                (provider, factory)
                for provider, factory in factories.items()
                if provider == selection.provider
            ),
            None,
        )
        if configured is None:
            raise ConnectionUnavailable(
                "connection_provider_unavailable",
                code="connection.provider.unavailable",
            )
        provider, factory = configured
        if selection.connection_id == "installation":
            credentials = self.installation_credentials.get(provider)
            if credentials is None:
                raise ConnectionUnavailable(
                    "installation_connection_unavailable",
                    code="connection.installation.unavailable",
                )
        else:
            if self.connections is None:
                raise ConnectionUnavailable(
                    "connection_unavailable", code="connection.unavailable"
                )
            credentials = await self.connections.credentials(
                context.owner_id, selection.connection_id, provider
            )
        return factory(), credentials

    async def __call__(
        self,
        prepared: PreparedWork,
        context: ExecutionContext,
    ) -> tuple[MongoDocument, bool] | PausedRun:
        needs_provider = (
            prepared.mapping_recipe is None
            if isinstance(prepared, PreparedExtractionRun)
            else not isinstance(prepared, PreparedModellingRun)
            or remaining_modelling_requires_provider(prepared, resume=context.resume)
        )
        search_policy = (
            prepared.inputs.evidence.corpus_search_policy
            if isinstance(prepared, PreparedModellingRun)
            else None
        )
        if search_policy is not None and self.corpus_access is None:
            raise CorpusReadAccessDenied("current corpus search access is unavailable")
        discovered: set[DocumentRef] = set()
        before_sensitive_use: Callable[[], Awaitable[None]] | None = None
        if self.corpus_access is not None:
            references = prepared_evidence_documents(prepared)
            await self.corpus_access.require_frozen_sources(
                context.owner_id, references
            )

            async def require_current_access() -> None:
                assert self.corpus_access is not None
                await self.corpus_access.require_frozen_sources(
                    context.owner_id,
                    (
                        *references,
                        *sorted(discovered, key=lambda item: item.model_dump_json()),
                    ),
                )

            before_sensitive_use = require_current_access
        corpus_search: Callable[[str, int], Awaitable[SearchReceipt]] | None = None
        if (
            isinstance(prepared, PreparedModellingRun)
            and search_policy is not None
            and needs_provider
        ):
            assert self.corpus_access is not None
            search_access = self.corpus_access
            search_scope = prepared.inputs.evidence.sources[0].document
            if (
                prepared.inputs.scope.project_id != search_access.installed.project_id
                or search_scope.corpus_id != search_access.installed.corpus_id
            ):
                raise CorpusReadAccessDenied(
                    "corpus search scope differs from installed source"
                )

            async def search_current(query: str, limit: int) -> SearchReceipt:
                page = await search_access.search_current(
                    context.owner_id,
                    query,
                    limit=limit,
                    policy=search_policy,
                )
                return SearchReceipt(
                    project_id=search_scope.project_id,
                    corpus_id=search_scope.corpus_id,
                    query=query,
                    normalized_query=search_policy.normalized_query(query),
                    limit=limit,
                    visibility_version=page.visibility_version,
                    candidate_count=page.candidate_count,
                    candidate_cap=page.candidate_cap,
                    incomplete=page.incomplete,
                    omission_reasons=page.omission_reasons,
                    hits=tuple(
                        SearchHit(
                            source=source_document(
                                hit.source.document, hit.source.sections
                            ),
                            score=hit.score,
                        )
                        for hit in page.hits
                    ),
                )

            corpus_search = search_current
        credentials = None
        adapter: CompletionAdapter | None = None
        retry_policy = RetryPolicy()
        if needs_provider:
            adapter, credentials, retry_policy = await self._completion_adapter(
                prepared, context
            )
        if adapter is not None and before_sensitive_use is not None:
            adapter = AccessCheckedAdapter(adapter, before_sensitive_use)
        async with AsyncExitStack() as stack:
            service = (
                await stack.enter_async_context(
                    CompletionService(
                        adapter,
                        limiter=self.limiter,
                        policy=retry_policy,
                    )
                )
                if adapter is not None
                else None
            )
            if isinstance(prepared, PreparedExtractionRun):
                if prepared.mapping_recipe is not None:
                    extraction_result = await check_extraction_proposal(
                        prepared,
                        map_source(prepared.mapping_recipe, prepared.source),
                        bounded_executor=run_bounded,
                    )
                else:
                    assert service is not None
                    extraction_result = await run_extraction(
                        prepared,
                        service=service,
                        credentials=credentials,
                        bounded_executor=run_bounded,
                    )
                extraction_output = encode_extraction_result(
                    prepared, extraction_result
                )
                return extraction_output.model_dump(
                    mode="json"
                ), extraction_output.report.valid
            if isinstance(prepared, PreparedModellingRun):
                has_gate = any(
                    stage.review_after for stage in prepared_workflow(prepared).stages
                )
                result = await run_modelling(
                    prepared,
                    execution=ProviderExecution(
                        service,
                        credentials=credentials,
                        before_sensitive_use=before_sensitive_use,
                    ),
                    tool_context=rebuild_modelling_tool_context(prepared),
                    corpus_search=corpus_search,
                    on_discovered=discovered.update,
                    checkpoint=CheckpointPersistence(
                        run_id=context.attempt_id,
                        resume=context.resume,
                        on_checkpoint=context.on_checkpoint
                        if has_gate or context.resume
                        else None,
                    ),
                    bounded_executor=run_bounded,
                )
                if result.status == "paused":
                    return PausedRun()
                durable = encode_modelling_result(prepared, result)
                return durable.model_dump(mode="json"), durable.report.valid
            assert service is not None
            annotation = await run_annotation(
                prepared, service=service, credentials=credentials
            )
            return annotation.model_dump(mode="json"), annotation.report.valid
