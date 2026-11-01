"""A new account's way in (F133; Johannes, 30 Oct: "new users to be put in a default group
… invite people from a specific permissions setup … then you don't need to approve them
anymore"; PP-D1 to PP-D3, built provisionally). An account administrator's invitation needs no
approval; a project administrator's still does and says who invited whom into what. An
invitation's groups are joined on accepting it (GS-7); the default groups once the account is
active, and only then. Records stored before these existed read as before. Fictional data
only."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Final

import pytest
from pymongo import MongoClient

from dmw.accounts import (
    AccountRole,
    AccountState,
    AccountWait,
    DisplayName,
    EmailTemplate,
    Grant,
    GroupName,
    InvitationPreview,
    InvitationState,
    InvitationTerms,
    InvitedMembership,
    ItemKindName,
    PasswordCredentials,
    Permission,
    ProjectRole,
    SessionTransport,
    SystemGroup,
    build_accounts_module,
)
from dmw.accounts.domain.permission_sets import grants_of
from dmw.accounts.persistence.groups import GROUP_CURATIONS_COLLECTION_NAME, GroupMemberRepository
from dmw.accounts.persistence.invitations import INVITATIONS_COLLECTION_NAME
from dmw.accounts.persistence.permission_events import PERMISSION_EVENTS_COLLECTION_NAME
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.events import EventBus
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.signup_support import last_email, register, sent_emails, token_in
from tests.accounts.support import (
    CLIENT_ADDRESS,
    PASSWORD,
    TEST_CURATABLE_ITEM_KINDS,
    DeliveringEmailSender,
    create_project,
    email,
    invite_and_accept,
    open_test_accounts,
    principal_of,
    project_group,
    set_up_administrator,
)
from tests.mongo_databases import TEST_MONGO_URL

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.accounts import (
        AccountsModule,
        Group,
        GroupId,
        InstallationSettings,
        Principal,
        User,
    )
    from dmw.kernel.config import DmwSettings
    from tests.accounts.support import ControlledClock


NOTHING: Final = frozenset[Grant]()
"""A group that gives nothing: these tests are about who joins it."""


async def _installed(accounts: AccountsModule, administrator: Principal) -> InstallationSettings:
    return (await accounts.installation_settings.history(administrator, limit=1))[-1].settings


async def _group_members(
    accounts: AccountsModule, administrator: Principal, group: Group
) -> set[str]:
    """The names of the people put into `group` themselves, in its scope's list."""
    view = (
        await accounts.access_lists.installation_list(administrator)
        if group.project_id is None
        else await accounts.access_lists.project_list(administrator, group.project_id)
    )
    (listed,) = (entry for entry in view.access.groups if entry.group.id == group.id)
    return {str(view.people[user_id].display_name) for user_id in listed.members}


