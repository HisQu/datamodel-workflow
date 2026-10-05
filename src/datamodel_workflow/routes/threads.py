"""Owner scoped recipe threads and current caller aliases."""

from collections.abc import Awaitable, Callable
from typing import Literal, get_args
from datamodel_workflow.runtime.connection_usage import ConnectionUsageService
from datamodel_workflow.core.usage import UsageContext, UsageSummary
from datamodel_workflow.connections.usage_policy import build_resource_scopes
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.export.service import ExportService
from datamodel_workflow.core.reports import StageReport
from fastapi import APIRouter, Depends, Query, Response
from datamodel_workflow.runtime.user_preferences import build_user_preferences_service
from datamodel_workflow.threads.thread_queries import (
    ThreadListQuery,
    ThreadSort,
    ThreadStatusFilter,
    parse_thread_status,
)
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.pipeline.catalogue import BUILTIN_RECIPES
from datamodel_workflow.pipeline.models import PreparedRun
from datamodel_workflow.steps.models import HumanInput
from datamodel_workflow.runtime.pipeline import PipelineRuntime
from datamodel_workflow.pipeline.models import PrepareCommand
from datamodel_workflow.runtime.pipeline_release import PipelineRelease
from datamodel_workflow.threads.pipeline import RecipeThread, CheckpointBody
from .pipeline import HumanStepInput
from datamodel_workflow.http_transport.errors import domain_errors, map_pipeline_error
from .thread_contracts import (
    AcceptDraft,
    StartIntent,
    AddMessage,
    ReplaceDocuments,
    RunAnnotation,
    RevisionRequest,
    thread_scope_dependency,
)
from .thread_modelling import RunModel, ReviewModel
from .thread_publishing import PublicationTarget
from .thread_extraction import RunExtraction, ReviewExtraction
from .thread_responses import (
    PublicThreadView,
    ThreadEventsView,
    SavedArtifactsView,
    SavedArtifactCandidateView,
    ThreadCapabilities,
    DraftExtractionThreadView,
    CapabilityStages,
    ShareExampleView,
    ContinuationPreview,
    PublicCarriedDraft,
)
from .pipeline_views import displayed_items, public_view
from .thread_item_responses import PublicThreadItemView
from datamodel_workflow.generation.saved_artifacts import SavedArtifactSelector
from datamodel_workflow.generation.prompts import PromptSource
from .pipeline_preview import prepared_preview
from pydantic import Field
from datamodel_workflow.threads.context_models import CarriedMessage
from datamodel_workflow.threads.run_preview import WorkflowPreview


class CompactThread(RevisionRequest):
    operation_id: str = Field(min_length=1, max_length=120)


class SendToDesign(RevisionRequest):
    """Return one exact recorded result to a design recipe with the owner's reason."""

    draft_item_id: str = Field(min_length=1, max_length=180)
    draft_revision: int = Field(strict=True, ge=1)
    reason: str = Field(min_length=1, max_length=16000)
    new_thread_id: str = Field(min_length=1, max_length=120)
    recipe_id: str = Field(min_length=1, max_length=120)
    recipe_source: PromptSource | None = None


class ContinueNew(RevisionRequest):
    new_thread_id: str = Field(min_length=1, max_length=120)


async def usage_summary(
    service: PipelineRuntime,
    owner: ThreadScope,
    thread: RecipeThread,
    kind: Literal["thread", "batch"],
) -> UsageSummary:
    """One owner-scoped projection of the shared usage ledger."""
    meter = ConnectionUsageService(
        service.store.database, resource_policy=service.settings.project.usage_limits
    )
    context = UsageContext(
        project_id=owner.project_id,
        thread_id=thread.thread_id,
        batch_id=thread.batch_id,
    )
    resource = next(
        item
        for item in build_resource_scopes(owner.owner_id, context)
        if item["kind"] == kind
    )
    return await meter.resource_summary(resource)


