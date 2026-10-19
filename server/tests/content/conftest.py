"""Fixtures for project content: repositories in a temporary directory, records in memory,
and the real embedded check engine (it needs no service)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest

from dmw.content import build_content_module_from_parts
from dmw.data import build_check_engine
from tests.content.in_memory_records import InMemoryContentRecords
from tests.content.support import version_store_provider
from tests.support import settings_with_local_configuration

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content import ContentModule
    from dmw.kernel.config import ContentSettings, DmwSettings


def settings_for(tmp_path: Path) -> DmwSettings:
    repositories = (tmp_path / "repositories").as_posix()
    return settings_with_local_configuration(
        tmp_path,
        f'[content]\nrepositories_root_directory = "{repositories}"\n'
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
def content_module(settings: DmwSettings, content_records: InMemoryContentRecords) -> ContentModule:
    return build_content_module_from_parts(
        settings.content,
        provider=version_store_provider(settings.content.repositories_root_directory),
        records=content_records,
        check_engine=build_check_engine(settings.data.checks),
        now=lambda: datetime.now(UTC),
    )
