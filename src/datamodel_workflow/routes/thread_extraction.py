"""Owner-scoped commands for an extraction draft pilot and its review receipt."""

from __future__ import annotations

from datamodel_workflow.core.errors import InvalidRequest

from collections.abc import Awaitable, Callable
from typing import Literal, Protocol

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import Field, model_validator

from ..extraction.candidate import (
    ExtractionCandidate,
    ExtractionContract,
    MappingCandidate,
)
from ..corpus.mapping import MappingRecipe
from ..extraction.prepared import PreparedExtractionRun
from ..generation.context import CompletionSelection
from ..generation.limits import OutputChoice
from datamodel_workflow.core.text_references import ReferenceId, TextSha256
from ..threads.extraction import (
    enqueue_extraction,
    extraction_intent,
    review_extraction,
)
from datamodel_workflow.threads.models import ModellingDraftRef
from datamodel_workflow.core.scopes import ThreadScope
from ..threads.pilots import ExtractionPilots
from ..threads.records import ThreadRecord
from ..threads.repository import ThreadConflict
from ..threads.service import ThreadService
from ..validation.review import CQReviewQuestion, ReviewedCQ, cq_review_questions
from .extraction_releases import PublishedPrepare
from .thread_contracts import RevisionRequest, public_thread, thread_errors
from .thread_responses import (
    DraftExtractionThreadView,
    PublicReference,
    ExtractionPilotPage,
    ExtractionPilotView,
)


class CandidateFactory(Protocol):
    async def __call__(self, scope: ThreadScope) -> ExtractionContract: ...


class SavedCandidateFactory(Protocol):
    async def __call__(
        self,
        service: ThreadService,
        scope: ThreadScope,
        draft: ModellingDraftRef,
        branch: str,
    ) -> ExtractionCandidate: ...


class PrepareExtraction(Protocol):
    async def __call__(
        self,
        scope: ThreadScope,
        candidate: ExtractionContract,
        document_id: str,
        intent: str,
        selection: CompletionSelection | None,
        *,
        mapping_recipe: MappingRecipe | None = None,
        output_choice: OutputChoice | None = None,
    ) -> PreparedExtractionRun: ...


class ReleasedPrepare(Protocol):
    async def __call__(
        self,
        scope: ThreadScope,
        release_sha256: str,
        document_id: str,
        intent: str,
        selection: CompletionSelection | None,
        *,
        branch: str,
        output_choice: OutputChoice | None = None,
    ) -> PreparedExtractionRun: ...


class RunExtraction(RevisionRequest):
    document_id: ReferenceId
    intent_item_id: ReferenceId
    candidate_sha256: TextSha256
    selection: CompletionSelection | None = None
    output_choice: OutputChoice | None = None
    model_draft: ModellingDraftRef | None = None
    publication_operation_id: ReferenceId | None = None
    release_sha256: TextSha256 | None = None

    @model_validator(mode="after")
    def one_authority(self) -> RunExtraction:
        if (
            sum(
                value is not None
                for value in (
                    self.model_draft,
                    self.publication_operation_id,
                    self.release_sha256,
                )
            )
            > 1
        ):
            raise ValueError(
                "Select one saved draft, published pilot, or reviewed release"
            )
        return self


class ReviewExtraction(RevisionRequest):
    draft_item_id: ReferenceId
    draft_revision: int = Field(strict=True, ge=1)
    decision: Literal["reviewed", "changes_requested"]
    current_sample_cqs: list[ReviewedCQ] | None = None


class RegisterPilot(RevisionRequest):
    pilot_id: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$")
    candidate_sha256: TextSha256
    model_draft: ModellingDraftRef | None = None
    publication_operation_id: ReferenceId | None = None


class ExtractionCandidateView(PublicReference):
    ready: bool
    authority: Literal["draft"]
    release_authorized: Literal[False]
    candidate_sha256: TextSha256
    snapshot_sha256: TextSha256
    prompt_sha256: TextSha256 | None
    document_scope: str
    has_shapes: bool
    cq_count: int
    cqs: list[CQReviewQuestion]
    model_draft: ModellingDraftRef | None


