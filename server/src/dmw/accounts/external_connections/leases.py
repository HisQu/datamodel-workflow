"""`RepositoryLeases`: access for one mirror fetch of a bound repository (ADR-0035 D5).

Module B asks before each fetch and once more before it publishes what it fetched. Every
lease checks again: the binding and the connection are active, the person who connected
is still an active account who may manage the project's curators (SC-27: a disabled
account or a lost membership stops background access), the remote is the bound
repository, and the person can still see it upstream. Only then is a credential minted.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, Final, final

from dmw.accounts.domain.permissions import Action, Principal, ProjectResource
from dmw.accounts.domain.users import AccountState
from dmw.accounts.external_connections.credentials import access_refused, repository_not_granted
from dmw.accounts.external_connections.model import (
    BindingState,
    ConnectionOwnerKind,
    ExternalConnectionState,
    RepositoryFacts,
    RepositoryLease,
)
from dmw.kernel.errors import DmwError, ErrorCode

_ANY_PROVIDER: Final = "external"
"""Named in a refusal before the connection, and so its provider, is known."""

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Mapping

    from dmw.accounts.external_connections.credentials import ConnectionCredentials
    from dmw.accounts.external_connections.model import (
        RepositoryBinding,
        RepositoryBindingId,
        RepositoryLocator,
        StoredConnection,
        TokenSet,
    )
    from dmw.accounts.external_connections.provider_port import ExternalProvider
    from dmw.accounts.external_connections.service import ProviderSlot
    from dmw.accounts.persistence.ports.external_connections import ExternalConnectionRecords
    from dmw.accounts.persistence.ports.identity import UserRecords
    from dmw.accounts.services.access_control import AccessControl
    from dmw.kernel.ids import ProjectId, UserId


def _same_repository(left: RepositoryLocator, right: RepositoryLocator) -> bool:
    return (left.host_url, left.owner.lower(), left.name.lower()) == (
        right.host_url,
        right.owner.lower(),
        right.name.lower(),
    )


async def anonymous_view(
    provider: ExternalProvider, repository: RepositoryLocator
) -> RepositoryFacts | DmwError | None:
    """The repository as anyone sees it without a connection: its facts, `None` if it is
    hidden from anyone (private, or missing), or the error when the provider cannot tell."""
    try:
        return await provider.inspect(repository, None)
    except DmwError as error:
        return error  # GitHub limits anonymous requests; the person's connection decides then


async def publicly_visible(provider: ExternalProvider, repository: RepositoryLocator) -> bool:
    """Whether the provider shows the repository as public to anyone, for a Cloud import's
    check; not when it cannot tell, except when it did not answer in time: that timeout
    (reason `timeout`) is raised, since asking the person to connect would not help."""
    seen = await anonymous_view(provider, repository)
    if isinstance(seen, DmwError) and seen.details.get("reason") == "timeout":
        raise seen
    return isinstance(seen, RepositoryFacts) and not seen.private


@final
class RepositoryLeases:
    __slots__ = ("_access", "_credentials", "_records", "_slots", "_users")

    def __init__(
        self,
        *,
        slots: Mapping[str, ProviderSlot],
        records: ExternalConnectionRecords,
        credentials: ConnectionCredentials | None,
        access: AccessControl,
        users: UserRecords,
    ) -> None:
        self._slots = slots
        self._records = records
        self._credentials = credentials
        self._access = access
        self._users = users

    async def lease(
        self, binding_id: RepositoryBindingId, *, project_id: ProjectId, remote: str
    ) -> RepositoryLease:
        """A credential for fetching `remote` into a source of `project_id`, or
        `PERMISSION_DENIED` with a stable `rule` (never a token) saying what stopped it."""
        binding = await self._records.binding(binding_id)
        if (
            binding is None
            or binding.state is not BindingState.ACTIVE
            or binding.project_id != project_id
        ):
            raise access_refused(_ANY_PROVIDER, "binding")
        stored, provider, credentials = self._provider_of(
            await self._records.connection(binding.connection_id)
        )
        if stored.connection.state is not ExternalConnectionState.ACTIVE:
            raise access_refused(provider.kind, stored.connection.state.value)
        await self._require_owner_still_eligible(stored, project_id, provider)
        repository = provider.locate(remote)
        if repository is None or not _same_repository(repository, binding.repository):
            raise access_refused(provider.kind, "repository")

        async def granted(current: StoredConnection, tokens: TokenSet) -> RepositoryLease:
            # Under the connection's lock: nothing revokes it or its bindings meanwhile.
            still = await self._records.binding(binding.id)
            if still is None or still.state is not BindingState.ACTIVE:
                raise access_refused(provider.kind, "binding")
            facts = await credentials.inspect(current, provider, repository, tokens)
            if facts is None:
                raise repository_not_granted(provider.kind, repository.full_name)
            if facts.repository_id != binding.repository_id:
                raise access_refused(provider.kind, "upstream_access")
            access = await provider.repository_access(repository, binding.repository_id)
            return RepositoryLease(
                binding.id,
                stored.connection.id,
                project_id,
                current.connection.generation,
                remote,
                access,
            )

        return await credentials.use(stored.connection.id, provider, granted)

    async def lease_for_person(
        self, *, person: UserId, project_id: ProjectId, remote: str
    ) -> RepositoryLease | None:
        """A credential from `person`'s own connection for one read of the private
        repository `remote` for `project_id`, with nothing stored (open work E3; built
        provisionally, awaiting acceptance). The checks are a binding's: the person may
        manage the project's curators, their connection is active and sees the repository,
        and an installation of DMW's App covers it. `None` when no provider knows the
        address or the repository is public, or when the person has no active connection and
        the provider cannot tell: it is read without one then. `repository_not_granted` when
        neither the person's connection nor an installation grants it (#227), and
        `PERMISSION_DENIED` with a `rule` for any other check."""
        slot = next((slot for slot in self._slots.values() if slot.locate(remote)), None)
        repository = None if slot is None else slot.locate(remote)
        if slot is None or slot.provider is None or repository is None:
            return None
        provider, credentials = slot.provider, self._credentials
        anonymous = await anonymous_view(provider, repository)
        if isinstance(anonymous, RepositoryFacts) and not anonymous.private:
            return None  # anyone reads it without a connection, so no rule of one applies
        stored = await self._records.connection_of(provider.instance, person)
        if (
            credentials is None
            or stored is None
            or stored.connection.owner_kind is not ConnectionOwnerKind.PERSON
            or stored.connection.state is not ExternalConnectionState.ACTIVE
        ):
            if anonymous is None and credentials is not None:
                raise repository_not_granted(provider.kind, repository.full_name)
            return None
        await self._require_owner_still_eligible(stored, project_id, provider)

        async def granted(current: StoredConnection, tokens: TokenSet) -> RepositoryLease | None:
            facts = await credentials.inspect(current, provider, repository, tokens)
            if facts is None:
                raise repository_not_granted(provider.kind, repository.full_name)
            if not facts.private:
                return None
            access = await provider.repository_access(repository, facts.repository_id)
            return RepositoryLease(
                None,
                stored.connection.id,
                project_id,
                current.connection.generation,
                remote,
                access,
            )

        return await credentials.use(stored.connection.id, provider, granted)

    @asynccontextmanager
    async def publishing(self, lease: RepositoryLease) -> AsyncIterator[bool]:
        """Whether the lease's grant still holds, kept so while the caller publishes what
        it fetched: a revocation of the connection waits until the publication is done,
        and one written before finds the grant gone. The connecting person's eligibility
        is checked again too (SC-27), and a binding's state when the lease has one."""
        if self._credentials is None:
            yield False
            return
        async with self._credentials.lock(lease.connection_id):
            # Read again under the lock: a revocation or an account switch may have
            # finished while this waited for it.
            yield await self._still_granted(lease)

    async def _still_granted(self, lease: RepositoryLease) -> bool:
        if lease.binding_id is not None:
            binding = await self._records.binding(lease.binding_id)
            if binding is None or binding.state is not BindingState.ACTIVE:
                return False
        stored = await self._records.connection(lease.connection_id)
        if (
            stored is None
            or stored.connection.state is not ExternalConnectionState.ACTIVE
            or stored.connection.generation != lease.connection_generation
        ):
            return False
        return await self._owner_still_eligible(stored, lease.project_id)

    async def binding(self, binding_id: RepositoryBindingId) -> RepositoryBinding | None:
        return await self._records.binding(binding_id)

    async def binding_for(
        self, *, project_id: ProjectId, remote: str
    ) -> RepositoryBindingId | None:
        """The project's oldest active binding of the repository `remote` names, which a
        read that no source keeps leases by; `None` if it has none. Each lease checks it
        again."""
        located = (slot.locate(remote) for slot in self._slots.values())
        repository = next((found for found in located if found is not None), None)
        if repository is None:
            return None
        return next(
            (
                binding.id
                for binding in await self._records.active_bindings_in(project_id)
                if _same_repository(binding.repository, repository)
            ),
            None,
        )

    def _provider_of(
        self, stored: StoredConnection | None
    ) -> tuple[StoredConnection, ExternalProvider, ConnectionCredentials]:
        if stored is None:
            raise access_refused(_ANY_PROVIDER, "connection")
        slot = self._slots.get(stored.connection.provider_kind)
        if slot is None or slot.provider is None or self._credentials is None:
            raise DmwError(
                ErrorCode.DEPENDENCY_UNAVAILABLE,
                "The external connection of this source is not configured on this server.",
                details={"provider": stored.connection.provider_kind, "reason": "not_configured"},
            )
        return stored, slot.provider, self._credentials

    async def _require_owner_still_eligible(
        self, stored: StoredConnection, project_id: ProjectId, provider: ExternalProvider
    ) -> None:
        if not await self._owner_still_eligible(stored, project_id):
            raise access_refused(provider.kind, "owner_not_eligible")

    async def _owner_still_eligible(self, stored: StoredConnection, project_id: ProjectId) -> bool:
        """The person who connected is an active account and may still manage the
        project's curators, as the import needed (SC-27)."""
        owner = await self._users.find_by_id(stored.connection.owner_user_id)
        return (
            owner is not None
            and owner.state is AccountState.ACTIVE
            and await self._access.can(
                Principal(owner.id, owner.account_role),
                Action.MANAGE_CURATORS,
                ProjectResource(project_id),
            )
        )
