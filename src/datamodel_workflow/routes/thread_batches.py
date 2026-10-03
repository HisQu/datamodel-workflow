"""The same recipe preparation over a document cohort."""

from collections.abc import Awaitable, Callable
from fastapi import APIRouter, Depends
from datamodel_workflow.core.errors import InvalidRequest, ResourceNotFound
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.pipeline.catalogue import BUILTIN_RECIPES, LEGACY_TASKS
from datamodel_workflow.pipeline.models import AutomationPolicy
from datamodel_workflow.runtime.pipeline import (
    PipelineRuntime,
    PrepareCommand,
    batch_input_sha256,
)
from typing import Literal
from pydantic import Field
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.generation.context import (
    CompletionSelection,
    WorkflowContextChoice,
)
from datamodel_workflow.generation.prompts import PersonalPromptChoice
from datamodel_workflow.core.limits import OutputChoice
from datamodel_workflow.threads.models import ModellingDraftRef
from datamodel_workflow.generation.saved_artifacts import SavedArtifactSelector
from datamodel_workflow.threads.cq.contracts import ThreadDecisionCQSource
from datamodel_workflow.threads.pipeline import RecipeThread
from datamodel_workflow.threads.preparation import external_input_aliases
from .thread_contracts import RequestModel, thread_scope_dependency
from .pipeline_preview import prepared_preview
from .thread_responses import (
    BatchMemberView,
    BatchPreviewItem,
    DatamodelBatchPreview,
    ThreadBatchView,
)
from datamodel_workflow.core.usage import UsageSummary
from .pipeline_views import public_thread
from .threads import usage_summary
from datamodel_workflow.http_transport.errors import domain_errors, map_pipeline_error


class BatchMemberInputs(FrozenModel):
    artifact_inputs: dict[str, SavedArtifactSelector] = Field(default_factory=dict)
    cq_decision: ThreadDecisionCQSource | None = None


class BatchRequest(FrozenModel, RequestModel):
    branch: str = Field(default="main", min_length=1, max_length=120)
    task: Literal["annotation", "datamodel", "extraction"] = "annotation"
    document_ids: list[str] = Field(min_length=1)
    intent: str = Field(min_length=1, max_length=16000)
    selection: CompletionSelection | None = None
    output_choice: OutputChoice | None = None
    personal_prompt: PersonalPromptChoice | None = None
    context_choice: WorkflowContextChoice | None = None
    model_draft: ModellingDraftRef | None = None
    candidate_sha256: str | None = None
    release_sha256: str | None = None
    member_inputs: dict[str, BatchMemberInputs] = Field(default_factory=dict)
    recipe_id: str | None = None
    automation: AutomationPolicy | None = None


class StartBatch(BatchRequest):
    batch_id: str = Field(min_length=1, max_length=105, pattern=r"^[a-zA-Z0-9_-]+$")
    expected_prepared_sha256: str | None = Field(
        default=None, pattern=r"^[0-9a-f]{64}$"
    )


def batch_view(rows: tuple[RecipeThread, ...]) -> ThreadBatchView:
    first = rows[0]
    items = [
        BatchMemberView(
            document_id=row.document_ids[0],
            thread_id=row.thread_id,
            status=public_thread(row).status,
            draft_item_id=None,
            last_error=None,
        )
        for row in rows
    ]
    return ThreadBatchView.model_validate(
        {
            "batch_id": first.batch_id,
            "branch": first.branch,
            "task": LEGACY_TASKS.get(first.recipe_id, "datamodel"),
            "created_at": first.created_at,
            "total": len(rows),
            "finished": sum(
                row.status in {"complete", "invalid", "failed", "cancelled"}
                for row in rows
            ),
            "items": items,
        }
    )


async def batch_command(
    service: PipelineRuntime,
    body: BatchRequest,
    owner: ThreadScope,
    expected_prepared_sha256: str | None = None,
) -> PrepareCommand:
    if len(set(body.document_ids)) != len(body.document_ids):
        raise InvalidRequest(
            "Select distinct batch documents", code="pipeline.batch_documents_duplicate"
        )
    if set(body.member_inputs) - set(body.document_ids):
        raise InvalidRequest(
            "Member inputs name documents outside the batch",
            code="pipeline.batch_member_unknown",
        )
    if body.model_draft is not None and (
        body.candidate_sha256 is not None or body.release_sha256 is not None
    ):
        raise InvalidRequest(
            "Select one model authority", code="pipeline.model_source_conflict"
        )
    if body.candidate_sha256 is not None and body.release_sha256 is None:
        raise InvalidRequest(
            "A candidate requires its selected release",
            code="pipeline.model_source_required",
        )
    bound_inputs = {}
    if body.release_sha256 is not None:
        release = await service.release.load_release(
            owner, body.release_sha256, branch=body.branch
        )
        if body.candidate_sha256 != release.candidate.candidate_sha256:
            raise InvalidRequest(
                "Candidate differs from the selected release",
                code="pipeline.release_candidate",
            )
        bound_inputs["model"] = service.registry.codec("release").encode(
            "released_model", release, StageReport(valid=True)
        )
    elif body.model_draft is not None:
        bound_inputs["model"] = await service.results.lookup_item(
            body.model_draft.model_thread_id,
            body.model_draft.draft_item_id,
            owner,
            expected_kind="model",
            draft_revision=body.model_draft.draft_revision,
        )
    document_bound_inputs = {}
    for document_id, member in body.member_inputs.items():
        selectors = external_input_aliases(member.artifact_inputs)
        if member.cq_decision is not None and "external.cqs" in selectors:
            raise InvalidRequest(
                "Select each member input once", code="pipeline.batch_input_conflict"
            )
        if "model" in bound_inputs and "external.model" in selectors:
            raise InvalidRequest(
                "Select one model authority", code="pipeline.model_source_conflict"
            )
        inputs = {
            alias: await service.results.lookup_selector(selector, owner)
            for alias, selector in selectors.items()
        }
        if member.cq_decision is not None:
            inputs["external.cqs"] = await service.results.lookup_item(
                member.cq_decision.thread_id,
                member.cq_decision.item_id,
                owner,
                expected_kind="cqs",
            )
        document_bound_inputs[document_id] = inputs
    return PrepareCommand(
        recipe_id=body.recipe_id or BUILTIN_RECIPES[body.task],
        selection=body.selection,
        intent=body.intent,
        automation=body.automation,
        output_choice=body.output_choice,
        context_choice=body.context_choice,
        expected_prepared_sha256=expected_prepared_sha256,
        recipe_source=service.recipe_source_for(body.personal_prompt)
        if body.personal_prompt
        else None,
        bound_inputs=bound_inputs,
        document_bound_inputs=document_bound_inputs,
    )


