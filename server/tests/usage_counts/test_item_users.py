"""Spec: the orchestrator, 15 Dec 2026, before the library retires the items only RG uses: with
item IDs, `dmw-usage-counts` counts how many projects no alias names use each of them (their own
items pin it, their bindings run or bind it, or a Run of theirs started from it) and how many
use any, without counting the project that holds an item as its own; it prints numbers and the
item IDs given, no project, and writes nothing. MongoDB and Git; fictional records only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.ids import ItemId
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.usage_counts.counting import ItemUsers, count_usage
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.data.knowledge import fictional_facts as fictional
from tests.usage_counts.fictional_installation import (
    ALPHA,
    BETA,
    BOUND_WORKFLOW,
    LIBRARY_STEP,
    OTHER,
    database_snapshot,
    fictional_installation,
    files_snapshot,
)

if TYPE_CHECKING:
    from pathlib import Path


pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

RUN_WORKFLOW = ItemId.parse(fictional.WORKFLOW.split("@")[0])
"""Runs of alpha and of the third project started from it."""
UNUSED = ItemId.generate()


async def test_it_counts_the_other_projects_using_each_item_and_writes_nothing(
    tmp_path: Path,
) -> None:
    settings = mongo_test_settings(tmp_path)
    items = frozenset({LIBRARY_STEP, BOUND_WORKFLOW, RUN_WORKFLOW, UNUSED})
    try:
        async with open_mongo_database_connection(settings.mongo) as connection:
            await fictional_installation(settings, connection)
            database_before = database_snapshot(settings)
            repositories_before = files_snapshot(settings.content.repositories_root_directory)

            report = await count_usage(settings, connection, {"beta": BETA}, items)
            without_alpha = await count_usage(settings, connection, {"alpha": ALPHA}, items)

            assert database_snapshot(settings) == database_before
            assert (
                files_snapshot(settings.content.repositories_root_directory) == repositories_before
            )
    finally:
        release_test_database(settings)

    # Alpha pins the step, runs the bound Workflow and started Runs from the third; the third
    # project started a Run from it too. Beta, named, is not asked about.
    assert report.item_users == ItemUsers(
        projects=2,
        by_item={
            str(LIBRARY_STEP): 1,
            str(BOUND_WORKFLOW): 1,
            str(RUN_WORKFLOW): 2,
            str(UNUSED): 0,
        },
    )
    assert without_alpha.item_users is not None
    assert without_alpha.item_users.projects == 1
    assert without_alpha.item_users.by_item[str(RUN_WORKFLOW)] == 1
    printed = str(report.as_json(None))
    assert str(ALPHA) not in printed
    assert str(OTHER) not in printed
