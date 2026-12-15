"""`AccountCapacity`: the two fail-safes before a new account (Johannes, 15 Dec 2026: "if we
hit 200 users or the file system is low we can have fail safes to not overflow the server").

- The account limit (`InstallationSettings.account_limit`): people's accounts with a proven
  email count, waiting for approval or active. Unconfirmed sign-ups don't, so nobody can fill
  the limit with addresses they don't hold; the request throttle and the floor bound those.
  Confirming one is where it starts to count, so the limit is checked there too. Disabled and
  rejected accounts don't count: an administrator makes room by disabling or rejecting.
- The data volume's floor (`DataVolume`): below it, a sign-up or a non-administrator's
  invitation makes no account. An administrator's invitation still does.

Both are checked, then written, without a lock: requests that count at the same moment can
each pass, so a burst can go past the limit by its own size. Existing accounts, re-enabled
ones and a seed's placeholders (an administrator's act) are never refused. Built
provisionally.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final, final

from dmw.accounts.domain.installation_settings import InstallationSettingName
from dmw.accounts.domain.users import AccountRole, AccountState
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.persistence.ports.identity import UserRecords
    from dmw.accounts.services.installation_settings import InstalledSettings
    from dmw.kernel.data_volume import DataVolume, DataVolumeReading

COUNTED_ACCOUNT_STATES: Final = frozenset({AccountState.PENDING_APPROVAL, AccountState.ACTIVE})


class RegistrationClosure(StrEnum):
    """Why self-registration takes no one now, whatever its mode."""

    ACCOUNT_LIMIT = "account_limit"
    STORAGE_LOW = "storage_low"


@dataclass(frozen=True, slots=True, kw_only=True)
class InstallationCapacity:
    """What an administrator sees beside the installation's settings."""

    accounts: int
    account_limit: int | None
    volume: DataVolumeReading

    @property
    def accounts_full(self) -> bool:
        return self.account_limit is not None and self.accounts >= self.account_limit

    @property
    def registration_closure(self) -> RegistrationClosure | None:
        if self.volume.low:
            return RegistrationClosure.STORAGE_LOW
        if self.accounts_full:
            return RegistrationClosure.ACCOUNT_LIMIT
        return None


@final
class AccountCapacity:
    __slots__ = ("_installed", "_users", "_volume")

    def __init__(
        self, *, users: UserRecords, installed: InstalledSettings, volume: DataVolume
    ) -> None:
        self._users = users
        self._installed = installed
        self._volume = volume

    @property
    def volume(self) -> DataVolume:
        return self._volume

    async def read(self) -> InstallationCapacity:
        return InstallationCapacity(
            accounts=await self._users.count_persons_in_states(COUNTED_ACCOUNT_STATES),
            account_limit=(await self._installed.current()).account_limit,
            volume=self._volume.read(),
        )

    async def require_new_account(self, maker: Principal | None) -> None:
        """Raise unless `maker` (None: the person signs up themselves) may make one more
        account: `storage_low`, except for an administrator, then `account_limit_reached`."""
        if maker is None or maker.account_role is not AccountRole.ADMINISTRATOR:
            self._volume.require_room()
        await self.require_account_slot()

    async def require_account_slot(self) -> None:
        """Raise `account_limit_reached` if the installation holds as many accounts as it
        allows: for an invitation being accepted (admitted below the floor when it was made)
        and for an email being proven, where an account starts to count."""
        limit = (await self._installed.current()).account_limit
        if limit is None:
            return
        if await self._users.count_persons_in_states(COUNTED_ACCOUNT_STATES) >= limit:
            raise account_limit_reached()


def account_limit_reached() -> DmwError:
    """No number in it: only administrators read the limit (`InstallationCapacity`)."""
    return DmwError(
        ErrorCode.ACCOUNT_LIMIT_REACHED,
        "This installation has reached its account limit. Ask an administrator.",
        details={"setting": InstallationSettingName.ACCOUNT_LIMIT.value},
    )