async def _invite(
    accounts: AccountsModule,
    inviter: User,
    local_part: str,
    *,
    membership: InvitedMembership | None = None,
    groups: frozenset[GroupId] = frozenset(),
) -> User:
    """Invite and accept; the account as acceptance left it."""
    issued = await accounts.invitations.invite(
        principal_of(inviter),
        InvitationTerms(
            email=email(local_part),
            account_role=AccountRole.MEMBER,
            membership=membership,
            groups=groups,
        ),
    )
    accepted = await accounts.invitations.accept(
        issued.acceptance_token,
        password=PASSWORD,
        display_name=DisplayName(local_part.replace(".", " ").title()),
    )
    return accepted.user


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_without_mail_an_administrators_invitation_is_active_at_once_in_its_groups(
    accounts: AccountsModule,
) -> None:
    administrator = await set_up_administrator(accounts)
    admin = principal_of(administrator)
    historians = await accounts.groups.create(
        admin, GroupName("Fictional historians"), project_id=None, parent_id=None, grants=NOTHING
    )
    project = await create_project(accounts, administrator, "Fictional register")

    invited = await _invite(
        accounts,
        administrator,
        "gus.guest",
        membership=InvitedMembership(project.id, ProjectRole.READER),
        groups=frozenset({historians.id}),
    )

    assert invited.state is AccountState.ACTIVE
    assert await accounts.users.list_pending(admin) == []
    assert await _group_members(accounts, admin, historians) == {"Gus Guest"}
    await accounts.sessions.log_in_with_password(
        PasswordCredentials(email=invited.email, password=PASSWORD),
        SessionTransport.BEARER,
        client_address=CLIENT_ADDRESS,
    )
    history = [
        event
        for event in await accounts.permission_history.account_history(admin)
        if event.user_id == invited.id
    ]
    assert (history[-1].previous_state, history[-1].state, history[-1].actor) == (
        AccountState.PENDING_VERIFICATION,
        AccountState.ACTIVE,
        administrator.id,
    )


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_with_mail_the_invited_person_confirms_once_and_needs_no_approval(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with open_test_accounts(
        tmp_path,
        clock,
        email_sender=DeliveringEmailSender(),
        extra_configuration="[accounts.sign_up]\nnotify_administrators = true",
    ) as accounts:
        administrator = await set_up_administrator(accounts)
        admin = principal_of(administrator)
        await accounts.users.set_notification_preference(admin, enabled=True)
        historians = await accounts.groups.create(
            admin,
            GroupName("Fictional historians"),
            project_id=None,
            parent_id=None,
            grants=NOTHING,
        )
        invited = await _invite(
            accounts, administrator, "gus.guest", groups=frozenset({historians.id})
        )
        assert invited.state is AccountState.PENDING_VERIFICATION
        assert await accounts.onboarding.waits_for(invited) is AccountWait.CONFIRM_EMAIL
        with pytest.raises(DmwError) as pending:
            await accounts.sessions.log_in_with_password(
                PasswordCredentials(email=invited.email, password=PASSWORD),
                SessionTransport.BEARER,
                client_address=CLIENT_ADDRESS,
            )
        assert pending.value.code is ErrorCode.ACCOUNT_PENDING
        assert pending.value.details["waits_for"] == AccountWait.CONFIRM_EMAIL.value
        # The invitation's groups are joined on accepting (GS-7), before the account may sign in.
        assert await _group_members(accounts, admin, historians) == {"Gus Guest"}

        confirmed = await accounts.registration.confirm_verification(
            token_in(await last_email(accounts, EmailTemplate.EMAIL_VERIFICATION))
        )

        assert confirmed.state is AccountState.ACTIVE
        assert await _group_members(accounts, admin, historians) == {"Gus Guest"}
        assert not [
            mail
            for mail in await sent_emails(accounts)
            if mail.template is EmailTemplate.SIGN_UP_REVIEW
        ]


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_a_project_administrators_invitation_still_waits_for_an_administrator(
    accounts: AccountsModule,
) -> None:
    administrator = await set_up_administrator(accounts)
    admin = principal_of(administrator)
    project = await create_project(accounts, administrator, "Fictional register")
    lead = await invite_and_accept(
        accounts,
        administrator,
        "lena.lead",
        project=project,
        role=ProjectRole.PROJECT_ADMINISTRATOR,
    )
    reviewers = await accounts.groups.create(
        principal_of(lead),
        GroupName("Fictional reviewers"),
        project_id=project.id,
        parent_id=None,
        grants=NOTHING,
    )
    staff = await accounts.groups.create(
        admin, GroupName("Fictional staff"), project_id=None, parent_id=None, grants=NOTHING
    )
    membership = InvitedMembership(project.id, ProjectRole.CONTRIBUTOR)
    # The forms offer what each may name, as the server's own rule says.
    # A project's own groups (its starter groups among them) only into that project; the
    # installation's groups only from an administrator (F133).
    offered = accounts.invitations.offerable_groups
    by_lead = await offered(principal_of(lead), project.id)
    assert reviewers.id in {group.id for group in by_lead}
    assert {group.project_id for group in by_lead} == {project.id}
    assert {reviewers.id, staff.id} <= {group.id for group in await offered(admin, project.id)}
    into_no_project = await offered(admin, None)
    assert staff.id in {group.id for group in into_no_project}
    assert {group.project_id for group in into_no_project} == {None}
    with pytest.raises(DmwError) as without_project:
        await offered(principal_of(lead), None)
    assert without_project.value.code is ErrorCode.PERMISSION_DENIED

    with pytest.raises(DmwError) as installation_group:
        await _invite(
            accounts, lead, "olaf.other", membership=membership, groups=frozenset({staff.id})
        )
    invited = await _invite(
        accounts, lead, "pia.pending", membership=membership, groups=frozenset({reviewers.id})
    )

    assert installation_group.value.details["rule"] == "invitation_group"
    assert invited.state is AccountState.PENDING_VERIFICATION
    assert await accounts.onboarding.waits_for(invited) is AccountWait.APPROVAL
    # The project's list shows them in the starter group of the invited role, not yet active.
    people = await accounts.access_lists.project_list(principal_of(lead), project.id)
    assert invited.id in {person.user_id for person in people.access.people}
    assert people.people[invited.id].state is not AccountState.ACTIVE
    assert await _group_members(accounts, admin, reviewers) == {"Pia Pending"}, (
        "the invitation's groups are joined on accepting (GS-7)"
    )
    offer = (await accounts.invitations.offers_accepted_by(admin, [invited.id]))[invited.id]
    assert (offer.invited_by, offer.project_name, offer.group_names) == (
        "Lena Lead",
        "Fictional register",
        ("Fictional reviewers",),
    )
    assert not offer.invitation.approves_account
    assert offer.needs_approval

    approved = await accounts.users.approve(admin, invited.id)
    assert approved.state is AccountState.ACTIVE


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_new_accounts_join_the_default_groups_once(accounts: AccountsModule) -> None:
    administrator = await set_up_administrator(accounts)
    admin = principal_of(administrator)
    everyone = await accounts.groups.create(
        admin, GroupName("Fictional everyone"), project_id=None, parent_id=None, grants=NOTHING
    )
    project = await create_project(accounts, administrator, "Fictional register")
    own = await accounts.groups.create(
        admin, GroupName("Fictional own"), project_id=project.id, parent_id=None, grants=NOTHING
    )
    before = await invite_and_accept(accounts, administrator, "early.bird")

    with pytest.raises(DmwError) as project_group:
        await accounts.installation_settings.change(
            admin,
            replace(await _installed(accounts, admin), new_account_groups=frozenset({own.id})),
            reason="Fictional: a project's group.",
        )
    await accounts.installation_settings.change(
        admin,
        replace(await _installed(accounts, admin), new_account_groups=frozenset({everyone.id})),
        reason="Fictional: everyone starts here.",
    )
    await register(accounts, email("rita.registered"), name="Rita Registered")
    verified = await accounts.registration.confirm_verification(
        token_in(await last_email(accounts, EmailTemplate.EMAIL_VERIFICATION))
    )
    assert verified.state is AccountState.PENDING_APPROVAL
    assert await _group_members(accounts, admin, everyone) == set()
    # A group that can't be written leaves the account waiting; approving again completes it.
    original = GroupMemberRepository.insert
    with pytest.MonkeyPatch.context() as broken:

        async def unavailable(*_args: object) -> bool:
            raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "Fictional: the database is away.")

        broken.setattr(GroupMemberRepository, "insert", unavailable)
        with pytest.raises(DmwError):
            await accounts.users.approve(admin, verified.id)
    assert GroupMemberRepository.insert is original
    assert [user.id for user in await accounts.users.list_pending(admin)] == [verified.id]
    approved = await accounts.users.approve(admin, verified.id)

    assert project_group.value.details["rule"] == "installation_group"
    assert await _group_members(accounts, admin, everyone) == {"Rita Registered"}
    assert str(before.display_name) not in await _group_members(accounts, admin, everyone)
    await accounts.group_members.remove_member(admin, everyone.id, approved.id)
    await accounts.users.disable(admin, approved.id)
    await accounts.users.enable(admin, approved.id)
    assert await _group_members(accounts, admin, everyone) == set()


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_an_invitations_preview_says_what_its_account_will_hold(
    accounts: AccountsModule,
) -> None:
    administrator = await set_up_administrator(accounts)
    admin = principal_of(administrator)
    project = await create_project(accounts, administrator, "Fictional register")
    everyone = await accounts.groups.create(
        admin, GroupName("Fictional everyone"), project_id=None, parent_id=None, grants=NOTHING
    )
    kind = ItemKindName("tool")
    historians = await accounts.groups.create(
        admin,
        GroupName("Fictional historians"),
        project_id=None,
        parent_id=None,
        grants=grants_of(Permission.VIEW, Permission.PROPOSE) | {Grant(Permission.CURATE, kind)},
    )
    await accounts.group_lists.include(admin, project.id, historians.id, {}, reason=None)
    await accounts.installation_settings.change(
        admin,
        replace(await _installed(accounts, admin), new_account_groups=frozenset({everyone.id})),
        reason="Fictional: everyone starts here.",
    )
    issued = await accounts.invitations.invite(
        admin,
        InvitationTerms(
            email=email("gus.guest"),
            account_role=AccountRole.MEMBER,
            membership=InvitedMembership(project.id, ProjectRole.READER),
            groups=frozenset({historians.id}),
        ),
    )

    preview = await accounts.invitations.preview(issued.acceptance_token)

    # Invited as a reader, the included group adds proposing and curating its kind.
    assert isinstance(preview, InvitationPreview)
    assert preview.holding is not None
    assert preview.holding.grants == grants_of(Permission.VIEW, Permission.PROPOSE) | {
        Grant(Permission.CURATE, kind)
    }
    readers = await project_group(accounts, administrator, project.id, SystemGroup.READERS)
    assert preview.holding.groups == (readers, historians.id)
    assert preview.joins == ("Fictional everyone", "Fictional historians")


