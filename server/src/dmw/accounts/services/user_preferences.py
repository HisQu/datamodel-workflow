"""Every user reads and changes their own view settings, and nobody else's."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

if TYPE_CHECKING:
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.domain.preferences import UserPreferences, UserPreferencesChange
    from dmw.accounts.persistence.ports.identity import UserRecords


@final
class UserPreferencesService:
    __slots__ = ("_users",)

    def __init__(self, *, users: UserRecords) -> None:
        self._users = users

    async def read(self, principal: Principal) -> UserPreferences:
        return _found(await self._users.preferences_of(principal.user_id))

    async def change(self, principal: Principal, change: UserPreferencesChange) -> UserPreferences:
        return _found(await self._users.change_preferences(principal.user_id, change))


def _found(preferences: UserPreferences | None) -> UserPreferences:
    if preferences is None:
        # A principal is an active user a session or token proved a moment ago.
        message = "Authenticated user no longer exists"
        raise RuntimeError(message)
    return preferences
