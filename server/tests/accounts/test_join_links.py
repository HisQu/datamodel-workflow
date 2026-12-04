"""Join links (#192.2): a signed-in account joins a project's group through a link, which holds
until it expires, is used up or is revoked; it gives nothing its maker may not give, at the
moment of joining too; its secret is stored only as a digest; guessing secrets is throttled; and
every making, use and revocation is in the project's permission history. Fictional data only."""

from __future__ import annotations

import asyncio
import hashlib
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import (
    ClientAddress,
    GroupName,
    JoinLinkOffer,
    JoinLinkState,
    JoinLinkTerms,
    Permission,
    PermissionChange,
    ProjectRole,
    SystemGroup,
)
from dmw.accounts.domain.credentials import SecretToken, TokenPurpose
from dmw.accounts.domain.permission_sets import grants_of
from dmw.accounts.persistence.join_links import JOIN_LINKS_COLLECTION_NAME
from dmw.accounts.persistence.permission_events import PERMISSION_EVENTS_COLLECTION_NAME
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.kernel.state_machine import IllegalStateTransitionError
from tests.accounts.permission_groups.support import leads
from tests.accounts.support import (
    create_project,
    invite_and_accept,
    principal_of,
    project_group,
    set_up_administrator,
)

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule, IssuedJoinLink, Project, User
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.kernel.config import DmwSettings
    from dmw.kernel.ids import UserId
    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

HERE = ClientAddress("192.0.2.10")


async def _project(accounts: AccountsModule, name: str) -> tuple[User, Project, GroupId]:
    administrator = await set_up_administrator(accounts)
    project = await create_project(accounts, administrator, name)
    readers = await project_group(accounts, administrator, project.id, SystemGroup.READERS)
    return administrator, project, readers


async def _make(
    accounts: AccountsModule,
    maker: User,
    project: Project,
    group: GroupId,
    *,
    uses: int = 5,
    lifetime: timedelta = timedelta(days=7),
) -> IssuedJoinLink:
    return await accounts.join_links.make(
        principal_of(maker),
        project.id,
        JoinLinkTerms(group_id=group, lifetime=lifetime, maximum_uses=uses),
    )


async def _members(
    accounts: AccountsModule, viewer: User, project: Project, group: GroupId
) -> frozenset[UserId]:
    view = await accounts.access_lists.project_list(principal_of(viewer), project.id)
    (listed,) = (entry for entry in view.access.groups if entry.group.id == group)
    return listed.members


async def test_a_signed_in_account_joins_the_links_group_and_the_access_page_lists_the_use(
    accounts: AccountsModule,
) -> None:
    administrator, project, readers = await _project(accounts, "Fictional charters")
    bea = await invite_and_accept(accounts, administrator, "bea.reader")
    issued = await _make(accounts, administrator, project, readers)

    preview = await accounts.join_links.preview(issued.secret, HERE)
    assert isinstance(preview, JoinLinkOffer)
    assert (preview.project_name, preview.group_name) == ("Fictional charters", "Readers")
    # DMW's own group says which it is, so the join page names it in its reader's language.
    assert preview.group_system is SystemGroup.READERS
    # Spec: round 4 of 16 Nov, item 1: the offer says what joining gives, as an invitation's
    # does (F133), so the page names the permissions in full.
    assert {grant.permission for grant in preview.holding.grants} == {Permission.VIEW}
    assert set(preview.names.values()) == {"Readers"}

    await accounts.join_links.join(principal_of(bea), issued.secret, HERE)

    assert bea.id in await _members(accounts, administrator, project, readers)
    (listed,) = await accounts.join_links.list_links(principal_of(administrator), project.id)
    assert (listed.link.uses, listed.link.maximum_uses) == (1, 5)
    assert listed.made_by == "Ada Admin"
    assert listed.group_name == "Readers"


async def test_making_using_and_revoking_a_link_is_in_the_projects_history(
    accounts: AccountsModule,
) -> None:
    administrator, project, readers = await _project(accounts, "Fictional letters")
    bea = await invite_and_accept(accounts, administrator, "bea.reader")
    issued = await _make(accounts, administrator, project, readers)
    link_id = issued.listed.link.id
    await accounts.join_links.join(principal_of(bea), issued.secret, HERE)
    await accounts.join_links.revoke(principal_of(administrator), link_id)

    events = await accounts.permission_history.history(
        principal_of(administrator), project.id, limit=200
    )
    about_the_link = [
        (event.change, event.user_id, event.actor)
        for event in events
        if event.group_change is not None and event.group_change.join_link_id == link_id
    ]
    assert about_the_link == [
        (PermissionChange.JOIN_LINK_MADE, None, administrator.id),
        (PermissionChange.GROUP_MEMBER_ADDED, bea.id, administrator.id),
        (PermissionChange.JOIN_LINK_REVOKED, None, administrator.id),
    ]


