"""Settings and connections for a test's own database (tests/mongo_databases.py).

Only for tests marked `mongo_integration`; they are skipped without DMW_TEST_MONGO_URL.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, Final

from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.mongo_databases import disposable_mongo_url, give_back_database, lease_database
from tests.support import settings_with_local_configuration

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.kernel.config import DmwSettings
    from dmw.kernel.persistence.ports import DatabaseConnection

SETUP_TOKEN: Final = "fictional-content-setup-token-0123456789"  # noqa: S105 - fictional


def mongo_test_settings(tmp_path: Path, *, extra_configuration: str = "") -> DmwSettings:
    """Settings for a test database of the test's own, a repository root in `tmp_path`, and an
    open first-administrator setup. Give the database back with `release_test_database`."""
    repositories = (tmp_path / "repositories").as_posix()
    search_indexes = (tmp_path / "search-indexes").as_posix()
    tool_uploads = (tmp_path / "tool-uploads").as_posix()
    return settings_with_local_configuration(
        tmp_path,
        f"""
        [mongo]
        connection_url = "{disposable_mongo_url()}"
        database_name = "{lease_database()}"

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
    """A connection to the settings' test database, which is given back afterwards."""
    try:
        async with open_mongo_database_connection(settings.mongo) as connection:
            yield connection
    finally:
        release_test_database(settings)


def release_test_database(settings: DmwSettings) -> None:
    give_back_database(settings.mongo.database_name)
