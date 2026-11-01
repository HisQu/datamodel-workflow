"""From roles to groups as permission sets (permissions revision 3, R3-6; accepted by Johannes
on 1 Nov 2026): the move changes nobody's access, runs at start-up once, writes nothing when it
would change someone's access, and keeps every record of today.

The proof compares the permission check before the move (the legacy `can`) with the new one
(`assess`) on every question: each installation action, each project action in each project (a
deleted one and DMW's own included), and reviewing every kind and every item that has its own
curator, for every account. The world holds every shape of grant there is, written as an
installation that hasn't moved holds it. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from dmw.accounts import build_accounts_module
from dmw.accounts.domain.installation_settings import InstallationSettings
from dmw.accounts.domain.permission_history import GROUP_SET_CHANGES
from dmw.accounts.domain.permission_mapping import MIGRATION_NAME
from dmw.accounts.domain.permission_sets import SystemGroup
from dmw.accounts.domain.permissions import Action
from dmw.accounts.persistence.permission_events import PERMISSION_EVENTS_COLLECTION_NAME
from dmw.accounts.persistence.storage import ACCOUNTS_COLLECTION_NAMES, MongoAccountRecords
from dmw.accounts.persistence.users import USERS_COLLECTION_NAME
from dmw.accounts.services.permission_migration import DecisionDifference, PermissionMigration
from dmw.api.permission_groups_dry_run import dry_run_on
from dmw.kernel.errors import DmwError
from dmw.kernel.events import EventBus
from dmw.kernel.persistence.documents import SortDirection
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.legacy_world import LegacyWorld, legacy_world, release_only_by_readers
from tests.accounts.support import TEST_CURATABLE_ITEM_KINDS

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from dmw.accounts import AccountsModule
    from dmw.accounts.domain.permission_state import PermissionState
    from dmw.kernel.config import DmwSettings
    from dmw.kernel.persistence.documents import Document
    from dmw.kernel.persistence.ports import DatabaseConnection
    from tests.accounts.support import ControlledClock


class _Unmoved:
    """Module A over a database whose start-up preparation hasn't run, so nothing moved."""

    def __init__(
        self,
        accounts: AccountsModule,
        records: MongoAccountRecords,
        connection: DatabaseConnection,
        settings: DmwSettings,
        clock: ControlledClock,
    ) -> None:
        self.accounts = accounts
        self.records = records
        self.connection = connection
        self.settings = settings
        self.clock = clock

    @property
    def first_start(self) -> InstallationSettings:
        return InstallationSettings.from_configuration(self.settings.accounts)

    async def world(self) -> LegacyWorld:
        return await legacy_world(self.accounts, self.records, self.clock.now(), self.first_start)