async def test_a_revoked_link_admits_nobody_and_says_so(accounts: AccountsModule) -> None:
    administrator, project, readers = await _project(accounts, "Fictional deeds")
    bea = await invite_and_accept(accounts, administrator, "bea.reader")
    issued = await _make(accounts, administrator, project, readers)
    await accounts.join_links.revoke(principal_of(administrator), issued.listed.link.id)

    assert await accounts.join_links.preview(issued.secret, HERE) is JoinLinkState.REVOKED
    with pytest.raises(IllegalStateTransitionError) as refused:
        await accounts.join_links.join(principal_of(bea), issued.secret, HERE)
    assert refused.value.details["state"] == JoinLinkState.REVOKED.value
    assert bea.id not in await _members(accounts, administrator, project, readers)


async def test_an_expired_link_admits_nobody_and_says_so(
    accounts: AccountsModule, clock: ControlledClock
) -> None:
    administrator, project, readers = await _project(accounts, "Fictional rolls")
    bea = await invite_and_accept(accounts, administrator, "bea.reader")
    issued = await _make(accounts, administrator, project, readers, lifetime=timedelta(hours=1))

    clock.advance(timedelta(hours=1))

    assert await accounts.join_links.preview(issued.secret, HERE) is JoinLinkState.EXPIRED
    with pytest.raises(IllegalStateTransitionError) as refused:
        await accounts.join_links.join(principal_of(bea), issued.secret, HERE)
    assert refused.value.details["state"] == JoinLinkState.EXPIRED.value


async def test_concurrent_joins_never_exceed_the_links_limit(accounts: AccountsModule) -> None:
    administrator, project, readers = await _project(accounts, "Fictional registers")
    people = [
        await invite_and_accept(accounts, administrator, f"reader.{index}") for index in range(4)
    ]
    issued = await _make(accounts, administrator, project, readers, uses=2)

    outcomes = await asyncio.gather(
        *(accounts.join_links.join(principal_of(person), issued.secret, HERE) for person in people),
        return_exceptions=True,
    )

    refused = [outcome for outcome in outcomes if isinstance(outcome, BaseException)]
    assert len(refused) == 2
    assert all(isinstance(outcome, IllegalStateTransitionError) for outcome in refused)
    joined = await _members(accounts, administrator, project, readers)
    assert sum(person.id in joined for person in people) == 2
    assert await accounts.join_links.preview(issued.secret, HERE) is JoinLinkState.USED_UP


async def test_a_link_gives_nothing_above_what_its_maker_may_give(
    accounts: AccountsModule,
) -> None:
    """A project's contributor manages nobody's access: they can't make a link at all; and a
    lead who manages people from a group below Administrators can't make one into it."""
    administrator, project, readers = await _project(accounts, "Fictional chronicles")
    cora = await invite_and_accept(
        accounts, administrator, "cora.contributor", project=project, role=ProjectRole.CONTRIBUTOR
    )
    contributors = await project_group(
        accounts, administrator, project.id, SystemGroup.CONTRIBUTORS
    )
    with pytest.raises(DmwError) as refused:
        await _make(accounts, cora, project, contributors)
    assert refused.value.code is ErrorCode.PERMISSION_DENIED

    lea = await invite_and_accept(accounts, administrator, "lea.lead")
    await leads(accounts, principal_of(administrator), project, lea)
    project_administrators = await project_group(
        accounts, administrator, project.id, SystemGroup.PROJECT_ADMINISTRATORS
    )
    with pytest.raises(DmwError) as outranked:
        await _make(accounts, lea, project, project_administrators)
    assert outranked.value.code is ErrorCode.PERMISSION_DENIED
    # Below their own group, they may.
    await _make(accounts, lea, project, readers)


