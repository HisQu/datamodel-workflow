"""The permission history applies PRV-173 (#334: a project's own groups give View there) only from
the installation's first start with it (accounts.md Q-67), proven on a disposable database shaped
like a live one from before this release: it holds no mark. A person in Curators only before that
start held no View then and could not review; after it they hold View and could. Starts write
the mark once: simultaneous or later starts keep the first time. Fictional people only."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import build_accounts_module
from dmw.accounts.domain.permission_sets import (
    PROJECT_GROUP_GRANTS_MARK,
    Grant,
    Permission,
    SystemGroup,
)
from dmw.accounts.persistence.permission_groups import PERMISSION_MIGRATIONS_COLLECTION_NAME
from dmw.kernel.events import EventBus
from dmw.kernel.ids import ItemId
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.support import (
    TEST_CURATABLE_ITEM_KINDS,
    accounts_test_settings,
    create_project,
    invite_and_accept,
    principal_of,
    project_group,
    set_up_administrator,
)
from tests.mongo_databases import leased_database
from tests.support import ROOMY_DATA_VOLUME

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable
    from pathlib import Path

    from dmw.accounts import AccountsModule
    from dmw.kernel.persistence.mongo import MongoDatabaseConnection
    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@asynccontextmanager
async def _starts(
    tmp_path: Path, clock: ControlledClock
) -> AsyncIterator[tuple[MongoDatabaseConnection, Callable[[], AccountsModule]]]:
    """A new module on one disposable database each call: a start of the server."""
    with leased_database() as database_name:
        settings = accounts_test_settings(tmp_path, database_name=database_name)
        async with open_mongo_database_connection(settings.mongo) as connection:

            def start() -> AccountsModule:
                return build_accounts_module(
                    connection,
                    settings.accounts,
                    connector_hub=settings.threads.connector_hub,
                    clock=clock,
                    events=EventBus(),
                    curatable_item_kinds=TEST_CURATABLE_ITEM_KINDS,
                    data_volume=ROOMY_DATA_VOLUME,
                )

            yield connection, start


async def test_the_history_gives_curators_view_only_from_the_first_start_with_the_rule(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with _starts(tmp_path, clock) as (connection, start):
        before = start()
        await before.ensure_storage_ready()
        ada = await set_up_administrator(before)
        admin = principal_of(ada)
        project = await create_project(before, ada, "Fictional letters")
        rob = await invite_and_accept(before, ada, "rob.reviewer")
        curators = await project_group(before, ada, project.id, SystemGroup.CURATORS)
        clock.advance(timedelta(minutes=1))
        await before.group_members.add_member(admin, curators, rob.id)
        # The live database never saw this release: no mark.
        migrations = connection.document_collection(PERMISSION_MIGRATIONS_COLLECTION_NAME)
        assert await migrations.delete_one({"_id": PROJECT_GROUP_GRANTS_MARK})
        clock.advance(timedelta(minutes=1))
        while_old = clock.now()
        clock.advance(timedelta(minutes=1))

        # Two starts at once write one mark; a later start keeps its time, so `while_new`,
        # before that later start, still reads the rule.
        twins = (start(), start())
        await asyncio.gather(*(module.ensure_storage_ready() for module in twins))
        clock.advance(timedelta(minutes=1))
        while_new = clock.now()
        clock.advance(timedelta(minutes=1))
        later = start()
        await later.ensure_storage_ready()

        then = await later.permission_history.permissions_at(admin, project.id, while_old)
        now = await later.permission_history.permissions_at(admin, project.id, while_new)

    kind = min(TEST_CURATABLE_ITEM_KINDS, key=str)
    item = ItemId.generate()
    view = Grant(Permission.VIEW)
    assert view not in then.held.get(rob.id, frozenset())
    assert rob.id not in then.curators_of(kind, item)
    assert view in now.held[rob.id]
    assert rob.id in now.curators_of(kind, item)
