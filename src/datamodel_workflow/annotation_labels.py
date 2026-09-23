from __future__ import annotations

from typing import Literal

from .github_io import (
    ANNOTATION_RELEVANT_LABELS_PATH,
    ONTOLOGY_REPO_NAME,
    REPO_OWNER,
    _get_file_from_ref,
)

ANNOTATION_LABELS_BRANCH = "main"


def parse_relevant_annotation_labels(content: str) -> list[str]:
    """Parse the GitHub relevant-labels.md file into ordered unique labels."""

    labels: list[str] = []
    seen: set[str] = set()
    for raw_line in content.splitlines():
        line = raw_line.strip().lstrip("\ufeff")
        if not line or line.startswith("#"):
            continue

        for label in line.split():
            if label in seen:
                continue
            seen.add(label)
            labels.append(label)

    return labels


def get_relevant_annotation_labels_from_github(
    *, ref_type: Literal["branch", "tag", "commit"] = "branch",
    ref_name: str = ANNOTATION_LABELS_BRANCH,
) -> dict[str, object]:
    """Load labels from the same selected source revision as the guidelines."""
    content, commit_sha, blob_sha = _get_file_from_ref(
        ONTOLOGY_REPO_NAME,
        ANNOTATION_RELEVANT_LABELS_PATH,
        ref_type=ref_type,
        ref_name=ref_name,
    )
    labels = parse_relevant_annotation_labels(content)
    if not labels:
        raise ValueError("Annotation label list is empty.")

    return {
        "labels": labels,
        "source": {
            "repo": f"{REPO_OWNER}/{ONTOLOGY_REPO_NAME}",
            "path": ANNOTATION_RELEVANT_LABELS_PATH,
            "ref": ref_name,
            "ref_type": ref_type,
            "commit_sha": commit_sha,
            "blob_sha": blob_sha,
            "sha": blob_sha,
        },
    }
