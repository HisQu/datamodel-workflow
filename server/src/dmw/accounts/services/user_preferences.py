"""Every user reads and changes their own view settings, and nobody else's."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

if TYPE_CHECKING:
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.domain.preferences import (
        AutoSettleAfter,
        PreferredReasoningLevel,
        UserPreferences,
        UserPreferencesChange,
    )
    from dmw.accounts.persistence.ports.identity import UserRecords
    from dmw.accounts.services.installation_settings import InstalledSettings
    from dmw.kernel.ids import UserId


@final
class UserPreferencesService:
    __slots__ = ("_installed", "_users")

    def __init__(self, *, users: UserRecords, installed: InstalledSettings) -> None:
        self._users = users
        self._installed = installed

    async def read(self, principal: Principal) -> UserPreferences:
        return _found(await self._users.preferences_of(principal.user_id))

    async def change(self, principal: Principal, change: UserPreferencesChange) -> UserPreferences:
        return _found(await self._users.change_preferences(principal.user_id, change))

    async def installation_reasoning_levels(self) -> tuple[PreferredReasoningLevel, ...]:
        """The level each agent runs with when neither the Run nor the person chose one: what
        "Standard" means beneath a person's own (an installation setting, read by everyone)."""
        return (await self._installed.current()).reasoning_levels or ()

    async def auto_settling(self) -> list[tuple[UserId, AutoSettleAfter]]:
        """Who has their inactive Threads settle themselves, and after how long (F69): for
        module C's sweep, which settles only in each person's own list."""
        return await self._users.auto_settling()


def _found(preferences: UserPreferences | None) -> UserPreferences:
    if preferences is None:
        # A principal is an active user a session or token proved a moment ago.
        message = "Authenticated user no longer exists"
        raise RuntimeError(message)
    return preferences
