"""A disposable MongoDB database per test, named `<prefix><random>` and dropped after.

Only for tests marked `mongo_integration`; they are skipped without DMW_TEST_MONGO_URL.
"""

from __future__ import annotations

import os
import uuid
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, Final

from pymongo import MongoClient

from dmw.kernel.config import TEST_MONGO_URL_ENVIRONMENT_VARIABLE
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.support import settings_with_local_configuration

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.kernel.config import DmwSettings
    from dmw.kernel.persistence.ports import DatabaseConnection

TEST_MONGO_URL: Final = os.environ.get(TEST_MONGO_URL_ENVIRONMENT_VARIABLE)
"""Read at import, before the autouse fixture clears every DMW_ variable."""
TEST_DATABASE_PREFIX: Final = "test_content_"
M2_TEST_DATABASE_PREFIX: Final = "test_m2_"
GAPS_TEST_DATABASE_PREFIX: Final = "test_gaps_"
M3_TEST_DATABASE_PREFIX: Final = "test_m3a_"
THREADS_TEST_DATABASE_PREFIX: Final = "test_m3b_"
THREAD_GAPS_TEST_DATABASE_PREFIX: Final = "test_gaps2_"
M5_TEST_DATABASE_PREFIX: Final = "test_m5_"
ONTOLOGY_TEST_DATABASE_PREFIX: Final = "test_onto_"
KNOWLEDGE_TEST_DATABASE_PREFIX: Final = "test_m6_"
SIGNUP_TEST_DATABASE_PREFIX: Final = "test_signup_"
PROCESSES_TEST_DATABASE_PREFIX: Final = "test_proc_"
SEEDING_TEST_DATABASE_PREFIX: Final = "test_seed_"
_DROPPABLE_DATABASE_PREFIXES: Final = (
    TEST_DATABASE_PREFIX,
    M2_TEST_DATABASE_PREFIX,
    GAPS_TEST_DATABASE_PREFIX,
    M3_TEST_DATABASE_PREFIX,
    THREADS_TEST_DATABASE_PREFIX,
    THREAD_GAPS_TEST_DATABASE_PREFIX,
    M5_TEST_DATABASE_PREFIX,
    ONTOLOGY_TEST_DATABASE_PREFIX,
    KNOWLEDGE_TEST_DATABASE_PREFIX,
    SIGNUP_TEST_DATABASE_PREFIX,
    PROCESSES_TEST_DATABASE_PREFIX,
    SEEDING_TEST_DATABASE_PREFIX,
)
SETUP_TOKEN: Final = "fictional-content-setup-token-0123456789"  # noqa: S105 - fictional


def mongo_test_settings(
    tmp_path: Path, *, database_prefix: str = TEST_DATABASE_PREFIX, extra_configuration: str = ""
) -> DmwSettings:
    """Settings for a fresh test database, a repository root in `tmp_path`, and an open
    first-administrator setup."""
    if TEST_MONGO_URL is None:
        message = "Use Mongo test settings only in tests marked mongo_integration."
        raise RuntimeError(message)
    repositories = (tmp_path / "repositories").as_posix()
    search_indexes = (tmp_path / "search-indexes").as_posix()
    tool_uploads = (tmp_path / "tool-uploads").as_posix()
    return settings_with_local_configuration(
        tmp_path,
        f"""
        [mongo]
        connection_url = "{TEST_MONGO_URL}"
        database_name = "{database_prefix}{uuid.uuid4().hex}"

        [accounts]
        first_administrator_setup_token = "{SETUP_TOKEN}"

        [content]
        repositories_root_directory = "{repositories}"
        search_index_directory = "{search_indexes}"
        synchronise_writes_to_disk = false

        [threads.tools]
        upload_directory = "{tool_uploads}"
        {extra_configuration}
        """,
    )


@asynccontextmanager
async def mongo_test_connection(settings: DmwSettings) -> AsyncIterator[DatabaseConnection]:
    """A connection to the settings' test database, which is dropped afterwards."""
    try:
        async with open_mongo_database_connection(settings.mongo) as connection:
            yield connection
    finally:
        drop_test_database(settings)


def drop_test_database(settings: DmwSettings) -> None:
    database_name = settings.mongo.database_name
    if not database_name.startswith(_DROPPABLE_DATABASE_PREFIXES):
        message = f"Refusing to drop '{database_name}': not a content test database."
        raise RuntimeError(message)
    client: MongoClient[dict[str, object]] = MongoClient(
        settings.mongo.connection_url.get_secret_value()
    )
    with client:
        client.drop_database(database_name)
