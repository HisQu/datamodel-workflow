"""Corpus acceptance views and decisions use the ordinary human-step queue."""

import json
from collections.abc import Awaitable, Callable

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.text_references import DocumentRef, ReferenceId, TextSha256
from datamodel_workflow.extraction.release import ExtractionRelease, ReleaseModel
from datamodel_workflow.generation.saved_artifacts import SavedArtifactSelector
from datamodel_workflow.runtime.pipeline import PipelineRuntime
from datamodel_workflow.pipeline.models import PreparedRun
from datamodel_workflow.steps.models import StepResult
from datamodel_workflow.threads.pipeline import RecipeThread
from datamodel_workflow.datamodel.validation.models import (
    CompetencyQuestion,
    DatasetCheckReport,
)
from datamodel_workflow.datamodel.validation.review import (
    CQReviewQuestion,
    ReviewedCQ,
    cq_review_questions,
    reviewed_answers,
)
from .thread_responses import PublicThreadView
from datamodel_workflow.http_transport.errors import domain_errors, map_pipeline_error
from .pipeline_views import public_view

Selection = tuple[PipelineRuntime, RecipeThread, PreparedRun, ExtractionRelease]


class AcceptExtraction(ReleaseModel):
    operation_id: ReferenceId
    draft_item_id: ReferenceId
    draft_revision: int = Field(ge=1)
    expected_accepted_revision: int = Field(ge=0)
    release_sha256: TextSha256
    expected_dataset_revision: int = Field(ge=0)
    dataset_review_revision: ReferenceId
    corpus_cqs: list[ReviewedCQ] = Field(default_factory=list)


class PreviewExtractionAcceptance(ReleaseModel):
    draft_item_id: ReferenceId
    draft_revision: int = Field(ge=1)
    expected_dataset_revision: int = Field(ge=0)
    corpus_cqs: list[ReviewedCQ] | None = None


