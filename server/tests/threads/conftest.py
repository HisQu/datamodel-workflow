"""Fixtures of module C's tests: a disposable MongoDB (`test_m3b_*`) and a fictional world."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.content.mongo_support import (
    PROCESSES_TEST_DATABASE_PREFIX,
    THREADS_TEST_DATABASE_PREFIX,
    drop_test_database,
    mongo_test_settings,
)
from tests.threads.support import MANIFEST, World, build_world, threads_settings_toml

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.kernel.config import DmwSettings


@pytest.fixture
def threads_settings(tmp_path: Path) -> DmwSettings:
    manifest = tmp_path / "model-capabilities.toml"
    manifest.write_text(MANIFEST, encoding="utf-8")
    return mongo_test_settings(
        tmp_path,
        database_prefix=THREADS_TEST_DATABASE_PREFIX,
        extra_configuration=threads_settings_toml(manifest.as_posix()),
    )


@pytest_asyncio.fixture
async def world(threads_settings: DmwSettings) -> AsyncIterator[World]:
    try:
        async with open_mongo_database_connection(threads_settings.mongo) as connection:
            built = await build_world(threads_settings, connection)
            try:
                yield built
            finally:
                await built.check_engine.stop()
    finally:
        drop_test_database(threads_settings)


@pytest_asyncio.fixture
async def processes_world(tmp_path: Path) -> AsyncIterator[World]:
    """A fictional world over a disposable `test_proc_*` database (processes as data)."""
    manifest = tmp_path / "model-capabilities.toml"
    manifest.write_text(MANIFEST, encoding="utf-8")
    settings = mongo_test_settings(
        tmp_path,
        database_prefix=PROCESSES_TEST_DATABASE_PREFIX,
        extra_configuration=threads_settings_toml(manifest.as_posix()),
    )
    try:
        async with open_mongo_database_connection(settings.mongo) as connection:
            built = await build_world(settings, connection)
            try:
                yield built
            finally:
                await built.check_engine.stop()
    finally:
        drop_test_database(settings)
