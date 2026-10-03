from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from ..http_transport.project_access import (
    ProjectAuthorizer,
    project_permission_dependency,
)
from ..projects.permissions import Permission

from datamodel_workflow.runtime import ontology_branches as branch_storage
from ..runtime import records
from datamodel_workflow.http_transport.errors import (
    domain_errors,
    map_record_error,
    reject_legacy_result_mutation,
)
from ..annotation.entity_normalization import (
    normalize_subentry_entities as _normalize_subentry_entities,
)
from datamodel_workflow.annotation.spans import infer_regest_annotation_spans
from ..http_transport.request_payloads import (
    AnnotationAcceptRequest,
    AnnotationCopyDraftRequest,
    AnnotationRejectRequest,
    AnnotationReviewRequest,
)
from ..http_transport.auth_dependencies import (
    get_authorized_user,
    get_authorized_root_user,
)
from ..generation_placeholders import (
    is_generation_placeholder_entry,
)
from ..i18n import tr as _tr
from .annotation_responses import (
    AnnotationCopySourcesResponse,
    AnnotationVersionsResponse,
    AnnotationReviewResponse,
    SuccessResponse,
    SuccessMessageResponse,
)


def _annotation_version_sort_key(version: str) -> tuple[int, ...]:
    normalized = str(version or "").strip().removeprefix("v")
    try:
        return tuple(int(part) for part in normalized.split(".") if part != "")
    except ValueError:
        return tuple()


def _normalize_annotation_version_for_lookup(version: str | None) -> str:
    return str(version or "").strip().removeprefix("v")


