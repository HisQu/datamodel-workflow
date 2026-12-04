"""Pull mirrors: a source repository follows branches of an upstream (SC-23, M3-10).

The fetch is a `git` child process (`upstream_git.py`), HTTPS or a local path, into a
quarantine (`upstream_fetch.py`). A public upstream needs no credentials; a private one is
fetched with a lease from module A (ADR-0035 D6), and the remote URL never holds it. The
fetch lands in tracking refs `refs/dmw/mirror/<branch>`; the host then
moves the accepted `refs/heads/<branch>` fast-forward, as the service, so a mirrored
movement is one `ref_updated` with origin `mirror`. The mirror's settings live in the
repository folder as `dmw-host.json`, with the time of the last fetch and, for a private
upstream, the opaque ID of A's binding, never a credential.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Final

from dmw.content.git_host.model import MirrorFetchResult, MirrorIn, MirrorStatus, RefOrigin
from dmw.content.git_host.ref_events import RefEventContext, ref_event_context
from dmw.content.git_host.sidecars import write_sidecar
from dmw.content.versioning.ports import ReferenceName, ReferenceUpdate
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.remote_addresses import readable_remote

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.refs import GitObjectId

HOST_STATE_FILE_NAME: Final = "dmw-host.json"
MIRROR_TRACKING_PREFIX: Final = "refs/dmw/mirror/"
_ALLOWED_REMOTE_SCHEMES: Final = ("https://", "file://")
_LOOPBACK_HTTP: Final = ("http://127.0.0.1:", "http://localhost:")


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
                credential_binding=mirror.get("credential_binding"),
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
            "credential_binding": mirror.credential_binding,
        },
        "last_fetched_at": None
        if state.last_fetched_at is None
        else state.last_fetched_at.isoformat(),
    }
    write_sidecar(directory / HOST_STATE_FILE_NAME, document)


def check_mirror_settings(mirror: MirrorIn, *, allow_local: bool) -> None:
    """Refuse a remote that is not HTTPS. `allow_local` (tests) also lets a local path, and
    `http://` on loopback for a private upstream's stand-in."""
    if any(character in mirror.remote for character in "\0\r\n"):
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "A mirror's remote holds no line break or NUL.",
            details={"field": "remote", "rule": "no_control_characters"},
        )
    if not readable_remote(mirror.remote):
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "A mirror's remote is an address a URL parser reads, with a numeric port.",
            details={"field": "remote", "rule": "readable_address"},
        )
    allowed = _ALLOWED_REMOTE_SCHEMES if allow_local else _ALLOWED_REMOTE_SCHEMES[:1]
    local_path = allow_local and "://" not in mirror.remote
    loopback = allow_local and mirror.remote.startswith(_LOOPBACK_HTTP)
    if mirror.credential_binding is not None and not (
        mirror.remote.startswith("https://") or loopback
    ):
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "A private repository is fetched over https:// only.",
            details={"field": "remote", "rule": "https"},
        )
    if not mirror.remote.startswith(allowed) and not local_path and not loopback:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "A mirror's remote is a public https:// address.",
            details={"field": "remote", "rule": "https"},
        )
    if mirror.has_credentials:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "A mirror's remote holds no user or password; a private repository is fetched "
            "through a connection.",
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


def publish_tracked_branches(
    store: VersionStore, targets: Mapping[str, ReferenceName]
) -> MirrorFetchResult:
    """Move each followed branch fast-forward to what the fetch tracked, as the service:
    one `ref_updated` with origin `mirror` per branch that moved. An upstream that rewrote
    history moves nothing. Each tracking ref is read by name, so a ref the store cannot
    list elsewhere does not hide it."""
    moves: list[ReferenceUpdate] = []
    moved: list[tuple[str, GitObjectId | None, GitObjectId]] = []
    for branch, target in targets.items():
        upstream = store.read_reference(ReferenceName(f"{MIRROR_TRACKING_PREFIX}{branch}"))
        if upstream is None:
            continue
        current = store.read_reference(target)
        if current == upstream:
            continue
        if current is not None and store.merge_base(current, upstream) != current:
            raise DmwError(
                ErrorCode.CONTENT_VERSION_CONFLICT,
                f"The upstream branch '{branch}' no longer continues DMW's copy; "
                "nothing was changed.",
                details={"branch": branch},
            )
        moves.append(ReferenceUpdate(target, current, upstream))
        moved.append((branch, current, upstream))
    if moves:
        with ref_event_context(RefEventContext(actor=None, origin=RefOrigin.MIRROR)):
            store.update_references(moves)
    return MirrorFetchResult(
        MirrorStatus.FETCHED if moved else MirrorStatus.UNCHANGED, tuple(moved)
    )
