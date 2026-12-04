"""Why DMW's GitHub App writes nothing to a repository: the refusals of
`GitHubRepositoryWriter` (repository_writes.py), each with its registry cause."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.accounts.external_connections.github.repository_writes import PullRequestDraft

WRITE_PERMISSIONS: Final = {"contents": "write", "pull_requests": "write"}
"""What the installation token asks for, as GitHub names it."""


def other_release(draft: PullRequestDraft) -> DmwError:
    return DmwError(
        ErrorCode.EXPORT_TARGET_FAILED,
        f"The branch {draft.branch} in {draft.repository} already holds another release or "
        f"base than this one; DMW never moves an existing branch or pull request.",
        details={"repository": draft.repository, "branch": draft.branch},
    )


def missing_permissions(granted: Mapping[str, str] | None) -> tuple[str, ...]:
    """The write permissions the installation lacks, as GitHub names them (`contents: write`);
    none when GitHub names no grants, so the token request decides."""
    if granted is None:
        return ()
    return tuple(
        f"{name}: {level}"
        for name, level in WRITE_PERMISSIONS.items()
        if granted.get(name) not in {"write", "admin"}
    )


def requested_permissions() -> tuple[str, ...]:
    return tuple(f"{name}: {level}" for name, level in WRITE_PERMISSIONS.items())


def lacks_permissions(full_name: str, missing: tuple[str, ...], *, exact: bool = True) -> DmwError:
    missing_names: list[JsonValue] = [*missing]
    lacked = ", ".join(missing) if exact else f"at least one of {', '.join(missing)}"
    return DmwError(
        ErrorCode.PERMISSION_DENIED,
        f"DMW's GitHub App lacks {lacked} on this repository; an owner of the repository "
        "grants it in the App's installation settings.",
        details={
            "provider": "github",
            "repository": full_name,
            "rule": "app_permission",
            "missing": missing_names,
        },
    )


def base_refused(draft: PullRequestDraft, problem: str) -> DmwError:
    return DmwError(
        ErrorCode.EXPORT_TARGET_FAILED,
        f"{draft.repository} {problem}, so DMW opens no pull request there: import the module "
        "again from a branch.",
        details={"repository": draft.repository, "rule": "base_branch"},
    )


def not_writable(full_name: str) -> DmwError:
    return DmwError(
        ErrorCode.PERMISSION_DENIED,
        "DMW's GitHub App is not installed on this repository with write access to contents "
        "and pull requests.",
        details={"provider": "github", "repository": full_name, "rule": "installed"},
    )
