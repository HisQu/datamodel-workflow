from __future__ import annotations

import asyncio
import logging
from typing import Literal

import requests
from fastapi import APIRouter, Depends, HTTPException, Request

from ..auth import get_current_user
from .. import branch_storage
from ..annotation_labels import get_relevant_annotation_labels_from_github
from ..github_errors import MovedReleaseTagError
from ..github_io import (
    ANNOTATION_GUIDELINES_PATH,
    ONTOLOGY_REPO_NAME,
    _get_file_from_ref,
    _get_github_tags,
    build_scoped_tag_name,
    get_changelog_entry_for_tag,
)
from ..i18n import tr as _tr
from .error_contracts import domain_errors

logger = logging.getLogger(__name__)


def create_github_annotation_router() -> APIRouter:
    router = APIRouter()

    @router.get("/api/github_annotation/labels")
    async def get_annotation_labels(
        request: Request,
        branch: str = branch_storage.MAIN_BRANCH,
        version: str | None = None,
        ref_type: Literal["branch", "tag", "commit"] | None = None,
        ref_name: str | None = None,
        current_user: object = Depends(get_current_user),
    ) -> dict[str, object]:
        """Get annotation labels used by the annotation editor."""
        label_ref_name = branch
        with domain_errors():
            try:
                if ref_type is not None or ref_name is not None:
                    if version is not None or ref_type is None or not ref_name:
                        raise HTTPException(
                            status_code=400,
                            detail="Supply either a guideline version or a complete explicit ref.",
                        )
                    label_ref_name = ref_name
                    label_payload = await asyncio.to_thread(
                        get_relevant_annotation_labels_from_github,
                        ref_type=ref_type, ref_name=ref_name,
                    )
                elif version is None and branch == branch_storage.MAIN_BRANCH:
                    label_payload = await asyncio.to_thread(
                        get_relevant_annotation_labels_from_github
                    )
                else:
                    branch_context = await branch_storage.resolve_branch_context(branch)
                    if version is None:
                        selected_ref_type: Literal["branch", "tag"] = "branch"
                        selected_ref_name = branch_context.github_branch
                    else:
                        selected_ref_type = "tag"
                        try:
                            selected_ref_name = build_scoped_tag_name(branch_context.branch_slug, version)
                        except ValueError:
                            raise HTTPException(400, detail={"code": "invalid_release_ref",
                                "message": "Select a valid release version for this branch."}) from None
                    label_ref_name = selected_ref_name
                    label_payload = await asyncio.to_thread(
                        get_relevant_annotation_labels_from_github,
                        ref_type=selected_ref_type, ref_name=selected_ref_name,
                    )
                return {
                    "success": True,
                    **label_payload,
                }
            except MovedReleaseTagError:
                raise HTTPException(409, detail="Release tag moved; select its recorded commit.") from None
            except requests.RequestException as exc:
                if isinstance(exc, requests.HTTPError) and exc.response is not None and exc.response.status_code == 404:
                    raise HTTPException(
                        status_code=404,
                        detail=_tr(
                            request, "github_annotation.labels_missing_at_ref", ref=label_ref_name
                        ),
                    ) from None
                raise HTTPException(502, detail={"code": "github_source_unavailable",
                    "message": "The GitHub source is unavailable; retry the request."}) from None
    @router.get("/api/github_annotation/tags")
    async def get_github_tags(
        request: Request,
        branch: str = branch_storage.MAIN_BRANCH,
        current_user: object = Depends(get_current_user),
    ) -> dict[str, object]:
        """Get all available tags from the GitHub repository."""
        with domain_errors():
            try:
                branch_context = await branch_storage.resolve_branch_context(branch)
                tag_list = await asyncio.to_thread(
                    _get_github_tags, ONTOLOGY_REPO_NAME, branch_context.branch_slug
                )
                return {"success": True, "tags": tag_list}
            except requests.RequestException:
                raise HTTPException(502, detail={"code": "github_source_unavailable",
                    "message": "The GitHub source is unavailable; retry the request."}) from None

    @router.get("/api/github_annotation/file/{tag}")
    async def get_github_file(
        tag: str,
        request: Request,
        branch: str = branch_storage.MAIN_BRANCH,
        current_user: object = Depends(get_current_user),
    ) -> dict[str, object]:
        """Get file content from a tag/version in the GitHub repository."""
        with domain_errors():
            try:
                branch_context = await branch_storage.resolve_branch_context(branch)
                try:
                    tag = build_scoped_tag_name(branch_context.branch_slug, tag)
                except ValueError:
                    raise HTTPException(400, detail={"code": "invalid_release_ref",
                        "message": "Select a valid release version for this branch."}) from None
                content, commit_sha, blob_sha = await asyncio.to_thread(
                    _get_file_from_ref,
                    ONTOLOGY_REPO_NAME, ANNOTATION_GUIDELINES_PATH,
                    ref_type="tag", ref_name=tag,
                )

                try:
                    changelog_entry = await asyncio.to_thread(
                        get_changelog_entry_for_tag, ONTOLOGY_REPO_NAME, tag
                    )
                except requests.RequestException as exc:
                    logger.warning(
                        "Could not fetch optional changelog (%s)", type(exc).__name__
                    )
                    changelog_entry = ""

                return {
                    "success": True,
                    "content": content,
                    "version": tag,
                    "commit_sha": commit_sha,
                    "blob_sha": blob_sha,
                    "changelog_entry": changelog_entry,
                }
            except MovedReleaseTagError:
                raise HTTPException(409, detail="Release tag moved; select its recorded commit.") from None
            except requests.RequestException:
                raise HTTPException(502, detail={"code": "github_source_unavailable",
                    "message": "The GitHub source is unavailable; retry the request."}) from None

    return router
