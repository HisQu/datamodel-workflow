"""The `RepositoryHost` port: the hosting half of source control (ADR-0022, SC-33).

It sits beside `VersionStore`. `VersionStore` reads and writes immutable versions; the host
owns which repositories exist, who may move which ref, the events a movement causes, and
mirrors. Module B implements it over Git (`GitRepositoryHost`); a future NRESE adapter
implements it the same way and must pass the same conformance tests
(`server/tests/source_control/`).

Transport is not part of the port. A backend gets its objects in by its own transport (for
Git, smart HTTP) and then asks the host to publish refs with `accept_push`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Sequence
    from contextlib import AbstractAsyncContextManager

    from dmw.content.domain.collections import CollectionKind, CollectionRecord
    from dmw.content.git_host.model import (
        MirrorFetchResult,
        MirrorIn,
        Pusher,
        PushResult,
        RefUpdated,
        RefUpdateRequest,
        UpstreamLease,
    )
    from dmw.kernel.ids import CollectionId, ProjectId, UserId
    from dmw.kernel.refs import GitObjectId


class UpstreamCredentials(Protocol):
    """Credentials for mirrors of private repositories, from module A's external
    connections (ADR-0035 D5). B imports nothing of A; the composition root adapts it."""

    async def lease(self, *, project_id: ProjectId, binding: str, remote: str) -> UpstreamLease:
        """A credential for fetching `remote` into a source of `project_id` now, or
        `PERMISSION_DENIED` (`rule` says why) / `DEPENDENCY_UNAVAILABLE`."""
        ...

    async def binding_for(self, *, project_id: ProjectId, remote: str) -> str | None:
        """The project's active binding of the repository `remote` names, by which a read
        that no source keeps leases (`upstream_reads.py`); `None` if it has none."""
        ...

    async def lease_for_person(
        self, *, person: UserId, project_id: ProjectId, remote: str
    ) -> UpstreamLease | None:
        """A credential from `person`'s own connection for one read of the private
        repository `remote` for `project_id`, with nothing stored (built provisionally);
        `None` if they have none for it or the repository is public. A decides."""
        ...

    def publishing(self, lease: UpstreamLease) -> AbstractAsyncContextManager[bool]:
        """Whether the lease's grant still holds, kept so until the block ends: B admits
        and publishes what it fetched inside it, and a revocation waits for that."""
        ...


class RepositoryHost(Protocol):
    async def create(
        self, *, project_id: ProjectId, kind: CollectionKind, name: str, actor: UserId
    ) -> CollectionRecord:
        """A new repository of kind `source` or `workspace` (a project has one workspace:
        `RESOURCE_ALREADY_EXISTS` for a second). IDs never change; names may."""
        ...

    async def describe(self, repository_id: CollectionId) -> CollectionRecord:
        """`RESOURCE_NOT_FOUND` if there is none. Archived repositories still resolve."""
        ...

    async def list_repositories(
        self, project_id: ProjectId, kind: CollectionKind
    ) -> list[CollectionRecord]: ...

    async def archive(self, repository_id: CollectionId) -> None:
        """Further writes are refused; every old read keeps working (SC-1)."""
        ...

    async def accept_push(
        self, repository_id: CollectionId, pusher: Pusher, updates: Sequence[RefUpdateRequest]
    ) -> PushResult:
        """Apply the push policy to refs whose objects already arrived: publish the allowed
        ones atomically (or as proposals) and report what became of each. Never moves an
        accepted head that policy reserves for reviewed merges."""
        ...

    async def references(self, repository_id: CollectionId) -> dict[str, GitObjectId]:
        """The visible branches (`refs/heads/...`) and their heads. All or none:
        `UnreadableReferencesError` if the store cannot read one of them."""
        ...

    async def configure_mirror(self, repository_id: CollectionId, mirror: MirrorIn | None) -> None:
        """Set or clear the pull mirror of a `source` repository. A private upstream's
        credential binding stays while the remote stays the same."""
        ...

    async def fetch_mirror(self, repository_id: CollectionId) -> MirrorFetchResult | None:
        """Fetch the upstream now and move the followed branches forward (one
        `ref_updated`, origin `mirror`, per branch that moved); `None`, with nothing moved,
        when the mirror's settings changed during the fetch. One fetch of a source at a
        time: its job (`MirrorJobs`) calls this."""
        ...

    async def events_after(
        self, repository_id: CollectionId, cursor: int, limit: int
    ) -> list[RefUpdated]:
        """`ref_updated` events after `cursor` (0 for all), oldest first. At least once,
        ordered per ref, replayable after a restart. While the store cannot read every ref,
        the recorded events come without reconciling lost movements."""
        ...
