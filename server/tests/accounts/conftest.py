"""Fixtures for accounts tests: a module on its own disposable database."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from dmw.accounts import build_accounts_module
from dmw.kernel.events import EventBus
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.support import (
    TEST_CURATABLE_ITEM_KINDS,
    ControlledClock,
    accounts_test_settings,
    open_test_accounts,
)
from tests.mongo_databases import leased_database
from tests.support import ROOMY_DATA_VOLUME

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterator
    from pathlib import Path

    from dmw.accounts import AccountsModule
    from dmw.kernel.config import DmwSettings


@pytest.fixture
def clock() -> ControlledClock:
    return ControlledClock()


@pytest.fixture
def test_database_name() -> Iterator[str]:
    with leased_database() as name:
        yield name


@pytest.fixture
def mongo_accounts_settings(tmp_path: Path, test_database_name: str) -> DmwSettings:
    return accounts_test_settings(tmp_path, database_name=test_database_name)


@pytest_asyncio.fixture
async def accounts(
    mongo_accounts_settings: DmwSettings, clock: ControlledClock
) -> AsyncIterator[AccountsModule]:
    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        module = build_accounts_module(
            connection,
            mongo_accounts_settings.accounts,
            connector_hub=mongo_accounts_settings.threads.connector_hub,
            clock=clock,
            events=EventBus(),
            curatable_item_kinds=TEST_CURATABLE_ITEM_KINDS,
            data_volume=ROOMY_DATA_VOLUME,
        )
        await module.ensure_storage_ready()
        yield module


@pytest_asyncio.fixture
async def connector_accounts(
    tmp_path: Path, clock: ControlledClock
) -> AsyncIterator[AccountsModule]:
    """The accounts module on a `test_m3a_` database, with a server origin configured."""
    async with open_test_accounts(tmp_path, clock) as module:
        yield module
