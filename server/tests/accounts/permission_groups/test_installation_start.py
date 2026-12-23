"""An installation's start and groups as permission sets (permissions revision 3, R3-2 and R3-6;
accepted by Johannes on 1 Nov 2026).

A first start gives the installation its Administrators, pinned on top with every installation
permission, and Everyone, pinned last, and records the move. 7957a4150 moved every installation
that started it, after proving that nobody's access changed; later releases no longer carry that
mapping. So a database from before the move that never moved is refused at start, writing
nothing, with the release to start on it once first (a required upgrade stop, as GitLab's).
Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts import (
    AccountRole,
    AccountState,
    DisplayName,
    Project,
    ProjectName,
    User,
    build_accounts_module,
)
from dmw.accounts.domain.installation_groups import MIGRATION_NAME
from dmw.accounts.domain.permission_sets import (
    INSTALLATION_PERMISSIONS,
    Permission,
    SystemGroup,
    grants_of,
)
from dmw.accounts.persistence.permission_groups import PERMISSION_MIGRATIONS_COLLECTION_NAME
from dmw.accounts.persistence.storage import ACCOUNTS_COLLECTION_NAMES, MongoAccountRecords
from dmw.accounts.services.permission_reader import PermissionReader
from dmw.kernel.errors import DmwError
from dmw.kernel.events import EventBus
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.persistence.documents import SortDirection
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.support import (
    PROJECT_CREATION_OFF,
    TEST_CURATABLE_ITEM_KINDS,
    accounts_test_settings,
    email,
)
from tests.support import ROOMY_DATA_VOLUME

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.accounts import AccountsModule
    from dmw.kernel.config import DmwSettings
    from dmw.kernel.persistence.documents import Document
    from dmw.kernel.persistence.ports import DatabaseConnection
    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.mark.parametrize(
    ("configuration", "everyone_creates_projects"), [("", True), (PROJECT_CREATION_OFF, False)]
)
async def test_a_first_start_makes_the_installations_administrators_and_everyone(
    tmp_path: Path,
    test_database_name: str,
    clock: ControlledClock,
    configuration: str,
    everyone_creates_projects: bool,  # noqa: FBT001 - a parameter of the case
) -> None:
    """R3-2: Administrators, pinned on top, hold every installation permission; Everyone, pinned
    last, holds "Create projects" where the configuration lets members create projects (J-1)."""
    settings = accounts_test_settings(
        tmp_path, database_name=test_database_name, extra_configuration=configuration
    )
    async with open_mongo_database_connection(settings.mongo) as connection:
        await _module(connection, settings, clock).ensure_storage_ready()
        state = await PermissionReader(MongoAccountRecords(connection)).whole()
        moved = await MongoAccountRecords(connection).permission_migrations.applied_at(
            MIGRATION_NAME
        )

    administrators = state.system_group(SystemGroup.ADMINISTRATORS)
    everyone = state.system_group(SystemGroup.EVERYONE)
    assert administrators is not None
    assert everyone is not None
    assert state.orders[None].group_ids == (administrators, everyone)
    assert state.own_grants(administrators) == grants_of(*INSTALLATION_PERMISSIONS)
    assert state.own_grants(everyone) == (
        grants_of(Permission.CREATE_PROJECTS) if everyone_creates_projects else frozenset()
    )
    assert moved == clock.now()


async def test_a_first_start_stopped_part_way_is_finished_by_the_next(
    mongo_accounts_settings: DmwSettings, clock: ControlledClock
) -> None:
    """A start that made the installation's groups but stopped before recording the move is no
    database from before: the next start finishes it, and makes nothing twice."""
    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        await _module(connection, mongo_accounts_settings, clock).ensure_storage_ready()
        made = await _every_record(connection)
        await connection.document_collection(PERMISSION_MIGRATIONS_COLLECTION_NAME).delete_one(
            {"_id": MIGRATION_NAME}
        )

        await _module(connection, mongo_accounts_settings, clock).ensure_storage_ready()

        assert await _every_record(connection) == made


async def test_a_database_from_before_that_never_moved_is_refused_at_start(
    mongo_accounts_settings: DmwSettings, clock: ControlledClock
) -> None:
    """Fail closed: a person's account and a project stored by a release before the move, and no
    move recorded. The start refuses before it writes anything, and names the release whose start
    moves such a database (7957a4150)."""
    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        records = MongoAccountRecords(connection)
        administrator = User(
            id=UserId.generate(),
            email=email("ada.admin"),
            display_name=DisplayName("Ada Admin"),
            account_role=AccountRole.ADMINISTRATOR,
            state=AccountState.ACTIVE,
            created_at=clock.now(),
            email_verified=True,
        )
        await records.users.insert(administrator, None, first_administrator=True)
        await records.projects.insert(
            Project(
                id=ProjectId.generate(),
                name=ProjectName("Fictional register"),
                created_by=administrator.id,
                created_at=clock.now(),
            )
        )
        before = await _every_record(connection)

        with pytest.raises(DmwError) as refused:
            await _module(connection, mongo_accounts_settings, clock).ensure_storage_ready()

        assert "7957a4150" in refused.value.message
        assert await _every_record(connection) == before


def _module(
    connection: DatabaseConnection, settings: DmwSettings, clock: ControlledClock
) -> AccountsModule:
    return build_accounts_module(
        connection,
        settings.accounts,
        connector_hub=settings.threads.connector_hub,
        clock=clock,
        events=EventBus(),
        curatable_item_kinds=TEST_CURATABLE_ITEM_KINDS,
        data_volume=ROOMY_DATA_VOLUME,
    )


async def _every_record(connection: DatabaseConnection) -> dict[str, list[Document]]:
    return {
        name: await connection.document_collection(name).find_many(
            {}, sort=(("_id", SortDirection.ASCENDING),), limit=None
        )
        for name in ACCOUNTS_COLLECTION_NAMES
    }
