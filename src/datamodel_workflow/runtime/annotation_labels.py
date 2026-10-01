"""Load annotation labels from the selected Git source revision."""

from __future__ import annotations

from typing import Literal

from ..annotation_labels import (
    ANNOTATION_LABELS_BRANCH,
    parse_relevant_annotation_labels,
)
from datamodel_workflow.core.errors import IntegrityViolation, stored_data_errors
from ..ontology_defaults import ANNOTATION_RELEVANT_LABELS_PATH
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
