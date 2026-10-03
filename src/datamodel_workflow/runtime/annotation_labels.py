"""Load annotation labels from the selected Git source revision."""

from __future__ import annotations

import asyncio
import logging
from typing import Literal

from datamodel_workflow.runtime import ontology_branches as branch_storage
from ..core.errors import InvalidRequest
from datamodel_workflow.datamodel.sources.defaults import ANNOTATION_GUIDELINES_PATH
from datamodel_workflow.datamodel.sources.versions import build_scoped_tag_name
from .io_failures import SOURCE_FAILURES

from ..annotation.label_selection import (
    ANNOTATION_LABELS_BRANCH,
    parse_relevant_annotation_labels,
)
from datamodel_workflow.core.errors import IntegrityViolation, stored_data_errors
from datamodel_workflow.datamodel.sources.defaults import (
    ANNOTATION_RELEVANT_LABELS_PATH,
)
from . import github as github_io


def get_relevant_annotation_labels_from_github(
    *,
    ref_type: Literal["branch", "tag", "commit"] = "branch",
    ref_name: str = ANNOTATION_LABELS_BRANCH,
) -> dict[str, object]:
    """Load labels from the same selected source revision as the guidelines."""
    content, commit_sha, blob_sha = github_io.read_github_file_at_ref(
        github_io.ONTOLOGY_REPO_NAME,
        ANNOTATION_RELEVANT_LABELS_PATH,
        ref_type=ref_type,
        ref_name=ref_name,
    )
    with stored_data_errors():
        labels = parse_relevant_annotation_labels(content)
    if not labels:
        raise IntegrityViolation("Annotation label list is empty.")
    return {
        "labels": labels,
        "content": content,
        "source": {
            "repo": f"{github_io.REPO_OWNER}/{github_io.ONTOLOGY_REPO_NAME}",
            "path": ANNOTATION_RELEVANT_LABELS_PATH,
            "ref": ref_name,
            "ref_type": ref_type,
            "commit_sha": commit_sha,
            "blob_sha": blob_sha,
            "sha": blob_sha,
        },
    }


async def resolve_annotation_ref(
    branch: str, version: str | None
) -> tuple[Literal["branch", "tag", "commit"], str]:
    """Resolve a guideline selection against the recorded review branch."""
    if version is None and branch == branch_storage.MAIN_BRANCH:
        return "branch", branch
    try:
        context = await branch_storage.resolve_branch_context(branch)
    except branch_storage.BranchValidationError:
        raise InvalidRequest(
            "Select a valid ontology branch.", code="ontology.branch.invalid"
        ) from None
    if version is None:
        return "branch", context.github_branch
    try:
        return "tag", build_scoped_tag_name(context.branch_slug, version)
    except ValueError:
        raise InvalidRequest(
            "Select a valid release version for this branch.",
            code="invalid_release_ref",
        ) from None


async def read_annotation_guideline(branch: str, version: str) -> dict[str, object]:
    """Read the selected guideline and its optional changelog from one release."""
    _ref_type, tag = await resolve_annotation_ref(branch, version)
    content, commit_sha, blob_sha = await asyncio.to_thread(
        github_io.read_github_file_at_ref,
        github_io.ONTOLOGY_REPO_NAME,
        ANNOTATION_GUIDELINES_PATH,
        ref_type="tag",
        ref_name=tag,
    )
    try:
        changelog_entry = await asyncio.to_thread(
            github_io.get_changelog_entry_for_tag, github_io.ONTOLOGY_REPO_NAME, tag
        )
    except SOURCE_FAILURES as error:
        logging.getLogger(__name__).warning(
            "Could not fetch optional changelog (%s)", type(error).__name__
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
