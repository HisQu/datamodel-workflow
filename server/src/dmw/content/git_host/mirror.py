"""Pull mirrors: a source repository follows branches of an upstream (SC-23, M3-10).

The fetch goes through libgit2 (pygit2), HTTPS or a local path. A public upstream needs no
credentials. A private one is fetched with a lease from module A (ADR-0035 D6): libgit2's
credentials callback offers it for the leased address alone, once, and the remote URL
never holds it. The fetch lands in tracking refs `refs/dmw/mirror/<branch>`; the host then
moves the accepted `refs/heads/<branch>` fast-forward, as the service, so a mirrored
movement is one `ref_updated` with origin `mirror`. The mirror's settings live in the
repository folder as `dmw-host.json`, with the time of the last fetch and, for a private
upstream, the opaque ID of A's binding, never a credential.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Final, override

import pygit2
from pygit2.enums import CredentialType
from pygit2.errors import Passthrough

from dmw.content.git_host.model import MirrorFetchResult, MirrorIn, MirrorStatus, RefOrigin
from dmw.content.git_host.ref_events import RefEventContext, ref_event_context
from dmw.content.versioning.ports import ReferenceName, ReferenceUpdate
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.json_forms import readable_json_bytes

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

    from dmw.content.git_host.model import UpstreamLease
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
    (directory / HOST_STATE_FILE_NAME).write_bytes(readable_json_bytes(document))


def check_mirror_settings(mirror: MirrorIn, *, allow_local: bool) -> None:
    """Refuse a remote that is not HTTPS. `allow_local` (tests) also lets a local path, and
    `http://` on loopback for a private upstream's stand-in."""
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


class _LeaseCallbacks(pygit2.RemoteCallbacks):
    """Offers the lease once, and only for its own address: a redirect to another URL, or a
    second request after the upstream refused it, gets nothing."""

    def __init__(self, lease: UpstreamLease) -> None:
        super().__init__()
        self._lease = lease
        self._offered = False

    @override
    def credentials(
        self, url: str, username_from_url: str | None, allowed_types: CredentialType
    ) -> pygit2.UserPass:
        if (
            self._offered
            or url != self._lease.remote
            or not allowed_types & CredentialType.USERPASS_PLAINTEXT
        ):
            raise Passthrough
        self._offered = True
        return pygit2.UserPass(self._lease.username, self._lease.password.get_secret_value())


def fetch_tracking_refs(
    directory: Path, remote: str, branches: Sequence[str], lease: UpstreamLease | None = None
) -> None:
    """Fetch the branches into `refs/dmw/mirror/<branch>`; the accepted refs do not move.
    With a `lease`, its credential is offered for `remote` alone."""
    if lease is not None and lease.remote != remote:
        raise DmwError(ErrorCode.INTERNAL_ERROR, "A mirror lease names another remote.")
    try:
        repository = pygit2.Repository(str(directory))
        anonymous = repository.remotes.create_anonymous(remote)
        anonymous.fetch(
            [f"+refs/heads/{branch}:{MIRROR_TRACKING_PREFIX}{branch}" for branch in branches],
            callbacks=None if lease is None else _LeaseCallbacks(lease),
        )
    except (pygit2.GitError, OSError, ValueError) as error:
        raise DmwError(
            ErrorCode.DEPENDENCY_UNAVAILABLE,
            "The mirror's upstream could not be fetched.",
            details={"remote": remote},
            cause=error,
        ) from error


def drop_tracking_refs(directory: Path, branches: Sequence[str]) -> None:
    """Forget what a fetch brought whose grant was revoked meanwhile (ADR-0035 D5); its
    objects stay unreferenced until Git collects them, and no ref of a reader leads there."""
    repository = pygit2.Repository(str(directory))
    for branch in branches:
        name = f"{MIRROR_TRACKING_PREFIX}{branch}"
        if name in repository.references:
            repository.references.delete(name)


def publish_tracked_branches(
    store: VersionStore, targets: Mapping[str, ReferenceName]
) -> MirrorFetchResult:
    """Move each followed branch fast-forward to what the fetch tracked, as the service:
    one `ref_updated` with origin `mirror` per branch that moved. An upstream that rewrote
    history moves nothing."""
    tracked = store.list_references(MIRROR_TRACKING_PREFIX)
    moves: list[ReferenceUpdate] = []
    moved: list[tuple[str, GitObjectId | None, GitObjectId]] = []
    for branch, target in targets.items():
        upstream = tracked.get(ReferenceName(f"{MIRROR_TRACKING_PREFIX}{branch}"))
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
