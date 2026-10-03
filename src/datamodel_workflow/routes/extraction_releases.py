"""Authenticated release decisions over frozen publication and pilot results."""

from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends

from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.text_references import ReferenceId, TextSha256
from datamodel_workflow.extraction.release import (
    ExtractionReleaseRef,
    PublicationRelease,
    ScientificReview,
    release_reference,
)
from datamodel_workflow.runtime.pipeline_release import (
    PipelineRelease,
    ReleasePreparation,
)
from datamodel_workflow.datamodel.validation.identity import digest
from datamodel_workflow.datamodel.validation.review import (
    CQReviewQuestion,
    cq_review_questions,
)
from datamodel_workflow.http_transport.errors import domain_errors, map_pipeline_error
from .thread_contracts import RequestModel
from .thread_responses import PublicReference


class PrepareRelease(RequestModel):
    publication_operation_id: ReferenceId
    branch: ReferenceId


class ApproveRelease(PrepareRelease):
    operation_id: ReferenceId
    pilot_thread_id: ReferenceId
    pilot_id: ReferenceId
    candidate_sha256: TextSha256
    policy_sha256: TextSha256
    mapping_sha256: TextSha256
    review: ScientificReview


class RegisterPilot(RequestModel):
    thread_id: ReferenceId
    pilot_id: ReferenceId
    candidate_sha256: TextSha256
    results: tuple[ArtifactRef, ...]


class ReleasePreparationView(PublicReference):
    authority: Literal["draft"]
    release_authorized: Literal[False]
    candidate_sha256: TextSha256
    result_reference: ArtifactRef
    snapshot_sha256: TextSha256
    publication: PublicationRelease
    policy_sha256: TextSha256
    mapping_sha256: TextSha256
    policy_content: str
    mapping_content: str
    recipe_content: str | None
    prompt_sha256: TextSha256 | None = None
    cq_count: int
    has_shapes: bool
    cqs: list[CQReviewQuestion]


class ExtractionReleaseView(PublicReference):
    authority: Literal["released"]
    release_authorized: Literal[True]
    release: ExtractionReleaseRef
    result_reference: ArtifactRef
    review: ScientificReview | None = None
    approved_at: datetime | None = None
    cqs: list[CQReviewQuestion] | None = None


def preparation_view(
    prepared: ReleasePreparation, result_reference: ArtifactRef
) -> ReleasePreparationView:
    return ReleasePreparationView(
        authority="draft",
        release_authorized=False,
        candidate_sha256=prepared.candidate.candidate_sha256,
        result_reference=result_reference,
        snapshot_sha256=prepared.candidate.contract.closure_sha256,
        publication=prepared.publication,
        policy_sha256=digest(prepared.policy_source.content),
        mapping_sha256=digest(prepared.mapping_source.content),
        policy_content=prepared.policy_source.content.decode(),
        mapping_content=prepared.mapping_source.content.decode(),
        recipe_content=prepared.recipe_source.content.decode()
        if prepared.recipe_source
        else None,
        cq_count=len(prepared.candidate.contract.cqs),
        has_shapes=prepared.candidate.contract.shapes is not None,
        cqs=cq_review_questions(prepared.candidate.contract.cqs),
    )


def create_extraction_release_router(
    *,
    scope: Callable[..., Awaitable[ThreadScope]],
    service_factory: Callable[[], Awaitable[PipelineRelease]],
    check_branch: Callable[[str], Awaitable[None]],
) -> APIRouter:
    router = APIRouter(prefix="/extraction-releases")

    @router.post("/prepare", response_model=ReleasePreparationView)
    async def prepare(
        body: PrepareRelease, owner: ThreadScope = Depends(scope)
    ) -> ReleasePreparationView:
        with domain_errors(map_pipeline_error):
            await check_branch(body.branch)
            service = await service_factory()
            prepared = await service.prepare_release(
                owner, body.publication_operation_id, body.branch
            )
            reference = await service.freeze_candidate(owner, body.branch, prepared)
            return preparation_view(prepared, reference)

    @router.post("/pilots", status_code=201, response_model=RegisterPilot)
    async def register(
        body: RegisterPilot, owner: ThreadScope = Depends(scope)
    ) -> RegisterPilot:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            await service.register_pilot(
                owner,
                body.thread_id,
                body.pilot_id,
                body.candidate_sha256,
                body.results,
            )
            return body

    @router.post(
        "/approve",
        status_code=201,
        response_model=ExtractionReleaseView,
        response_model_exclude_unset=True,
    )
    async def approve(
        body: ApproveRelease, owner: ThreadScope = Depends(scope)
    ) -> ExtractionReleaseView:
        with domain_errors(map_pipeline_error):
            await check_branch(body.branch)
            if body.review.reviewer_id != owner.owner_id:
                raise InvalidRequest(
                    "Authenticated owner must record the release decision",
                    code="extraction.release.reviewer_mismatch",
                )
            service = await service_factory()
            existing = await service.approved_operation(
                owner,
                body.operation_id,
                publication_operation_id=body.publication_operation_id,
                branch=body.branch,
                pilot_thread_id=body.pilot_thread_id,
                pilot_id=body.pilot_id,
                candidate_sha256=body.candidate_sha256,
                policy_sha256=body.policy_sha256,
                mapping_sha256=body.mapping_sha256,
                review=body.review,
            )
            if existing is not None:
                return ExtractionReleaseView(
                    authority="released",
                    release_authorized=True,
                    release=release_reference(existing),
                    result_reference=service.result_reference(existing),
                )
            prepared = await service.prepare_release(
                owner, body.publication_operation_id, body.branch
            )
            if (
                body.candidate_sha256 != prepared.candidate.candidate_sha256
                or body.policy_sha256 != digest(prepared.policy_source.content)
                or body.mapping_sha256 != digest(prepared.mapping_source.content)
            ):
                raise InvalidRequest(
                    "Release preparation changed since review",
                    code="pipeline.release_conflict",
                )
            release = await service.approve_release(
                owner,
                operation_id=body.operation_id,
                branch=body.branch,
                preparation=prepared,
                pilot_thread_id=body.pilot_thread_id,
                pilot_id=body.pilot_id,
                review=body.review,
            )
            return ExtractionReleaseView(
                authority="released",
                release_authorized=True,
                release=release_reference(release),
                result_reference=service.result_reference(release),
            )

    @router.get(
        "/{release_sha256}",
        response_model=ExtractionReleaseView,
        response_model_exclude_unset=True,
    )
    async def get_release(
        release_sha256: str, owner: ThreadScope = Depends(scope)
    ) -> ExtractionReleaseView:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            release = await service.load_release(owner, release_sha256)
            await check_branch(release.branch)
            return ExtractionReleaseView(
                authority="released",
                release_authorized=True,
                release=release_reference(release),
                result_reference=service.result_reference(release),
                review=release.review,
                approved_at=release.approved_at,
                cqs=cq_review_questions(release.candidate.contract.cqs),
            )

    return router
