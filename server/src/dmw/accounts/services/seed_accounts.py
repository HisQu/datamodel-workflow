"""Resolve historical seed actors without credentials or project authority.

Built provisionally, awaiting acceptance (ADR-0027). Email proof is explicit; account
activation by an administrator is not proof. Unverified collisions require resolution.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.accounts.domain.permissions import Action, InstallationResource
from dmw.accounts.domain.users import AccountRole, AccountState, User
from dmw.kernel.ids import UserId

if TYPE_CHECKING:
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.domain.values import DisplayName, EmailAddress
    from dmw.accounts.persistence.ports.identity import UserRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.permission_history import PermissionHistoryService


class SeedAccountService:
    def __init__(
        self,
        users: UserRecords,
        access: AccessControl,
        clock: Clock,
        history: PermissionHistoryService,
    ) -> None:
        self._users, self._access, self._clock, self._history = users, access, clock, history

    async def actors(self, user_ids: set[UserId]) -> dict[UserId, User]:
        """Caller checked access to the history; returns no authentication material."""
        return await self._users.find_by_ids(user_ids)

    async def resolve(
        self,
        principal: Principal,
        *,
        email: EmailAddress,
        display_name: DisplayName,
        source_email_verified: bool,
    ) -> User | None:
        await self._access.require(principal, Action.MANAGE_ACCOUNTS, InstallationResource())
        existing = await self._users.find_by_email(email)
        if existing is None:
            user = User(
                id=UserId.generate(),
                email=email,
                display_name=display_name,
                account_role=AccountRole.MEMBER,
                state=AccountState.PENDING_VERIFICATION,
                created_at=self._clock.now(),
                invited=True,
            )
            await self._users.insert(user, None, first_administrator=False)
            existing = await self._users.find_by_email(email)
            if existing is not None and existing.id == user.id:
                await self._history.account_changed(user, None, actor=principal.user_id)
        return self._matched(existing, source_email_verified=source_email_verified)

    async def existing_actor(
        self, *, email: EmailAddress, source_email_verified: bool
    ) -> User | None:
        """Read-only historical attribution. Caller checked access to its project history.
        An unresolved email may match later when its existing owner verifies it.
        """
        return self._matched(
            await self._users.find_by_email(email), source_email_verified=source_email_verified
        )

    @staticmethod
    def _matched(existing: User | None, *, source_email_verified: bool) -> User | None:
        if existing is not None and (
            (source_email_verified and existing.email_verified)
            or (
                existing.invited
                and existing.state is AccountState.PENDING_VERIFICATION
                and not existing.email_verified
            )
        ):
            return existing
        return None
