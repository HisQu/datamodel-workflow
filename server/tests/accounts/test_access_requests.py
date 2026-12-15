"""Requests for access through module A's services, on a clock the test moves (accounts.md
GS-8, "As built (slice 3, server)"): a request waits 30 days, granting one tells other modules
whose access changed, a purge removes a project's requests, and the switch reads as on in
records from before it. Fictional people only; a disposable database."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest
from pymongo import MongoClient

from dmw.accounts import (
    AccessRequestState,
    Grant,
    Permission,
    ProjectRole,
    RequestReason,
    SystemGroup,
    build_accounts_module,
)
from dmw.accounts.persistence.permission_events import PERMISSION_EVENTS_COLLECTION_NAME
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.events import EventBus
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.permission_groups.test_access_events import heard as heard  # noqa: PLC0414 - pytest fixture
from tests.accounts.support import (
    TEST_CURATABLE_ITEM_KINDS,
    create_project,
    invite_and_accept,
    principal_of,
    project_group,
    set_up_administrator,
)
from tests.mongo_databases import disposable_mongo_url
from tests.support import ROOMY_DATA_VOLUME

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule, Principal
    from dmw.kernel.config import DmwSettings
    from dmw.kernel.ids import ProjectId
    from tests.accounts.permission_groups.test_access_events import _Heard
    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

PROPOSE = Grant(Permission.PROPOSE)
REASON = RequestReason("Fictional: I transcribe the register.")


async def _ask(accounts: AccountsModule, asker: Principal, project_id: ProjectId) -> None:
    await accounts.access_requests.ask(asker, project_id, PROPOSE, REASON)


async def test_a_request_waits_thirty_days_and_then_may_be_asked_again(
    accounts: AccountsModule, clock: ControlledClock
) -> None:
    """GS-8: a request waits 30 days (built provisionally); then it reads expired, nobody is
    asked to decide it, and the person may ask again."""
    ada = await set_up_administrator(accounts)
    project = await create_project(accounts, ada, "Fictional register")
    bo = principal_of(
        await invite_and_accept(
            accounts, ada, "bo.reader", project=project, role=ProjectRole.READER
        )
    )
    await _ask(accounts, bo, project.id)

    clock.advance(timedelta(days=29))
    with pytest.raises(DmwError) as still_waiting:
        await _ask(accounts, bo, project.id)
    clock.advance(timedelta(days=1))
    (expired,) = await accounts.access_requests.own(bo)
    to_decide = await accounts.access_requests.decidable(principal_of(ada), project.id)
    await _ask(accounts, bo, project.id)

    assert still_waiting.value.code is ErrorCode.RESOURCE_ALREADY_EXISTS
    assert expired.observed_state(clock.now()) is AccessRequestState.EXPIRED
    assert to_decide == []
    newest, older = await accounts.access_requests.own(bo)
    assert newest.observed_state(clock.now()) is AccessRequestState.PENDING
    assert older.stored_state is AccessRequestState.EXPIRED, "stored when asked again"


async def test_granting_a_request_tells_other_modules_whose_access_changed(heard: _Heard) -> None:
    """GS-8: granting goes through adding a member, so module A says who and where (SOT-01c)."""
    accounts = heard.accounts
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional register")
    bo = await invite_and_accept(
        accounts, ada, "bo.reader", project=project, role=ProjectRole.READER
    )
    request = await accounts.access_requests.ask(principal_of(bo), project.id, PROPOSE, REASON)
    contributors = await project_group(accounts, ada, project.id, SystemGroup.CONTRIBUTORS)
    heard.events.clear()

    granted = await accounts.access_requests.grant(admin, request.id, contributors)

    assert granted.stored_state is AccessRequestState.GRANTED
    assert granted.granted_through == contributors
    assert [(event.user_ids, event.project_ids) for event in heard.events] == [
        (frozenset({bo.id}), frozenset({project.id}))
    ]


async def test_a_purge_removes_the_projects_requests(
    accounts: AccountsModule, clock: ControlledClock
) -> None:
    """GS-8: a purge removes a project's requests; another project's stay."""
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    gone = await create_project(accounts, ada, "Fictional drafts")
    kept = await create_project(accounts, ada, "Fictional register")
    bo = await invite_and_accept(accounts, ada, "bo.reader", project=gone, role=ProjectRole.READER)
    await accounts.group_members.add_member(
        admin, await project_group(accounts, ada, kept.id, SystemGroup.READERS), bo.id
    )
    for project in (gone, kept):
        await _ask(accounts, principal_of(bo), project.id)
    lifecycle = accounts.project_lifecycle
    lifecycle.attach_purgers([])

    await lifecycle.delete(admin, gone.id, typed_name="Fictional drafts")
    clock.advance(timedelta(days=31))
    await lifecycle.purge(admin, gone.id, typed_name="Fictional drafts")

    remaining = await accounts.access_requests.own(principal_of(bo))
    assert [request.project_id for request in remaining] == [kept.id]


async def test_installation_settings_from_before_the_switch_read_as_on(
    accounts: AccountsModule, mongo_accounts_settings: DmwSettings, clock: ControlledClock
) -> None:
    """GS-8, PV3-5: `access_requests` is on in records made before the setting existed."""
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    current = (await accounts.installation_settings.history(admin, limit=1))[-1].settings
    await accounts.installation_settings.change(
        admin, replace(current, access_requests=False), reason="Fictional: off for a while."
    )
    database = mongo_accounts_settings.mongo.database_name
    with MongoClient[dict[str, object]](disposable_mongo_url()) as client:
        client[database][PERMISSION_EVENTS_COLLECTION_NAME].update_many(
            {"change": "installation_settings_changed"},
            {"$unset": {"settings.access_requests": ""}},
        )

    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        started = build_accounts_module(
            connection,
            mongo_accounts_settings.accounts,
            connector_hub=mongo_accounts_settings.threads.connector_hub,
            clock=clock,
            events=EventBus(),
            curatable_item_kinds=TEST_CURATABLE_ITEM_KINDS,
            data_volume=ROOMY_DATA_VOLUME,
        )
        await started.ensure_storage_ready()
        records = await started.installation_settings.history(admin, limit=10)

    assert [record.settings.access_requests for record in records] == [True] * len(records)
