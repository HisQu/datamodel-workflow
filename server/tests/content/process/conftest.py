"""Fixtures for process item tests that need a real MongoDB: the content module on a
disposable database, dropped afterwards. Only for tests marked `mongo_integration`."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest_asyncio

from dmw.content import build_content_module
from dmw.data import build_check_engine
from dmw.kernel.data_volume import DataVolume
from dmw.threads import ThreadsStepCatalogue
from tests.content.mongo_support import (
    mongo_test_connection,
    mongo_test_settings,
)
from tests.content.support import FixedProjectCurators

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.content import ContentModule


@pytest_asyncio.fixture
async def mongo_content(tmp_path: Path) -> AsyncIterator[ContentModule]:
    settings = mongo_test_settings(tmp_path)
    check_engine = build_check_engine(settings.data.checks)
    check_engine.start()
    try:
        async with mongo_test_connection(settings) as connection:
            module = build_content_module(
                settings.content,
                connection,
                data_volume=DataVolume.of(settings.content),
                check_engine=check_engine,
                step_catalogue=ThreadsStepCatalogue(),
                iri_base=settings.data.identifiers.iri_base,
                project_curators=FixedProjectCurators(),
            )
            yield module
            # No test here searches: a preparation still under way stops with the connection.
            await module.search_preparation.until_prepared(0)
    finally:
        await check_engine.stop()
