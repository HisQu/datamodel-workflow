from __future__ import annotations

from datamodel_workflow.github_errors import SourceReadError

import asyncio
import logging
from typing import Literal

import requests
from fastapi import APIRouter, Depends, HTTPException, Request

from ..auth import get_current_user
from .. import branch_storage
from ..runtime.annotation_labels import get_relevant_annotation_labels_from_github
from datamodel_workflow.core.errors import InvalidRequest, ResourceNotFound
from ..github_errors import GitHubFileNotFoundError, MovedReleaseTagError
from ..ontology_defaults import ANNOTATION_GUIDELINES_PATH
from ..runtime.github import (
    ONTOLOGY_REPO_NAME,
    REPO_OWNER,
    read_github_file_at_ref,
    list_github_release_tags,
    get_changelog_entry_for_tag,
)
from ..ontology_versions import build_scoped_tag_name
from ..i18n import tr as _tr
from ..ontology_defaults import ANNOTATION_RELEVANT_LABELS_PATH
from .annotation_responses import (
    AnnotationLabelsResponse,
    GitHubTagsResponse,
    AnnotationGuidelineResponse,
)
from datamodel_workflow.http_errors import domain_errors

logger = logging.getLogger(__name__)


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
    if version is None and branch == branch_storage.MAIN_BRANCH:
        return "branch", branch
    try:
        context = await branch_storage.resolve_branch_context(branch)
    except branch_storage.BranchValidationError:
        raise InvalidRequest(
            "Select a valid ontology branch.", code="ontology.branch.invalid"
        ) from None
    except branch_storage.BranchNotFoundError:
        raise ResourceNotFound("Ontology branch was not found.") from None
    if version is None:
        return "branch", context.github_branch
    try:
        return "tag", build_scoped_tag_name(context.branch_slug, version)
    except ValueError:
        raise HTTPException(
            400,
            detail={
                "code": "invalid_release_ref",
                "message": "Select a valid release version for this branch.",
            },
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


def create_github_annotation_router() -> APIRouter:
    router = APIRouter()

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
            except (requests.RequestException, SourceReadError) as exc:
                missing = isinstance(exc, GitHubFileNotFoundError) or (
                    isinstance(exc, requests.HTTPError)
                    and exc.response is not None
                    and exc.response.status_code == 404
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
        "/api/github_annotation/tags",
        response_model=GitHubTagsResponse,
        response_model_exclude_unset=True,
    )
    async def get_github_tags(
        request: Request,
        branch: str = branch_storage.MAIN_BRANCH,
        current_user: object = Depends(get_current_user),
    ) -> GitHubTagsResponse:
        """Get all available tags from the GitHub repository."""
        with domain_errors():
            try:
                branch_context = await branch_storage.resolve_branch_context(branch)
                tag_list = await asyncio.to_thread(
                    list_github_release_tags,
                    ONTOLOGY_REPO_NAME,
                    branch_context.branch_slug,
                )
                return GitHubTagsResponse.model_validate(
                    {"success": True, "tags": tag_list}
                )
            except (requests.RequestException, SourceReadError):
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
                branch_context = await branch_storage.resolve_branch_context(branch)
                try:
                    tag = build_scoped_tag_name(branch_context.branch_slug, tag)
                except ValueError:
                    raise HTTPException(
                        400,
                        detail={
                            "code": "invalid_release_ref",
                            "message": "Select a valid release version for this branch.",
                        },
                    ) from None
                content, commit_sha, blob_sha = await asyncio.to_thread(
                    read_github_file_at_ref,
                    ONTOLOGY_REPO_NAME,
                    ANNOTATION_GUIDELINES_PATH,
                    ref_type="tag",
                    ref_name=tag,
                )

                try:
                    changelog_entry = await asyncio.to_thread(
                        get_changelog_entry_for_tag, ONTOLOGY_REPO_NAME, tag
                    )
                except (requests.RequestException, SourceReadError) as exc:
                    logger.warning(
                        "Could not fetch optional changelog (%s)", type(exc).__name__
                    )
                    changelog_entry = ""

                return AnnotationGuidelineResponse.model_validate(
                    {
                        "success": True,
                        "content": content,
                        "version": tag,
                        "commit_sha": commit_sha,
                        "blob_sha": blob_sha,
                        "changelog_entry": changelog_entry,
                    }
                )
            except MovedReleaseTagError:
                raise HTTPException(
                    409, detail="Release tag moved; select its recorded commit."
                ) from None
            except (requests.RequestException, SourceReadError):
                raise HTTPException(
                    502,
                    detail={
                        "code": "github_source_unavailable",
                        "message": "The GitHub source is unavailable; retry the request.",
                    },
                ) from None

    return router
