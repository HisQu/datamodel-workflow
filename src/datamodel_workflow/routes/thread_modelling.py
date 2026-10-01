"""Small modelling commands using the same authorization, queue and audit history."""

from __future__ import annotations

from ..runtime.prompt_repository import read_pinned_prompt
from datamodel_workflow.runtime.bounded_execution import run_bounded

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest

from collections.abc import Awaitable, Callable
from typing import Literal, Protocol

import requests
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import Field, field_validator
from pymongo.errors import PyMongoError

from ..datamodel_snapshots.builder import SnapshotBuildError
from ..datamodel_snapshots.content_cache import SnapshotIntegrityError
from ..datamodel_snapshots.source import SnapshotSourceError
from ..generation.context import CompletionSelection, WorkflowContextChoice
from ..generation.limits import OutputChoice
from ..generation.modelling import PreparedModellingRun
from ..generation.prompts import PersonalPromptChoice
from ..runtime.modelling_requests import ModellingRequest
from datamodel_workflow.core.text_references import ReferenceId
from ..threads.cq import CQDecisionRequest, save_cq_decision
from ..threads.cq.catalogue import CatalogueReader, PinnedCQCatalogue, catalogue_menu
from datamodel_workflow.threads.models import ModellingDraftRef
from datamodel_workflow.core.scopes import ThreadScope
from ..threads.model_revision import ModelRdfEdit, revise_terminal_model
from ..threads.modelling import (
    bind_modelling_turn,
    continue_modelling,
    enqueue_modelling,
    modelling_context,
    review_modelling,
    ModellingTurnSelection,
)
from ..threads.records import ThreadRecord
from ..threads.repository import ThreadConflict
from ..threads.stage_review import decide_stage_review, stage_review_context
from ..threads.item_bodies import StageReviewRequest
from ..threads.prepared import CheckFrozenSources, prepared_documents
from ..threads.run_preview import (
    WorkflowPreview,
    prepared_input_sha256,
    prepared_preview,
)
from datamodel_workflow.core.result_kinds import SavedArtifactKind
from ..threads.saved_artifacts import SavedArtifactSelector, saved_artifact_candidates
from ..threads.service import ThreadService
from .thread_contracts import RevisionRequest, public_thread, thread_errors
from .thread_responses import (
    PublicThreadView,
    CQCatalogueView,
    SavedArtifactsView,
    StageReviewDetail,
)
from .provenance import create_thread_provenance_router


class PrepareModel(Protocol):
    async def __call__(
        self,
        request: ModellingRequest,
        *,
        scope: ThreadScope,
    ) -> PreparedModellingRun: ...


