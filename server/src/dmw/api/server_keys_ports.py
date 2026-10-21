"""Module A as server hosts need it (ADR-0023): pairing, revoking, the signed message."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts import (
    AccountRole,
    DeviceDescription,
    DevicePublicKey,
    Principal,
    connector_signing_input,
)

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule
    from dmw.kernel.ids import ConnectorId, UserId

SERVER_HOST_PLATFORM = ("dmw-server", "none")


@final
class AccountsServerHostAccounts:
    """Pairs a server host as if its user had approved the pairing. The API checks first
    that an account administrator asks and that the user is active; approving uses only
    the user's ID, so their account role does not matter here."""

    __slots__ = ("_accounts",)

    def __init__(self, accounts: AccountsModule) -> None:
        self._accounts = accounts

    async def pair_server_host(
        self, user_id: UserId, *, public_key: str, label: str, version: str
    ) -> ConnectorId:
        pairing = self._accounts.connector_pairing
        started = await pairing.start(
            DeviceDescription(
                public_key=DevicePublicKey.parse(public_key),
                label=label,
                platform_os=SERVER_HOST_PLATFORM[0],
                platform_arch=SERVER_HOST_PLATFORM[1],
                connector_version=version,
            )
        )
        device = await pairing.approve(
            Principal(user_id=user_id, account_role=AccountRole.MEMBER), started.user_code
        )
        return device.id

    async def revoke_server_host(self, connector_id: ConnectorId, *, revoked_by: UserId) -> None:
        await self._accounts.connector_pairing.revoke(
            Principal(user_id=revoked_by, account_role=AccountRole.ADMINISTRATOR), connector_id
        )

    def authentication_message(self, connector_id: ConnectorId, nonce: str) -> bytes:
        return connector_signing_input(
            server_origin=self._accounts.connector_policy.require_server_origin(),
            connector_id=connector_id,
            nonce=nonce,
        )
