"""Explicit thread API for the separately owned inbox frontend and local Swagger checks."""

from __future__ import annotations

from ..connections.usage import ConnectionUsageService
from ..connections.usage_models import UsageContext, UsageSummary
from ..runtime.bounded_execution import run_bounded
from datamodel_workflow.core.errors import InvalidRequest

from collections.abc import Awaitable, Callable
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from ..corpus.models import CorpusReadAccessDenied
from ..generation.context import PreparedRun
from ..generation.modelling_inputs import PreparedModellingRun
from datamodel_workflow.threads.models import AcceptCommand, ThreadCreate
from datamodel_workflow.core.scopes import AcceptedScope, ThreadScope
from ..threads.modelling_drafts import reviewed_cq_output, reviewed_model_output
from ..threads.modelling_drafts import load_saved_modelling_draft
from ..threads.records import ThreadRecord, may_reselect_after_connection_failure
from ..threads.repository import ThreadConflict, ThreadIntentIdentity
from ..threads.run_preview import (
    WorkflowPreview,
    prepared_input_sha256,
    prepared_preview,
)
from ..threads.service import ThreadService
from ..export.service import ExportService
from .thread_continuation import create_continuation_router
from .thread_dependencies import (
    ThreadServices,
    ThreadPreparations,
    ThreadSources,
    ExtractionPreparations,
)
from .thread_contracts import (
    AcceptDraft,
    AddMessage,
    CopyDraft,
    EditDraft,
    ReplaceDocuments,
    RevisionRequest,
    RunAnnotation,
    StartIntent,
    ThreadListingQuery,
    public_thread,
    thread_errors,
    thread_scope_dependency,
)
from ..threads.commands import StartAnnotation
from .thread_modelling import create_modelling_router
from .thread_extraction import (
    create_extraction_router,
)
from .extraction_releases import create_extraction_release_router
from .extraction_acceptance import create_extraction_acceptance_router
from .thread_responses import (
    AcceptanceReceipt,
    AnnotationPreparationView,
    PublicThreadView,
    PublicThreadItemView,
    ShareExampleView,
    ThreadCapabilities,
    ThreadEventsView,
    public_items,
)


def _require_annotation_turn(thread: ThreadRecord, expected_revision: int) -> None:
    """Only an unchanged, unstarted annotation intent may be prepared."""
    if thread.revision != expected_revision:
        raise ThreadConflict("stale thread revision", thread)
    if thread.task != "annotation":
        raise ThreadConflict("datamodel generation is unavailable", thread)
    if thread.status != "needs_input" or (
        thread.work and not may_reselect_after_connection_failure(thread)
    ):
        raise ThreadConflict("saved intent already has an annotation run", thread)