class RunModel(RevisionRequest):
    selection: CompletionSelection
    output_choice: OutputChoice | None = None
    document_ids: list[ReferenceId] = Field(min_length=1, max_length=20)
    intent_item_id: str = Field(min_length=1, max_length=120)
    prior_draft_item_id: str | None = Field(default=None, min_length=1, max_length=120)
    cq_decision_item_id: str | None = Field(default=None, min_length=1, max_length=120)
    personal_prompt: PersonalPromptChoice | None = None
    context_choice: WorkflowContextChoice | None = None
    artifact_inputs: dict[str, SavedArtifactSelector] = Field(default_factory=dict)
    expected_prepared_sha256: str | None = Field(
        default=None, pattern=r"^[0-9a-f]{64}$"
    )

    @field_validator("document_ids")
    @classmethod
    def unique(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("duplicate selected document ID")
        return value


class ReviewModel(RevisionRequest):
    draft_item_id: str = Field(min_length=1, max_length=120)
    draft_revision: int = Field(strict=True, ge=1)
    decision: Literal["reviewed", "changes_requested"]


class ReviseTerminalModel(RevisionRequest):
    draft_item_id: str = Field(min_length=1, max_length=120)
    draft_revision: int = Field(strict=True, ge=1)
    tbox: str = Field(min_length=1, max_length=200_000)
    abox: str = Field(min_length=1, max_length=200_000)
    shapes: str = Field(max_length=200_000)


class ReviewStage(RevisionRequest):
    operation_id: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$")
    attempt_id: str = Field(min_length=1, max_length=120)
    stage_id: str = Field(min_length=1, max_length=120)
    checkpoint_item_id: str = Field(min_length=1, max_length=180)
    checkpoint_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    decision: Literal["continue", "changes_requested"]
    reason: str | None = Field(default=None, max_length=16000)


class SaveCQDecision(CQDecisionRequest, RevisionRequest):
    """Use the domain request contract with the shared HTTP revision precondition."""


async def read_pinned_catalogue(
    reader: CatalogueReader | None,
    closure_sha256: str | None,
    module_ids: tuple[str, ...] | None,
) -> PinnedCQCatalogue:
    """Translate recognized source availability failures without masking domain faults."""
    if reader is None:
        raise HTTPException(503, "CQ catalogue is not configured")
    try:
        return await reader(closure_sha256, module_ids)
    except SnapshotBuildError as error:
        raise HTTPException(
            409,
            {"code": error.code, "message": "CQ catalogue snapshot cannot be resolved"},
        ) from None
    except SnapshotIntegrityError:
        raise IntegrityViolation("CQ catalogue integrity check failed.") from None
    except SnapshotSourceError as error:
        raise HTTPException(
            502,
            {
                "code": error.code,
                "message": "CQ catalogue source could not be verified",
            },
        ) from None
    except requests.RequestException:
        raise HTTPException(
            502,
            {
                "code": "snapshot.source.unavailable",
                "message": "CQ catalogue source could not be verified",
            },
        ) from None
    except (PyMongoError, TimeoutError):
        raise HTTPException(503, "CQ catalogue source is unavailable") from None


async def prepare_modelling_turn(
    service: ThreadService,
    thread_id: str,
    body: RunModel,
    owner: ThreadScope,
    *,
    check_branch: Callable[[str], Awaitable[None]],
    prepare: PrepareModel | None,
    check_frozen_sources: CheckFrozenSources | None,
    catalogue_reader: CatalogueReader | None,
) -> PreparedModellingRun:
    """Authorize a selected turn and freeze its exact request and saved evidence."""
    turn = await modelling_context(
        service,
        thread_id,
        owner,
        ModellingTurnSelection(
            body.expected_revision,
            body.intent_item_id,
            body.prior_draft_item_id,
            body.cq_decision_item_id,
        ),
        check_frozen_sources=check_frozen_sources,
        catalogue_reader=catalogue_reader,
    )
    thread = turn.thread
    await check_branch(thread.branch)
    if not set(body.document_ids) <= {doc.document_id for doc in thread.documents}:
        raise InvalidRequest(
            "select only documents linked to this thread",
            code="thread.modelling.document_not_linked",
        )
    if prepare is None:
        raise HTTPException(503, "Modelling snapshot and prompt are not configured")
    base = await prepare(
        ModellingRequest(
            document_ids=tuple(body.document_ids),
            intent=turn.intent,
            branch=thread.branch,
            selection=body.selection,
            personal_prompt=body.personal_prompt,
            context_choice=body.context_choice,
            selected_cqs=turn.selected_cqs,
            artifact_inputs=body.artifact_inputs or None,
            output_choice=body.output_choice,
        ),
        scope=owner,
    )
    prepared = bind_modelling_turn(
        base, correction=turn.correction, prior=turn.prior, reader=read_pinned_prompt
    )
    if any(doc not in thread.documents for doc in prepared_documents(prepared)):
        raise ThreadConflict("source changed since the thread linked it", thread)
    return prepared


async def authorized_modelling_service(
    service_factory: Callable[[], Awaitable[ThreadService]],
    thread_id: str,
    owner: ThreadScope,
    *,
    check_branch: Callable[[str], Awaitable[None]],
) -> tuple[ThreadService, ThreadRecord]:
    service = await service_factory()
    thread = await service.repository.get(thread_id, owner)
    await check_branch(thread.branch)
    return service, thread


def create_modelling_router(
    *,
    scope: Callable[..., ThreadScope],
    service_factory: Callable[[], Awaitable[ThreadService]],
    check_branch: Callable[[str], Awaitable[None]],
    prepare: PrepareModel | None,
    check_frozen_sources: CheckFrozenSources | None = None,
    catalogue_reader: CatalogueReader | None = None,
) -> APIRouter:
    router = APIRouter()

    async def read_catalogue(
        closure_sha256: str | None,
        module_ids: tuple[str, ...] | None,
    ) -> PinnedCQCatalogue:
        return await read_pinned_catalogue(catalogue_reader, closure_sha256, module_ids)

    async def prepared_turn(
        thread_id: str,
        body: RunModel,
        owner: ThreadScope,
    ) -> tuple[ThreadService, PreparedModellingRun]:
        service = await service_factory()
        prepared = await prepare_modelling_turn(
            service,
            thread_id,
            body,
            owner,
            check_branch=check_branch,
            prepare=prepare,
            check_frozen_sources=check_frozen_sources,
            catalogue_reader=read_catalogue if catalogue_reader else None,
        )
        return service, prepared

    @router.post(
        "/{thread_id}/model-preview",
        response_model=WorkflowPreview,
        response_model_exclude_unset=True,
    )
    async def model_preview(
        thread_id: str,
        body: RunModel,
        owner: ThreadScope = Depends(scope),
    ) -> WorkflowPreview:
        with thread_errors():
            _, prepared = await prepared_turn(thread_id, body, owner)
            return prepared_preview(prepared)

    @router.get(
        "/{thread_id}/saved-artifacts",
        response_model=SavedArtifactsView,
        response_model_exclude_unset=True,
    )
    async def saved_artifacts(
        thread_id: str,
        kind: SavedArtifactKind | None = None,
        after_sequence: int = Query(default=0, ge=0),
        limit: int = Query(default=100, ge=1, le=200),
        owner: ThreadScope = Depends(scope),
    ) -> SavedArtifactsView:
        with thread_errors():
            service = await service_factory()
            thread = await service.repository.get(thread_id, owner)
            await check_branch(thread.branch)
            return SavedArtifactsView.from_wire(
                await saved_artifact_candidates(
                    service.repository,
                    owner,
                    thread_id,
                    branch=thread.branch,
                    kind=kind,
                    after_sequence=after_sequence,
                    limit=limit,
                )
            )

    @router.post(
        "/{thread_id}/model",
        status_code=202,
        response_model=PublicThreadView,
        response_model_exclude_unset=True,
    )
    async def model(
        thread_id: str,
        body: RunModel,
        owner: ThreadScope = Depends(scope),
    ) -> PublicThreadView:
        with thread_errors():
            service, prepared = await prepared_turn(thread_id, body, owner)
            if (
                body.expected_prepared_sha256 is not None
                and prepared_input_sha256(prepared) != body.expected_prepared_sha256
            ):
                raise ThreadConflict("prepared model changed since preview")
            return public_thread(
                await enqueue_modelling(
                    service,
                    thread_id,
                    owner,
                    prepared=prepared,
                    expected_revision=body.expected_revision,
                    intent_item_id=body.intent_item_id,
                )
            )

    @router.get(
        "/{thread_id}/cq-catalogue",
        response_model=CQCatalogueView,
        response_model_exclude_unset=True,
    )
    async def cq_catalogue(
        thread_id: str,
        owner: ThreadScope = Depends(scope),
    ) -> CQCatalogueView:
        with thread_errors():
            _service, thread = await authorized_modelling_service(
                service_factory,
                thread_id,
                owner,
                check_branch=check_branch,
            )
            if thread.task != "datamodel":
                raise InvalidRequest(
                    "thread is not a modelling thread",
                    code="thread.modelling.task_required",
                )
            return CQCatalogueView.from_wire(
                catalogue_menu(await read_catalogue(None, None))
            )

    @router.post(
        "/{thread_id}/continue",
        response_model=PublicThreadView,
        response_model_exclude_unset=True,
    )
    async def continue_thread(
        thread_id: str,
        body: RevisionRequest,
        owner: ThreadScope = Depends(scope),
    ) -> PublicThreadView:
        with thread_errors():
            service, _ = await authorized_modelling_service(
                service_factory,
                thread_id,
                owner,
                check_branch=check_branch,
            )
            return public_thread(
                await continue_modelling(
                    service,
                    thread_id,
                    owner,
                    body.expected_revision,
                )
            )

    @router.post(
        "/{thread_id}/review",
        response_model=PublicThreadView,
        response_model_exclude_unset=True,
    )
    async def review(
        thread_id: str,
        body: ReviewModel,
        owner: ThreadScope = Depends(scope),
    ) -> PublicThreadView:
        with thread_errors():
            service, _ = await authorized_modelling_service(
                service_factory,
                thread_id,
                owner,
                check_branch=check_branch,
            )
            return public_thread(
                await review_modelling(
                    service,
                    thread_id,
                    owner,
                    **body.model_dump(),
                )
            )

    @router.put(
        "/{thread_id}/model-draft",
        response_model=PublicThreadView,
        response_model_exclude_unset=True,
    )
    async def edit_model_draft(
        thread_id: str,
        body: ReviseTerminalModel,
        owner: ThreadScope = Depends(scope),
    ) -> PublicThreadView:
        with thread_errors():
            service, _ = await authorized_modelling_service(
                service_factory,
                thread_id,
                owner,
                check_branch=check_branch,
            )
            return public_thread(
                await revise_terminal_model(
                    service,
                    owner,
                    ModellingDraftRef(
                        model_thread_id=thread_id,
                        draft_item_id=body.draft_item_id,
                        draft_revision=body.draft_revision,
                    ),
                    expected_revision=body.expected_revision,
                    edit=ModelRdfEdit(body.tbox, body.abox, body.shapes),
                    check_frozen_sources=check_frozen_sources,
                    bounded_executor=run_bounded,
                )
            )

    @router.get(
        "/{thread_id}/stage-review",
        response_model=StageReviewDetail,
        response_model_exclude_unset=True,
    )
    async def pending_stage_review(
        thread_id: str,
        owner: ThreadScope = Depends(scope),
    ) -> StageReviewDetail:
        with thread_errors():
            service, _ = await authorized_modelling_service(
                service_factory,
                thread_id,
                owner,
                check_branch=check_branch,
            )
            _thread, context = await stage_review_context(service, thread_id, owner)
            return StageReviewDetail.from_wire(context)

    @router.post(
        "/{thread_id}/stage-review",
        response_model=PublicThreadView,
        response_model_exclude_unset=True,
    )
    async def stage_review(
        thread_id: str,
        body: ReviewStage,
        owner: ThreadScope = Depends(scope),
    ) -> PublicThreadView:
        with thread_errors():
            service, _ = await authorized_modelling_service(
                service_factory,
                thread_id,
                owner,
                check_branch=check_branch,
            )
            return public_thread(
                await decide_stage_review(
                    service,
                    thread_id,
                    owner,
                    operation_id=body.operation_id,
                    request=StageReviewRequest.model_validate(
                        body.model_dump(exclude={"operation_id"})
                    ),
                )
            )

    @router.post(
        "/{thread_id}/cq-decisions",
        response_model=PublicThreadView,
        response_model_exclude_unset=True,
    )
    async def cq_decision(
        thread_id: str,
        body: SaveCQDecision,
        owner: ThreadScope = Depends(scope),
    ) -> PublicThreadView:
        with thread_errors():
            service, _ = await authorized_modelling_service(
                service_factory,
                thread_id,
                owner,
                check_branch=check_branch,
            )
            await save_cq_decision(
                service,
                thread_id,
                owner,
                expected_revision=body.expected_revision,
                check_frozen_sources=check_frozen_sources,
                catalogue_reader=read_catalogue if catalogue_reader else None,
                request=CQDecisionRequest.model_validate_json(
                    body.model_dump_json(exclude={"expected_revision"})
                ),
            )
            return public_thread(await service.repository.get(thread_id, owner))

    router.include_router(
        create_thread_provenance_router(
            scope=scope,
            service_factory=service_factory,
            check_branch=check_branch,
            check_frozen_sources=check_frozen_sources,
            catalogue_reader=read_catalogue if catalogue_reader else None,
        )
    )
    return router