def create_ner_router(*, authorize: ProjectAuthorizer | None = None) -> APIRouter:

    router = APIRouter()

    @router.get(
        "/api/ner/copy-sources/{regest_id}",
        dependencies=[
            Depends(project_permission_dependency(Permission.CORPUS_READ, authorize))
        ],
        response_model=AnnotationCopySourcesResponse,
        response_model_exclude_unset=True,
    )
    async def list_ner_copy_sources(
        regest_id: str,
        http_request: Request,
        branch: str = "main",
        target_version: str | None = None,
        current_user: dict[str, Any] = Depends(get_authorized_user),
    ) -> AnnotationCopySourcesResponse:
        """List accepted annotation versions that can seed a new review draft."""
        with domain_errors(map_record_error):
            normalized_target_version = _normalize_annotation_version_for_lookup(
                target_version
            )
            branch_context = await branch_storage.resolve_branch_context(branch)
            annotations = await branch_storage.get_annotated_regests_by_regest_id(
                branch_context, regest_id
            )
            versions = []
            for annotation in annotations:
                if is_generation_placeholder_entry(annotation):
                    continue
                if (
                    normalized_target_version
                    and annotation.version == normalized_target_version
                ):
                    continue
                versions.append(
                    {
                        "version": annotation.version,
                        "created_at": (
                            annotation.created_at.isoformat()
                            if hasattr(annotation, "created_at")
                            else None
                        ),
                        "header_entity_count": len(
                            getattr(annotation, "header_entities", []) or []
                        ),
                        "subentry_entity_count": len(
                            getattr(annotation, "subentry_entities", []) or []
                        ),
                    }
                )

            versions.sort(
                key=lambda item: _annotation_version_sort_key(item["version"]),
                reverse=True,
            )
            return AnnotationCopySourcesResponse.model_validate(
                {
                    "success": True,
                    "data": {
                        "regest_id": regest_id,
                        "versions": versions,
                    },
                }
            )

    @router.get(
        "/api/ner/versions/{regest_id}",
        dependencies=[
            Depends(project_permission_dependency(Permission.CORPUS_READ, authorize))
        ],
        response_model=AnnotationVersionsResponse,
        response_model_exclude_unset=True,
    )
    async def list_ner_versions(
        regest_id: str,
        http_request: Request,
        branch: str = "main",
        current_user: dict[str, Any] = Depends(get_authorized_user),
    ) -> AnnotationVersionsResponse:
        """List accepted annotations and drafts already stored for this document."""
        with domain_errors(map_record_error):
            branch_context = await branch_storage.resolve_branch_context(branch)
            annotations = await branch_storage.get_annotated_regests_by_regest_id(
                branch_context, regest_id
            )
            versions = [
                {
                    "version": annotation.version,
                    "generation_placeholder": is_generation_placeholder_entry(
                        annotation
                    ),
                }
                for annotation in annotations
            ]
            versions.sort(
                key=lambda item: _annotation_version_sort_key(item["version"]),
                reverse=True,
            )
            return AnnotationVersionsResponse.model_validate(
                {
                    "success": True,
                    "data": {
                        "regest_id": regest_id,
                        "versions": versions,
                    },
                }
            )

    @router.post(
        "/api/ner/copy-draft",
        dependencies=[
            Depends(project_permission_dependency(Permission.RESULT_REVIEW, authorize))
        ],
        response_model=AnnotationReviewResponse,
        response_model_exclude_unset=True,
    )
    async def create_ner_copy_draft(
        request: AnnotationCopyDraftRequest,
        http_request: Request,
        current_user: dict[str, Any] = Depends(get_authorized_user),
    ) -> AnnotationReviewResponse:
        """Require an exact recorded result when reusing annotations."""
        reject_legacy_result_mutation()

    @router.post(
        "/api/ner/review",
        dependencies=[
            Depends(project_permission_dependency(Permission.RESULT_REVIEW, authorize))
        ],
        response_model=AnnotationReviewResponse,
        response_model_exclude_unset=True,
    )
    async def review_ner_annotation(
        request: AnnotationReviewRequest,
        http_request: Request,
        current_user: dict[str, Any] = Depends(get_authorized_user),
    ) -> AnnotationReviewResponse:
        """Fetch generated annotations for review before accepting/rejecting."""
        with domain_errors(map_record_error):
            # Fetch the annotation from database
            branch_context = await branch_storage.resolve_branch_context(request.branch)
            annotation_entry = (
                await branch_storage.get_annotated_regest_by_id_and_version(
                    branch_context, request.regest_id, request.version
                )
            )

            if not annotation_entry:
                raise HTTPException(
                    status_code=404,
                    detail=_tr(
                        http_request,
                        "ner.annotation_not_found_for_review",
                        regest_id=request.regest_id,
                        version=request.version,
                    ),
                )

            raw_regest = await records.read_raw(request.regest_id)
            if not raw_regest:
                raise HTTPException(
                    status_code=404,
                    detail=_tr(
                        http_request,
                        "regest.not_found",
                        regest_id=request.regest_id,
                    ),
                )

            # Normalize to 0-based indices for editor logic.
            normalized_subentry_entities = _normalize_subentry_entities(
                annotation_entry.subentry_entities,
                target_base=0,
            )
            header_entities, subentry_entities, omitted_entities = (
                infer_regest_annotation_spans(
                    header_text=raw_regest.header,
                    subentry_texts=raw_regest.subentries,
                    header_entities=annotation_entry.header_entities,
                    subentry_entities=normalized_subentry_entities,
                )
            )

            # Format the response for the review dialog
            return AnnotationReviewResponse.model_validate(
                {
                    "success": True,
                    "data": {
                        "regest_id": annotation_entry.regest_id,
                        "version": annotation_entry.version,
                        "header_entities": header_entities,
                        "subentry_entities": subentry_entities,
                        "omitted_entity_count": len(omitted_entities),
                        "generation_placeholder": is_generation_placeholder_entry(
                            annotation_entry
                        ),
                        "has_entities": bool(header_entities or subentry_entities),
                        "created_at": annotation_entry.created_at.isoformat(),
                    },
                }
            )

    @router.post(
        "/api/ner/accept",
        dependencies=[
            Depends(project_permission_dependency(Permission.RESULT_ACCEPT, authorize))
        ],
        response_model=SuccessResponse,
        response_model_exclude_unset=True,
    )
    async def accept_ner_annotation(
        request: AnnotationAcceptRequest,
        http_request: Request,
        current_user: dict[str, Any] = Depends(get_authorized_user),
    ) -> SuccessResponse:
        """Require a checked, revisioned human action for acceptance."""
        reject_legacy_result_mutation()

    @router.post(
        "/api/ner/reject",
        dependencies=[
            Depends(project_permission_dependency(Permission.RESULT_REVIEW, authorize))
        ],
        response_model=SuccessMessageResponse,
        response_model_exclude_unset=True,
    )
    async def reject_ner_annotation(
        request: AnnotationRejectRequest,
        http_request: Request,
        current_user: dict[str, Any] = Depends(get_authorized_user),
    ) -> SuccessMessageResponse:
        """Require a recorded rejection that preserves the evidence."""
        reject_legacy_result_mutation()

    @router.post(
        "/api/ner/delete",
        dependencies=[
            Depends(project_permission_dependency(Permission.RESULT_ACCEPT, authorize))
        ],
        response_model=SuccessMessageResponse,
        response_model_exclude_unset=True,
    )
    async def delete_ner_annotation(
        request: AnnotationRejectRequest,
        http_request: Request,
        current_user: dict[str, Any] = Depends(get_authorized_root_user),
    ) -> SuccessMessageResponse:
        """Preserve result history; record rejection through a human step."""
        reject_legacy_result_mutation()

    return router
