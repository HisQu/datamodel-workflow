"""The lists of invitations (accounts.md, "List / revoke invitations | project or installation";
GS-7): which ones a project's and the installation's list hold, and which of them their reader may
revoke, which is what revoking itself answers. Fictional data only."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import (
    AccountRole,
    GroupName,
    InvitationState,
    InvitationTerms,
    InvitedMembership,
    ProjectRole,
    SystemGroup,
)
from dmw.accounts.domain.credentials import SecretToken, TokenPurpose
from dmw.accounts.domain.identifiers import InvitationId
from dmw.accounts.domain.invitations import Invitation
from dmw.accounts.persistence.storage import MongoAccountRecords
from dmw.api.routes.accounts.responses import ListedInvitationBody
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.support import (
    create_project,
    email,
    invite_and_accept,
    principal_of,
    project_group,
    set_up_administrator,
)

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.accounts import AccountsModule, GroupId, Principal, Project, User
    from dmw.kernel.config import DmwSettings
    from dmw.kernel.ids import ProjectId
    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def _invite(
    accounts: AccountsModule,
    inviter: User,
    local_part: str,
    *groups: GroupId,
    role: AccountRole = AccountRole.MEMBER,
) -> InvitationId:
    terms = InvitationTerms(email=email(local_part), account_role=role, groups=frozenset(groups))
    return (await accounts.invitations.invite(principal_of(inviter), terms)).invitation.id


async def _listed(
    accounts: AccountsModule, reader: Principal, project_id: ProjectId | None
) -> dict[str, bool]:
    """Each listed invitation by the part of its address before the @: may its reader revoke it."""
    rows = await accounts.invitations.list_invitations(reader, project_id)
    return {str(row.offer.invitation.email).split("@")[0]: row.revocable for row in rows}


async def _lead_of(accounts: AccountsModule, administrator: User, project: Project) -> Principal:
    """Someone who manages the project's people and no accounts."""
    lead = await invite_and_accept(
        accounts, administrator, "hal.lead", project=project, role=ProjectRole.PROJECT_ADMINISTRATOR
    )
    return principal_of(lead)


async def _refused(
    accounts: AccountsModule, reader: Principal, invitation: InvitationId
) -> ErrorCode:
    with pytest.raises(DmwError) as refused:
        await accounts.invitations.revoke(reader, invitation)
    return refused.value.code


async def test_a_projects_list_holds_its_open_invitations_and_which_its_reader_may_revoke(
    accounts: AccountsModule, clock: ControlledClock, mongo_accounts_settings: DmwSettings
) -> None:
    """Whoever manages a project's people sees the invitations still open into it, never a
    finished one, one into another project or one into none. One that also carries an
    installation group or makes an administrator needs managing accounts to revoke (GS-7); one
    stored before invitations carried groups, with its role, does not."""
    administrator = await set_up_administrator(accounts)
    project = await create_project(accounts, administrator, "Fictional diaries")
    other = await create_project(accounts, administrator, "Fictional ledgers")
    lead = await _lead_of(accounts, administrator, project)
    contributor = await invite_and_accept(accounts, administrator, "cem.member", project=project)
    readers = await project_group(accounts, administrator, project.id, SystemGroup.READERS)
    elsewhere = await project_group(accounts, administrator, other.id, SystemGroup.READERS)
    staff = await accounts.groups.create(
        principal_of(administrator),
        GroupName("Fictional staff"),
        project_id=None,
        parent_id=None,
        grants=frozenset(),
    )

    await _invite(accounts, administrator, "too.late", readers)
    clock.advance(timedelta(hours=accounts.settings.invitation_lifetime_hours))
    await accounts.invitations.revoke(
        lead, await _invite(accounts, administrator, "called.off", readers)
    )
    await _invite(accounts, administrator, "into.another", elsewhere)
    await _invite(accounts, administrator, "into.none")
    opened = await _invite(accounts, administrator, "ida.open", readers)
    with_staff = await _invite(accounts, administrator, "sam.staff", readers, staff.id)
    chief = await _invite(
        accounts, administrator, "ada.chief", readers, role=AccountRole.ADMINISTRATOR
    )
    legacy = await _store_legacy(mongo_accounts_settings, administrator, project, clock.now())

    assert await _listed(accounts, lead, project.id) == {
        "ida.open": True,
        "old.reader": True,
        "sam.staff": False,
        "ada.chief": False,
    }
    for not_theirs in (with_staff, chief):
        assert await _refused(accounts, lead, not_theirs) is ErrorCode.PERMISSION_DENIED
    for theirs in (opened, legacy):
        await accounts.invitations.revoke(lead, theirs)
    assert set(await _listed(accounts, lead, project.id)) == {"sam.staff", "ada.chief"}
    for reader, project_id in (
        (principal_of(contributor), project.id),
        (lead, other.id),
        (lead, None),
    ):
        with pytest.raises(DmwError) as hidden:
            await accounts.invitations.list_invitations(reader, project_id)
        assert hidden.value.code is ErrorCode.PERMISSION_DENIED

    everything = await _listed(accounts, principal_of(administrator), None)
    assert len(everything) == 10, "the installation's list keeps every invitation in any state"
    assert {name for name, revocable in everything.items() if revocable} == {
        "into.another",
        "into.none",
        "sam.staff",
        "ada.chief",
    }


