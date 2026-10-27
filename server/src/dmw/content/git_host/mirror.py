"""Pull mirrors: a source repository follows branches of a public upstream (SC-23, M3-10).

The fetch goes through libgit2 (pygit2), HTTPS or a local path, no credentials in
MVP 3. It lands in tracking refs `refs/dmw/mirror/<branch>`; the host then moves the
accepted `refs/heads/<branch>` fast-forward, as the service, so a mirrored movement is
one `ref_updated` with origin `mirror`. The mirror's settings live in the repository
folder as `dmw-host.json`, with the time of the last fetch.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Final

import pygit2

from dmw.content.git_host.model import MirrorIn
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.json_forms import readable_json_bytes

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

HOST_STATE_FILE_NAME: Final = "dmw-host.json"
MIRROR_TRACKING_PREFIX: Final = "refs/dmw/mirror/"
_ALLOWED_REMOTE_SCHEMES: Final = ("https://", "file://")


@dataclass(frozen=True, slots=True)
class HostState:
    """What the host keeps beside a repository."""

    mirror_in: MirrorIn | None
    last_fetched_at: datetime | None


def read_host_state(directory: Path) -> HostState:
    path = directory / HOST_STATE_FILE_NAME
    if not path.exists():
        return HostState(mirror_in=None, last_fetched_at=None)
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        mirror = document["mirror_in"]
        fetched = document["last_fetched_at"]
        return HostState(
            mirror_in=None
            if mirror is None
            else MirrorIn(
                remote=mirror["remote"],
                branches=tuple(mirror["branches"]),
                interval_seconds=mirror["interval_seconds"],
            ),
            last_fetched_at=None if fetched is None else datetime.fromisoformat(fetched),
        )
    except (ValueError, KeyError, TypeError) as error:
        raise DmwError(
            ErrorCode.STORED_CONTENT_INVALID,
            "A repository's host settings are damaged.",
            cause=error,
        ) from error


def write_host_state(directory: Path, state: HostState) -> None:
    mirror = state.mirror_in
    document = {
        "mirror_in": None
        if mirror is None
        else {
            "remote": mirror.remote,
            "branches": list(mirror.branches),
            "interval_seconds": mirror.interval_seconds,
        },
        "last_fetched_at": None
        if state.last_fetched_at is None
        else state.last_fetched_at.isoformat(),
    }
    (directory / HOST_STATE_FILE_NAME).write_bytes(readable_json_bytes(document))


def check_mirror_settings(mirror: MirrorIn, *, allow_local: bool) -> None:
    """Refuse a remote that is not public HTTPS (a local path only where `allow_local`)."""
    allowed = _ALLOWED_REMOTE_SCHEMES if allow_local else _ALLOWED_REMOTE_SCHEMES[:1]
    local_path = allow_local and "://" not in mirror.remote
    if not mirror.remote.startswith(allowed) and not local_path:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "A mirror's remote is a public https:// address.",
            details={"field": "remote", "rule": "https"},
        )
    if mirror.has_credentials:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "A mirror's remote holds no user or password: only public repositories are fetched.",
            details={"field": "remote", "rule": "no_credentials"},
        )
    if not mirror.branches or any(
        not branch or branch.startswith("-") or ".." in branch for branch in mirror.branches
    ):
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "A mirror follows at least one plain branch name.",
            details={"field": "branches", "rule": "branch_names"},
        )
    if mirror.interval_seconds is not None and mirror.interval_seconds < 1:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "A mirror's interval is at least one second.",
            details={"field": "interval_seconds", "rule": "positive"},
        )


def fetch_tracking_refs(directory: Path, remote: str, branches: Sequence[str]) -> None:
    """Fetch the branches into `refs/dmw/mirror/<branch>`; the accepted refs do not move."""
    try:
        repository = pygit2.Repository(str(directory))
        anonymous = repository.remotes.create_anonymous(remote)
        anonymous.fetch(
            [f"+refs/heads/{branch}:{MIRROR_TRACKING_PREFIX}{branch}" for branch in branches]
        )
    except (pygit2.GitError, OSError, ValueError) as error:
        raise DmwError(
            ErrorCode.DEPENDENCY_UNAVAILABLE,
            "The mirror's upstream could not be fetched.",
            details={"remote": remote},
            cause=error,
        ) from error
