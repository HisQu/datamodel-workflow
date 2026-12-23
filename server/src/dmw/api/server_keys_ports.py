"""Module A as server hosts need it (ADR-0023): pairing and the signed message."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts import (
    AccountRole,
    ConnectorDeviceState,
    DeviceDescription,
    DevicePublicKey,
    Principal,
    connector_signing_input,
)
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule
    from dmw.kernel.ids import ConnectorId, UserId

SERVER_HOST_PLATFORM = ("dmw-server", "none")


@final
class AccountsServerHostAccounts:
    """Pairs a server host as if its user had approved the pairing, once module A lets the
    user use the server's keys in some project (MA-C4); approving uses only the user's ID,
    so their account role does not matter here."""

    __slots__ = ("_accounts",)

    def __init__(self, accounts: AccountsModule) -> None:
        self._accounts = accounts

    async def pair_server_host(
        self, user_id: UserId, *, public_key: str, label: str, version: str
    ) -> ConnectorId:
        pairing = self._accounts.connector_pairing
        principal = Principal(user_id=user_id, account_role=AccountRole.MEMBER)
        started = await pairing.start(
            DeviceDescription(
                public_key=DevicePublicKey.parse(public_key),
                label=label,
                platform_os=SERVER_HOST_PLATFORM[0],
                platform_arch=SERVER_HOST_PLATFORM[1],
                connector_version=version,
            )
        )
        # The server pairs this device for itself, in no browser session; its sync reads the
        # grant again (PR-1).
        device = await pairing.approve(principal, started.user_code, session=None)
        return device.id

    async def host_device_active(self, user_id: UserId, connector_id: ConnectorId) -> bool:
        principal = Principal(user_id=user_id, account_role=AccountRole.MEMBER)
        try:
            device = await self._accounts.connector_pairing.owned(principal, connector_id)
        except DmwError as error:
            # Gone, not unreadable: on any other error the sync tries this person again.
            if error.code is not ErrorCode.RESOURCE_NOT_FOUND:
                raise
            return False
        return device.state is ConnectorDeviceState.ACTIVE

    def authentication_message(self, connector_id: ConnectorId, nonce: str) -> bytes:
        return connector_signing_input(
            server_origin=self._accounts.connector_policy.require_server_origin(),
            connector_id=connector_id,
            nonce=nonce,
        )
