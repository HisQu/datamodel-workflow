from __future__ import annotations

from .github_io import (
    ANNOTATION_RELEVANT_LABELS_PATH,
    ONTOLOGY_REPO_NAME,
    REPO_OWNER,
    _get_file_from_branch,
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


def get_relevant_annotation_labels_from_github() -> dict:
    """Fetch current annotation labels from GitHub.

    TODO: Fetch this from the selected annotation/ontology tag once label lists are versioned with annotation guideline releases.
    """

    content, blob_sha = _get_file_from_branch(
        ONTOLOGY_REPO_NAME,
        ANNOTATION_RELEVANT_LABELS_PATH,
        ANNOTATION_LABELS_BRANCH,
    )
    labels = parse_relevant_annotation_labels(content)
    if not labels:
        raise ValueError("Annotation label list is empty.")

    return {
        "labels": labels,
        "source": {
            "repo": f"{REPO_OWNER}/{ONTOLOGY_REPO_NAME}",
            "path": ANNOTATION_RELEVANT_LABELS_PATH,
            "ref": ANNOTATION_LABELS_BRANCH,
            "sha": blob_sha,
        },
    }
