"""Fixtures for project content: repositories in a temporary directory, records in memory,
and the real embedded check engine (it needs no service). Tests that join content with
knowledge data (impact, release checks) ask for `knowledge`: module D on the test MongoDB."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from dmw.content import build_content_module_from_parts
from dmw.content.search.sqlite_corpus_search import SqliteCorpusSearch
from dmw.data import build_check_engine, open_data_module
from dmw.kernel.events import EventBus
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.threads import ThreadsStepCatalogue
from tests.content.in_memory_records import InMemoryContentRecords
from tests.content.mongo_support import (
    KNOWLEDGE_TEST_DATABASE_PREFIX,
    drop_test_database,
    mongo_test_settings,
)
from tests.content.support import FixedProjectCurators, version_store_provider
from tests.support import settings_with_local_configuration

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.content import ContentModule
    from dmw.data import KnowledgeData
    from dmw.kernel.config import ContentSettings, DmwSettings


def settings_for(tmp_path: Path) -> DmwSettings:
    repositories = (tmp_path / "repositories").as_posix()
    search_indexes = (tmp_path / "search-indexes").as_posix()
    return settings_with_local_configuration(
        tmp_path,
        f'[content]\nrepositories_root_directory = "{repositories}"\n'
        f'search_index_directory = "{search_indexes}"\n'
        "synchronise_writes_to_disk = false\n",
    )


@pytest.fixture
def settings(tmp_path: Path) -> DmwSettings:
    return settings_for(tmp_path)


@pytest.fixture
def content_settings(settings: DmwSettings) -> ContentSettings:
    return settings.content


@pytest.fixture
def content_records() -> InMemoryContentRecords:
    return InMemoryContentRecords()


@pytest.fixture
def content_events() -> EventBus:
    """The bus the content module publishes on (ADR-0026-D4)."""
    return EventBus()


@pytest_asyncio.fixture
async def content_module(
    settings: DmwSettings, content_records: InMemoryContentRecords, content_events: EventBus
) -> AsyncIterator[ContentModule]:
    check_engine = build_check_engine(settings.data.checks)
    check_engine.start()
    try:
        yield build_content_module_from_parts(
            settings.content,
            provider=version_store_provider(settings.content.repositories_root_directory),
            records=content_records,
            check_engine=check_engine,
            step_catalogue=ThreadsStepCatalogue(),
            corpus_search=SqliteCorpusSearch(settings.content.search_index_directory),
            iri_base=settings.data.identifiers.iri_base,
            project_curators=FixedProjectCurators(),
            now=lambda: datetime.now(UTC),
            events=content_events,
        )
    finally:
        await check_engine.stop()


@pytest_asyncio.fixture
async def knowledge(tmp_path: Path) -> AsyncIterator[KnowledgeData]:
    """Disposable real knowledge data; MongoDB tests only."""
    settings = mongo_test_settings(tmp_path, database_prefix=KNOWLEDGE_TEST_DATABASE_PREFIX)
    try:
        async with (
            open_mongo_database_connection(settings.mongo) as connection,
            open_data_module(
                settings.data, connection, now=lambda: datetime.now(UTC), store_directory=None
            ) as data,
        ):
            yield data.knowledge
    finally:
        drop_test_database(settings)