def create_extraction_router(
    *,
    scope: Callable[..., ThreadScope],
    service_factory: Callable[[], Awaitable[ThreadService]],
    check_branch: Callable[[str], Awaitable[None]],
    candidate_factory: CandidateFactory,
    saved_candidate_factory: SavedCandidateFactory | None = None,
    prepare_run: PrepareExtraction,
    prepare_released_run: ReleasedPrepare | None = None,
    prepare_published: PublishedPrepare | None = None,
) -> APIRouter:
    router = APIRouter()

    def bound_draft(
        thread: ThreadRecord, requested: ModellingDraftRef | None
    ) -> ModellingDraftRef | None:
        bound = thread.model_draft
        if bound is not None and requested is not None and requested != bound:
            raise ThreadConflict(
                "extraction thread is bound to another modelling draft", thread
            )
        return bound or requested

    async def selected_candidate(
        service: ThreadService,
        owner: ThreadScope,
        draft: ModellingDraftRef | None,
        branch: str,
        publication_operation_id: str | None = None,
    ) -> ExtractionContract:
        if publication_operation_id is not None:
            if draft is not None or prepare_published is None:
                raise InvalidRequest(
                    "Select one configured published extraction pilot",
                    code="extraction.pilot.selection",
                )
            return (
                await prepare_published(
                    service, owner, publication_operation_id, branch
                )
            ).candidate
        if draft is None:
            return await candidate_factory(owner)
        if saved_candidate_factory is None:
            raise HTTPException(
                503, "Saved modelling draft extraction is not configured"
            )
        return await saved_candidate_factory(service, owner, draft, branch)

    @router.post(
        "/{thread_id}/pilots",
        status_code=201,
        response_model=ExtractionPilotView,
        response_model_exclude_unset=True,
    )
    async def register_pilot(
        thread_id: str,
        body: RegisterPilot,
        owner: ThreadScope = Depends(scope),
    ) -> ExtractionPilotView:
        with thread_errors():
            service = await service_factory()
            thread = await service.repository.get(thread_id, owner)
            await check_branch(thread.branch)
            draft = bound_draft(thread, body.model_draft)
            pilots = ExtractionPilots(service.repository.threads.database)
            existing = await pilots.existing(
                thread_id,
                owner,
                pilot_id=body.pilot_id,
                expected_revision=body.expected_revision,
                candidate_sha256=body.candidate_sha256,
                model_draft=draft,
            )
            if existing is not None:
                return ExtractionPilotView.from_wire(existing)
            selected = await selected_candidate(
                service, owner, draft, thread.branch, body.publication_operation_id
            )
            if selected.candidate_sha256 != body.candidate_sha256:
                raise ThreadConflict(
                    "extraction candidate changed; refresh its summary", thread
                )
            return ExtractionPilotView.from_wire(
                await pilots.register(
                    thread_id,
                    owner,
                    pilot_id=body.pilot_id,
                    expected_revision=body.expected_revision,
                    candidate_sha256=selected.candidate_sha256,
                    model_draft=draft,
                )
            )

    @router.get(
        "/{thread_id}/pilots",
        response_model=ExtractionPilotPage,
        response_model_exclude_unset=True,
    )
    async def list_pilots(
        thread_id: str,
        after: str | None = Query(default=None, max_length=120),
        limit: int = Query(default=20, ge=1, le=200),
        owner: ThreadScope = Depends(scope),
    ) -> ExtractionPilotPage:
        with thread_errors():
            service = await service_factory()
            thread = await service.repository.get(thread_id, owner)
            await check_branch(thread.branch)
            return ExtractionPilotPage.from_wire(
                await ExtractionPilots(service.repository.threads.database).list(
                    thread_id,
                    owner,
                    after=after,
                    limit=limit,
                )
            )

    @router.get(
        "/{thread_id}/pilots/{pilot_id}",
        response_model=ExtractionPilotView,
        response_model_exclude_unset=True,
    )
    async def pilot(
        thread_id: str,
        pilot_id: str,
        owner: ThreadScope = Depends(scope),
    ) -> ExtractionPilotView:
        with thread_errors():
            service = await service_factory()
            thread = await service.repository.get(thread_id, owner)
            await check_branch(thread.branch)
            return ExtractionPilotView.from_wire(
                await ExtractionPilots(service.repository.threads.database).get(
                    thread_id,
                    pilot_id,
                    owner,
                )
            )

    @router.get("/extraction-candidate", response_model=ExtractionCandidateView)
    async def candidate(
        model_thread_id: str | None = Query(default=None),
        draft_item_id: str | None = Query(default=None),
        draft_revision: int | None = Query(default=None, ge=1),
        owner: ThreadScope = Depends(scope),
    ) -> ExtractionCandidateView:
        with thread_errors():
            parts = (model_thread_id, draft_item_id, draft_revision)
            selected: ExtractionContract
            if any(part is not None for part in parts) and not all(
                part is not None for part in parts
            ):
                raise InvalidRequest(
                    "select model_thread_id, draft_item_id and draft_revision together",
                    code="extraction.model_draft.identity_incomplete",
                )
            if (
                model_thread_id is None
                or draft_item_id is None
                or draft_revision is None
            ):
                selected = await candidate_factory(owner)
                draft = None
            else:
                draft = ModellingDraftRef(
                    model_thread_id=model_thread_id,
                    draft_item_id=draft_item_id,
                    draft_revision=draft_revision,
                )
                service = await service_factory()
                model_thread = await service.repository.get(
                    draft.model_thread_id, owner
                )
                await check_branch(model_thread.branch)
                selected = await selected_candidate(
                    service, owner, draft, model_thread.branch
                )
            return ExtractionCandidateView.from_wire(
                {
                    "ready": True,
                    "authority": "draft",
                    "release_authorized": False,
                    "candidate_sha256": selected.candidate_sha256,
                    "snapshot_sha256": selected.contract.closure_sha256,
                    "prompt_sha256": selected.prompt_sha256
                    if isinstance(selected, ExtractionCandidate)
                    else None,
                    "document_scope": selected.contract.policy.scope,
                    "has_shapes": selected.contract.shapes is not None,
                    "cq_count": len(selected.contract.cqs),
                    "cqs": cq_review_questions(selected.contract.cqs),
                    "model_draft": selected.model_draft.model_dump(mode="json")
                    if selected.model_draft
                    else None,
                }
            )

    @router.post(
        "/{thread_id}/extract",
        status_code=202,
        response_model=DraftExtractionThreadView,
        response_model_exclude_unset=True,
    )
    async def extract(
        thread_id: str,
        body: RunExtraction,
        owner: ThreadScope = Depends(scope),
    ) -> DraftExtractionThreadView:
        with thread_errors():
            service = await service_factory()
            thread, intent = await extraction_intent(
                service,
                thread_id,
                owner,
                expected_revision=body.expected_revision,
                document_id=body.document_id,
                intent_item_id=body.intent_item_id,
            )
            await check_branch(thread.branch)
            if body.release_sha256 is not None:
                if thread.model_draft is not None or prepare_released_run is None:
                    raise InvalidRequest(
                        "Select an unbound thread and configured reviewed release",
                        code="extraction.release.binding_invalid",
                    )
                prepared = await prepare_released_run(
                    owner,
                    body.release_sha256,
                    body.document_id,
                    intent,
                    body.selection,
                    branch=thread.branch,
                    output_choice=body.output_choice,
                )
            elif body.publication_operation_id is not None:
                if thread.model_draft is not None or prepare_published is None:
                    raise InvalidRequest(
                        "Select an unbound thread and configured published pilot",
                        code="extraction.pilot.binding_invalid",
                    )
                published = await prepare_published(
                    service, owner, body.publication_operation_id, thread.branch
                )
                prepared = await prepare_run(
                    owner,
                    published.candidate,
                    body.document_id,
                    intent,
                    body.selection,
                    mapping_recipe=(
                        MappingRecipe.model_validate_json(
                            published.recipe_source.content
                        )
                        if published.recipe_source is not None
                        else None
                    ),
                    output_choice=body.output_choice,
                )
            else:
                draft = bound_draft(thread, body.model_draft)
                selected = await selected_candidate(
                    service, owner, draft, thread.branch
                )
                if isinstance(selected, MappingCandidate):
                    if selected.recipe_source is None or body.selection is not None:
                        raise InvalidRequest(
                            "Mapping requires its pinned recipe and no provider selection",
                            code="extraction.mapping.selection_invalid",
                        )
                    prepared = await prepare_run(
                        owner,
                        selected,
                        body.document_id,
                        intent,
                        None,
                        mapping_recipe=MappingRecipe.model_validate_json(
                            selected.recipe_source.content
                        ),
                        output_choice=body.output_choice,
                    )
                else:
                    if body.selection is None:
                        raise InvalidRequest(
                            "Provider extraction requires an explicit provider selection",
                            code="extraction.provider.required",
                        )
                    prepared = await prepare_run(
                        owner,
                        selected,
                        body.document_id,
                        intent,
                        body.selection,
                        output_choice=body.output_choice,
                    )
            if prepared.candidate.candidate_sha256 != body.candidate_sha256:
                raise ThreadConflict(
                    "extraction candidate changed; refresh its summary", thread
                )
            queued = await enqueue_extraction(
                service,
                thread_id,
                owner,
                prepared=prepared,
                expected_revision=body.expected_revision,
                intent_item_id=body.intent_item_id,
            )
            return DraftExtractionThreadView.from_wire(
                {
                    "thread": public_thread(queued),
                    "authority": "released" if prepared.release else "draft",
                    "release_authorized": prepared.release is not None,
                }
            )

    @router.post(
        "/{thread_id}/extraction-review",
        response_model=DraftExtractionThreadView,
        response_model_exclude_unset=True,
    )
    async def review(
        thread_id: str,
        body: ReviewExtraction,
        owner: ThreadScope = Depends(scope),
    ) -> DraftExtractionThreadView:
        with thread_errors():
            service = await service_factory()
            thread = await service.repository.get(thread_id, owner)
            await check_branch(thread.branch)
            reviewed = await review_extraction(
                service,
                thread_id,
                owner,
                **body.model_dump(exclude={"current_sample_cqs"}),
                current_sample_cqs=body.current_sample_cqs,
            )
            return DraftExtractionThreadView.from_wire(
                {
                    "thread": public_thread(reviewed),
                    "authority": "draft",
                    "release_authorized": False,
                }
            )

    return router
