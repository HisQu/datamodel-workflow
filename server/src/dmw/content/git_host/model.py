"""Values of DMW's Git host: who pushes, what a push asks for, what became of it, and the
`ref_updated` event (ADR-0022, SC-25 to SC-30).

Nothing here knows Git's wire protocol or pygit2, so a future NRESE host speaks the same
values.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from dmw.kernel.remote_addresses import public_remote

if TYPE_CHECKING:
    from datetime import datetime

    from pydantic import SecretStr

    from dmw.content.versioning.ports import ReferenceName
    from dmw.kernel.ids import CollectionId, UserId
    from dmw.kernel.refs import GitObjectId


@dataclass(frozen=True, slots=True)
class Pusher:
    """Who pushes, as module A decided it. Never taken from commit author text (SC-27).

    `is_source_maintainer`: who may move a source's `main`, as module A's merge rules
    answer it (`ReviewAuthority.maintains_source`)."""

    user_id: UserId
    is_source_maintainer: bool


@dataclass(frozen=True, slots=True)
class RefUpdateRequest:
    """One ref a push wants to move. `expected` `None`: create. `new` `None`: delete."""

    ref: ReferenceName
    expected: GitObjectId | None
    new: GitObjectId | None


class PushVerdict(StrEnum):
    ACCEPTED = "accepted"
    """The ref moved as asked."""
    PROPOSED = "proposed"
    """The push became a proposal: the objects sit under a protected proposal ref and no
    accepted head moved (ADR-0003)."""
    REFUSED = "refused"


@dataclass(frozen=True, slots=True)
class PushRule:
    """What the push policy decided for one ref, before any ref moves."""

    verdict: PushVerdict
    published_ref: ReferenceName | None
    require_fast_forward: bool = False
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class RefOutcome:
    request: RefUpdateRequest
    verdict: PushVerdict
    published_ref: ReferenceName | None
    reason: str | None


@dataclass(frozen=True, slots=True)
class PushResult:
    outcomes: tuple[RefOutcome, ...]

    @property
    def refused(self) -> tuple[RefOutcome, ...]:
        return tuple(outcome for outcome in self.outcomes if outcome.verdict is PushVerdict.REFUSED)


class RefOrigin(StrEnum):
    """Which path moved a ref. Consumers use it to avoid loops (SC-30)."""

    API = "api"
    PUSH = "push"
    MIRROR = "mirror"
    RECONCILE = "reconcile"
    """Recorded later, from the refs themselves, because the server stopped between a ref
    moving and its event being written."""


@dataclass(frozen=True, slots=True)
class RefUpdated:
    """A durable ref movement (SC-28). Delivery is at least once, ordered per ref."""

    event_id: str
    repository_id: CollectionId
    ref: str
    old: GitObjectId | None
    new: GitObjectId | None
    actor: UserId | None
    """`None`: the server itself or a service."""
    at: datetime
    sequence: int
    """1 for a ref's first event, then one more for each; gaps mean a lost event."""
    transaction_id: str
    origin: RefOrigin
    correlation_id: str | None
    cursor: int
    """The event's position in its repository's log; resume with `events_after(cursor)`."""


@dataclass(frozen=True, slots=True)
class TransferRecord:
    """Bytes one Git request moved, for the transfer budgets (SC-7, SC-8). Application
    bytes as Git sent them: the request body and the response body."""

    repository_id: CollectionId
    service: str
    """`info/refs`, `git-upload-pack` or `git-receive-pack`."""
    received_bytes: int
    sent_bytes: int


class MirrorStatus(StrEnum):
    UNCHANGED = "unchanged"
    FETCHED = "fetched"


class FetchFailure(StrEnum):
    """Why a mirror fetch failed, as far as the server can tell; the web app words each."""

    DEADLINE = "deadline"
    """It ran past `mirror_fetch_deadline_seconds`; nothing it brought was kept."""
    STALLED = "stalled"
    """The upstream sent next to nothing for `mirror_fetch_stall_seconds`."""
    UNREACHABLE = "unreachable"
    """The upstream's address did not resolve or accept a connection."""
    NOT_FOUND = "not_found"
    """The upstream says the repository is not there, or needs access DMW lacks."""
    ACCESS_WITHDRAWN = "access_withdrawn"
    """The connection to the repository's host no longer grants access."""
    NOT_CONFIGURED = "not_configured"
    """External connections are not configured on this server."""
    HISTORY_REWRITTEN = "history_rewritten"
    """The upstream branch no longer continues DMW's copy; nothing was changed."""
    STORAGE_LOW = "storage_low"
    """The server's disk has no room for it above the floor it keeps free (`DataVolume`):
    not begun, or stopped and nothing kept."""
    OTHER = "other"
    """Anything else; the server's log names the cause."""


@dataclass(frozen=True, slots=True)
class MirrorIn:
    """A pull mirror (SC-23): fetch `branches` of an HTTPS `remote` into the repository.

    `interval_seconds` `None`: only when asked (the webhook path). A public remote needs no
    credentials. A private one names `credential_binding`, module A's opaque binding of
    this repository to the source (ADR-0035); A gives a credential for each fetch, and the
    remote itself never holds one."""

    remote: str
    branches: tuple[str, ...]
    interval_seconds: int | None
    credential_binding: str | None = None

    @property
    def has_credentials(self) -> bool:
        """Whether the remote names a user or password (`https://user:secret@host/...`)."""
        parts = urlsplit(self.remote)
        return parts.username is not None or parts.password is not None

    @property
    def public_remote(self) -> str:
        """The remote as readers of the source may see it (`public_remote`): no user,
        password, query or fragment. A local path, which only tests may follow, as it is."""
        return self.remote if "://" not in self.remote else public_remote(self.remote)


@dataclass(frozen=True, slots=True)
class UpstreamLease:
    """A credential for one fetch of `remote`, from module A (ADR-0035 D5, D6). libgit2's
    credentials callback offers it for `remote` alone; it never enters a URL, a file, a
    log line or a message, and `password` prints as `**********`."""

    remote: str
    username: str
    password: SecretStr
    grant: object
    """A's own record of what the lease was granted under; B only hands it back."""


@dataclass(frozen=True, slots=True)
class MirrorFetchResult:
    status: MirrorStatus
    moved: tuple[tuple[str, GitObjectId | None, GitObjectId], ...]
    """Each branch that moved: name, old head, new head."""
