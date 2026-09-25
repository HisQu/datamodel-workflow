"""Owner-scoped commands for an extraction draft pilot and its review receipt."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Literal, Protocol

from fastapi import APIRouter, Depends
from pydantic import Field

from ..extraction.candidate import ExtractionCandidate
from ..extraction.prepared import PreparedExtractionRun
from ..generation.context import CompletionSelection
from ..text_references import ReferenceId, TextSha256
from ..threads.extraction import (
    enqueue_extraction, extraction_intent, review_extraction,
)
from ..threads.models import ThreadScope
from ..threads.repository import ThreadConflict
from ..threads.service import ThreadService
from .thread_contracts import RevisionRequest, public_thread, thread_errors


class CandidateFactory(Protocol):
    async def __call__(self, scope: ThreadScope) -> ExtractionCandidate: ...


class PrepareExtraction(Protocol):
    async def __call__(
        self, scope: ThreadScope, candidate: ExtractionCandidate,
        document_id: str, intent: str, selection: CompletionSelection,
    ) -> PreparedExtractionRun: ...


class RunExtraction(RevisionRequest):
    document_id: ReferenceId
    intent_item_id: ReferenceId
    candidate_sha256: TextSha256
    selection: CompletionSelection


class ReviewExtraction(RevisionRequest):
    draft_item_id: ReferenceId
    draft_revision: int = Field(strict=True, ge=1)
    decision: Literal["reviewed", "changes_requested"]


def create_extraction_router(
    *, scope: Callable[..., ThreadScope],
    service_factory: Callable[[], Awaitable[ThreadService]],
    check_branch: Callable[[str], Awaitable[None]],
    candidate_factory: CandidateFactory,
    prepare_run: PrepareExtraction,
) -> APIRouter:
    router = APIRouter()

    @router.get("/extraction-candidate")
    async def candidate(owner: ThreadScope = Depends(scope)) -> dict[str, object]:
        with thread_errors():
            selected = await candidate_factory(owner)
            return {
                "ready": True,
                "authority": "draft",
                "release_authorized": False,
                "candidate_sha256": selected.candidate_sha256,
                "snapshot_sha256": selected.contract.closure_sha256,
                "prompt_sha256": selected.prompt_sha256,
                "document_scope": selected.contract.policy.scope,
                "has_shapes": selected.contract.shapes is not None,
                "cq_count": len(selected.contract.cqs),
            }

    @router.post("/{thread_id}/extract", status_code=202)
    async def extract(
        thread_id: str, body: RunExtraction,
        owner: ThreadScope = Depends(scope),
    ) -> dict[str, object]:
        with thread_errors():
            service = await service_factory()
            thread, intent = await extraction_intent(
                service, thread_id, owner, expected_revision=body.expected_revision,
                document_id=body.document_id, intent_item_id=body.intent_item_id,
            )
            await check_branch(thread["branch"])
            selected = await candidate_factory(owner)
            if selected.candidate_sha256 != body.candidate_sha256:
                raise ThreadConflict("extraction candidate changed; refresh its summary", thread)
            prepared = await prepare_run(
                owner, selected, body.document_id, intent, body.selection,
            )
            queued = await enqueue_extraction(
                service, thread_id, owner, prepared=prepared,
                expected_revision=body.expected_revision,
                intent_item_id=body.intent_item_id,
            )
            return {"thread": public_thread(queued), "authority": "draft",
                    "release_authorized": False}

    @router.post("/{thread_id}/extraction-review")
    async def review(
        thread_id: str, body: ReviewExtraction,
        owner: ThreadScope = Depends(scope),
    ) -> dict[str, object]:
        with thread_errors():
            service = await service_factory()
            thread = await service.repository.get(thread_id, owner)
            await check_branch(thread["branch"])
            reviewed = await review_extraction(
                service, thread_id, owner, **body.model_dump(),
            )
            return {"thread": public_thread(reviewed), "authority": "draft",
                    "release_authorized": False}

    return router