async def test_a_link_admits_nobody_once_its_maker_may_no_longer_add_people(
    accounts: AccountsModule,
) -> None:
    """The maker's authority is checked again at the moment of joining."""
    administrator, project, readers = await _project(accounts, "Fictional cartularies")
    pia = await invite_and_accept(
        accounts, administrator, "pia.lead", project=project, role=ProjectRole.PROJECT_ADMINISTRATOR
    )
    bea = await invite_and_accept(accounts, administrator, "bea.reader")
    issued = await _make(accounts, pia, project, readers)
    project_administrators = await project_group(
        accounts, administrator, project.id, SystemGroup.PROJECT_ADMINISTRATORS
    )
    await accounts.group_members.remove_member(
        principal_of(administrator), project_administrators, pia.id
    )

    with pytest.raises(DmwError) as refused:
        await accounts.join_links.join(principal_of(bea), issued.secret, HERE)

    assert refused.value.code is ErrorCode.PERMISSION_DENIED
    assert refused.value.details["reason"] == "maker_authority"
    assert bea.id not in await _members(accounts, administrator, project, readers)


async def test_only_whoever_manages_the_projects_people_lists_and_revokes_its_links(
    accounts: AccountsModule,
) -> None:
    administrator, project, readers = await _project(accounts, "Fictional annals")
    bea = await invite_and_accept(
        accounts, administrator, "bea.reader", project=project, role=ProjectRole.READER
    )
    issued = await _make(accounts, administrator, project, readers)

    for attempt in (
        accounts.join_links.list_links(principal_of(bea), project.id),
        accounts.join_links.revoke(principal_of(bea), issued.listed.link.id),
    ):
        with pytest.raises(DmwError) as refused:
            await attempt
        assert refused.value.code is ErrorCode.PERMISSION_DENIED


async def test_the_secret_is_stored_only_as_its_digest(
    accounts: AccountsModule, mongo_accounts_settings: DmwSettings
) -> None:
    administrator, project, readers = await _project(accounts, "Fictional ledgers")
    issued = await _make(accounts, administrator, project, readers)
    assert issued.secret.has_purpose(TokenPurpose.JOIN_LINK)

    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        collection = connection.document_collection(JOIN_LINKS_COLLECTION_NAME)
        (stored,) = await collection.find_many({}, sort=(), limit=None)

    assert issued.secret.value not in repr(stored)
    assert stored["token_digest"] == hashlib.sha256(issued.secret.value.encode()).hexdigest()
    (listed,) = await accounts.join_links.list_links(principal_of(administrator), project.id)
    assert issued.secret.value not in repr(listed)


async def test_only_an_event_through_a_link_stores_the_links_identity(
    accounts: AccountsModule, mongo_accounts_settings: DmwSettings
) -> None:
    """Other new events keep the shape they had before join links."""
    administrator, project, readers = await _project(accounts, "Fictional court rolls")
    bea = await invite_and_accept(accounts, administrator, "bea.reader")
    cy = await invite_and_accept(accounts, administrator, "cy.reader")
    issued = await _make(accounts, administrator, project, readers)
    await accounts.join_links.join(principal_of(bea), issued.secret, HERE)
    await accounts.group_members.add_member(principal_of(administrator), readers, cy.id)

    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        collection = connection.document_collection(PERMISSION_EVENTS_COLLECTION_NAME)
        added = await collection.find_many(
            {"change": PermissionChange.GROUP_MEMBER_ADDED.value}, sort=(), limit=None
        )

    by_person = {stored["user_id"]: stored for stored in added}
    assert by_person[bea.id.value]["join_link_id"] == issued.listed.link.id.value
    assert "join_link_id" not in by_person[cy.id.value]


async def test_guessed_secrets_lock_the_address_out_as_failed_sign_ins_do(
    accounts: AccountsModule,
) -> None:
    """After the free failures an address is refused, even with a real secret; a valid
    secret's uses don't count, so many people can join from one network."""
    administrator, project, readers = await _project(accounts, "Fictional muniments")
    issued = await _make(accounts, administrator, project, readers)
    for _ in range(3):
        await accounts.join_links.preview(issued.secret, HERE)

    refusals: list[ErrorCode] = []
    while ErrorCode.RATE_LIMITED not in refusals and len(refusals) < 100:
        try:
            await accounts.join_links.preview(SecretToken.issue(TokenPurpose.JOIN_LINK), HERE)
        except DmwError as error:
            refusals.append(error.code)
    assert set(refusals) == {ErrorCode.RESOURCE_NOT_FOUND, ErrorCode.RATE_LIMITED}

    with pytest.raises(DmwError) as refused:
        await accounts.join_links.preview(issued.secret, HERE)
    assert refused.value.code is ErrorCode.RATE_LIMITED
    assert isinstance(
        await accounts.join_links.preview(issued.secret, ClientAddress("192.0.2.11")),
        JoinLinkOffer,
    )


