"""Authenticated read-only selection for an ordinary, explicitly started batch."""

from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field

from ..corpus.visibility import CorpusUnavailable
from ..text_references import ReferenceId, TextSha256
from ..threads.batches import BatchService
from ..threads.models import ThreadScope
from ..threads.prepared import CheckFrozenSources
from ..threads.reprocessing import ReprocessingPreview, preview_reprocessing
from .thread_contracts import RequestModel, thread_errors


class ReprocessingRequest(RequestModel):
    corpus_id: ReferenceId = Field(max_length=120)
    document_ids: list[Annotated[str, Field(min_length=1, max_length=120)]] = Field(min_length=1)
    target_thread_id: ReferenceId = Field(max_length=120)
    target_release_sha256: TextSha256


def create_reprocessing_router(
    *, scope: Callable[..., ThreadScope], batch_service: Callable[[], Awaitable[BatchService]],
    check_branch: Callable[[str], Awaitable[None]], check_sources: CheckFrozenSources,
) -> APIRouter:
    router = APIRouter()

    @router.post("/{batch_id}/reprocessing-preview", response_model=ReprocessingPreview)
    async def preview(batch_id: str, body: ReprocessingRequest,
                      owner: ThreadScope = Depends(scope)) -> ReprocessingPreview:
        with thread_errors():
            batch = await batch_service()
            try:
                return await preview_reprocessing(batch, owner, batch_id=batch_id,
                    **body.model_dump(), check_sources=check_sources, check_branch=check_branch)
            except CorpusUnavailable:
                raise HTTPException(503, detail={"code": "source_unavailable",
                    "message": "Source publication is pending or unavailable; retry the preview."}) from None

    return router
