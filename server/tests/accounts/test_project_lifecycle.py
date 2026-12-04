"""Deleting, restoring and purging a project (F121): who may, what a deleted project still
grants (nothing), the restore period, the purge's modules, and the history. Fictional data
only."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Final

import pytest

from dmw.accounts import (
    Action,
    PermissionChange,
    ProjectResource,
    ProjectRole,
    ProjectState,
    TokenScope,
)
from dmw.accounts.domain.project_lifecycle import ProjectEvent
from dmw.accounts.persistence.groups import GROUPS_COLLECTION_NAME
from dmw.accounts.persistence.permission_events import PERMISSION_EVENTS_COLLECTION_NAME
from dmw.accounts.persistence.permission_groups import GROUP_PERMISSIONS_COLLECTION_NAME
from dmw.accounts.persistence.projects import (
    MEMBERSHIPS_COLLECTION_NAME,
    PROJECTS_COLLECTION_NAME,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.persistence.documents import SortDirection
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.support import (
    create_project,
    invite_and_accept,
    principal_of,
    set_up_administrator,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable

    from dmw.accounts import AccountsModule, Principal
    from dmw.kernel.config import DmwSettings
    from dmw.kernel.ids import ProjectId
    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

NAME: Final = "Fictional Letters"


async def _refused(attempt: Awaitable[object]) -> ErrorCode:
    with pytest.raises(DmwError) as raised:
        await attempt
    return raised.value.code


async def _lifecycle_history(
    accounts: AccountsModule, administrator: Principal, project_id: ProjectId
) -> list[tuple[PermissionChange, str | None]]:
    lifecycle = {
        PermissionChange.PROJECT_DELETED,
        PermissionChange.PROJECT_RESTORED,
        PermissionChange.PROJECT_PURGED,
    }
    events = await accounts.permission_history.history(administrator, project_id, limit=50)
    return [
        (event.change, None if event.actor is None else str(event.actor))
        for event in events
        if event.change in lifecycle
    ]


async def test_project_administrators_delete_and_administrators_restore(
    accounts: AccountsModule, clock: ControlledClock
) -> None:
    """Johannes, 29 Oct: "for admins" "(and owners of the project)"; the name typed once
    more; out of every list and closed to everyone until an administrator restores it."""
    administrator = await set_up_administrator(accounts)
    admin = principal_of(administrator)
    project = await create_project(accounts, administrator, NAME)
    owner = principal_of(
        await invite_and_accept(
            accounts,
            administrator,
            "ola.owner",
            project=project,
            role=ProjectRole.PROJECT_ADMINISTRATOR,
        )
    )
    contributor = principal_of(
        await invite_and_accept(accounts, administrator, "cleo.contributor", project=project)
    )
    lifecycle = accounts.project_lifecycle
    resource = ProjectResource(project.id)

    assert Action.DELETE_PROJECT in await accounts.access.permitted_actions(admin, resource)
    assert Action.DELETE_PROJECT in await accounts.access.permitted_actions(owner, resource)
    assert Action.DELETE_PROJECT not in await accounts.access.permitted_actions(
        contributor, resource
    )
    assert (
        await _refused(lifecycle.delete(contributor, project.id, typed_name=NAME))
        is ErrorCode.PERMISSION_DENIED
    )
    assert (
        await _refused(lifecycle.delete(owner, project.id, typed_name="fictional letters"))
        is ErrorCode.INVALID_VALUE
    )

    # A tool's token, issued before the deletion, as module C issues one per turn.
    issued = await accounts.scoped_tokens.issue(
        user_id=contributor.user_id,
        project_id=project.id,
        scope=TokenScope(kind="tool_output_upload", attributes={"turn_id": "fictional"}),
        lifetime=timedelta(hours=1),
    )
    deleted = await lifecycle.delete(owner, project.id, typed_name=NAME)
    assert deleted.state is ProjectState.DELETED
    assert deleted.deletion is not None
    assert deleted.deletion.deleted_by == owner.user_id
    assert deleted.deletion.purgeable_from == clock.now() + timedelta(days=30)
    assert (
        await _refused(accounts.scoped_tokens.authenticate(issued.token))
        is ErrorCode.AUTHENTICATION_REQUIRED
    )

    for person in (admin, owner, contributor):
        assert project.id not in [
            shown.id for shown in await accounts.projects.list_visible(person)
        ]
        assert await accounts.access.permitted_actions(person, resource) == frozenset()
        assert (
            await _refused(accounts.projects.get(person, project.id))
            is ErrorCode.RESOURCE_NOT_FOUND
        )
    assert (
        await _refused(lifecycle.delete(admin, project.id, typed_name=NAME))
        is ErrorCode.RESOURCE_NOT_FOUND
    )
    # Restoring is the administrators' alone; the project's own administrators no longer see it.
    assert await _refused(lifecycle.deleted_projects(owner)) is ErrorCode.PERMISSION_DENIED
    assert await _refused(lifecycle.restore(owner, project.id)) is ErrorCode.PERMISSION_DENIED
    assert [listed.id for listed in await lifecycle.deleted_projects(admin)] == [project.id]

    restored = await lifecycle.restore(admin, project.id)
    assert (restored.state, restored.deletion) == (ProjectState.ACTIVE, None)
    # The record keeps each move with who did it, whatever the history's second write does.
    assert [(move.event, move.actor) for move in restored.transitions] == [
        (ProjectEvent.DELETE, owner.user_id),
        (ProjectEvent.RESTORE, admin.user_id),
    ]
    assert (await accounts.scoped_tokens.authenticate(issued.token)).project_id == project.id
    assert await lifecycle.deleted_projects(admin) == []
    assert await accounts.access.can(contributor, Action.PROPOSE_CHANGE, resource)
    assert project.id in [shown.id for shown in await accounts.projects.list_visible(contributor)]
    assert (
        await _refused(lifecycle.restore(admin, project.id)) is ErrorCode.ILLEGAL_STATE_TRANSITION
    )
    assert await _lifecycle_history(accounts, admin, project.id) == [
        (PermissionChange.PROJECT_DELETED, str(owner.user_id)),
        (PermissionChange.PROJECT_RESTORED, str(admin.user_id)),
    ]


async def test_the_installations_own_project_is_never_deleted(accounts: AccountsModule) -> None:
    """F121, F62: the DMW core offers no deletion, not even to the installation."""
    administrator = await set_up_administrator(accounts)
    admin = principal_of(administrator)
    installation = await accounts.installation.principal()
    core = await accounts.installation.own_dmw_project(None)
    resource = ProjectResource(core)

    assert not await accounts.access.can(admin, Action.DELETE_PROJECT, resource)
    assert not await accounts.access.can(installation, Action.DELETE_PROJECT, resource)
    assert await accounts.access.can(installation, Action.PROPOSE_CHANGE, resource)
    assert (
        await _refused(accounts.project_lifecycle.delete(admin, core, typed_name="DMW"))
        is ErrorCode.PERMISSION_DENIED
    )


async def test_a_purge_refuses_up_front_while_some_data_has_no_purger(
    accounts: AccountsModule, clock: ControlledClock
) -> None:
    """No project counts as purged while a module's data of it would stay."""
    administrator = await set_up_administrator(accounts)
    admin = principal_of(administrator)
    project = await create_project(accounts, administrator, NAME)
    lifecycle = accounts.project_lifecycle
    lifecycle.attach_purgers([], unpurged=["Threads"])
    await lifecycle.delete(admin, project.id, typed_name=NAME)
    clock.advance(timedelta(days=30))

    assert not lifecycle.purge_available
    assert (
        await _refused(lifecycle.purge(admin, project.id, typed_name=NAME))
        is ErrorCode.PROJECT_PURGE_UNAVAILABLE
    )
    [still] = await lifecycle.deleted_projects(admin)
    assert still.state is ProjectState.DELETED
    assert (await lifecycle.restore(admin, project.id)).state is ProjectState.ACTIVE


