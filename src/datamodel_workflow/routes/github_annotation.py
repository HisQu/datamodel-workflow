from __future__ import annotations

import asyncio
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from ..http_transport.project_access import (
    ProjectAuthorizer,
    project_permission_dependency,
)
from ..projects.permissions import Permission

from ..http_transport.auth_dependencies import get_current_user
from datamodel_workflow.runtime import ontology_branches as branch_storage
from ..runtime.annotation_labels import (
    get_relevant_annotation_labels_from_github,
    read_annotation_guideline,
    resolve_annotation_ref,
)
from ..runtime.io_failures import SOURCE_FAILURES, remote_status
from datamodel_workflow.core.errors import InvalidRequest
from ..github_errors import GitHubFileNotFoundError, MovedReleaseTagError
from ..runtime.github import (
    ONTOLOGY_REPO_NAME,
    REPO_OWNER,
)
from ..i18n import tr as _tr
from datamodel_workflow.datamodel.sources.defaults import (
    ANNOTATION_RELEVANT_LABELS_PATH,
)
from .annotation_responses import (
    AnnotationLabelsResponse,
    AnnotationGuidelineResponse,
)
from datamodel_workflow.http_transport.errors import domain_errors


async def _selected_label_ref(
    branch: str,
    version: str | None,
    ref_type: Literal["branch", "tag", "commit"] | None,
    ref_name: str | None,
) -> tuple[Literal["branch", "tag", "commit"], str]:
    if ref_type is not None or ref_name is not None:
        if version is not None or ref_type is None or not ref_name:
            raise HTTPException(
                400,
                detail="Supply either a guideline version or a complete explicit ref.",
            )
        return ref_type, ref_name
    try:
        return await resolve_annotation_ref(branch, version)
    except InvalidRequest as error:
        if error.code != "invalid_release_ref":
            raise
        raise HTTPException(
            400, detail={"code": error.code, "message": error.public_message}
        ) from None


def _unavailable_label_payload(ref_name: str) -> AnnotationLabelsResponse:
    return AnnotationLabelsResponse.model_validate(
        {
            "success": True,
            "available": False,
            "labels": [],
            "version": ref_name,
            "source": {
                "repo": f"{REPO_OWNER}/{ONTOLOGY_REPO_NAME}",
                "path": ANNOTATION_RELEVANT_LABELS_PATH,
                "ref": ref_name,
                "ref_type": "tag",
            },
        }
    )


def create_github_annotation_router(
    *, authorize: ProjectAuthorizer | None = None
) -> APIRouter:
    router = APIRouter(
        dependencies=[
            Depends(project_permission_dependency(Permission.CORPUS_READ, authorize))
        ]
    )

    @router.get(
        "/api/github_annotation/labels",
        response_model=AnnotationLabelsResponse,
        response_model_exclude_unset=True,
    )
    async def get_annotation_labels(
        request: Request,
        branch: str = branch_storage.MAIN_BRANCH,
        version: str | None = None,
        ontology_version: str | None = None,
        ref_type: Literal["branch", "tag", "commit"] | None = None,
        ref_name: str | None = None,
        current_user: object = Depends(get_current_user),
    ) -> AnnotationLabelsResponse:
        """Read the authored label selection at the requested source revision."""
        label_ref_name = branch
        with domain_errors():
            try:
                if version is not None and ontology_version is not None:
                    raise HTTPException(
                        400, detail="Supply a single annotation label version."
                    )
                selected_ref_type, label_ref_name = await _selected_label_ref(
                    branch,
                    version if version is not None else ontology_version,
                    ref_type,
                    ref_name,
                )
                label_payload = await asyncio.to_thread(
                    get_relevant_annotation_labels_from_github,
                    ref_type=selected_ref_type,
                    ref_name=label_ref_name,
                )
                return AnnotationLabelsResponse.model_validate(
                    {
                        "success": True,
                        "available": True,
                        **label_payload,
                    }
                )
            except MovedReleaseTagError:
                raise HTTPException(
                    409, detail="Release tag moved; select its recorded commit."
                ) from None
            except SOURCE_FAILURES as exc:
                missing = (
                    isinstance(exc, GitHubFileNotFoundError)
                    or remote_status(exc) == 404
                )
                if missing and ontology_version is not None:
                    return AnnotationLabelsResponse.model_validate(
                        _unavailable_label_payload(label_ref_name)
                    )
                if missing:
                    raise HTTPException(
                        status_code=404,
                        detail=_tr(
                            request,
                            "github_annotation.labels_missing_at_ref",
                            ref=label_ref_name,
                        ),
                    ) from None
                raise HTTPException(
                    502,
                    detail={
                        "code": "github_source_unavailable",
                        "message": "The GitHub source is unavailable; retry the request.",
                    },
                ) from None

    @router.get(
        "/api/github_annotation/file/{tag}",
        response_model=AnnotationGuidelineResponse,
        response_model_exclude_unset=True,
    )
    async def get_github_file(
        tag: str,
        request: Request,
        branch: str = branch_storage.MAIN_BRANCH,
        current_user: object = Depends(get_current_user),
    ) -> AnnotationGuidelineResponse:
        """Get file content from a tag/version in the GitHub repository."""
        with domain_errors():
            try:
                payload = await read_annotation_guideline(branch, tag)
                return AnnotationGuidelineResponse.model_validate(payload)
            except InvalidRequest as error:
                if error.code != "invalid_release_ref":
                    raise
                raise HTTPException(
                    400, detail={"code": error.code, "message": error.public_message}
                ) from None
            except MovedReleaseTagError:
                raise HTTPException(
                    409, detail="Release tag moved; select its recorded commit."
                ) from None
            except SOURCE_FAILURES:
                raise HTTPException(
                    502,
                    detail={
                        "code": "github_source_unavailable",
                        "message": "The GitHub source is unavailable; retry the request.",
                    },
                ) from None

    return router
