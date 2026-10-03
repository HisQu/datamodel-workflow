"""Historical ontology rejection and deletion transport."""

from __future__ import annotations
from typing import Any
from fastapi import APIRouter, Depends, Request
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
from ..http_transport.errors import reject_legacy_result_mutation
from .annotation_responses import SuccessMessageResponse


async def reject_ontology(
    request: OntologyRejectRequest,
    http_request: Request,
    current_user: dict[str, Any] = Depends(get_authorized_user),
) -> SuccessMessageResponse:
    reject_legacy_result_mutation()


async def delete_ontology(
    request: OntologyRejectRequest,
    http_request: Request,
    current_user: dict[str, Any] = Depends(get_authorized_root_user),
) -> SuccessMessageResponse:
    reject_legacy_result_mutation()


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
