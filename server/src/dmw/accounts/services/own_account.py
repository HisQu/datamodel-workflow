"""`OwnAccountService`: what a signed-in person changes in their own account (F82, #338). Today
the name; every screen reads it from the account, so it shows at once, and records that keep a
name keep the one they were made under."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.services.shared_lookups import existing_user

if TYPE_CHECKING:
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.domain.users import User
    from dmw.accounts.domain.values import DisplayName
    from dmw.accounts.persistence.ports.identity import OwnAccountRecords, UserRecords


@final
class OwnAccountService:
    __slots__ = ("_own_accounts", "_users")

    def __init__(self, *, users: UserRecords, own_accounts: OwnAccountRecords) -> None:
        self._users = users
        self._own_accounts = own_accounts

    async def change_display_name(self, principal: Principal, name: DisplayName) -> User:
        """Rename the principal's own account; the account as it is now."""
        await self._own_accounts.change_display_name(principal.user_id, name)
        # An account gone meanwhile: `existing_user` says so.
        return await existing_user(self._users, principal.user_id)