def create_thread_router(
    *,
    project_id: str,
    services: ThreadServices,
    preparations: ThreadPreparations,
    sources: ThreadSources = ThreadSources(),
    capabilities: Callable[[], dict[str, object]] | None = None,
    extraction: ExtractionPreparations = ExtractionPreparations(),
    publication_repository: str | None = None,
    export_service_factory: Callable[[], Awaitable[ExportService]] | None = None,
) -> APIRouter:
    service_factory, check_branch = services.service_factory, services.check_branch
    corpus_policy, check_frozen_sources = (
        services.corpus_policy,
        services.check_frozen_sources,
    )
    catalogue_reader, usage_policy = services.catalogue_reader, services.usage_policy
    prepare, prepare_model = preparations.annotation, preparations.modelling
    load_documents, normalize_document_id, corpus_id = (
        sources.load_documents,
        sources.normalize_document_id,
        sources.corpus_id,
    )
    extraction_candidate, saved_extraction_candidate = (
        extraction.candidate,
        extraction.saved_candidate,
    )
    prepare_extraction, prepare_released_extraction = (
        extraction.run,
        extraction.released,
    )
    prepare_published_extraction = extraction.published
    router = APIRouter(prefix="/api/threads", tags=["reviewed annotation workflow"])
    scope = thread_scope_dependency(project_id=project_id, corpus_policy=corpus_policy)

    def canonical_ids(document_ids: list[str]) -> list[str]:
        resolved = [
            normalize_document_id(identifier) if normalize_document_id else identifier
            for identifier in document_ids
        ]
        if len(set(resolved)) != len(resolved):
            raise InvalidRequest(
                "select distinct source documents", code="thread.sources.id_duplicate"
            )
        return resolved

    router.include_router(
        create_modelling_router(
            scope=scope,
            service_factory=service_factory,
            check_branch=check_branch,
            prepare=prepare_model,
            check_frozen_sources=check_frozen_sources,
            catalogue_reader=catalogue_reader,
        )
    )
    router.include_router(
        create_continuation_router(
            scope=scope,
            service_factory=service_factory,
            check_branch=check_branch,
        )
    )
    if export_service_factory is not None:
        from .extraction_exports import create_extraction_export_router

        router.include_router(
            create_extraction_export_router(
                scope=scope,
                service_factory=export_service_factory,
                check_branch=check_branch,
            ),
            prefix="/extraction-exports",
        )
    if extraction_candidate is not None and prepare_extraction is not None:
        if (
            prepare_published_extraction is not None
            and check_frozen_sources is not None
        ):
            router.include_router(
                create_extraction_release_router(
                    scope=scope,
                    service_factory=service_factory,
                    check_branch=check_branch,
                    prepare=prepare_published_extraction,
                    check_sources=check_frozen_sources,
                )
            )
        router.include_router(
            create_extraction_acceptance_router(
                scope=scope,
                service_factory=service_factory,
                check_branch=check_branch,
            )
        )
        router.include_router(
            create_extraction_router(
                scope=scope,
                service_factory=service_factory,
                check_branch=check_branch,
                candidate_factory=extraction_candidate,
                prepare_run=prepare_extraction,
                saved_candidate_factory=saved_extraction_candidate,
                prepare_released_run=prepare_released_extraction,
                prepare_published=prepare_published_extraction,
            )
        )
    if publication_repository is not None:
        from ..branch_storage import BRANCH_REGISTRY_COLLECTION
        from ..runtime.github_publisher import GitHubPublisher
        from ..publishing.operations import MongoPublicationOperations
        from .thread_publishing import create_publishing_router

        router.include_router(
            create_publishing_router(
                bounded_executor=run_bounded,
                scope=scope,
                service_factory=service_factory,
                check_branch=check_branch,
                repository=publication_repository,
                git=GitHubPublisher(publication_repository),
                operations_factory=lambda service: MongoPublicationOperations(
                    service.repository.threads.database,
                    registry_collection=BRANCH_REGISTRY_COLLECTION,
                ),
                check_frozen_sources=check_frozen_sources,
            )
        )

    @router.get("/{thread_id}/usage", response_model=UsageSummary)
    async def usage(
        thread_id: str, owner: ThreadScope = Depends(scope)
    ) -> UsageSummary:
        with thread_errors():
            service = await service_factory()
            thread = await service.repository.get(thread_id, owner)
            await check_branch(thread.branch)
            meter = ConnectionUsageService(
                service.repository.threads.database, resource_policy=usage_policy
            )
            context = UsageContext(project_id=owner.project_id, thread_id=thread_id)
            resource = next(
                item
                for item in meter.resource_scopes(owner.owner_id, context)
                if item["kind"] == "thread"
            )
            return await meter.resource_summary(resource)

    @router.post("/preview", response_model=AnnotationPreparationView)
    async def preview(
        body: StartAnnotation, owner: ThreadScope = Depends(scope)
    ) -> AnnotationPreparationView:
        with thread_errors():
            await check_branch(body.branch)
            return AnnotationPreparationView.model_validate(await prepare(body, owner))

    @router.post(
        "",
        status_code=202,
        response_model=PublicThreadView,
        response_model_exclude_unset=True,
    )
    async def start(
        body: StartAnnotation, owner: ThreadScope = Depends(scope)
    ) -> PublicThreadView:
        with thread_errors():
            await check_branch(body.branch)
            prepared = await prepare(body, owner)
            service = await service_factory()
            thread = await service.start(
                ThreadCreate(
                    **owner.model_dump(),
                    thread_id=body.thread_id,
                    task="annotation",
                    branch=body.branch,
                    documents=(prepared.document,),
                    initial_message=body.intent,
                    lane=body.lane,
                ),
                prepared,
            )
            return public_thread(thread)

    @router.post(
        "/intents",
        status_code=201,
        response_model=PublicThreadView,
        response_model_exclude_unset=True,
    )
    async def start_intent(
        body: StartIntent, owner: ThreadScope = Depends(scope)
    ) -> PublicThreadView:
        with thread_errors():
            await check_branch(body.branch)
            document_ids = canonical_ids(body.document_ids)
            service = await service_factory()
            existing = await service.repository.find_existing_intent(
                body.thread_id,
                owner,
                ThreadIntentIdentity(
                    task=body.task,
                    branch=body.branch,
                    document_ids=tuple(document_ids),
                    initial_message=body.intent,
                    model_draft=body.model_draft,
                ),
            )
            if existing is not None:
                return public_thread(existing)
            if body.model_draft is not None:
                await load_saved_modelling_draft(
                    service.repository,
                    owner,
                    body.model_draft,
                    body.branch,
                    check_frozen_sources=check_frozen_sources,
                )
            if load_documents is None:
                raise HTTPException(503, "Source document loader unavailable")
            documents = await load_documents(document_ids, owner)
            return public_thread(
                await service.repository.create(
                    ThreadCreate(
                        **owner.model_dump(),
                        thread_id=body.thread_id,
                        task=body.task,
                        branch=body.branch,
                        documents=documents,
                        initial_message=body.intent,
                        initial_status="needs_input",
                        model_draft=body.model_draft,
                    )
                )
            )

    @router.get("/capabilities", response_model=ThreadCapabilities)
    async def get_capabilities(
        owner: ThreadScope = Depends(scope),
    ) -> ThreadCapabilities:
        _ = owner
        return ThreadCapabilities.model_validate(
            capabilities()
            if capabilities is not None
            else {
                "can_save_intent": load_documents is not None,
                "annotation_ready": False,
                "datamodel_generation_ready": False,
                "reasons": ["configuration_unavailable"],
                "stages": {
                    "intent": load_documents is not None,
                    "annotation": False,
                    "datamodel": False,
                },
            }
        )

    @router.get(
        "", response_model=list[PublicThreadView], response_model_exclude_unset=True
    )
    async def listing(
        query: Annotated[ThreadListingQuery, Query()],
        owner: ThreadScope = Depends(scope),
    ) -> list[PublicThreadView]:
        with thread_errors():
            service = await service_factory()
            rows = await service.repository.list_for(
                owner,
                corpus_id=corpus_id,
                page=query.page(),
                filters=query.filters(),
                recipe=query.recipe(),
            )
            return [public_thread(row) for row in rows]

    @router.get(
        "/{thread_id}",
        response_model=PublicThreadView,
        response_model_exclude_unset=True,
    )
    async def status(
        thread_id: str, owner: ThreadScope = Depends(scope)
    ) -> PublicThreadView:
        with thread_errors():
            service = await service_factory()
            return public_thread(await service.repository.get(thread_id, owner))

    @router.put(
        "/{thread_id}/documents",
        response_model=PublicThreadView,
        response_model_exclude_unset=True,
    )
    async def replace_documents(
        thread_id: str,
        body: ReplaceDocuments,
        owner: ThreadScope = Depends(scope),
    ) -> PublicThreadView:
        with thread_errors():
            document_ids = canonical_ids(body.document_ids)
            refresh_document_ids = canonical_ids(body.refresh_document_ids)
            service = await service_factory()
            thread = await service.repository.get(thread_id, owner)
            if thread.revision != body.expected_revision:
                raise ThreadConflict("stale thread revision", thread)
            await check_branch(thread.branch)
            if load_documents is None:
                raise HTTPException(503, "Source document loader unavailable")
            old = {
                normalize_document_id(doc.document_id)
                if normalize_document_id
                else doc.document_id: doc
                for doc in thread.documents
            }
            if len(old) != len(thread.documents):
                raise InvalidRequest(
                    "linked source aliases are ambiguous",
                    code="thread.sources.alias_ambiguous",
                )
            refreshed = set(refresh_document_ids)
            if not refreshed.issubset(old):
                raise InvalidRequest(
                    "only linked sources can be refreshed",
                    code="thread.sources.refresh_not_linked",
                )
            new_ids = [
                identifier
                for identifier in document_ids
                if identifier not in old or identifier in refreshed
            ]
            loaded = await load_documents(new_ids, owner) if new_ids else ()
            new = {doc.document_id: doc for doc in loaded}
            documents = tuple((old | new)[identifier] for identifier in document_ids)
            return public_thread(
                await service.repository.replace_documents(
                    thread_id,
                    owner,
                    documents,
                    body.expected_revision,
                )
            )

    @router.post(
        "/{thread_id}/messages",
        response_model=PublicThreadView,
        response_model_exclude_unset=True,
    )
    async def add_message(
        thread_id: str,
        body: AddMessage,
        owner: ThreadScope = Depends(scope),
    ) -> PublicThreadView:
        with thread_errors():
            service = await service_factory()
            thread = await service.repository.get(thread_id, owner)
            await check_branch(thread.branch)
            await service.repository.add_message(
                thread_id,
                owner,
                body.text,
                body.expected_revision,
                item_id=body.message_id,
                notes_only=True,
            )
            return public_thread(await service.repository.get(thread_id, owner))

    async def prepared_annotation_turn(
        thread_id: str,
        body: RunAnnotation,
        owner: ThreadScope,
    ) -> tuple[ThreadService, PreparedRun]:
        service = await service_factory()
        thread = await service.repository.get(thread_id, owner)
        _require_annotation_turn(thread, body.expected_revision)
        await check_branch(thread.branch)
        targets = [
            doc
            for doc in thread.documents
            if doc.document_id == body.target_document_id
        ]
        if len(targets) != 1:
            raise InvalidRequest(
                "target document is not linked to this thread",
                code="thread.sources.target_not_linked",
            )
        items = await service.repository.items_for(thread_id, owner, limit=1000)
        if not items or items[0].type != "user_message":
            raise ThreadConflict("initial intent item is missing", thread)
        if len(items) == 1000 and await service.repository.items_for(
            thread_id, owner, after_sequence=items[-1].sequence, limit=1
        ):
            raise ThreadConflict("thread exceeds the first-run item limit", thread)
        intent = "\n\n".join(
            item.body.text for item in items if item.type == "user_message"
        )
        if len(intent) > 16000:
            raise ThreadConflict(
                "saved intent exceeds the annotation input limit", thread
            )
        prepared = await prepare(
            StartAnnotation(
                thread_id=thread_id,
                document_id=body.target_document_id,
                branch=thread.branch,
                intent=intent,
                selection=body.selection,
                output_choice=body.output_choice,
                personal_prompt=body.personal_prompt,
                context_choice=body.context_choice,
                lane=thread.lane,
            ),
            owner,
        )
        if prepared.document != targets[0]:
            raise ThreadConflict("source changed since the thread linked it", thread)
        return service, prepared

    @router.post(
        "/{thread_id}/annotation-preview",
        response_model=WorkflowPreview,
        response_model_exclude_unset=True,
    )
    async def annotation_preview(
        thread_id: str,
        body: RunAnnotation,
        owner: ThreadScope = Depends(scope),
    ) -> WorkflowPreview:
        with thread_errors():
            _, prepared = await prepared_annotation_turn(thread_id, body, owner)
            return prepared_preview(prepared)

    @router.post(
        "/{thread_id}/run",
        status_code=202,
        response_model=PublicThreadView,
        response_model_exclude_unset=True,
    )
    async def run_saved(
        thread_id: str,
        body: RunAnnotation,
        owner: ThreadScope = Depends(scope),
    ) -> PublicThreadView:
        with thread_errors():
            service, prepared = await prepared_annotation_turn(thread_id, body, owner)
            if (
                body.expected_prepared_sha256 is not None
                and prepared_input_sha256(prepared) != body.expected_prepared_sha256
            ):
                raise ThreadConflict("prepared annotation changed since preview")
            return public_thread(
                await service.run_prepared(
                    thread_id,
                    owner,
                    prepared,
                    body.expected_revision,
                )
            )

    @router.get("/{thread_id}/items", response_model=list[PublicThreadItemView])
    async def items(
        thread_id: str,
        after_sequence: int = Query(default=0, ge=0),
        limit: int = Query(default=100, ge=1, le=200),
        item_type: Literal["cq_decision"] | None = Query(default=None, alias="type"),
        owner: ThreadScope = Depends(scope),
    ) -> list[PublicThreadItemView]:
        with thread_errors():
            service = await service_factory()
            records = await service.repository.items_for(
                thread_id,
                owner,
                after_sequence=after_sequence,
                limit=limit,
                item_type=item_type,
            )
            thread = await service.repository.get(thread_id, owner)
            return await public_items(service.repository, thread, records)

    @router.get(
        "/{thread_id}/events",
        response_model=ThreadEventsView,
        response_model_exclude_unset=True,
    )
    async def events(
        thread_id: str,
        after_sequence: int = Query(default=0, ge=0),
        limit: int = Query(default=100, ge=1, le=200),
        owner: ThreadScope = Depends(scope),
    ) -> ThreadEventsView:
        """Replayable cursor events and status use the same audited thread state."""
        with thread_errors():
            service = await service_factory()
            records = await service.repository.items_for(
                thread_id, owner, after_sequence=after_sequence, limit=limit
            )
            thread = await service.repository.get(thread_id, owner)
            return ThreadEventsView(
                thread=public_thread(thread),
                items=await public_items(service.repository, thread, records),
                next_sequence=records[-1].sequence if records else after_sequence,
            )

    @router.put(
        "/{thread_id}/draft",
        response_model=PublicThreadView,
        response_model_exclude_unset=True,
    )
    async def edit(
        thread_id: str, body: EditDraft, owner: ThreadScope = Depends(scope)
    ) -> PublicThreadView:
        with thread_errors():
            service = await service_factory()
            thread = await service.repository.get(thread_id, owner)
            await check_branch(thread.branch)
            return public_thread(
                await service.edit(
                    thread_id,
                    owner,
                    draft=body.draft,
                    expected_revision=body.expected_revision,
                )
            )

    @router.post("/{thread_id}/accept", response_model=AcceptanceReceipt)
    async def accept(
        thread_id: str, body: AcceptDraft, owner: ThreadScope = Depends(scope)
    ) -> AcceptanceReceipt:
        with thread_errors():
            service = await service_factory()
            thread = await service.repository.get(thread_id, owner)
            await check_branch(thread.branch)
            if not thread.work:
                raise HTTPException(409, "Thread has no prepared annotation run")
            prepared = await service.repository.prepared_for(thread)
            if not isinstance(prepared, PreparedRun):
                raise HTTPException(
                    409, "Only annotation drafts use this acceptance route"
                )
            return AcceptanceReceipt.from_wire(
                await service.accept(
                    AcceptCommand(
                        **owner.model_dump(),
                        **body.model_dump(),
                        thread_id=thread_id,
                        document=prepared.document,
                    )
                )
            )

    async def research_example_scope(
        service: ThreadService,
        thread_id: str,
        owner: ThreadScope,
    ) -> tuple[ThreadRecord, AcceptedScope | None]:
        thread = await service.repository.get(thread_id, owner)
        await check_branch(thread.branch)
        if thread.task != "datamodel" or thread.status != "accepted":
            return thread, None
        work = thread.work
        prepared = (
            await service.repository.prepared_for(thread) if work is not None else None
        )
        if (
            not isinstance(prepared, PreparedModellingRun)
            or len(prepared.inputs.evidence.sources) != 1
        ):
            return thread, None
        current = thread.current_draft
        draft = (
            await service.repository.item_for(thread, current.item_id)
            if current
            else None
        )
        kind = (
            draft.body.content.kind
            if draft is not None and draft.type == "draft"
            else None
        )
        task = (
            {"datamodel": "datamodel", "cqs": "cq"}.get(kind)
            if isinstance(kind, str)
            else None
        )
        if task is None:
            return thread, None
        return thread, AcceptedScope(
            project_id=owner.project_id,
            branch=thread.branch,
            task=task,
            snapshot_sha256=prepared.inputs.scope.snapshot.closure_sha256,
            document=prepared.inputs.evidence.sources[0].document,
        )

    @router.get("/{thread_id}/share-example", response_model=ShareExampleView)
    async def research_example_state(
        thread_id: str,
        owner: ThreadScope = Depends(scope),
    ) -> ShareExampleView:
        with thread_errors():
            service = await service_factory()
            thread, accepted_scope = await research_example_scope(
                service, thread_id, owner
            )
            if accepted_scope is None:
                return ShareExampleView(
                    eligible=False, shared=False, accepted_revision=0
                )
            record = await service.acceptance.accepted_state(accepted_scope)
            producer = record.get("provenance", {}) if record else {}
            current = thread.current_draft
            eligible = False
            if current:
                try:
                    loader = (
                        reviewed_cq_output
                        if accepted_scope.task == "cq"
                        else reviewed_model_output
                    )
                    await loader(
                        service.repository,
                        thread_id,
                        owner,
                        draft_item_id=current.item_id,
                        draft_revision=current.revision,
                        check_frozen_sources=service.acceptance.check_sources,
                    )
                    eligible = True
                except (ThreadConflict, CorpusReadAccessDenied):
                    pass
            return ShareExampleView(
                eligible=eligible,
                shared=bool(
                    record
                    and current is not None
                    and producer.get("thread_id") == thread_id
                    and producer.get("draft_item_id") == current.item_id
                    and producer.get("draft_revision") == current.revision
                ),
                accepted_revision=record.get("revision", 0) if record else 0,
            )

    @router.post("/{thread_id}/share-example", response_model=AcceptanceReceipt)
    async def share_research_example(
        thread_id: str,
        body: AcceptDraft,
        owner: ThreadScope = Depends(scope),
    ) -> AcceptanceReceipt:
        with thread_errors():
            service = await service_factory()
            _, accepted_scope = await research_example_scope(service, thread_id, owner)
            if accepted_scope is None:
                raise ThreadConflict(
                    "research example requires one reviewed primary source"
                )
            share = {
                "datamodel": service.acceptance.share_model,
                "cq": service.acceptance.share_cq,
            }[accepted_scope.task]
            return AcceptanceReceipt.from_wire(
                await share(
                    AcceptCommand(
                        **owner.model_dump(),
                        **body.model_dump(),
                        thread_id=thread_id,
                        document=accepted_scope.document,
                    )
                )
            )

    @router.post(
        "/{thread_id}/retry",
        status_code=202,
        response_model=PublicThreadView,
        response_model_exclude_unset=True,
    )
    async def retry(
        thread_id: str, body: RevisionRequest, owner: ThreadScope = Depends(scope)
    ) -> PublicThreadView:
        with thread_errors():
            service = await service_factory()
            thread = await service.repository.get(thread_id, owner)
            await check_branch(thread.branch)
            if not thread.work:
                raise HTTPException(409, "Thread has no prepared annotation run")
            return public_thread(
                await service.retry(
                    thread_id,
                    owner,
                    await service.repository.prepared_for(thread),
                    body.expected_revision,
                )
            )

    @router.post(
        "/{thread_id}/copy",
        response_model=PublicThreadView,
        response_model_exclude_unset=True,
    )
    async def copy(
        thread_id: str, body: CopyDraft, owner: ThreadScope = Depends(scope)
    ) -> PublicThreadView:
        with thread_errors():
            await check_branch(body.branch)
            service = await service_factory()
            return public_thread(
                await service.copy(
                    thread_id,
                    owner,
                    new_thread_id=body.new_thread_id,
                    branch=body.branch,
                )
            )

    @router.post(
        "/{thread_id}/{action}",
        response_model=PublicThreadView,
        response_model_exclude_unset=True,
    )
    async def action(
        thread_id: str,
        action: Literal["cancel", "reject"],
        body: RevisionRequest,
        owner: ThreadScope = Depends(scope),
    ) -> PublicThreadView:
        with thread_errors():
            service = await service_factory()
            return public_thread(
                await service.change_status(
                    thread_id,
                    owner,
                    action=action,
                    expected_revision=body.expected_revision,
                )
            )

    return router
