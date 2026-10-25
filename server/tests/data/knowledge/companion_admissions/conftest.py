"""One disposable fictional Mongo database per companion test."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest_asyncio

from dmw.data import open_data_module
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.content.mongo_support import (
    KNOWLEDGE_TEST_DATABASE_PREFIX,
    drop_test_database,
    mongo_test_settings,
)
from tests.data.knowledge.companion_admissions.support import TARGET

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.data import KnowledgeData


@pytest_asyncio.fixture
async def knowledge(tmp_path: Path) -> AsyncIterator[KnowledgeData]:
    settings = mongo_test_settings(
        tmp_path,
        database_prefix=KNOWLEDGE_TEST_DATABASE_PREFIX,
        extra_configuration=f'''
        [[data.exports.targets]]
        id = "{TARGET}"
        title = "Fictional companion export"
        kind = "directory"
        directory = "{(tmp_path / "exports").as_posix()}"
    ''',
    )
    try:
        async with (
            open_mongo_database_connection(settings.mongo) as connection,
            open_data_module(
                settings.data, connection, now=lambda: datetime.now(UTC), store_directory=None
            ) as data,
        ):
            await data.knowledge.recover()
            yield data.knowledge
    finally:
        drop_test_database(settings)