class _RecordingPurger:
    """A module's purger that fails once, as a purge cut off by a crash would."""

    purged_data = "fictional module data"

    def __init__(self) -> None:
        self.calls: list[ProjectId] = []

    async def purge_project(self, project_id: ProjectId) -> None:
        self.calls.append(project_id)
        if len(self.calls) == 1:
            raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "Fictional outage.")


async def test_a_purge_waits_for_the_restore_period_and_can_be_finished_after_a_cut(
    accounts: AccountsModule, clock: ControlledClock, mongo_accounts_settings: DmwSettings
) -> None:
    administrator = await set_up_administrator(accounts)
    admin = principal_of(administrator)
    installation = accounts.installation_settings
    settings = (await installation.history(admin, limit=1))[-1].settings
    assert settings.deleted_project_restore_days == 30
    assert (
        await _refused(
            installation.change(
                admin, replace(settings, deleted_project_restore_days=0), reason="At once."
            )
        )
        is ErrorCode.INVALID_VALUE
    )
    await installation.change(
        admin, replace(settings, deleted_project_restore_days=7), reason="A week is enough."
    )
    project = await create_project(accounts, administrator, NAME)
    member = await invite_and_accept(accounts, administrator, "lea.reader", project=project)
    purger = _RecordingPurger()
    lifecycle = accounts.project_lifecycle
    lifecycle.attach_purgers([purger])

    await lifecycle.delete(admin, project.id, typed_name=NAME)
    # A later change of the period moves no date already shown.
    await installation.change(
        admin, replace(settings, deleted_project_restore_days=90), reason="Back to safe."
    )
    assert (
        await _refused(lifecycle.purge(admin, project.id, typed_name=NAME))
        is ErrorCode.PROJECT_RESTORE_PERIOD_RUNNING
    )
    clock.advance(timedelta(days=7))
    assert (
        await _refused(lifecycle.purge(principal_of(member), project.id, typed_name=NAME))
        is ErrorCode.PERMISSION_DENIED
    )
    assert (
        await _refused(lifecycle.purge(admin, project.id, typed_name="Letters"))
        is ErrorCode.INVALID_VALUE
    )
    assert (
        await _refused(lifecycle.purge(admin, project.id, typed_name=NAME))
        is ErrorCode.DEPENDENCY_UNAVAILABLE
    )
    [cut] = await lifecycle.deleted_projects(admin)
    assert cut.state is ProjectState.PURGING
    assert (
        await _refused(lifecycle.restore(admin, project.id)) is ErrorCode.ILLEGAL_STATE_TRANSITION
    )

    purged = await lifecycle.purge(admin, project.id, typed_name=NAME)
    assert purger.calls == [project.id, project.id]
    assert purged.state is ProjectState.PURGED
    assert purged.deletion is not None
    assert (purged.deletion.purged_by, purged.deletion.purged_at) == (admin.user_id, clock.now())
    assert [listed.state for listed in await lifecycle.deleted_projects(admin)] == [
        ProjectState.PURGED
    ]
    # A's own records of the project are gone, its groups first; its record and history stay.
    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        for name in (
            GROUPS_COLLECTION_NAME,
            GROUP_PERMISSIONS_COLLECTION_NAME,
            MEMBERSHIPS_COLLECTION_NAME,
        ):
            records = connection.document_collection(name)
            assert await records.count({"project_id": project.id.value}) == 0, name
        events = connection.document_collection(PERMISSION_EVENTS_COLLECTION_NAME)
        lifecycle_events = await events.find_many(
            {"project_id": project.id.value, "change": {"$regex": "^project_(deleted|purged)$"}},
            sort=(("_id", SortDirection.ASCENDING),),
            limit=None,
        )
        assert [(event["change"], event["actor"]) for event in lifecycle_events] == [
            ("project_deleted", admin.user_id.value),
            ("project_purged", admin.user_id.value),
        ]
    assert (
        await _refused(lifecycle.purge(admin, project.id, typed_name=NAME))
        is ErrorCode.ILLEGAL_STATE_TRANSITION
    )