def create_thread_router(
    *,
    project_id: str,
    service_factory: Callable[[], Awaitable[PipelineRuntime]],
    check_branch: Callable[[str], Awaitable[None]],
    corpus_policy: Callable[[str], Awaitable[bool]] | None = None,
    publication: PublicationTarget | None = None,
    export_service_factory: Callable[[], Awaitable[ExportService]] | None = None,
) -> APIRouter:
    from .extraction_acceptance import create_extraction_acceptance_router
    from .extraction_exports import create_extraction_export_router
    from .extraction_releases import create_extraction_release_router
    from .provenance import create_thread_provenance_router
    from .thread_publishing import create_publishing_router

    scope = thread_scope_dependency(project_id=project_id, corpus_policy=corpus_policy)
    router = APIRouter(prefix="/api/threads", tags=["recipe threads"])

    async def releases() -> PipelineRelease:
        return (await service_factory()).release

    router.include_router(
        create_extraction_release_router(
            scope=scope, service_factory=releases, check_branch=check_branch
        )
    )
    router.include_router(
        create_extraction_acceptance_router(
            scope=scope, service_factory=service_factory, check_branch=check_branch
        )
    )
    router.include_router(
        create_thread_provenance_router(scope=scope, service_factory=service_factory)
    )
    if publication is not None:
        router.include_router(
            create_publishing_router(
                scope=scope,
                service_factory=service_factory,
                check_branch=check_branch,
                target=publication,
            )
        )
    if export_service_factory is not None:
        router.include_router(
            create_extraction_export_router(
                scope=scope,
                service_factory=export_service_factory,
                check_branch=check_branch,
            ),
            prefix="/extraction-exports",
        )

    @router.get("/capabilities", response_model=ThreadCapabilities)
    async def capabilities(owner: ThreadScope = Depends(scope)) -> ThreadCapabilities:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            ready = service.settings.workflow.prompt_source is not None
            reasons = [] if ready else ["recipe.source_unconfigured"]
            return ThreadCapabilities(
                can_save_intent=True,
                max_batch_documents=service.settings.workflow.max_batch_documents,
                annotation_ready=ready,
                reasons=reasons,
                datamodel_generation_ready=ready,
                datamodel_reasons=reasons,
                extraction_ready=ready,
                extraction_reasons=reasons,
                saved_extraction_ready=ready,
                saved_extraction_reasons=reasons,
                stages=CapabilityStages(
                    intent=True, annotation=ready, datamodel=ready, extraction=ready
                ),
            )

    @router.post("", response_model=PublicThreadView)
    @router.post("/intents", response_model=PublicThreadView)
    async def intent(
        body: StartIntent, owner: ThreadScope = Depends(scope)
    ) -> PublicThreadView:
        with domain_errors(map_pipeline_error):
            await check_branch(body.branch)
            service = await service_factory()
            return await public_view(
                service,
                await service.create(
                    body.thread_id,
                    owner,
                    branch=body.branch,
                    recipe_id=body.recipe_id or BUILTIN_RECIPES[body.task],
                    recipe_source=body.recipe_source,
                    context_choice=body.context_choice,
                    document_ids=tuple(body.document_ids),
                    intent=body.intent,
                ),
            )

    @router.get("", response_model=list[PublicThreadView])
    async def listing(
        response: Response,
        branch: str | None = None,
        document_id: str | None = None,
        recipe_id: str | None = None,
        result_type: str | None = None,
        search: str | None = None,
        sort: ThreadSort | None = None,
        status: str | None = Query(
            default=None,
            json_schema_extra={"enum": [*get_args(ThreadStatusFilter), None]},
        ),
        before: str | None = None,
        cursor: str | None = None,
        limit: int = Query(default=50, ge=1, le=200),
        owner: ThreadScope = Depends(scope),
    ) -> list[PublicThreadView]:
        with domain_errors(map_pipeline_error):
            selected_status = parse_thread_status(status)
            service = await service_factory()
            preference_service = build_user_preferences_service(
                service.settings,
                service.store.database,
                service.store.thread_revisions,
                service.results,
            )
            preferences = (await preference_service.read(owner)).preferences
            selected_sort = sort or preferences.thread_sort
            page = await service.store.list_page(
                owner,
                ThreadListQuery(
                    limit=limit,
                    branch=branch,
                    recipe_id=recipe_id,
                    document_id=document_id,
                    result_type=result_type,
                    search=search,
                    status=selected_status,
                    sort=selected_sort,
                    manual_order=preferences.thread_order
                    if selected_sort == "manual"
                    else (),
                ),
                preferences=preferences,
                policy=preference_service.policy,
                cursor=cursor,
                before=before,
            )
            if page.next_cursor is not None:
                response.headers["X-Next-Cursor"] = page.next_cursor
            return [
                (await public_view(service, entry.thread)).model_copy(
                    update={
                        "recipe_id": entry.thread.recipe_id,
                        "name": entry.name,
                        "result_types": entry.result_types,
                        "read_revision": entry.read_revision,
                        "unread": entry.unread,
                    }
                )
                for entry in page.entries
            ]

    async def prepare(
        thread_id: str, body: RunAnnotation | RunModel, owner: ThreadScope
    ) -> tuple[PipelineRuntime, PreparedRun]:
        service = await service_factory()
        thread = await service.store.get(thread_id, owner)
        document_ids = (
            tuple(body.document_ids)
            if isinstance(body, RunModel)
            else (body.target_document_id,)
        )
        selectors = body.artifact_inputs if isinstance(body, RunModel) else {}
        bound_inputs = {
            alias: await service.results.lookup_selector(selector, owner)
            for alias, selector in selectors.items()
        }
        command = PrepareCommand(
            recipe_id=thread.recipe_id,
            selection=body.selection,
            document_ids=document_ids,
            output_choice=body.output_choice,
            context_choice=body.context_choice,
            expected_prepared_sha256=body.expected_prepared_sha256,
            recipe_source=service.recipe_source_for(body.personal_prompt)
            if body.personal_prompt is not None
            else None,
            bound_inputs=bound_inputs,
        )
        return service, await service.prepare(thread_id, owner, command)

    @router.post("/{thread_id}/run", status_code=202, response_model=PublicThreadView)
    async def run_alias(
        thread_id: str, body: RunAnnotation, owner: ThreadScope = Depends(scope)
    ) -> PublicThreadView:
        with domain_errors(map_pipeline_error):
            service, prepared = await prepare(thread_id, body, owner)
            return await public_view(
                service,
                await service.submit(
                    thread_id, owner, body.expected_revision, prepared
                ),
            )

    @router.post("/{thread_id}/model", status_code=202, response_model=PublicThreadView)
    async def model_alias(
        thread_id: str, body: RunModel, owner: ThreadScope = Depends(scope)
    ) -> PublicThreadView:
        with domain_errors(map_pipeline_error):
            service, prepared = await prepare(thread_id, body, owner)
            return await public_view(
                service,
                await service.submit(
                    thread_id, owner, body.expected_revision, prepared
                ),
            )

    @router.post("/{thread_id}/annotation-preview", response_model=WorkflowPreview)
    async def annotation_preview(
        thread_id: str, body: RunAnnotation, owner: ThreadScope = Depends(scope)
    ) -> WorkflowPreview:
        with domain_errors(map_pipeline_error):
            return prepared_preview((await prepare(thread_id, body, owner))[1])

    @router.post("/{thread_id}/model-preview", response_model=WorkflowPreview)
    async def model_preview(
        thread_id: str, body: RunModel, owner: ThreadScope = Depends(scope)
    ) -> WorkflowPreview:
        with domain_errors(map_pipeline_error):
            return prepared_preview((await prepare(thread_id, body, owner))[1])

    @router.post(
        "/{thread_id}/human-input", response_model=PublicThreadView, status_code=202
    )
    async def human(
        thread_id: str, body: HumanStepInput, owner: ThreadScope = Depends(scope)
    ) -> PublicThreadView:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            return await public_view(
                service,
                await service.human(
                    thread_id, owner, body.expected_revision, body.input
                ),
            )

    @router.post(
        "/{thread_id}/extract",
        status_code=202,
        response_model=DraftExtractionThreadView,
    )
    async def extract_alias(
        thread_id: str, body: RunExtraction, owner: ThreadScope = Depends(scope)
    ) -> DraftExtractionThreadView:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            thread = await service.store.get(thread_id, owner)
            await check_branch(thread.branch)
            bound_inputs = {}
            if body.release_sha256 is not None:
                release = await service.release.load_release(
                    owner, body.release_sha256, branch=thread.branch
                )
                if release.candidate.candidate_sha256 != body.candidate_sha256:
                    raise InvalidRequest(
                        "Candidate differs from the selected release",
                        code="pipeline.release_candidate",
                    )
                bound_inputs["model"] = service.registry.codec("release").encode(
                    "released_model", release, StageReport(valid=True)
                )
            command = PrepareCommand(
                recipe_id=thread.recipe_id,
                selection=body.selection,
                document_ids=(body.document_id,),
                output_choice=body.output_choice,
                bound_inputs=bound_inputs,
            )
            prepared = await service.prepare(thread_id, owner, command)
            view = await public_view(
                service,
                await service.submit(
                    thread_id, owner, body.expected_revision, prepared
                ),
            )
            return DraftExtractionThreadView(
                thread=view,
                authority="released" if body.release_sha256 else "draft",
                release_authorized=body.release_sha256 is not None,
            )

    async def review_alias(
        thread_id: str, body: ReviewModel | ReviewExtraction, owner: ThreadScope
    ) -> PublicThreadView:
        service = await service_factory()
        thread = await service.store.get(thread_id, owner)
        if thread.pending_step_id is None:
            raise InvalidRequest("No human step is pending", code="thread.human_input")
        prepared = await service.store.prepared_for(thread)
        pending = next(
            step for step in prepared.steps if step.id == thread.pending_step_id
        )
        target_id = pending.inputs.get("target")
        checkpoints = await service.store.checkpoints(thread)
        target = next(
            (
                checkpoint
                for checkpoint in checkpoints
                if checkpoint.step_id == target_id
            ),
            None,
        )
        item = next(
            (
                item.body
                for item in thread.items
                if isinstance(item.body, CheckpointBody)
                and target is not None
                and item.body.run_id == target.run_id
                and item.body.ordinal == target.ordinal
            ),
            None,
        )
        if (
            target is None
            or item is None
            or item.item_id != body.draft_item_id
            or body.draft_revision != target.ordinal + 1
        ):
            raise InvalidRequest(
                "Review must name the exact pending result", code="thread.review_target"
            )
        supplied = HumanInput(
            step_id=thread.pending_step_id,
            actor_id=owner.owner_id,
            reason="Human review",
            payload={
                "decision": {"reviewed": "accept", "changes_requested": "change"}[
                    body.decision
                ]
            },
        )
        return await public_view(
            service,
            await service.human(thread_id, owner, body.expected_revision, supplied),
        )

    @router.post(
        "/{thread_id}/review", status_code=202, response_model=PublicThreadView
    )
    async def review(
        thread_id: str, body: ReviewModel, owner: ThreadScope = Depends(scope)
    ) -> PublicThreadView:
        with domain_errors(map_pipeline_error):
            return await review_alias(thread_id, body, owner)

    @router.post(
        "/{thread_id}/extraction-review",
        status_code=202,
        response_model=DraftExtractionThreadView,
    )
    async def extraction_review(
        thread_id: str, body: ReviewExtraction, owner: ThreadScope = Depends(scope)
    ) -> DraftExtractionThreadView:
        with domain_errors(map_pipeline_error):
            return DraftExtractionThreadView(
                thread=await review_alias(thread_id, body, owner),
                authority="draft",
                release_authorized=False,
            )

    @router.post("/{thread_id}/messages", response_model=PublicThreadView)
    async def message(
        thread_id: str, body: AddMessage, owner: ThreadScope = Depends(scope)
    ) -> PublicThreadView:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            return await public_view(
                service,
                await service.add_message(
                    thread_id, owner, body.expected_revision, body.message_id, body.text
                ),
            )

    @router.put("/{thread_id}/documents", response_model=PublicThreadView)
    async def documents(
        thread_id: str, body: ReplaceDocuments, owner: ThreadScope = Depends(scope)
    ) -> PublicThreadView:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            return await public_view(
                service,
                await service.replace_documents(
                    thread_id,
                    owner,
                    body.expected_revision,
                    tuple(body.document_ids),
                    refresh_document_ids=tuple(body.refresh_document_ids),
                    operation_id=body.operation_id,
                ),
            )

    @router.post("/{thread_id}/retry", status_code=202, response_model=PublicThreadView)
    async def retry(
        thread_id: str, body: RevisionRequest, owner: ThreadScope = Depends(scope)
    ) -> PublicThreadView:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            return await public_view(
                service, await service.retry(thread_id, owner, body.expected_revision)
            )

    @router.post(
        "/{thread_id}/accept", status_code=202, response_model=PublicThreadView
    )
    @router.post(
        "/{thread_id}/share-example", status_code=202, response_model=PublicThreadView
    )
    async def accept(
        thread_id: str, body: AcceptDraft, owner: ThreadScope = Depends(scope)
    ) -> PublicThreadView:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            thread = await service.store.get(thread_id, owner)
            return await public_view(
                service,
                await service.approve_result(
                    thread_id,
                    owner,
                    thread.revision,
                    body.draft_item_id,
                    body.draft_revision,
                    body.operation_id,
                ),
            )

    @router.get("/{thread_id}/share-example", response_model=ShareExampleView)
    async def share_state(
        thread_id: str, owner: ThreadScope = Depends(scope)
    ) -> ShareExampleView:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            state = await service.share_example_state(thread_id, owner)
            return ShareExampleView(**state.model_dump())

    @router.post("/{thread_id}/continue", response_model=PublicThreadView)
    async def continue_thread(
        thread_id: str, body: RevisionRequest, owner: ThreadScope = Depends(scope)
    ) -> PublicThreadView:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            return await public_view(
                service,
                await service.continue_run(thread_id, owner, body.expected_revision),
            )

    @router.post("/{thread_id}/compact", response_model=PublicThreadView)
    async def compact(
        thread_id: str, body: CompactThread, owner: ThreadScope = Depends(scope)
    ) -> PublicThreadView:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            return await public_view(
                service,
                await service.continue_run(
                    thread_id,
                    owner,
                    body.expected_revision,
                    compact=True,
                    operation_id=body.operation_id,
                ),
            )

    @router.post("/{thread_id}/continue-in-new-thread", response_model=PublicThreadView)
    async def continue_new(
        thread_id: str, body: ContinueNew, owner: ThreadScope = Depends(scope)
    ) -> PublicThreadView:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            return await public_view(
                service,
                await service.continue_run(
                    thread_id,
                    owner,
                    body.expected_revision,
                    new_thread_id=body.new_thread_id,
                ),
            )

    @router.post("/{thread_id}/send-to-design", response_model=PublicThreadView)
    async def send_to_design(
        thread_id: str, body: SendToDesign, owner: ThreadScope = Depends(scope)
    ) -> PublicThreadView:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            thread = await service.store.get(thread_id, owner)
            await check_branch(thread.branch)
            await service.send_selected_to_design(
                thread_id,
                owner,
                body.expected_revision,
                draft_item_id=body.draft_item_id,
                draft_revision=body.draft_revision,
                reason=body.reason,
                new_thread_id=body.new_thread_id,
                recipe_id=body.recipe_id,
                recipe_source=body.recipe_source,
            )
            return await public_view(
                service, await service.store.get(body.new_thread_id, owner)
            )

    @router.get("/{thread_id}/continuation-preview", response_model=ContinuationPreview)
    async def continuation_preview(
        thread_id: str, owner: ThreadScope = Depends(scope)
    ) -> ContinuationPreview:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            thread = await service.store.get(thread_id, owner)
            view = await public_view(service, thread)
            messages = [
                CarriedMessage(
                    thread_id=thread_id,
                    item_id=item.body.message_id,
                    text=item.body.text,
                )
                for item in thread.items
                if item.body.type == "message"
            ]
            return ContinuationPreview(
                schema_version=1,
                original_intent=CarriedMessage(
                    thread_id=thread_id, item_id="intent", text=thread.intent
                ),
                active_corrections=(),
                pending_notes=tuple(messages),
                current_draft=PublicCarriedDraft(
                    thread_id=thread_id,
                    item_id=view.current_draft.item_id,
                    revision=view.current_draft.revision,
                )
                if view.current_draft
                else None,
                questions=(),
                unresolved=(),
                source_refs=thread.documents,
            )

    @router.post("/{thread_id}/cancel", response_model=PublicThreadView)
    async def cancel(
        thread_id: str, body: RevisionRequest, owner: ThreadScope = Depends(scope)
    ) -> PublicThreadView:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            return await public_view(
                service,
                await service.cancel(
                    thread_id, owner, body.expected_revision, "Owner cancelled run"
                ),
            )

    @router.get("/{thread_id}/items", response_model=list[PublicThreadItemView])
    async def items(
        thread_id: str,
        after_sequence: int = Query(default=0, ge=0),
        limit: int = Query(default=100, ge=1, le=200),
        owner: ThreadScope = Depends(scope),
    ) -> list[PublicThreadItemView]:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            thread = await service.store.history(
                thread_id, owner, after_sequence=after_sequence, limit=limit
            )
            return await displayed_items(service, thread)

    @router.get("/{thread_id}/events", response_model=ThreadEventsView)
    async def events(
        thread_id: str,
        after_sequence: int = Query(default=0, ge=0),
        limit: int = Query(default=100, ge=1, le=200),
        owner: ThreadScope = Depends(scope),
    ) -> ThreadEventsView:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            thread = await service.store.history(
                thread_id, owner, after_sequence=after_sequence, limit=limit
            )
            selected = await displayed_items(service, thread)
            return ThreadEventsView(
                thread=await public_view(service, thread),
                items=selected,
                next_sequence=selected[-1].root.sequence
                if selected
                else after_sequence,
            )

    @router.get("/{thread_id}/usage", response_model=UsageSummary)
    async def usage(
        thread_id: str, owner: ThreadScope = Depends(scope)
    ) -> UsageSummary:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            thread = await service.store.get(thread_id, owner)
            await check_branch(thread.branch)
            return await usage_summary(service, owner, thread, "thread")

    @router.get("/{thread_id}/saved-artifacts", response_model=SavedArtifactsView)
    async def saved_artifacts(
        thread_id: str,
        kind: str,
        after_sequence: int = Query(default=0, ge=0),
        limit: int = Query(default=50, ge=1, le=200),
        owner: ThreadScope = Depends(scope),
    ) -> SavedArtifactsView:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            service.registry.codec(kind)
            thread = await service.store.get(thread_id, owner)
            checkpoints = (
                await service.store.checkpoints(thread) if thread.prepared else ()
            )
            selected = [
                checkpoint
                for checkpoint in checkpoints
                if checkpoint.result is not None
                and checkpoint.result.reference.kind == kind
                and checkpoint.ordinal + 1 > after_sequence
            ][:limit]
            return SavedArtifactsView(
                items=[
                    SavedArtifactCandidateView(
                        selector=SavedArtifactSelector(
                            thread_id=thread_id,
                            item_id=checkpoint.result.reference.origin.item_id,
                            stage_id=checkpoint.step_id,
                            sha256=checkpoint.result.reference.sha256,
                        ),
                        kind=kind,
                        source_type="stage_checkpoint",
                        draft_revision=checkpoint.ordinal + 1,
                        summary=checkpoint.step_id,
                    )
                    for checkpoint in selected
                    if checkpoint.result is not None
                    and checkpoint.result.reference.origin
                ],
                next_after_sequence=selected[-1].ordinal + 1
                if len(selected) == limit
                else None,
            )

    @router.get("/{thread_id}", response_model=PublicThreadView)
    async def status(
        thread_id: str, owner: ThreadScope = Depends(scope)
    ) -> PublicThreadView:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            return await public_view(service, await service.store.get(thread_id, owner))

    return router
