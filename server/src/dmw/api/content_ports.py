"""Adapters from module A to the ports project content (module B) declares, so B imports
nothing of A (architecture §4.3)."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, final

from dmw.accounts import DisplayName, EmailAddress, RepositoryBindingId, RepositoryLease
from dmw.content.public.git_host import UpstreamLease
from dmw.content.public.project import ProjectItemKind
from dmw.content.public.reviews import HistoricalActor
from dmw.content.public.services import HistoricalAccount

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Collection, Mapping

    from dmw.accounts import AccountsModule, Principal, User
    from dmw.kernel.ids import ProjectId, UserId


@final
class AccountsProjectCurators:
    """`ProjectCurators` over accounts' curator assignments: kind-wide scopes only."""

    __slots__ = ("_accounts",)

    def __init__(self, accounts: AccountsModule) -> None:
        self._accounts = accounts

    async def curators_by_kind(
        self, project_id: ProjectId
    ) -> Mapping[ProjectItemKind, frozenset[UserId]]:
        known = {kind.value: kind for kind in ProjectItemKind}
        return {
            known[name]: users
            for name, users in (await self._accounts.curators.kind_curators(project_id)).items()
            if name in known
        }


@final
class AccountsHistoricalActors:
    """`HistoricalActorAccounts` over accounts' seed actors, for one caller. The caller
    has checked access to the history; no authentication material leaves accounts."""

    __slots__ = ("_accounts", "_principal")

    def __init__(self, accounts: AccountsModule, principal: Principal) -> None:
        self._accounts = accounts
        self._principal = principal

    async def recorded(self, user_ids: Collection[UserId]) -> Mapping[UserId, HistoricalActor]:
        users = await self._accounts.seed_accounts.actors(set(user_ids))
        return {
            user_id: HistoricalActor(
                display_name=user.display_name.text,
                email=user.email.normalised,
                email_verified=user.email_verified,
            )
            for user_id, user in users.items()
        }

    async def existing(
        self, actor: HistoricalActor, *, source_email_verified: bool
    ) -> HistoricalAccount | None:
        return _account(
            await self._accounts.seed_accounts.existing_actor(
                email=EmailAddress(actor.normalised_email),
                source_email_verified=source_email_verified,
            )
        )

    async def resolved(
        self, actor: HistoricalActor, *, source_email_verified: bool
    ) -> HistoricalAccount | None:
        return _account(
            await self._accounts.seed_accounts.resolve(
                self._principal,
                email=EmailAddress(actor.normalised_email),
                display_name=DisplayName(actor.display_name),
                source_email_verified=source_email_verified,
            )
        )


def _account(user: User | None) -> HistoricalAccount | None:
    if user is None:
        return None
    return HistoricalAccount(
        account_id=user.id, unverified_placeholder=user.invited and not user.email_verified
    )


@final
class AccountsUpstreamCredentials:
    """`UpstreamCredentials` over accounts' external connections (ADR-0035 D5): module A
    decides and mints each lease; B only hands the lease to libgit2 and back."""

    __slots__ = ("_accounts",)

    def __init__(self, accounts: AccountsModule) -> None:
        self._accounts = accounts

    async def lease(self, *, project_id: ProjectId, binding: str, remote: str) -> UpstreamLease:
        granted = await self._accounts.external_connections.leases.lease(
            RepositoryBindingId.parse(binding), project_id=project_id, remote=remote
        )
        return _upstream_lease(granted)

    async def lease_for_person(
        self, *, person: UserId, project_id: ProjectId, remote: str
    ) -> UpstreamLease | None:
        granted = await self._accounts.external_connections.leases.lease_for_person(
            person=person, project_id=project_id, remote=remote
        )
        return None if granted is None else _upstream_lease(granted)

    async def binding_for(self, *, project_id: ProjectId, remote: str) -> str | None:
        found = await self._accounts.external_connections.leases.binding_for(
            project_id=project_id, remote=remote
        )
        return None if found is None else str(found)

    @asynccontextmanager
    async def publishing(self, lease: UpstreamLease) -> AsyncIterator[bool]:
        grant = lease.grant
        if not isinstance(grant, RepositoryLease):
            yield False
            return
        async with self._accounts.external_connections.leases.publishing(grant) as granted:
            yield granted


def _upstream_lease(granted: RepositoryLease) -> UpstreamLease:
    return UpstreamLease(
        remote=granted.remote,
        username=granted.access.username,
        password=granted.access.password,
        grant=granted,
    )
