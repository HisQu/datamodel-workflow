"""Where requests one may grant wait (accounts.md GS-8; F133: "communicate clearly what things
are waiting for"; PRV-180): `waiting_scopes` counts, in every scope, exactly what `decidable`
lists there, names a project only to someone who may open it, and leaves out a project that
isn't active until it is restored (GS-6). Fictional people only; a disposable database."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import GroupName, ProjectRole, RequestReason
from dmw.accounts.domain.permission_sets import Grant, Permission
from tests.accounts.support import (
    TEST_CURATABLE_ITEM_KINDS,
    create_project,
    invite_and_accept,
    principal_of,
    set_up_administrator,
)

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule, Principal
    from dmw.kernel.ids import ProjectId
    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

REASON = RequestReason("Fictional: I transcribe the register.")
CURATE = Grant(Permission.CURATE, min(TEST_CURATABLE_ITEM_KINDS, key=str))


async def _counted(
    accounts: AccountsModule, person: Principal
) -> dict[ProjectId | None, tuple[str | None, int]]:
    scopes = await accounts.access_requests.waiting_scopes(person)
    return {scope.project_id: (scope.project_name, scope.waiting) for scope in scopes}


async def test_each_scope_counts_what_its_deciders_may_grant_and_names_only_open_projects(
    accounts: AccountsModule, clock: ControlledClock
) -> None:
    """For every person and every scope, the count is the length of `decidable` there, where the
    person may open the project, and the row carries the project's own name. Mia manages the
    installation's accounts and is in no group of the register: she may grant Bo's request
    through an included installation group, but no screen she may open lists it, so she gets
    no row. She may give what the group gives, as her own group holds it at the installation
    (`may_give`), and that group is not included in the register. Expired and own requests
    count nowhere."""
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    register = await create_project(accounts, ada, "Fictional register")
    chronicle = await create_project(accounts, ada, "Fictional chronicle")
    lea = await invite_and_accept(
        accounts, ada, "lea.lead", project=register, role=ProjectRole.PROJECT_ADMINISTRATOR
    )
    quinn = await invite_and_accept(
        accounts, ada, "quinn.lead", project=chronicle, role=ProjectRole.PROJECT_ADMINISTRATOR
    )
    bo = await invite_and_accept(
        accounts, ada, "bo.reader", project=register, role=ProjectRole.READER
    )
    olaf = await invite_and_accept(accounts, ada, "olaf.outside")
    mia = await invite_and_accept(accounts, ada, "mia.accounts")
    account_managers = await accounts.groups.create(
        admin,
        GroupName("Fictional account managers"),
        project_id=None,
        parent_id=None,
        grants=frozenset({Grant(Permission.MANAGE_ACCOUNTS), Grant(Permission.VIEW), CURATE}),
    )
    await accounts.group_members.add_member(admin, account_managers.id, mia.id)
    curators = await accounts.groups.create(
        admin,
        GroupName("Fictional curators"),
        project_id=None,
        parent_id=None,
        grants=frozenset({Grant(Permission.VIEW), CURATE}),
    )
    await accounts.group_lists.include(admin, register.id, curators.id, {}, reason=None)
    asks = accounts.access_requests.ask
    await asks(principal_of(bo), register.id, Grant(Permission.PROPOSE), REASON)
    clock.advance(timedelta(days=30))
    await asks(principal_of(bo), register.id, CURATE, REASON)
    await asks(principal_of(olaf), register.id, Grant(Permission.VIEW), REASON)
    await asks(principal_of(olaf), chronicle.id, Grant(Permission.VIEW), REASON)
    await asks(principal_of(olaf), None, Grant(Permission.MANAGE_ACCOUNTS), REASON)
    people = {"ada": ada, "lea": lea, "quinn": quinn, "bo": bo, "olaf": olaf, "mia": mia}
    names = {register.id: "Fictional register", chronicle.id: "Fictional chronicle"}

    for who, user in people.items():
        person = principal_of(user)
        counted = await _counted(accounts, person)
        listed = {project.id for project in await accounts.projects.list_visible(person)}
        for scope in (register.id, chronicle.id, None):
            decidable = len(await accounts.access_requests.decidable(person, scope))
            opens = scope is None or scope in listed
            expected = (names.get(scope) if scope else None, decidable)
            assert counted.get(scope) == (expected if decidable and opens else None), (who, scope)
        assert set(counted) - {None} <= listed, who

    assert await _counted(accounts, principal_of(lea)) == {register.id: (names[register.id], 2)}
    assert len(await accounts.access_requests.decidable(principal_of(mia), register.id)) == 1
    assert register.id not in await _counted(accounts, principal_of(mia)), "no View, no row"
    assert await _counted(accounts, principal_of(bo)) == {}, "one's own request waits for others"


async def test_a_deleted_projects_requests_wait_nowhere_until_it_is_restored(
    accounts: AccountsModule,
) -> None:
    """GS-6: a project that isn't active is a block, so its requests are in neither read; they
    stay stored (GS-8: only a purge removes them) and wait again once it is restored."""
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    drafts = await create_project(accounts, ada, "Fictional drafts")
    olaf = await invite_and_accept(accounts, ada, "olaf.outside")
    await accounts.access_requests.ask(
        principal_of(olaf), drafts.id, Grant(Permission.VIEW), REASON
    )
    lifecycle = accounts.project_lifecycle

    await lifecycle.delete(admin, drafts.id, typed_name="Fictional drafts")
    deleted = (
        await accounts.access_requests.waiting_scopes(admin),
        await accounts.access_requests.decidable(admin, drafts.id),
    )
    await lifecycle.restore(admin, drafts.id)
    restored = await _counted(accounts, admin)

    assert deleted == ([], [])
    assert restored == {drafts.id: ("Fictional drafts", 1)}
