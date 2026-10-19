"""Fixtures for accounts tests: a module on its own disposable database."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from dmw.accounts import build_accounts_module
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.support import (
    ControlledClock,
    accounts_test_settings,
    disposable_test_database,
)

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
    with disposable_test_database() as name:
        yield name


@pytest.fixture
def mongo_accounts_settings(tmp_path: Path, test_database_name: str) -> DmwSettings:
    return accounts_test_settings(tmp_path, database_name=test_database_name)


@pytest_asyncio.fixture
async def accounts(
    mongo_accounts_settings: DmwSettings, clock: ControlledClock
) -> AsyncIterator[AccountsModule]:
    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        module = build_accounts_module(connection, mongo_accounts_settings.accounts, clock=clock)
        await module.ensure_storage_ready()
        yield module
