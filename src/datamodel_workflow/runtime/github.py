"""GitHub repository I/O using installation auth and the shared snapshot source."""

from __future__ import annotations

import base64
import logging
from collections.abc import Mapping
from typing import Any, Literal
from urllib.parse import quote

import requests
from pymongo.errors import PyMongoError

from ..datamodel_snapshots.errors import SnapshotIntegrityError, SnapshotSourceError
from ..github_errors import (
    GitHubFileNotFoundError,
    GitHubPublicationConflictError,
    MovedReleaseTagError,
    SourceReadError,
)
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from ..ontology_file_manifest import generation_context_entry
from ..ontology_versions import build_scoped_tag_name, strip_scoped_tag_name
from ..ontology_changelog import extract_changelog_entry
from .github_auth import (
    GITHUB_API_URL,
    get_github_read_headers,
    get_github_write_headers,
    github_settings,
)
from .snapshots import get_snapshot_source

logger = logging.getLogger(__name__)
REPO_OWNER = "HisQu"
VERSION_FILE = "VERSION"
CHANGELOG_FILE = "CHANGELOG.md"
ONTOLOGY_REPO_NAME = github_settings.ontology_repo_name
COMMITTER = {"name": "Datamodel-Workflow", "email": "kontakt@datamodel.hisqu.de"}
session = requests.Session()


def _read_github(
    url: str, *, params: Mapping[str, str | int] | None = None
) -> requests.Response:
    """Read mutable metadata fresh; immutable source caching belongs to SnapshotSource."""
    return session.get(
        url,
        headers=get_github_read_headers(),
        params=params,
        timeout=(5, 30),
    )


def _get_file_sha(repo_name: str, file_path: str, branch: str = "main") -> str | None:
    try:
        return read_github_file_at_ref(
            repo_name,
            file_path,
            ref_type="branch",
            ref_name=branch,
        )[2]
    except GitHubFileNotFoundError:
        return None
    except requests.HTTPError as error:
        if error.response is not None and error.response.status_code == 404:
            return None
        raise


def put_github_file(
    repo_name: str,
    file_path: str,
    content: str,
    msg: str,
    *,
    branch: str,
    sha: str | None = None,
) -> dict[str, object]:
    target_branch = str(branch or "").strip()
    if not target_branch:
        raise InvalidRequest(
            "GitHub writes require an explicit target branch.",
            code="github.write.branch_required",
        )
    response = requests.put(
        f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/contents/{file_path}",
        headers=get_github_write_headers(),
        json={
            "message": msg,
            "content": base64.b64encode(content.encode()).decode(),
            "branch": target_branch,
            **({"sha": sha} if sha else {}),
            "committer": COMMITTER,
        },
        timeout=(5, 30),
    )
    response.raise_for_status()
    invalidate_snapshot_refs(repo_name, branch=target_branch)
    payload: dict[str, object] = response.json()
    return payload


