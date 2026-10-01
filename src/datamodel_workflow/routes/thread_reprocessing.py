"""Authenticated read-only selection for an ordinary, explicitly started batch."""

from collections.abc import Awaitable, Callable

from fastapi import APIRouter, Depends, HTTPException

from ..corpus.models import CorpusUnavailable
from ..corpus.sources import CurrentSourceReferences
from ..threads.batches import BatchService
from datamodel_workflow.core.scopes import ThreadScope
from ..threads.prepared import CheckFrozenSources
from ..threads.reprocessing import (
    ReprocessingPreview,
    ReprocessingRequest,
    preview_reprocessing,
)
from .thread_contracts import thread_errors


def create_reprocessing_router(
    *,
    scope: Callable[..., ThreadScope],
    batch_service: Callable[[], Awaitable[BatchService]],
    check_branch: Callable[[str], Awaitable[None]],
    check_sources: CheckFrozenSources,
    source_references: Callable[[BatchService], CurrentSourceReferences],
) -> APIRouter:
    router = APIRouter()

    @router.post("/{batch_id}/reprocessing-preview", response_model=ReprocessingPreview)
    async def preview(
        batch_id: str, body: ReprocessingRequest, owner: ThreadScope = Depends(scope)
    ) -> ReprocessingPreview:
        with thread_errors():
            batch = await batch_service()
            try:
                return await preview_reprocessing(
                    batch,
                    owner,
                    body,
                    batch_id=batch_id,
                    source_references=source_references(batch),
                    check_sources=check_sources,
                    check_branch=check_branch,
                )
            except CorpusUnavailable:
                raise HTTPException(
                    503,
                    detail={
                        "code": "source_unavailable",
                        "message": "Source publication is pending or unavailable; retry the preview.",
                    },
                ) from None

    return router
