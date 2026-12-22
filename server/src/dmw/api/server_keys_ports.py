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
        """The person's one active server host device: any other they still have is revoked
        first, so a pairing whose record was never stored (a stop between the two writes)
        leaves none behind. This assumes one server process serves the hosts: two would each
        revoke the other's device at every pairing, and their hosts would take turns."""
        pairing = self._accounts.connector_pairing
        principal = Principal(user_id=user_id, account_role=AccountRole.MEMBER)
        for device in await pairing.list_connectors(principal):
            held_by_server = (
                device.device.platform_os,
                device.device.platform_arch,
            ) == SERVER_HOST_PLATFORM
            if held_by_server and device.state is ConnectorDeviceState.ACTIVE:
                await pairing.revoke(principal, device.id)
        started = await pairing.start(
            DeviceDescription(
                public_key=DevicePublicKey.parse(public_key),
                label=label,
                platform_os=SERVER_HOST_PLATFORM[0],
                platform_arch=SERVER_HOST_PLATFORM[1],
                connector_version=version,
            )
        )
        device = await pairing.approve(principal, started.user_code)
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
