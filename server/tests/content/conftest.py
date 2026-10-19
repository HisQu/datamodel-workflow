"""Fixtures for project content: repositories in a temporary directory, records in memory."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest

from dmw.content import build_content_module_from_parts
from tests.content.in_memory_records import InMemoryContentRecords
from tests.content.support import version_store_provider
from tests.support import settings_with_local_configuration

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content import ContentModule
    from dmw.kernel.config import ContentSettings


def content_settings_for(tmp_path: Path) -> ContentSettings:
    repositories = (tmp_path / "repositories").as_posix()
    return settings_with_local_configuration(
        tmp_path,
        f'[content]\nrepositories_root_directory = "{repositories}"\n'
        "synchronise_writes_to_disk = false\n",
    ).content


@pytest.fixture
def content_settings(tmp_path: Path) -> ContentSettings:
    return content_settings_for(tmp_path)


@pytest.fixture
def content_records() -> InMemoryContentRecords:
    return InMemoryContentRecords()


@pytest.fixture
def content_module(
    content_settings: ContentSettings, content_records: InMemoryContentRecords
) -> ContentModule:
    return build_content_module_from_parts(
        content_settings,
        provider=version_store_provider(content_settings.repositories_root_directory),
        records=content_records,
        now=lambda: datetime.now(UTC),
    )
