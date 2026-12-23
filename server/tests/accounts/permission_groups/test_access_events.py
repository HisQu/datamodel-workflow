"""Module A tells other modules when someone's access in a project may have changed
(SOT-01c): after a write, with who, where and when, so module C can ask the permission check
again and end the turns of whoever may no longer work there. Fictional people only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from dmw.accounts import build_accounts_module
from dmw.accounts.domain.permission_sets import SystemGroup
from dmw.kernel.events import EventBus, ProjectAccessChanged
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.support import (
    TEST_CURATABLE_ITEM_KINDS,
    create_project,
    invite_and_accept,
    principal_of,
    set_up_administrator,
)
from tests.support import ROOMY_DATA_VOLUME

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from dmw.accounts import AccountsModule
    from dmw.kernel.config import DmwSettings
    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


class _Heard:
    def __init__(self, accounts: AccountsModule, events: list[ProjectAccessChanged]) -> None:
        self.accounts = accounts
        self.events = events


@pytest_asyncio.fixture
async def heard(
    mongo_accounts_settings: DmwSettings, clock: ControlledClock
) -> AsyncIterator[_Heard]:
    bus = EventBus()
    events: list[ProjectAccessChanged] = []

    async def record(event: ProjectAccessChanged) -> None:
        events.append(event)

    bus.subscribe(ProjectAccessChanged, record)
    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        accounts = build_accounts_module(
            connection,
            mongo_accounts_settings.accounts,
            connector_hub=mongo_accounts_settings.threads.connector_hub,
            clock=clock,
            events=bus,
            curatable_item_kinds=TEST_CURATABLE_ITEM_KINDS,
            data_volume=ROOMY_DATA_VOLUME,
        )
        await accounts.ensure_storage_ready()
        yield _Heard(accounts, events)


async def test_taking_someone_out_of_a_project_group_says_who_and_where(heard: _Heard) -> None:
    accounts = heard.accounts
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    pia = await invite_and_accept(accounts, ada, "pia.person", project=project)
    view = await accounts.access_lists.project_list(admin, project.id)
    contributors = next(
        g.group.id for g in view.access.groups if g.system is SystemGroup.CONTRIBUTORS
    )
    heard.events.clear()

    await accounts.group_members.remove_member(admin, contributors, pia.id)

    [event] = heard.events
    assert (event.user_ids, event.project_ids) == (frozenset({pia.id}), frozenset({project.id}))


async def test_disabling_an_account_ends_its_access_everywhere(heard: _Heard) -> None:
    accounts = heard.accounts
    ada = await set_up_administrator(accounts)
    pia = await invite_and_accept(accounts, ada, "pia.person")
    heard.events.clear()

    await accounts.users.disable(principal_of(ada), pia.id)

    [event] = heard.events
    assert (event.user_ids, event.project_ids) == (frozenset({pia.id}), None)


async def test_an_item_curators_change_says_who_and_where(heard: _Heard) -> None:
    from dmw.accounts.domain.projects import CurationScope  # noqa: PLC0415
    from dmw.kernel.ids import ItemId  # noqa: PLC0415

    accounts = heard.accounts
    ada = await set_up_administrator(accounts)
    project = await create_project(accounts, ada, "Fictional letters")
    dora = await invite_and_accept(accounts, ada, "dora.contributor", project=project)
    kind = min(TEST_CURATABLE_ITEM_KINDS, key=str)
    heard.events.clear()

    await accounts.curators.assign(
        principal_of(ada), project.id, dora.id, CurationScope(kind, ItemId.generate())
    )

    [event] = heard.events
    assert (event.user_ids, event.project_ids) == (frozenset({dora.id}), frozenset({project.id}))