class ExtractionAcceptanceState(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: DocumentRef
    release_sha256: TextSha256
    expected_accepted_revision: int
    expected_dataset_revision: int
    pending_operation: bool
    corpus_cqs: list[CQReviewQuestion]


class ExtractionAcceptancePreview(ExtractionAcceptanceState):
    manifest_sha256: TextSha256
    check_sha256: TextSha256
    report: DatasetCheckReport
    blocking: bool


def create_extraction_acceptance_router(
    *,
    scope: Callable[..., Awaitable[ThreadScope]],
    service_factory: Callable[[], Awaitable[PipelineRuntime]],
    check_branch: Callable[[str], Awaitable[None]],
) -> APIRouter:
    router = APIRouter()

    async def context(thread_id: str, owner: ThreadScope) -> Selection:
        service = await service_factory()
        thread = await service.store.get(thread_id, owner)
        await check_branch(thread.branch)
        prepared = await service.store.prepared_for(thread)
        releases = [
            ExtractionRelease.model_validate(
                service.registry.codec(value.reference.kind).decode(value)
            )
            for value in prepared.bound_inputs.values()
            if service.registry.codec(value.reference.kind).schema is ExtractionRelease
        ]
        if len(releases) != 1 or len(prepared.documents) != 1:
            raise InvalidRequest(
                "Select a result under one frozen release",
                code="extraction.acceptance.release_required",
            )
        return service, thread, prepared, releases[0]

    async def state(
        service: PipelineRuntime,
        prepared: PreparedRun,
        release: ExtractionRelease,
        branch: str,
        owner: ThreadScope,
    ) -> ExtractionAcceptanceState:
        source = prepared.documents[0].document
        value = await service.release.acceptance_state(
            owner, release.release_sha256, source, branch=branch
        )
        questions = TypeAdapter(tuple[CompetencyQuestion, ...]).validate_json(
            json.dumps(value["cqs"])
        )
        return ExtractionAcceptanceState(
            source=source,
            release_sha256=release.release_sha256,
            expected_accepted_revision=value["current_revision"],
            expected_dataset_revision=value["dataset_revision"],
            pending_operation=value["pending_operation"],
            corpus_cqs=cq_review_questions(questions),
        )

    async def selected(
        service: PipelineRuntime,
        thread: RecipeThread,
        body: PreviewExtractionAcceptance | AcceptExtraction,
        owner: ThreadScope,
    ) -> StepResult:
        checkpoints = await service.store.checkpoints(thread)
        checkpoint = next(
            (
                value
                for value in checkpoints
                if value.result is not None
                and value.result.reference.origin is not None
                and value.result.reference.origin.item_id == body.draft_item_id
            ),
            None,
        )
        if (
            checkpoint is None
            or checkpoint.result is None
            or checkpoint.ordinal + 1 != body.draft_revision
        ):
            raise InvalidRequest(
                "Selected revision differs from its checkpoint",
                code="pipeline.result_selector",
            )
        selector = SavedArtifactSelector(
            thread_id=thread.thread_id,
            item_id=body.draft_item_id,
            stage_id=checkpoint.step_id,
            sha256=checkpoint.result.reference.sha256,
        )
        return await service.results.lookup_selector(selector, owner)

    @router.get(
        "/{thread_id}/extraction/acceptance", response_model=ExtractionAcceptanceState
    )
    async def read_state(
        thread_id: str, owner: ThreadScope = Depends(scope)
    ) -> ExtractionAcceptanceState:
        with domain_errors(map_pipeline_error):
            service, thread, prepared, release = await context(thread_id, owner)
            return await state(service, prepared, release, thread.branch, owner)

    @router.post(
        "/{thread_id}/extraction/acceptance-preview",
        response_model=ExtractionAcceptancePreview,
    )
    async def preview(
        thread_id: str,
        body: PreviewExtractionAcceptance,
        owner: ThreadScope = Depends(scope),
    ) -> ExtractionAcceptancePreview:
        with domain_errors(map_pipeline_error):
            service, thread, prepared, release = await context(thread_id, owner)
            target = await selected(service, thread, body, owner)
            checked = await service.release.preview_acceptance(
                owner,
                target.reference,
                branch=thread.branch,
                expected_dataset_revision=body.expected_dataset_revision,
                corpus_expectations=reviewed_answers(body.corpus_cqs)
                if body.corpus_cqs is not None
                else None,
            )
            current = await state(service, prepared, release, thread.branch, owner)
            return ExtractionAcceptancePreview(
                **current.model_dump(),
                manifest_sha256=checked.checked.composition.manifest_sha256,
                check_sha256=checked.checked.check_sha256,
                report=checked.checked.report,
                blocking=checked.checked.report.blocking,
            )

    @router.post(
        "/{thread_id}/extraction/accept",
        status_code=202,
        response_model=PublicThreadView,
    )
    async def accept(
        thread_id: str, body: AcceptExtraction, owner: ThreadScope = Depends(scope)
    ) -> PublicThreadView:
        with domain_errors(map_pipeline_error):
            service, thread, prepared, release = await context(thread_id, owner)
            if body.release_sha256 != release.release_sha256:
                raise InvalidRequest(
                    "Select the exact bound release",
                    code="extraction.acceptance.release_mismatch",
                )
            await selected(service, thread, body, owner)
            current = await state(service, prepared, release, thread.branch, owner)
            if (
                current.expected_accepted_revision != body.expected_accepted_revision
                or current.expected_dataset_revision != body.expected_dataset_revision
            ):
                raise InvalidRequest(
                    "Accepted dataset changed since review",
                    code="pipeline.accept_dataset_conflict",
                )
            payload = TypeAdapter(dict).dump_python(
                {
                    "expected_dataset_revision": body.expected_dataset_revision,
                    "dataset_review_revision": body.dataset_review_revision,
                    "corpus_expectations": reviewed_answers(body.corpus_cqs),
                },
                mode="json",
            )
            queued = await service.approve_result(
                thread_id,
                owner,
                thread.revision,
                body.draft_item_id,
                body.draft_revision,
                body.operation_id,
                acceptance_payload=payload,
            )
            return await public_view(service, queued)

    return router
