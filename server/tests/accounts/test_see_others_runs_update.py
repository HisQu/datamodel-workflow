"""See others' Runs reaches existing groups once (brief of 9 Dec, run-visibility: "ON for every
existing role by default, so nothing changes for current projects"), proven on a disposable
database shaped like a live one from before this release: its groups hold no such grant. A later
start gives it to every group that gives View and to the Curators starter group (the lead's
decision (b)), records each move with its reason, and runs once; a group a project switched it
off for keeps it off. Fictional people only."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, cast

import pytest

from dmw.accounts import build_accounts_module
from dmw.accounts.domain.groups import GroupName
from dmw.accounts.domain.identifiers import GroupId
from dmw.accounts.domain.permission_history import PermissionChange
from dmw.accounts.domain.permission_sets import Grant, Override, Permission, SystemGroup, grants_of
from dmw.accounts.domain.see_others_runs_update import MIGRATION_NAME, REASON
from dmw.accounts.persistence.permission_groups import (
    GROUP_INCLUSIONS_COLLECTION_NAME,
    GROUP_PERMISSIONS_COLLECTION_NAME,
    PERMISSION_MIGRATIONS_COLLECTION_NAME,
)
from dmw.kernel.events import EventBus
from dmw.kernel.persistence.documents import SortDirection
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.support import (
    TEST_CURATABLE_ITEM_KINDS,
    accounts_test_settings,
    create_project,
    principal_of,
    set_up_administrator,
)
from tests.mongo_databases import leased_database
from tests.support import ROOMY_DATA_VOLUME

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable
    from pathlib import Path

    from dmw.accounts import AccountsModule
    from dmw.kernel.ids import ProjectId
    from dmw.kernel.persistence.mongo import MongoDatabaseConnection
    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

SEE = Permission.SEE_OTHERS_RUNS.value


@asynccontextmanager
async def _database(
    tmp_path: Path, clock: ControlledClock
) -> AsyncIterator[tuple[MongoDatabaseConnection, Callable[[], AccountsModule]]]:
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


async def _grants(
    connection: MongoDatabaseConnection, project_id: ProjectId
) -> dict[str, tuple[str | None, set[str]]]:
    """Each of the project's groups' system role and stored grants, by group ID."""
    stored = connection.document_collection(GROUP_PERMISSIONS_COLLECTION_NAME)
    found = await stored.find_many(
        {"project_id": project_id.value}, sort=[("_id", SortDirection.ASCENDING)], limit=None
    )
    return {
        str(document["_id"]): (
            str(document["system"]) if document["system"] is not None else None,
            {str(grant) for grant in cast("list[object]", document["grants"])},
        )
        for document in found
    }


async def test_a_later_start_gives_viewing_and_curators_groups_see_others_runs_once(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with _database(tmp_path, clock) as (connection, start):
        before = start()
        await before.ensure_storage_ready()
        administrator = await set_up_administrator(before)
        principal = principal_of(administrator)
        project = await create_project(before, administrator, "Fictional registers")
        # An installation group the project includes, switching View on there.
        staff = await before.groups.create(
            principal,
            GroupName.parse("Fictional staff"),
            project_id=None,
            parent_id=None,
            grants=frozenset(),
        )
        await before.group_lists.include(
            principal, project.id, staff.id, {Grant(Permission.VIEW): Override.ON}, reason=None
        )
        # The live database never saw this release: no group holds the grant, and no mark.
        stored = connection.document_collection(GROUP_PERMISSIONS_COLLECTION_NAME)
        await stored.update_many({}, {"$pull": {"grants": SEE}})
        migrations = connection.document_collection(PERMISSION_MIGRATIONS_COLLECTION_NAME)
        assert await migrations.delete_one({"_id": MIGRATION_NAME})
        old = await _grants(connection, project.id)

        after = start()
        await after.ensure_storage_ready()
        moved = await _grants(connection, project.id)
        # Every group that gives View sees others' Runs as before, and so do Curators; the
        # rest is as it was.
        gaining = {
            group
            for group, (system, grants) in old.items()
            if Permission.VIEW.value in grants or system == SystemGroup.CURATORS.value
        }
        assert {
            group: (system, grants | {SEE} if group in gaining else grants)
            for group, (system, grants) in old.items()
        } == moved
        assert {old[group][0] for group in gaining} == {
            SystemGroup.PROJECT_ADMINISTRATORS.value,
            SystemGroup.CURATORS.value,
            SystemGroup.CONTRIBUTORS.value,
            SystemGroup.READERS.value,
        }
        # The history says each move, by the installation, with its reason.
        history = await after.permission_history.history(principal, project.id, limit=1000)
        recorded = {
            str(event.group_change.group_id)
            for event in history
            if event.change is PermissionChange.GROUP_GRANTS_CHANGED
            and event.group_change is not None
            and event.group_change.reason == REASON
            and event.actor not in {None, administrator.id}
        }
        assert recorded == gaining
        # The inclusion that switches View on switches See others' Runs on too.
        inclusions = connection.document_collection(GROUP_INCLUSIONS_COLLECTION_NAME)
        (included,) = await inclusions.find_many(
            {"group_id": staff.id.value}, sort=[("_id", SortDirection.ASCENDING)], limit=None
        )
        assert included["overrides"] == {Permission.VIEW.value: "on", SEE: "on"}

        # A project switches it off for its Readers; a later start keeps it off and writes
        # nothing.
        (readers,) = (
            group for group, (system, _) in moved.items() if system == SystemGroup.READERS.value
        )
        await after.groups.set_grants(
            principal, GroupId.parse(readers), grants_of(Permission.VIEW), reason=None
        )
        switched = await _grants(connection, project.id)
        written = await after.permission_history.history(principal, project.id, limit=1000)
        again = start()
        await again.ensure_storage_ready()
        assert await _grants(connection, project.id) == switched
        assert SEE not in switched[readers][1]
        assert await again.permission_history.history(principal, project.id, limit=1000) == written