def create_batch_router(
    *,
    project_id: str,
    service_factory: Callable[[], Awaitable[PipelineRuntime]],
    check_branch: Callable[[str], Awaitable[None]],
    corpus_policy: Callable[[str], Awaitable[bool]] | None = None,
) -> APIRouter:
    router = APIRouter(tags=["recipe batches"])
    scope = thread_scope_dependency(project_id=project_id, corpus_policy=corpus_policy)

    @router.post("/api/batches/preview", response_model=DatamodelBatchPreview)
    @router.post("/api/thread-batches/preview", response_model=DatamodelBatchPreview)
    async def preview(
        body: BatchRequest, owner: ThreadScope = Depends(scope)
    ) -> DatamodelBatchPreview:
        with domain_errors(map_pipeline_error):
            await check_branch(body.branch)
            service = await service_factory()
            prepared = await service.preview_batch(
                owner,
                await batch_command(service, body, owner),
                branch=body.branch,
                document_ids=tuple(body.document_ids),
            )
            return DatamodelBatchPreview(
                task=LEGACY_TASKS.get(
                    body.recipe_id or BUILTIN_RECIPES[body.task], "datamodel"
                ),
                prepared_input_sha256=batch_input_sha256(prepared),
                items=[
                    BatchPreviewItem(
                        document_id=run.documents[0].document.document_id,
                        preview=prepared_preview(run),
                    )
                    for run in prepared
                ],
            )

    @router.post("/api/batches", status_code=202, response_model=ThreadBatchView)
    @router.post("/api/thread-batches", status_code=202, response_model=ThreadBatchView)
    async def start(
        body: StartBatch, owner: ThreadScope = Depends(scope)
    ) -> ThreadBatchView:
        with domain_errors(map_pipeline_error):
            await check_branch(body.branch)
            service = await service_factory()
            command = await batch_command(
                service, body, owner, body.expected_prepared_sha256
            )
            rows = await service.start_batch(
                owner,
                command,
                branch=body.branch,
                document_ids=tuple(body.document_ids),
                batch_id=body.batch_id,
            )
            return batch_view(rows)

    @router.get("/api/batches", response_model=list[ThreadBatchView])
    @router.get("/api/thread-batches", response_model=list[ThreadBatchView])
    async def listing(
        branch: str | None = None, owner: ThreadScope = Depends(scope)
    ) -> list[ThreadBatchView]:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            rows = await service.store.list(owner, limit=1000)
            ids = dict.fromkeys(
                row.batch_id
                for row in rows
                if row.batch_id and (branch is None or row.branch == branch)
            )
            return [
                batch_view(tuple(row for row in rows if row.batch_id == identifier))
                for identifier in ids
            ]

    async def members(
        service: PipelineRuntime, batch_id: str, owner: ThreadScope
    ) -> tuple[RecipeThread, ...]:
        rows = tuple(
            row
            for row in await service.store.list(owner, limit=1000)
            if row.batch_id == batch_id
        )
        if not rows:
            raise ResourceNotFound("Batch not found")
        return rows

    @router.get("/api/batches/{batch_id}/usage", response_model=UsageSummary)
    @router.get("/api/thread-batches/{batch_id}/usage", response_model=UsageSummary)
    async def usage(batch_id: str, owner: ThreadScope = Depends(scope)) -> UsageSummary:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            rows = await members(service, batch_id, owner)
            await check_branch(rows[0].branch)
            return await usage_summary(service, owner, rows[0], "batch")

    @router.get("/api/batches/{batch_id}", response_model=ThreadBatchView)
    @router.get("/api/thread-batches/{batch_id}", response_model=ThreadBatchView)
    async def status(
        batch_id: str, owner: ThreadScope = Depends(scope)
    ) -> ThreadBatchView:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            return batch_view(await members(service, batch_id, owner))

    return router
