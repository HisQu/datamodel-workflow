"""First-administrator setup: once per database, only with the configured token."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest
from pydantic import SecretStr

from dmw.accounts import AccountRole, DisplayName, SecretToken, build_accounts_module
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.events import EventBus
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.support import (
    PASSWORD,
    SETUP_TOKEN,
    TEST_CURATABLE_ITEM_KINDS,
    email,
    set_up_administrator,
)
from tests.support import ROOMY_DATA_VOLUME

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule
    from dmw.kernel.config import DmwSettings
    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def _set_up(accounts: AccountsModule, local_part: str, token: str = SETUP_TOKEN) -> None:
    await accounts.first_administrator.set_up(
        SecretToken(token),
        email=email(local_part),
        password=PASSWORD,
        display_name=DisplayName("Fictional Admin"),
    )


async def test_setup_creates_one_administrator_and_then_closes(accounts: AccountsModule) -> None:
    assert await accounts.first_administrator.is_open()

    administrator = await set_up_administrator(accounts)

    assert administrator.account_role is AccountRole.ADMINISTRATOR
    assert not await accounts.first_administrator.is_open()
    with pytest.raises(DmwError) as raised:
        await _set_up(accounts, "second.admin")
    assert raised.value.code is ErrorCode.FIRST_ADMINISTRATOR_SETUP_CLOSED
    assert raised.value.details == {"reason": "already_completed"}


async def test_concurrent_setups_create_exactly_one_administrator(
    accounts: AccountsModule,
) -> None:
    outcomes = await asyncio.gather(
        *(_set_up(accounts, f"racing.admin.{attempt}") for attempt in range(3)),
        return_exceptions=True,
    )

    failures = [outcome for outcome in outcomes if isinstance(outcome, BaseException)]
    assert len(failures) == 2
    assert all(
        isinstance(failure, DmwError) and failure.code is ErrorCode.FIRST_ADMINISTRATOR_SETUP_CLOSED
        for failure in failures
    )


async def test_wrong_token_is_rejected(accounts: AccountsModule) -> None:
    wrong_token = "fictional-wrong-token-0123456789abcdef"  # noqa: S105 - fictional
    with pytest.raises(DmwError) as raised:
        await _set_up(accounts, "ada.admin", token=wrong_token)

    assert raised.value.code is ErrorCode.INVALID_CREDENTIALS
    assert await accounts.first_administrator.is_open()


async def test_setup_is_closed_without_a_configured_token(
    mongo_accounts_settings: DmwSettings, clock: ControlledClock
) -> None:
    without_token = mongo_accounts_settings.accounts.model_copy(
        update={"first_administrator_setup_token": SecretStr("")}
    )
    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        accounts = build_accounts_module(
            connection,
            without_token,
            connector_hub=mongo_accounts_settings.threads.connector_hub,
            clock=clock,
            events=EventBus(),
            curatable_item_kinds=TEST_CURATABLE_ITEM_KINDS,
            data_volume=ROOMY_DATA_VOLUME,
        )
        await accounts.ensure_storage_ready()

        assert not await accounts.first_administrator.is_open()
        with pytest.raises(DmwError) as raised:
            await _set_up(accounts, "ada.admin")

    assert raised.value.code is ErrorCode.FIRST_ADMINISTRATOR_SETUP_CLOSED
    assert raised.value.details == {"reason": "not_configured"}