async def test_a_lifecycle_line_the_history_missed_is_written_from_the_record(
    accounts: AccountsModule, mongo_accounts_settings: DmwSettings
) -> None:
    """The move is kept on the project's record in the same write; a history line that
    failed to write after it comes back at the next start, once. The controlled clock
    stands still, so both deletions have the same stored time and the same person."""
    administrator = await set_up_administrator(accounts)
    admin = principal_of(administrator)
    project = await create_project(accounts, administrator, NAME)
    lifecycle = accounts.project_lifecycle
    await lifecycle.delete(admin, project.id, typed_name=NAME)
    await lifecycle.restore(admin, project.id)
    await lifecycle.delete(admin, project.id, typed_name=NAME)
    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        events = connection.document_collection(PERMISSION_EVENTS_COLLECTION_NAME)
        assert await events.delete_one(
            {"project_id": project.id.value, "change": "project_deleted"}
        )

    history = accounts.permission_history
    assert await history.reconcile_project_lifecycles() == 1
    assert await history.reconcile_project_lifecycles() == 0
    await lifecycle.restore(admin, project.id)
    assert [change for change, _ in await _lifecycle_history(accounts, admin, project.id)] == [
        PermissionChange.PROJECT_RESTORED,
        PermissionChange.PROJECT_DELETED,
        PermissionChange.PROJECT_DELETED,
        PermissionChange.PROJECT_RESTORED,
    ]


async def test_records_from_before_deleting_existed_read_as_active_and_can_be_deleted(
    accounts: AccountsModule, mongo_accounts_settings: DmwSettings
) -> None:
    """The live database is never reset: a project stored without a state is active, and
    an installation settings record without the restore period has the default."""
    administrator = await set_up_administrator(accounts)
    admin = principal_of(administrator)
    project = await create_project(accounts, administrator, NAME)
    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        projects = connection.document_collection(PROJECTS_COLLECTION_NAME)
        assert await projects.update_one(
            {"_id": project.id.value}, {"$unset": {"state": "", "deletion": ""}}
        )
        events = connection.document_collection(PERMISSION_EVENTS_COLLECTION_NAME)
        assert await events.update_many(
            {"change": "installation_settings_changed"},
            {"$unset": {"settings.deleted_project_restore_days": ""}},
        )

    assert [shown.id for shown in await accounts.projects.list_visible(admin)] == [project.id]
    assert (await accounts.projects.get(admin, project.id)).project.state is ProjectState.ACTIVE
    settings = (await accounts.installation_settings.history(admin, limit=1))[-1].settings
    assert settings.deleted_project_restore_days == 30
    deleted = await accounts.project_lifecycle.delete(admin, project.id, typed_name=NAME)
    assert deleted.state is ProjectState.DELETED
