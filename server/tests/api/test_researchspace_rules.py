"""Module A's publishing facts for module D (K-13) follow a project's lifecycle (F121): a
deleted project publishes nothing, and A announces each deletion and restore so D applies its
pages again. Fictional data only."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import build_accounts_module
from dmw.api.researchspace_rules import AccountsPublishingRules
from dmw.kernel.events import EventBus, ProjectLifecycleChanged
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.support import (
    TEST_CURATABLE_ITEM_KINDS,
    ControlledClock,
    accounts_test_settings,
    create_project,
    principal_of,
    set_up_administrator,
)
from tests.mongo_databases import leased_database
from tests.support import ROOMY_DATA_VOLUME

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.kernel.ids import ProjectId

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def test_a_deleted_project_publishes_nothing_until_it_is_restored(tmp_path: Path) -> None:
    events = EventBus()
    announced: list[ProjectId] = []

    async def note(event: ProjectLifecycleChanged) -> None:
        announced.append(event.project_id)

    events.subscribe(ProjectLifecycleChanged, note)
    with leased_database() as database_name:
        settings = accounts_test_settings(tmp_path, database_name=database_name)
        async with open_mongo_database_connection(settings.mongo) as connection:
            accounts = build_accounts_module(
                connection,
                settings.accounts,
                connector_hub=settings.threads.connector_hub,
                clock=ControlledClock(),
                events=events,
                curatable_item_kinds=TEST_CURATABLE_ITEM_KINDS,
                data_volume=ROOMY_DATA_VOLUME,
            )
            await accounts.ensure_storage_ready()
            administrator = await set_up_administrator(accounts)
            admin = principal_of(administrator)
            project = await create_project(accounts, administrator, "Fictional Letters")
            rules = await accounts.project_settings.in_force(project.id)
            await accounts.project_settings.change(
                admin,
                project.id,
                replace(rules, publish_to_researchspace=True),
                reason="Fictional demo.",
            )
            publishing = AccountsPublishingRules(accounts)
            assert await publishing.publishes(str(project.id))
            assert await publishing.publishing_projects() == {str(project.id)}

            await accounts.project_lifecycle.delete(
                admin, project.id, typed_name="Fictional Letters"
            )
            assert not await publishing.publishes(str(project.id))
            assert await publishing.publishing_projects() == frozenset()

            await accounts.project_lifecycle.restore(admin, project.id)
            assert await publishing.publishes(str(project.id))
            assert announced == [project.id, project.id]
