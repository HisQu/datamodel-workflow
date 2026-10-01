"""Explicit preparation and human approval of immutable extraction releases."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

from collections.abc import Awaitable, Callable
from typing import Protocol
from typing import Literal
from datetime import datetime

from fastapi import APIRouter, Depends

from datamodel_workflow.core.errors import InvalidRequest
from ..extraction.candidate import ExtractionCandidate
from ..extraction.release import (
    ExtractionReleaseRef,
    PublicationRelease,
    ScientificReview,
    release_reference,
)
from datamodel_workflow.core.text_references import ReferenceId, TextSha256
from ..threads.extraction_releases import (
    ExtractionReleases,
    ReleasePreparation,
    ReleaseSelection,
)
from datamodel_workflow.core.scopes import ThreadScope
from ..threads.prepared import CheckFrozenSources
from ..threads.service import ThreadService
from ..validation.identity import digest
from ..validation.review import CQReviewQuestion, cq_review_questions
from .thread_contracts import RequestModel, thread_errors
from .thread_responses import PublicReference


class PublishedPrepare(Protocol):
    async def __call__(
        self,
        service: ThreadService,
        scope: ThreadScope,
        operation_id: str,
        branch: str,
    ) -> ReleasePreparation: ...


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


class ReleasePreparationView(PublicReference):
    authority: Literal["draft"]
    release_authorized: Literal[False]
    candidate_sha256: TextSha256
    snapshot_sha256: TextSha256
    publication: PublicationRelease
    policy_sha256: TextSha256
    mapping_sha256: TextSha256
    policy_content: str
    mapping_content: str
    recipe_content: str | None
    prompt_sha256: TextSha256 | None
    cq_count: int
    has_shapes: bool
    cqs: list[CQReviewQuestion]


class ExtractionReleaseView(PublicReference):
    authority: Literal["released"]
    release_authorized: Literal[True]
    release: ExtractionReleaseRef
    review: ScientificReview | None = None
    approved_at: datetime | None = None
    cqs: list[CQReviewQuestion] | None = None


def preparation_view(prepared: ReleasePreparation) -> ReleasePreparationView:
    candidate = prepared.candidate
    return ReleasePreparationView(
        authority="draft",
        release_authorized=False,
        candidate_sha256=candidate.candidate_sha256,
        snapshot_sha256=candidate.contract.closure_sha256,
        publication=prepared.publication,
        policy_sha256=digest(prepared.policy_source.content),
        mapping_sha256=digest(prepared.mapping_source.content),
        policy_content=prepared.policy_source.content.decode("utf-8"),
        mapping_content=prepared.mapping_source.content.decode("utf-8"),
        recipe_content=prepared.recipe_source.content.decode("utf-8")
        if prepared.recipe_source
        else None,
        prompt_sha256=candidate.prompt_sha256
        if isinstance(candidate, ExtractionCandidate)
        else None,
        cq_count=len(candidate.contract.cqs),
        has_shapes=candidate.contract.shapes is not None,
        cqs=cq_review_questions(candidate.contract.cqs),
    )


def create_extraction_release_router(
    *,
    scope: Callable[..., ThreadScope],
    service_factory: Callable[[], Awaitable[ThreadService]],
    prepare: PublishedPrepare,
    check_branch: Callable[[str], Awaitable[None]],
    check_sources: CheckFrozenSources,
) -> APIRouter:
    router = APIRouter(prefix="/extraction-releases")

    @router.post("/prepare", response_model=ReleasePreparationView)
    async def prepare_release(
        body: PrepareRelease, owner: ThreadScope = Depends(scope)
    ) -> ReleasePreparationView:
        with thread_errors():
            await check_branch(body.branch)
            service = await service_factory()
            return preparation_view(
                await prepare(
                    service, owner, body.publication_operation_id, body.branch
                )
            )

    @router.post(
        "/approve",
        status_code=201,
        response_model=ExtractionReleaseView,
        response_model_exclude_unset=True,
    )
    async def approve_release(
        body: ApproveRelease, owner: ThreadScope = Depends(scope)
    ) -> ExtractionReleaseView:
        with thread_errors():
            await check_branch(body.branch)
            if body.review.reviewer_id != owner.owner_id:
                raise InvalidRequest(
                    "The authenticated owner must record the release decision",
                    code="extraction.release.reviewer_mismatch",
                )
            service = await service_factory()
            store = ExtractionReleases(service.repository.threads.database)
            selection = ReleaseSelection(
                pilot_thread_id=body.pilot_thread_id,
                pilot_id=body.pilot_id,
                candidate_sha256=body.candidate_sha256,
                policy_sha256=body.policy_sha256,
                mapping_sha256=body.mapping_sha256,
            )
            existing = await store.approved_operation(
                owner,
                body.operation_id,
                publication_operation_id=body.publication_operation_id,
                branch=body.branch,
                selection=selection,
                review=body.review,
            )
            if existing is not None:
                return ExtractionReleaseView(
                    authority="released",
                    release_authorized=True,
                    release=release_reference(existing),
                )
            prepared = await prepare(
                service, owner, body.publication_operation_id, body.branch
            )
            release = await store.approve(
                owner,
                operation_id=body.operation_id,
                branch=body.branch,
                preparation=prepared,
                selection=selection,
                review=body.review,
                check_sources=check_sources,
                bounded_executor=run_bounded,
            )
            return ExtractionReleaseView(
                authority="released",
                release_authorized=True,
                release=release_reference(release),
            )

    @router.get(
        "/{release_sha256}",
        response_model=ExtractionReleaseView,
        response_model_exclude_unset=True,
    )
    async def get_release(
        release_sha256: str, owner: ThreadScope = Depends(scope)
    ) -> ExtractionReleaseView:
        with thread_errors():
            service = await service_factory()
            release = await ExtractionReleases(service.repository.threads.database).get(
                owner, release_sha256
            )
            await check_branch(release.branch)
            return ExtractionReleaseView(
                authority="released",
                release_authorized=True,
                release=release_reference(release),
                review=release.review,
                cqs=cq_review_questions(release.candidate.contract.cqs),
                approved_at=release.approved_at,
            )

    return router
