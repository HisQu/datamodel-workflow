"""A person switches tools off on one of their PCs (Johannes, 14 Dec 13:20: "people can aleady
set usage of their PC and select that they opt in and out of tools under their preferences";
13:35, on the stored list: "ok"): only the PC's owner sets the list, while the PC is active;
the PC's connector reads it; each tool is listed once; and a PC stored before the setting has
nothing switched off. Fictional people and tools only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from dmw.accounts import SwitchedOffTool
from dmw.accounts.domain.connectors import MAXIMUM_SWITCHED_OFF_TOOLS
from dmw.accounts.persistence.connectors import CONNECTOR_DEVICES_COLLECTION_NAME
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.support import invite_and_accept, principal_of, set_up_administrator
from tests.accounts.test_connectors import _paired

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule
    from dmw.kernel.config import DmwSettings

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

CONVERTER = SwitchedOffTool(item_id=ItemId.generate(), name="convert_fictional_letters")
COUNTER = SwitchedOffTool(item_id=ItemId.generate(), name="count_fictional_words")


async def test_only_a_pcs_owner_switches_tools_off_there_and_its_connector_reads_them(
    connector_accounts: AccountsModule,
) -> None:
    administrator = await set_up_administrator(connector_accounts)
    member = await invite_and_accept(connector_accounts, administrator, "fictional.member")
    _, connector_id = await _paired(connector_accounts, member, Ed25519PrivateKey.generate())
    pairing = connector_accounts.connector_pairing
    owner = principal_of(member)

    assert (await pairing.owned(owner, connector_id)).switched_off_tools == ()
    # Each tool once: the same tool twice is one entry.
    written = await pairing.set_switched_off_tools(
        owner, connector_id, [CONVERTER, COUNTER, CONVERTER]
    )
    assert written.switched_off_tools == (CONVERTER, COUNTER)
    active = await connector_accounts.connector_authentication.active_connector(connector_id)
    assert active is not None
    assert active.switched_off_tools == (CONVERTER, COUNTER)
    # Switched back on: the list without it.
    back_on = await pairing.set_switched_off_tools(owner, connector_id, [COUNTER])
    assert back_on.switched_off_tools == (COUNTER,)

    with pytest.raises(DmwError) as not_theirs:
        await pairing.set_switched_off_tools(principal_of(administrator), connector_id, [])
    too_many = [
        SwitchedOffTool(item_id=ItemId.generate(), name=f"fictional_{number}")
        for number in range(MAXIMUM_SWITCHED_OFF_TOOLS + 1)
    ]
    with pytest.raises(DmwError) as over_the_bound:
        await pairing.set_switched_off_tools(owner, connector_id, too_many)
    await pairing.revoke(owner, connector_id)
    with pytest.raises(DmwError) as revoked:
        await pairing.set_switched_off_tools(owner, connector_id, [])

    assert not_theirs.value.code is ErrorCode.RESOURCE_NOT_FOUND
    assert over_the_bound.value.code is ErrorCode.INVALID_VALUE
    assert revoked.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION


async def test_a_pc_stored_before_the_setting_has_nothing_switched_off(
    accounts: AccountsModule, mongo_accounts_settings: DmwSettings
) -> None:
    """Johannes, 14 Dec 13:35: a PC's record without the list reads as nothing switched off,
    so nothing migrates."""
    administrator = await set_up_administrator(accounts)
    _, connector_id = await _paired(accounts, administrator, Ed25519PrivateKey.generate())
    await accounts.connector_pairing.set_switched_off_tools(
        principal_of(administrator), connector_id, [CONVERTER]
    )
    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        devices = connection.document_collection(CONNECTOR_DEVICES_COLLECTION_NAME)
        assert await devices.update_one(
            {"_id": connector_id.value}, {"$unset": {"switched_off_tools": ""}}
        )

    owned = await accounts.connector_pairing.owned(principal_of(administrator), connector_id)
    active = await accounts.connector_authentication.active_connector(connector_id)
    assert owned.switched_off_tools == ()
    assert active is not None
    assert active.switched_off_tools == ()
