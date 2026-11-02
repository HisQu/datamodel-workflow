"""A disposable test database for the server-key tests that need one."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest_asyncio

from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.content.mongo_support import mongo_test_settings, release_test_database

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.kernel.persistence.ports import DatabaseConnection


@pytest_asyncio.fixture
async def connection(tmp_path: Path) -> AsyncIterator[DatabaseConnection]:
    settings = mongo_test_settings(tmp_path)
    try:
        async with open_mongo_database_connection(settings.mongo) as opened:
            yield opened
    finally:
        release_test_database(settings)
