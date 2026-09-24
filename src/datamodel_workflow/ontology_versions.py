"""Pure branch and version rules shared by contracts and legacy adapters."""

from __future__ import annotations

import re

MAIN_BRANCH = "main"
BRANCH_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
SCOPED_VERSION_RE = re.compile(
    r"^(?P<branch>[a-z0-9][a-z0-9_-]*)_v(?P<version>\d+\.\d+\.\d+)$"
)


class BranchValidationError(ValueError):
    """The branch cannot be used by the installed RG storage adapter."""


def version_sort_key(version: str) -> tuple[int, ...]:
    """Numeric order for stored dotted versions, including a leading v."""
    normalized = str(version or "").strip().removeprefix("v")
    try:
        return tuple(int(part) for part in normalized.split("."))
    except ValueError as exc:
        raise BranchValidationError(
            f"Version '{version}' is not a valid semantic version."
        ) from exc


def normalize_branch_slug(branch: str | None) -> str:
    if branch is not None and not isinstance(branch, str):
        raise BranchValidationError("Branch slug must be a string.")
    slug = (branch or MAIN_BRANCH).strip().lower() or MAIN_BRANCH
    return validate_branch_slug(slug)


def validate_branch_slug(branch_slug: str) -> str:
    # MongoDBAPI validates the same public storage contract at its own boundary;
    # importing its collection_scopes here would also import its database client.
    if not isinstance(branch_slug, str) or not BRANCH_SLUG_RE.fullmatch(branch_slug):
        raise BranchValidationError(
            "Branch slug must use lowercase letters, numbers, hyphen, or underscore "
            "and start with a lowercase letter or number."
        )
    return branch_slug


def normalize_ontology_version(branch_slug: str, version: str) -> str:
    """Return a bare SemVer and reject tags scoped to another branch."""
    normalized_branch = normalize_branch_slug(branch_slug)
    raw_version = str(version or "").strip()
    scoped_match = SCOPED_VERSION_RE.fullmatch(raw_version)
    if scoped_match:
        scoped_branch = scoped_match.group("branch")
        if scoped_branch != normalized_branch:
            raise ValueError(
                f"Ontology version {version!r} belongs to branch "
                f"{scoped_branch!r}, not {normalized_branch!r}."
            )
        return scoped_match.group("version")
    normalized_version = raw_version.removeprefix("v")
    if not SEMVER_RE.fullmatch(normalized_version):
        raise ValueError(f"Invalid semantic version: {version}")
    return normalized_version


def build_scoped_tag_name(branch_slug: str, version: str) -> str:
    """Build the existing {branch_slug}_v{version} tag format."""
    normalized_branch = normalize_branch_slug(branch_slug)
    normalized_version = normalize_ontology_version(normalized_branch, version)
    return f"{normalized_branch}_v{normalized_version}"


def strip_scoped_tag_name(tag_name: str, branch_slug: str) -> str:
    prefix = f"{branch_slug}_v"
    if not tag_name.startswith(prefix):
        raise ValueError(f"Tag '{tag_name}' does not belong to branch '{branch_slug}'.")
    return tag_name[len(prefix) :]