@pytest.mark.mongo_integration
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "finished", [InvitationState.REVOKED, InvitationState.EXPIRED, InvitationState.ACCEPTED]
)
async def test_a_finished_invitations_link_tells_its_holder_only_its_state(
    accounts: AccountsModule, clock: ControlledClock, finished: InvitationState
) -> None:
    """F133, round 2's security fix: once revoked, expired or accepted, an invitation's link
    tells whoever holds it its state and nothing it offered: no names, groups or holdings."""
    administrator = await set_up_administrator(accounts)
    admin = principal_of(administrator)
    project = await create_project(accounts, administrator, "Fictional register")
    issued = await accounts.invitations.invite(
        admin,
        InvitationTerms(
            email=email("fay.finished"),
            account_role=AccountRole.MEMBER,
            membership=InvitedMembership(project.id, ProjectRole.READER),
        ),
    )
    match finished:
        case InvitationState.REVOKED:
            await accounts.invitations.revoke(admin, issued.invitation.id)
        case InvitationState.EXPIRED:
            clock.advance(timedelta(days=366))
        case _:
            await accounts.invitations.accept(
                issued.acceptance_token, password=PASSWORD, display_name=DisplayName("Fay")
            )

    assert await accounts.invitations.preview(issued.acceptance_token) is finished


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_the_server_takes_up_a_database_of_records_from_before_by_itself(
    accounts: AccountsModule, mongo_accounts_settings: DmwSettings, clock: ControlledClock
) -> None:
    """Stored data stays as it is (server-db-permanent; the orchestrator, 31 Oct): a database
    holding only records from before F133 (accounts, an invitation and installation settings
    without the new fields, no group curation collection) is taken up by a server starting on
    it. It creates `accounts_group_curations` with its unique index, rewrites no record, and
    reads the old ones as no groups, no approval and no default groups."""
    administrator = await set_up_administrator(accounts)
    admin = principal_of(administrator)
    await accounts.invitations.invite(
        admin,
        InvitationTerms(
            email=email("old.invite"), account_role=AccountRole.MEMBER, membership=None
        ),
    )
    await accounts.installation_settings.change(
        admin,
        # "Members create projects" is Everyone's grant now and no setting to change.
        replace(await _installed(accounts, admin), creator_curates=False),
        reason="Fictional: a record to age.",
    )
    database = mongo_accounts_settings.mongo.database_name
    with MongoClient[dict[str, object]](TEST_MONGO_URL) as client:
        old = client[database]
        old.drop_collection(GROUP_CURATIONS_COLLECTION_NAME)
        old[INVITATIONS_COLLECTION_NAME].update_many(
            {}, {"$unset": {"group_ids": "", "approves_account": ""}}
        )
        old[PERMISSION_EVENTS_COLLECTION_NAME].update_many(
            {"change": "installation_settings_changed"},
            {"$unset": {"settings.new_account_groups": ""}},
        )
        before = {name: list(old[name].find()) for name in old.list_collection_names()}

    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        started = build_accounts_module(
            connection,
            mongo_accounts_settings.accounts,
            connector_hub=mongo_accounts_settings.threads.connector_hub,
            clock=clock,
            events=EventBus(),
            curatable_item_kinds=TEST_CURATABLE_ITEM_KINDS,
        )
        await started.ensure_storage_ready()
        (offer,) = await started.invitations.list_invitations(admin, None)
        settings = await _installed(started, admin)

    with MongoClient[dict[str, object]](TEST_MONGO_URL) as client:
        new = client[database]
        indexes = {
            index["name"]: index for index in new[GROUP_CURATIONS_COLLECTION_NAME].list_indexes()
        }
        after = {name: list(new[name].find()) for name in before}
    assert indexes["project_group_unique"]["unique"] is True
    assert after == before
    assert offer.invitation.group_ids == frozenset()
    assert not offer.invitation.approves_account
    assert settings.new_account_groups == frozenset()
    assert not settings.creator_curates