@pytest_asyncio.fixture
async def unmoved(
    mongo_accounts_settings: DmwSettings, clock: ControlledClock
) -> AsyncIterator[_Unmoved]:
    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        accounts = build_accounts_module(
            connection,
            mongo_accounts_settings.accounts,
            connector_hub=mongo_accounts_settings.threads.connector_hub,
            clock=clock,
            events=EventBus(),
            curatable_item_kinds=TEST_CURATABLE_ITEM_KINDS,
        )
        yield _Unmoved(
            accounts, MongoAccountRecords(connection), connection, mongo_accounts_settings, clock
        )


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_the_move_changes_nobodys_access(unmoved: _Unmoved) -> None:
    await unmoved.world()

    dry_run = await unmoved.accounts.permission_migration.dry_run()

    assert dry_run.differences == ()
    assert dry_run.questions > 500
    assert dry_run.report.release_snapshots == ()


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_the_dry_run_command_writes_nothing(unmoved: _Unmoved) -> None:
    """It runs on an installation's own database: not even the server's one-time start-up
    preparation may change a record there."""
    world = await unmoved.world()
    # A record that module A's start-up preparation would still change (PK-10's reset).
    await unmoved.connection.document_collection(USERS_COLLECTION_NAME).update_one(
        {"_id": world.administrator.id.value},
        {
            "$set": {"preferences.personal_memory_policy": "keep"},
            "$unset": {"personal_memory_policy_reset": ""},
        },
    )
    before = await _every_record(unmoved.connection)

    result = await dry_run_on(unmoved.settings)

    assert result.differences == ()
    assert await _every_record(unmoved.connection) == before


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_applying_it_writes_once_and_keeps_every_record_of_today(unmoved: _Unmoved) -> None:
    world = await unmoved.world()
    migration = unmoved.accounts.permission_migration
    before = await migration.legacy()

    report = await migration.apply()
    stored = await migration.stored_state()
    events = await _group_events(unmoved.connection)
    again = await migration.apply()

    _, differences = await migration.compare(stored)
    assert differences == ()
    assert again == report
    assert await migration.stored_state() == stored
    assert await _group_events(unmoved.connection) == events
    after = await migration.legacy()
    assert after.memberships == before.memberships
    assert after.curator_assignments == before.curator_assignments
    assert after.group_grants == before.group_grants
    assert after.group_curations == before.group_curations
    assert after.rules == before.rules
    assert after.users == before.users
    assert set(before.groups) <= set(after.groups)
    assert set(before.group_members) <= set(after.group_members)
    administrators = stored.system_group(SystemGroup.ADMINISTRATORS)
    assert administrators is not None
    assert world.administrator.id in stored.members[administrators]
    curators = stored.system_group(SystemGroup.CURATORS, world.register.id)
    assert curators is not None
    assert stored.members[curators] == {world.administrator.id}
    assert _members_recorded(events) == _members_of(stored)


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_release_roles_not_closed_upwards_keep_todays_releasers_in_a_group(
    unmoved: _Unmoved,
) -> None:
    world = await unmoved.world()
    await release_only_by_readers(
        unmoved.accounts, unmoved.records, world, unmoved.clock.now(), unmoved.first_start
    )

    dry_run = await unmoved.accounts.permission_migration.dry_run()

    assert dry_run.differences == ()
    assert dry_run.report.release_snapshots == (world.letters.id,)


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_the_servers_start_moves_an_installation_once(unmoved: _Unmoved) -> None:
    await unmoved.world()

    await unmoved.accounts.ensure_storage_ready()

    migration = unmoved.accounts.permission_migration
    assert await unmoved.records.permission_migrations.applied_at(MIGRATION_NAME) is not None
    _, differences = await migration.compare(await migration.stored_state())
    assert differences == ()


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_a_move_that_would_change_someones_access_writes_nothing(
    unmoved: _Unmoved, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Failing closed: the server refuses to start rather than change anyone's access."""
    world = await unmoved.world()

    async def one_difference(
        self: PermissionMigration, state: PermissionState
    ) -> tuple[int, tuple[DecisionDifference, ...]]:
        del self, state
        difference = DecisionDifference(
            user_id=world.people[0].id,
            action=Action.PROPOSE_CHANGE,
            project_id=world.register.id,
            item_kind=None,
            today=True,
            migrated=False,
        )
        return 1, (difference,)

    monkeypatch.setattr(PermissionMigration, "compare", one_difference)

    with pytest.raises(DmwError):
        await unmoved.accounts.permission_migration.apply()

    assert await unmoved.records.permission_migrations.applied_at(MIGRATION_NAME) is None
    assert await unmoved.records.group_permissions.list_all() == []
    assert await _group_events(unmoved.connection) == []


async def _every_record(connection: DatabaseConnection) -> dict[str, list[Document]]:
    return {
        name: await connection.document_collection(name).find_many(
            {}, sort=(("_id", SortDirection.ASCENDING),), limit=None
        )
        for name in ACCOUNTS_COLLECTION_NAMES
    }


async def _group_events(connection: DatabaseConnection) -> list[Document]:
    return await connection.document_collection(PERMISSION_EVENTS_COLLECTION_NAME).find_many(
        {"change": {"$in": sorted(GROUP_SET_CHANGES)}},
        sort=(("_id", SortDirection.ASCENDING),),
        limit=None,
    )


def _members_recorded(events: list[Document]) -> set[tuple[str, str]]:
    return {
        (str(event["group_id"]), str(event["user_id"]))
        for event in events
        if event["change"] == "group_member_added"
    }


def _members_of(state: PermissionState) -> set[tuple[str, str]]:
    return {
        (str(group_id.value), str(user_id.value))
        for group_id, people in state.members.items()
        for user_id in people
    }
