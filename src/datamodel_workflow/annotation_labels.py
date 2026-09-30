from __future__ import annotations

from typing import Literal

from rg_ontology_processor.mark_annotation_labels import parse_class_names

from .ontology_defaults import ANNOTATION_RELEVANT_LABELS_PATH
from .errors import IntegrityViolation, stored_data_errors

ANNOTATION_LABELS_BRANCH = "main"


def parse_relevant_annotation_labels(content: str) -> list[str]:
    """Parse the GitHub relevant-labels.md file into ordered unique labels."""

    return list(dict.fromkeys(parse_class_names(content)))


def get_relevant_annotation_labels_from_github(
    *, ref_type: Literal["branch", "tag", "commit"] = "branch",
    ref_name: str = ANNOTATION_LABELS_BRANCH,
) -> dict[str, object]:
    """Load labels from the same selected source revision as the guidelines."""
    from . import github_io

    content, commit_sha, blob_sha = github_io._get_file_from_ref(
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
