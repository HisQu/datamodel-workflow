"""Git-backed prompt files, catalogue pages, and owner-scoped saves."""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from ..datamodel_snapshots.models import git_blob_sha
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from .prompts import (
    PromptSet,
    PromptSource,
    parse_prompt_set,
    personal_prompt_path,
    resolve_prompt_blocks,
)


@dataclass(frozen=True)
class BranchPrompt:
    commit_sha: str
    content: str | None
    blob_sha: str | None


@dataclass(frozen=True)
class PersonalPromptPage:
    items: tuple[tuple[str, BranchPrompt], ...]
    next_cursor: str | None


@dataclass(frozen=True)
class PromptWriteReceipt:
    commit_sha: str
    blob_sha: str


def _personal_prompt_cursor(cursor: str, owner_id: str) -> tuple[str, str]:
    """Decode a continuation bound to an exact commit and valid owner-local set ID."""
    commit_sha, separator, after = cursor.partition(":")
    if separator != ":" or re.fullmatch(r"[0-9a-f]{40}", commit_sha) is None:
        raise InvalidRequest(
            "invalid personal prompt cursor", code="prompt.cursor_invalid"
        )
    try:
        personal_prompt_path(owner_id, after)
    except InvalidRequest:
        raise InvalidRequest(
            "invalid personal prompt cursor", code="prompt.cursor_invalid"
        ) from None
    return commit_sha, after


def list_personal_branch(
    repository: str,
    branch: str,
    owner_id: str,
    cursor: str | None = None,
    limit: int = 50,
) -> PersonalPromptPage:
    """Page this owner's Git directory with file reads pinned to one commit."""
    from ..datamodel_snapshots.source import SnapshotSourceError
    from ..runtime.snapshots import get_snapshot_source

    directory = personal_prompt_path(owner_id, "catalogue").rsplit("/", 1)[0]
    source = get_snapshot_source()
    if not 1 <= limit <= 100:
        raise InvalidRequest(
            "personal prompt page size must be between 1 and 100",
            code="prompt.page_size_out_of_range",
        )
    after = ""
    if cursor is None:
        commit_sha = source.resolve_ref(repository, "branch", branch).commit_sha
    else:
        commit_sha, after = _personal_prompt_cursor(cursor, owner_id)
    entries = source.list_pinned_directory(repository, commit_sha, directory)
    candidates: list[tuple[str, str, str]] = []
    for entry in entries:
        if not entry.name.endswith(".yaml"):
            continue
        set_id = entry.name.removesuffix(".yaml")
        try:
            path = personal_prompt_path(owner_id, set_id)
        except InvalidRequest:
            continue
        if set_id <= after:
            continue
        if entry.path != path:
            raise SnapshotSourceError(
                "personal prompt listing has an unexpected path",
                code="snapshot.source.directory_path_mismatch",
            )
        candidates.append((set_id, path, entry.blob_sha))
    candidates.sort(key=lambda item: item[0])
    listed: list[tuple[str, BranchPrompt]] = []
    page = candidates[:limit]
    for set_id, path, blob_sha in page:
        pinned = source.read_pinned_file(repository, commit_sha, path)
        if pinned.expected_blob_sha != blob_sha:
            raise SnapshotSourceError(
                "personal prompt listing differs from pinned bytes",
                code="snapshot.source.pinned_bytes_mismatch",
            )
        try:
            content = pinned.content.decode("utf-8")
        except UnicodeDecodeError:
            continue
        listed.append(
            (
                set_id,
                BranchPrompt(
                    commit_sha,
                    content,
                    pinned.expected_blob_sha,
                ),
            )
        )
    next_cursor = f"{commit_sha}:{page[-1][0]}" if len(candidates) > limit else None
    return PersonalPromptPage(tuple(listed), next_cursor)


def read_personal_branch(repository: str, branch: str, path: str) -> BranchPrompt:
    """Read a verified branch head and its exact file, or the absent file at that head."""
    import requests

    from ..runtime.snapshots import get_snapshot_source

    source = get_snapshot_source()
    resolved = source.resolve_ref(repository, "branch", branch)
    try:
        pinned = source.read_pinned_file(repository, resolved.commit_sha, path)
    except requests.HTTPError as error:
        if error.response is None or error.response.status_code != 404:
            raise
        return BranchPrompt(resolved.commit_sha, None, None)
    return BranchPrompt(
        resolved.commit_sha, pinned.content.decode("utf-8"), pinned.expected_blob_sha
    )


def write_personal_branch(
    repository: str, branch: str, path: str, content: str, expected_blob_sha: str | None
) -> PromptWriteReceipt:
    """Use the existing GitHub App writer with explicit branch and blob CAS."""
    from ..github_io import REPO_OWNER, put_github_file

    owner, separator, repo_name = repository.partition("/")
    if separator != "/" or owner != REPO_OWNER or not repo_name:
        raise IntegrityViolation(
            "personal prompt repository must use the configured GitHub App owner"
        )
    result = put_github_file(
        repo_name,
        path,
        content,
        "Update personal workflow prompt",
        branch=branch,
        sha=expected_blob_sha,
    )
    commit = result.get("commit") if isinstance(result, dict) else None
    file = result.get("content") if isinstance(result, dict) else None
    commit_sha = commit.get("sha") if isinstance(commit, dict) else None
    blob_sha = file.get("sha") if isinstance(file, dict) else None
    if (
        not isinstance(commit_sha, str)
        or re.fullmatch(r"[0-9a-f]{40}", commit_sha) is None
        or blob_sha != git_blob_sha(content.encode("utf-8"))
    ):
        raise IntegrityViolation(
            "GitHub write response lacks the exact commit and content identity"
        )
    return PromptWriteReceipt(commit_sha=commit_sha, blob_sha=blob_sha)


def read_pinned_prompt(source: PromptSource) -> str:
    """Read verified bytes through the shared snapshot/Git cache at an exact commit."""
    from ..runtime.snapshots import get_snapshot_source

    pinned = get_snapshot_source().read_pinned_file(
        source.repository,
        source.commit_sha,
        source.path,
    )
    return pinned.content.decode("utf-8")


def prompt_last_changed_at(source: PromptSource) -> str | None:
    """Read the pinned file's last Git change date through the source adapter."""
    from ..runtime.snapshots import get_snapshot_source

    return get_snapshot_source().last_pinned_file_change(
        source.repository,
        source.commit_sha,
        source.path,
    )


async def save_personal_prompt(
    *,
    actor_id: str,
    source: PromptSource,
    content: str,
    writer: Callable[[PromptSource, str], Awaitable[None]],
) -> PromptSet:
    """Enforce edit ownership before the injected Git/cache writer is invoked."""
    if source.scope != "personal" or source.owner_id != actor_id:
        raise PermissionError("only the personal prompt owner may edit this file")
    prompt_set = parse_prompt_set(content)
    if source.path != personal_prompt_path(actor_id, prompt_set.id):
        raise InvalidRequest(
            "personal prompt path must match its owner and set ID",
            code="prompt.personal_path_mismatch",
        )
    resolve_prompt_blocks(prompt_set, source, reader=read_pinned_prompt)
    await writer(source, content)
    return prompt_set
