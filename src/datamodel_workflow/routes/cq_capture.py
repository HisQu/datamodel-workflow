"""Explicit capture of project-shared CQ evidence, without caller credentials."""

from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import APIRouter, Depends

from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.corpus.cq_capture import CQCaptureRequest, CQCaptureResult
from datamodel_workflow.http_transport.auth_dependencies import get_authorized_user
from datamodel_workflow.http_transport.errors import domain_errors
from datamodel_workflow.runtime.cq_capture import CQManagerCapture


def create_cq_capture_router(
    *, project_id: str, service_factory: Callable[[], Awaitable[CQManagerCapture]]
) -> APIRouter:
    router = APIRouter(prefix="/api/corpus/captures", tags=["source revisions"])

    @router.post("/cq-manager", response_model=CQCaptureResult)
    async def capture_question(
        request: CQCaptureRequest,
        user: dict[str, Any] = Depends(get_authorized_user),
    ) -> CQCaptureResult:
        with domain_errors():
            service = await service_factory()
            return await service.capture(
                request, ThreadScope(project_id=project_id, owner_id=str(user["_id"]))
            )

    return router