async def _store_legacy(
    settings: DmwSettings, administrator: User, project: Project, now: datetime
) -> InvitationId:
    """An invitation from before invitations carried groups: a project and a role."""
    stored = Invitation(
        id=InvitationId.generate(),
        email=email("old.reader"),
        account_role=AccountRole.MEMBER,
        membership=InvitedMembership(project.id, ProjectRole.READER),
        group_ids=frozenset(),
        approves_account=False,
        stored_state=InvitationState.PENDING,
        invited_by=administrator.id,
        invited_at=now,
        expires_at=now + timedelta(days=7),
        finished_at=None,
        accepted_user_id=None,
    )
    async with open_mongo_database_connection(settings.mongo) as connection:
        token = SecretToken.issue(TokenPurpose.INVITATION)
        assert await MongoAccountRecords(connection).invitations.insert(stored, token.digest())
    return stored.id


async def test_the_installations_list_outlives_a_deleted_project_with_an_open_invitation(
    accounts: AccountsModule,
) -> None:
    """Deleting keeps a project's invitations until it is purged (F121). Administration reads
    the others meanwhile, and the project's own shows as not revocable, as revoking answers."""
    administrator = await set_up_administrator(accounts)
    admin = principal_of(administrator)
    project = await create_project(accounts, administrator, "Fictional diaries")
    readers = await project_group(accounts, administrator, project.id, SystemGroup.READERS)
    kept = await _invite(accounts, administrator, "ida.open", readers)
    await _invite(accounts, administrator, "into.none")

    await accounts.project_lifecycle.delete(admin, project.id, typed_name="Fictional diaries")
    assert await _listed(accounts, admin, None) == {"ida.open": False, "into.none": True}
    assert await _refused(accounts, admin, kept) is ErrorCode.RESOURCE_NOT_FOUND

    await accounts.project_lifecycle.restore(admin, project.id)
    assert await _listed(accounts, admin, None) == {"ida.open": True, "into.none": True}
    await accounts.invitations.revoke(admin, kept)


async def test_a_list_tells_every_state_at_the_one_time_it_was_read(
    accounts: AccountsModule, clock: ControlledClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An invitation that expires while its list is read is never answered as expired and
    revocable at once: here every further look at the clock is past its expiry."""
    administrator = await set_up_administrator(accounts)
    project = await create_project(accounts, administrator, "Fictional diaries")
    readers = await project_group(accounts, administrator, project.id, SystemGroup.READERS)
    await _invite(accounts, administrator, "ida.open", readers)
    lifetime = timedelta(hours=accounts.settings.invitation_lifetime_hours)
    read_at = clock.now

    def passing() -> datetime:
        now = read_at()
        clock.advance(lifetime)
        return now

    monkeypatch.setattr(clock, "now", passing)
    (listed,) = await accounts.invitations.list_invitations(principal_of(administrator), project.id)

    body = ListedInvitationBody.of_listed(listed)
    assert (body.state, body.revocable) == (InvitationState.PENDING, True)
    assert (
        await accounts.invitations.list_invitations(principal_of(administrator), project.id) == []
    )