async def test_one_account_takes_one_use_even_joining_twice_at_once(
    accounts: AccountsModule,
) -> None:
    administrator, project, readers = await _project(accounts, "Fictional obituaries")
    bea = await invite_and_accept(accounts, administrator, "bea.reader")
    issued = await _make(accounts, administrator, project, readers, uses=3)

    outcomes = await asyncio.gather(
        *(accounts.join_links.join(principal_of(bea), issued.secret, HERE) for _ in range(3)),
        return_exceptions=True,
    )

    assert sum(not isinstance(outcome, BaseException) for outcome in outcomes) == 1
    (listed,) = await accounts.join_links.list_links(principal_of(administrator), project.id)
    assert listed.link.uses == 1
    events = await accounts.permission_history.history(
        principal_of(administrator), project.id, limit=200
    )
    assert [
        event.user_id
        for event in events
        if event.change is PermissionChange.GROUP_MEMBER_ADDED
        and event.group_change is not None
        and event.group_change.join_link_id == listed.link.id
    ] == [bea.id]


async def test_a_refused_join_gives_its_use_back(accounts: AccountsModule) -> None:
    """Someone in the group already takes no use; the next person still can."""
    administrator, project, readers = await _project(accounts, "Fictional necrologies")
    bea = await invite_and_accept(
        accounts, administrator, "bea.reader", project=project, role=ProjectRole.READER
    )
    ben = await invite_and_accept(accounts, administrator, "ben.reader")
    issued = await _make(accounts, administrator, project, readers, uses=1)

    with pytest.raises(DmwError) as refused:
        await accounts.join_links.join(principal_of(bea), issued.secret, HERE)
    assert refused.value.code is ErrorCode.RESOURCE_ALREADY_EXISTS

    await accounts.join_links.join(principal_of(ben), issued.secret, HERE)
    assert ben.id in await _members(accounts, administrator, project, readers)


async def test_revoking_a_link_into_a_removed_group_is_still_in_the_history(
    accounts: AccountsModule,
) -> None:
    administrator, project, _ = await _project(accounts, "Fictional visitations")
    scribes = await accounts.groups.create(
        principal_of(administrator),
        GroupName("Fictional scribes"),
        project_id=project.id,
        parent_id=None,
        grants=grants_of(Permission.VIEW),
    )
    issued = await _make(accounts, administrator, project, scribes.id)
    await accounts.groups.delete(principal_of(administrator), scribes.id)

    await accounts.join_links.revoke(principal_of(administrator), issued.listed.link.id)

    events = await accounts.permission_history.history(
        principal_of(administrator), project.id, limit=200
    )
    assert [
        event.change
        for event in events
        if event.group_change is not None
        and event.group_change.join_link_id == issued.listed.link.id
    ] == [PermissionChange.JOIN_LINK_MADE, PermissionChange.JOIN_LINK_REVOKED]


async def test_a_deleted_projects_link_says_nothing_of_what_it_offered(
    accounts: AccountsModule,
) -> None:
    administrator, project, readers = await _project(accounts, "Fictional surveys")
    issued = await _make(accounts, administrator, project, readers)
    await accounts.project_lifecycle.delete(
        principal_of(administrator), project.id, typed_name="Fictional surveys"
    )

    with pytest.raises(DmwError) as refused:
        await accounts.join_links.preview(issued.secret, HERE)
    assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND


async def test_replaying_a_link_that_admits_nobody_backs_off_as_failed_sign_ins_do(
    accounts: AccountsModule,
) -> None:
    administrator, project, readers = await _project(accounts, "Fictional inventories")
    issued = await _make(accounts, administrator, project, readers)
    await accounts.join_links.revoke(principal_of(administrator), issued.listed.link.id)

    outcomes: list[object] = []
    while ErrorCode.RATE_LIMITED not in outcomes and len(outcomes) < 100:
        try:
            outcomes.append(await accounts.join_links.preview(issued.secret, HERE))
        except DmwError as error:
            outcomes.append(error.code)
    assert outcomes[0] is JoinLinkState.REVOKED
    assert outcomes[-1] is ErrorCode.RATE_LIMITED
