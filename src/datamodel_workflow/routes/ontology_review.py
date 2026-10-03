"""Historical ontology rejection and deletion transport."""

from __future__ import annotations
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Request
from ..http_transport.project_access import (
    ProjectAuthorizer,
    project_permission_dependency,
)
from ..projects.permissions import Permission
from ..http_transport.request_payloads import OntologyRejectRequest
from ..http_transport.auth_dependencies import (
    get_authorized_user,
    get_authorized_root_user,
)
from ..http_transport.errors import domain_errors
from ..i18n import tr as _tr
from ..runtime.ontology_records import remove_ontology
from .annotation_responses import SuccessMessageResponse


async def _reject_ontology_impl(
    request: OntologyRejectRequest, http_request: Request
) -> SuccessMessageResponse:
    with domain_errors():
        result = await remove_ontology(
            branch=request.branch,
            regest_id=request.regest_id,
            version=request.version,
            delete_linked_annotations=bool(request.delete_linked_annotations),
        )
        if result != "deleted":
            raise HTTPException(
                status_code=404 if result == "missing" else 400,
                detail=_tr(
                    http_request,
                    "ontology.not_found_for_version"
                    if result == "missing"
                    else "ontology.failed_delete_for_version",
                    regest_id=request.regest_id,
                    version=request.version,
                ),
            )
        return SuccessMessageResponse(
            success=True,
            message=_tr(
                http_request,
                "ontology.rejected_deleted",
                regest_id=request.regest_id,
                version=request.version,
            ),
        )


async def reject_ontology(
    request: OntologyRejectRequest,
    http_request: Request,
    current_user: dict[str, Any] = Depends(get_authorized_user),
) -> SuccessMessageResponse:
    return await _reject_ontology_impl(request, http_request)


async def delete_ontology(
    request: OntologyRejectRequest,
    http_request: Request,
    current_user: dict[str, Any] = Depends(get_authorized_root_user),
) -> SuccessMessageResponse:
    return await _reject_ontology_impl(request, http_request)


def create_ontology_review_router(
    *, authorize: ProjectAuthorizer | None = None
) -> APIRouter:
    router = APIRouter()
    router.post(
        "/api/ontology/reject",
        dependencies=[
            Depends(project_permission_dependency(Permission.RESULT_REVIEW, authorize))
        ],
        response_model=SuccessMessageResponse,
    )(reject_ontology)
    router.post(
        "/api/ontology/delete",
        dependencies=[
            Depends(project_permission_dependency(Permission.RESULT_ACCEPT, authorize))
        ],
        response_model=SuccessMessageResponse,
    )(delete_ontology)
    return router
