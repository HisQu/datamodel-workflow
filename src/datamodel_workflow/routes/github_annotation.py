from __future__ import annotations

import logging

import requests
from fastapi import APIRouter, Depends, HTTPException, Request

from ..auth import get_current_user
from .. import branch_storage
from ..annotation_labels import (
    get_relevant_annotation_labels_from_github,
    parse_relevant_annotation_labels,
)
from ..github_io import (
    ANNOTATION_GUIDELINES_PATH,
    ANNOTATION_RELEVANT_LABELS_PATH,
    ONTOLOGY_REPO_NAME,
    REPO_OWNER,
    GitHubFileNotFoundError,
    _get_file_from_tag,
    _get_github_tags,
    build_scoped_tag_name,
    get_changelog_entry_for_tag,
)
from ..i18n import tr as _tr

logger = logging.getLogger(__name__)


def create_github_annotation_router() -> APIRouter:
    router = APIRouter()

    @router.get("/api/github_annotation/labels")
    async def get_annotation_labels(
        request: Request,
        branch: str = branch_storage.MAIN_BRANCH,
        ontology_version: str | None = None,
        current_user=Depends(get_current_user),
    ):
        """Get branch-current or ontology-versioned annotation labels."""
        try:
            branch_context = await branch_storage.resolve_branch_context(branch)
            if ontology_version:
                tag = build_scoped_tag_name(
                    branch_context.branch_slug,
                    ontology_version,
                )
                try:
                    content, blob_sha = _get_file_from_tag(
                        ONTOLOGY_REPO_NAME,
                        ANNOTATION_RELEVANT_LABELS_PATH,
                        tag,
                    )
                except GitHubFileNotFoundError:
                    return {
                        "success": True,
                        "available": False,
                        "labels": [],
                        "version": tag,
                        "source": {
                            "repo": f"{REPO_OWNER}/{ONTOLOGY_REPO_NAME}",
                            "path": ANNOTATION_RELEVANT_LABELS_PATH,
                            "ref": tag,
                        },
                    }
                labels = parse_relevant_annotation_labels(content)
                if not labels:
                    raise ValueError("Annotation label list is empty.")
                label_payload = {
                    "available": True,
                    "labels": labels,
                    "content": content,
                    "source": {
                        "repo": f"{REPO_OWNER}/{ONTOLOGY_REPO_NAME}",
                        "path": ANNOTATION_RELEVANT_LABELS_PATH,
                        "ref": tag,
                        "sha": blob_sha,
                    },
                }
            else:
                label_payload = get_relevant_annotation_labels_from_github(
                    branch_context.github_branch
                )
                label_payload["available"] = True
            return {
                "success": True,
                **label_payload,
            }
        except branch_storage.BranchValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except branch_storage.BranchNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            logger.error("Invalid annotation label list: %s", exc)
            raise HTTPException(status_code=500, detail=str(exc))
        except requests.RequestException as exc:
            logger.error("Error fetching annotation labels from GitHub: %s", exc)
            raise HTTPException(
                status_code=500,
                detail=_tr(request, "github_annotation.failed_fetch_file"),
            )

    @router.get("/api/github_annotation/tags")
    async def get_github_tags(
        request: Request,
        branch: str = branch_storage.MAIN_BRANCH,
        current_user=Depends(get_current_user),
    ):
        """Get all available tags from the GitHub repository."""
        try:
            branch_context = await branch_storage.resolve_branch_context(branch)
            tag_list = _get_github_tags(ONTOLOGY_REPO_NAME, branch_context.branch_slug)
            return {"success": True, "tags": tag_list}
        except requests.RequestException as exc:
            logger.error("Error fetching tags from GitHub: %s", exc)
            raise HTTPException(
                status_code=500,
                detail=_tr(request, "github_annotation.failed_fetch_tags"),
            )

    @router.get("/api/github_annotation/file/{tag}")
    async def get_github_file(
        tag,
        request: Request,
        branch: str = branch_storage.MAIN_BRANCH,
        current_user=Depends(get_current_user),
    ):
        """Get file content from a tag/version in the GitHub repository."""
        try:
            branch_context = await branch_storage.resolve_branch_context(branch)
            tag = build_scoped_tag_name(branch_context.branch_slug, tag)
            content, commit_sha = _get_file_from_tag(
                ONTOLOGY_REPO_NAME, ANNOTATION_GUIDELINES_PATH, tag
            )

            try:
                changelog_entry = get_changelog_entry_for_tag(ONTOLOGY_REPO_NAME, tag)
            except Exception as exc:
                logger.warning(
                    "Warning: Could not fetch changelog for %s: %s", tag, exc
                )
                changelog_entry = ""

            return {
                "success": True,
                "content": content,
                "version": tag,
                "commit_sha": commit_sha,
                "changelog_entry": changelog_entry,
            }
        except requests.RequestException as exc:
            logger.error("Error fetching file from GitHub: %s", exc)
            raise HTTPException(
                status_code=500,
                detail=_tr(request, "github_annotation.failed_fetch_file"),
            )

    return router
