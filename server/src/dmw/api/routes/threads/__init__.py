"""Routes of Threads (module C): HTTP for every write and read, and the browser's live
WebSocket (threads.md, Provided interface; T-15). What a person sends to any HTTP route here is
screened first (`screened_body`, T-16)."""

from __future__ import annotations

from typing import Final

from fastapi import APIRouter, Depends

from dmw.api.routes.threads.batches import batches_router
from dmw.api.routes.threads.conversation import threads_router
from dmw.api.routes.threads.dependencies import thread_caller
from dmw.api.routes.threads.erasures import erasures_router
from dmw.api.routes.threads.hosting import hosting_router
from dmw.api.routes.threads.html_pages import html_pages_router
from dmw.api.routes.threads.imports import imports_router
from dmw.api.routes.threads.live_socket import live_router
from dmw.api.routes.threads.maintained_rebuilds import maintained_rebuilds_router
from dmw.api.routes.threads.memories import memories_router
from dmw.api.routes.threads.placements import placements_router
from dmw.api.routes.threads.review_folds import review_folds_router
from dmw.api.routes.threads.workflow_choice import workflow_choice_router
from dmw.api.screened_bodies import screened_body

_screened_router = APIRouter(dependencies=[Depends(thread_caller), Depends(screened_body)])
for _router in (
    threads_router,
    workflow_choice_router,
    hosting_router,
    imports_router,
    erasures_router,
    batches_router,
    memories_router,
    html_pages_router,
    placements_router,
    maintained_rebuilds_router,
    review_folds_router,
):
    _screened_router.include_router(_router)

THREADS_ROUTERS: Final = (_screened_router, live_router)

__all__ = ["THREADS_ROUTERS"]
