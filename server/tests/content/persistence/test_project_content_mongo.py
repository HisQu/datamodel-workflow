"""A project has one content collection, even when its first two change sets race (D-8):
the unique index lets one record in, and the other caller uses it."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest

from dmw.content import build_content_module
from dmw.content.public.versioning import CollectionKind
from dmw.data import build_check_engine
from dmw.kernel.data_volume import DataVolume
from dmw.kernel.ids import ProjectId, UserId
from dmw.threads import ThreadsStepCatalogue
from tests.content.mongo_support import (
    mongo_test_connection,
    mongo_test_settings,
)
from tests.content.support import FixedProjectCurators

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def test_racing_first_change_sets_share_one_project_content(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path)
    async with mongo_test_connection(settings) as connection:
        content = build_content_module(
            settings.content,
            connection,
            data_volume=DataVolume.of(settings.content),
            check_engine=build_check_engine(settings.data.checks),
            step_catalogue=ThreadsStepCatalogue(),
            iri_base=settings.data.identifiers.iri_base,
            project_curators=FixedProjectCurators(),
        )
        project_id = ProjectId.generate()

        first, second = await asyncio.gather(
            content.project_content.open_project_content(project_id, UserId.generate()),
            content.project_content.open_project_content(project_id, UserId.generate()),
        )
        listed = await content.project_content.find_project_content(project_id)

        assert first == second == listed
        assert first.kind is CollectionKind.PROJECT_CONTENT
