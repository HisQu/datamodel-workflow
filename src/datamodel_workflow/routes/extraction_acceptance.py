"""Authenticated prospective corpus review and explicit extraction acceptance."""

from collections.abc import Awaitable, Callable

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from datamodel_workflow.core.errors import InvalidRequest
from ..extraction.prepared import PreparedExtractionRun
from ..extraction.release import ReleaseModel
from datamodel_workflow.core.text_references import DocumentRef, ReferenceId, TextSha256
from ..threads.acceptance.extraction import (
    ExtractionAcceptCommand,
    ExtractionPreviewCommand,
    extraction_dataset_state,
    prospective_extraction,
)
from datamodel_workflow.core.scopes import ThreadScope
from .thread_responses import AcceptanceReceipt
from ..threads.service import ThreadService
from datamodel_workflow.validation.models import DatasetCheckReport, applicable_cqs
from ..validation.review import (
    CQReviewQuestion,
    ReviewedCQ,
    cq_review_questions,
    reviewed_answers,
)
from .thread_contracts import thread_errors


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
    scope: Callable[..., ThreadScope],
    service_factory: Callable[[], Awaitable[ThreadService]],
    check_branch: Callable[[str], Awaitable[None]],
) -> APIRouter:
    router = APIRouter()

    async def context(
        thread_id: str, owner: ThreadScope
    ) -> tuple[ThreadService, PreparedExtractionRun, str]:
        service = await service_factory()
        thread = await service.repository.get(thread_id, owner)
        await check_branch(thread.branch)
        prepared = await service.repository.prepared_for(thread)
        if not isinstance(prepared, PreparedExtractionRun) or prepared.release is None:
            raise InvalidRequest(
                "Select an extraction bound to its reviewed release.",
                code="extraction.acceptance.release_required",
            )
        return service, prepared, thread.branch

    async def state(
        service: ThreadService,
        prepared: PreparedExtractionRun,
        branch: str,
        owner: ThreadScope,
    ) -> ExtractionAcceptanceState:
        assert prepared.release is not None
        value = await extraction_dataset_state(
            service.acceptance,
            owner,
            prepared.source.document,
            prepared.release.release_sha256,
            branch,
        )
        return ExtractionAcceptanceState(
            source=prepared.source.document,
            release_sha256=prepared.release.release_sha256,
            expected_accepted_revision=value.accepted_revision,
            expected_dataset_revision=value.dataset_revision,
            pending_operation=value.pending_operation,
            corpus_cqs=cq_review_questions(value.questions),
        )

    @router.get(
        "/{thread_id}/extraction/acceptance", response_model=ExtractionAcceptanceState
    )
    async def read_state(
        thread_id: str, owner: ThreadScope = Depends(scope)
    ) -> ExtractionAcceptanceState:
        with thread_errors():
            service, prepared, branch = await context(thread_id, owner)
            return await state(service, prepared, branch, owner)

    @router.post(
        "/{thread_id}/extraction/acceptance-preview",
        response_model=ExtractionAcceptancePreview,
    )
    async def preview(
        thread_id: str,
        body: PreviewExtractionAcceptance,
        owner: ThreadScope = Depends(scope),
    ) -> ExtractionAcceptancePreview:
        with thread_errors():
            service, prepared, _branch = await context(thread_id, owner)
            assert prepared.release is not None
            command = ExtractionPreviewCommand(
                **owner.model_dump(),
                thread_id=thread_id,
                document=prepared.source.document,
                release_sha256=prepared.release.release_sha256,
                **body.model_dump(exclude={"corpus_cqs"}),
                corpus_expectations=reviewed_answers(body.corpus_cqs)
                if body.corpus_cqs is not None
                else None,
            )
            prospective = await prospective_extraction(service.acceptance, command)
            accepted = await service.acceptance.accepted_state(prospective.scope)
            return ExtractionAcceptancePreview(
                source=prepared.source.document,
                release_sha256=prepared.release.release_sha256,
                expected_accepted_revision=(accepted or {}).get("revision", 0),
                expected_dataset_revision=int(
                    prospective.checked.composition.snapshot_revision
                ),
                pending_operation=False,
                corpus_cqs=cq_review_questions(applicable_cqs(prospective.contract)),
                manifest_sha256=prospective.checked.composition.manifest_sha256,
                check_sha256=prospective.checked.check_sha256,
                report=prospective.checked.report,
                blocking=prospective.checked.report.blocking,
            )

    @router.post("/{thread_id}/extraction/accept", response_model=AcceptanceReceipt)
    async def accept(
        thread_id: str, body: AcceptExtraction, owner: ThreadScope = Depends(scope)
    ) -> AcceptanceReceipt:
        with thread_errors():
            service, prepared, _branch = await context(thread_id, owner)
            assert prepared.release is not None
            if body.release_sha256 != prepared.release.release_sha256:
                raise InvalidRequest(
                    "Select the exact release bound to this extraction.",
                    code="extraction.acceptance.release_mismatch",
                )
            command = ExtractionAcceptCommand(
                **owner.model_dump(),
                **body.model_dump(exclude={"corpus_cqs"}),
                corpus_expectations=reviewed_answers(body.corpus_cqs),
                thread_id=thread_id,
                document=prepared.source.document,
            )
            return AcceptanceReceipt.from_wire(
                await service.acceptance.accept_extraction(command)
            )

    return router