def git_request(
    repo_name: str,
    method: str,
    path: str,
    *,
    json: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Fresh Git database requests use the application's mutation credentials."""
    response = requests.request(
        method,
        f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/git/{path.lstrip('/')}",
        headers=get_github_write_headers(),
        timeout=30,
        json=json,
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise IntegrityViolation("GitHub returned a non-object response.")
    return payload


def commit_files(
    repo_name: str,
    files: Mapping[str, bytes],
    *,
    base_tree: str,
    parent_commit: str,
    message: str,
    commit_time: str | None = None,
) -> str:
    """Create one immutable commit; its branch remains unchanged until advance."""
    if not files or not base_tree or not parent_commit:
        raise InvalidRequest(
            "Git publication requires files and a pinned parent tree.",
            code="github.publication.commit_inputs_required",
        )
    entries = []
    for path, content in sorted(files.items()):
        if not path or path.startswith("/") or ".." in path.split("/"):
            raise InvalidRequest(
                f"Invalid publication path: {path}",
                code="github.publication.invalid_path",
            )
        blob = git_request(
            repo_name,
            "POST",
            "blobs",
            json={
                "content": base64.b64encode(content).decode("ascii"),
                "encoding": "base64",
            },
        )
        entries.append(
            {"path": path, "mode": "100644", "type": "blob", "sha": blob["sha"]}
        )
    tree = git_request(
        repo_name, "POST", "trees", json={"base_tree": base_tree, "tree": entries}
    )
    actor = {**COMMITTER, **({"date": commit_time} if commit_time else {})}
    commit = git_request(
        repo_name,
        "POST",
        "commits",
        json={
            "message": message,
            "tree": tree["sha"],
            "parents": [parent_commit],
            "author": actor,
            "committer": actor,
        },
    )
    return str(commit["sha"])


def advance_branch(repo_name: str, branch: str, commit: str) -> None:
    """Fast-forward only; a concurrent sibling of the pinned parent is rejected."""
    if not branch.strip():
        raise InvalidRequest(
            "GitHub writes require an explicit target branch.",
            code="github.write.branch_required",
        )
    try:
        git_request(
            repo_name,
            "PATCH",
            f"refs/heads/{quote(branch, safe='/')}",
            json={"sha": commit, "force": False},
        )
    except requests.HTTPError as error:
        if error.response is not None and error.response.status_code in (409, 422):
            raise GitHubPublicationConflictError(
                "Publication branch changed or cannot be advanced."
            ) from error
        raise
    invalidate_snapshot_refs(repo_name, branch=branch)


def list_github_release_tags(
    repo_name: str, branch_slug: str = "main"
) -> list[dict[str, str]]:
    url = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/tags"
    tags = []
    page = 1
    while True:
        response = _read_github(
            url,
            params={"per_page": 100, "page": page},
        )
        response.raise_for_status()
        page_tags = response.json()
        if not page_tags:
            break
        tags.extend(page_tags)
        if len(page_tags) < 100:
            break
        page += 1

    prefix = f"{branch_slug}_v"
    return [
        {
            "name": f"v{strip_scoped_tag_name(tag['name'], branch_slug)}",
            "scoped_name": tag["name"],
            "commit": tag["commit"]["sha"],
        }
        for tag in tags
        if tag["name"].startswith(prefix)
    ]


def _get_file_from_branch(
    repo_name: str, file_path: str, branch: str = "main"
) -> tuple[str, str]:
    content, _, blob_sha = read_github_file_at_ref(
        repo_name,
        file_path,
        ref_type="branch",
        ref_name=branch,
    )
    return content, blob_sha


def _get_file_from_tag(repo_name: str, file_path: str, tag: str) -> tuple[str, str]:
    try:
        content, _, blob_sha = read_github_file_at_ref(
            repo_name,
            file_path,
            ref_type="tag",
            ref_name=tag,
        )
    except requests.HTTPError as error:
        if error.response is not None and error.response.status_code == 404:
            raise GitHubFileNotFoundError(
                "Requested file is unavailable at this release.",
            ) from error
        raise
    return content, blob_sha


def read_github_file_at_ref(
    repo_name: str,
    file_path: str,
    *,
    ref_type: Literal["branch", "tag", "commit"],
    ref_name: str,
) -> tuple[str, str, str]:
    if ref_type not in {"branch", "tag", "commit"}:
        raise InvalidRequest(
            f"Unsupported GitHub ref type: {ref_type}",
            code="github.ref.unsupported_type",
        )

    try:
        resolved = get_snapshot_source().resolve_file(
            f"{REPO_OWNER}/{repo_name}",
            ref_type,
            ref_name,
            file_path,
        )
        if resolved.ref_moved:
            raise MovedReleaseTagError(
                f"Release tag moved: {ref_name}; select its recorded commit."
            )
        source = resolved.source
        if source.expected_blob_sha is None:
            raise SnapshotIntegrityError(
                "Verified source is missing its Git blob hash."
            )
        return (
            source.content.decode("utf-8"),
            source.commit_sha,
            source.expected_blob_sha,
        )
    except MovedReleaseTagError:
        raise
    except requests.HTTPError as error:
        if error.response is not None and error.response.status_code == 404:
            raise GitHubFileNotFoundError(str(error)) from error
        raise SourceReadError(str(error)) from error
    except (
        requests.RequestException,
        SnapshotSourceError,
        SnapshotIntegrityError,
    ) as error:
        raise SourceReadError(str(error)) from error


def invalidate_snapshot_refs(
    repo_name: str,
    *,
    tag_name: str | None = None,
    branch: str = "main",
) -> None:
    """Invalidate mutable snapshot refs after writes; file blobs stay content-addressed."""
    try:
        source = get_snapshot_source()
        source.invalidate(
            f"{REPO_OWNER}/{repo_name}", ref_type="branch", ref_name=branch
        )
        if tag_name:
            source.invalidate(
                f"{REPO_OWNER}/{repo_name}", ref_type="tag", ref_name=tag_name
            )
    except (SnapshotSourceError, SnapshotIntegrityError, PyMongoError) as error:
        logger.warning("Could not invalidate cache (%s)", type(error).__name__)


def get_head_commit_sha(repo_name: str, branch: str = "main") -> str:
    return (
        get_snapshot_source()
        .resolve_ref(
            f"{REPO_OWNER}/{repo_name}",
            "branch",
            branch,
        )
        .commit_sha
    )


def get_tag_ref(repo_name: str, tag_name: str) -> dict[str, Any] | None:
    """Read the exact tag object without peeling annotated tags."""
    try:
        return git_request(repo_name, "GET", f"ref/tags/{quote(tag_name, safe='')}")
    except requests.HTTPError as error:
        if error.response is not None and error.response.status_code == 404:
            return None
        raise


def get_tag_ref_sha(repo_name: str, tag_name: str) -> str | None:
    value = get_tag_ref(repo_name, tag_name)
    return str(value["object"]["sha"]) if value is not None else None


def create_branch_ref(
    repo_name: str, branch_name: str, source_branch: str = "main"
) -> str:
    """Create a new branch pointing to the head commit of the source branch,
    and return the commit SHA.
    """
    # Establish mutation authority before resolving or caching the source ref.
    get_github_write_headers()
    commit_sha = get_head_commit_sha(repo_name, source_branch)
    create_branch_at_commit(repo_name, branch_name, commit_sha)
    return commit_sha


def create_branch_at_commit(repo_name: str, branch_name: str, commit_sha: str) -> None:
    """Create a branch from the exact base used to prepare its release."""
    git_request(
        repo_name,
        "POST",
        "refs",
        json={"ref": f"refs/heads/{branch_name}", "sha": commit_sha},
    )
    invalidate_snapshot_refs(repo_name, branch=branch_name)


def delete_branch_ref(repo_name: str, branch_name: str) -> None:
    requests.delete(
        f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/git/refs/heads/{branch_name}",
        headers=get_github_write_headers(),
    ).raise_for_status()
    invalidate_snapshot_refs(repo_name, branch=branch_name)


def create_tag_ref(repo_name: str, tag_name: str, commit_sha: str) -> None:
    try:
        git_request(
            repo_name,
            "POST",
            "refs",
            json={"ref": f"refs/tags/{tag_name}", "sha": commit_sha},
        )
    except requests.HTTPError as error:
        if error.response is None or error.response.status_code != 422:
            raise
        existing = get_tag_ref_sha(repo_name, tag_name)
        if existing != commit_sha:
            if existing is None:
                raise
            raise GitHubPublicationConflictError(
                "Release tag already points to another object."
            ) from error
    invalidate_snapshot_refs(repo_name, tag_name=tag_name)


def delete_tag_ref(repo_name: str, tag_name: str) -> None:
    requests.delete(
        f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/git/refs/tags/{tag_name}",
        headers=get_github_write_headers(),
    ).raise_for_status()
    invalidate_snapshot_refs(repo_name, tag_name=tag_name)


def get_processed_ontology_content(
    ontology_version: str,
    *,
    branch_slug: str = "main",
    repo_name: str = ONTOLOGY_REPO_NAME,
    processed_path: str | None = None,
) -> str:
    processed_path = processed_path or generation_context_entry().processed_path
    tag_to_fetch = build_scoped_tag_name(branch_slug, ontology_version)
    fetched_content, _ = _get_file_from_tag(repo_name, processed_path, tag_to_fetch)
    return fetched_content or ""


def get_changelog_entry_for_tag(repo_name: str, tag: str) -> str:
    """Fetch CHANGELOG.md for a tag and return the entry body for that version."""

    tag_to_fetch = tag
    try:
        changelog_content, _ = _get_file_from_tag(
            repo_name, CHANGELOG_FILE, tag_to_fetch
        )
    except requests.RequestException:
        return ""

    return extract_changelog_entry(changelog_content or "", tag_to_fetch)
