"""Join links under controlled interleavings and write failures (#192.2): a link revoked or
expired while a join is checked admits nobody; a use comes back when the membership was
definitely not written, and stays spent when it was, or may have been. Fictional data only."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import ClientAddress, JoinLinkState, JoinLinkTerms, PermissionChange, SystemGroup
from dmw.accounts.persistence.groups import GroupMemberRepository
from dmw.accounts.services.permission_groups.members import GroupMemberService
from dmw.accounts.services.permission_history import PermissionHistoryService
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.state_machine import IllegalStateTransitionError
from tests.accounts.support import (
    create_project,
    invite_and_accept,
    principal_of,
    project_group,
    set_up_administrator,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from dmw.accounts import AccountsModule, IssuedJoinLink, Principal, Project, User
    from dmw.accounts.domain.groups import GroupMember
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.permission_history import GroupChangeRecord
    from dmw.accounts.services.permission_groups.members import MemberAddition
    from dmw.kernel.ids import ProjectId, UserId
    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

HERE = ClientAddress("192.0.2.20")


class _PausedCheck:
    """Holds the first join's addition check, after it passed, until `resume`: the moment
    between reserving a use and writing the membership."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.reached = asyncio.Event()
        self._resume = asyncio.Event()
        self._held = False
        original = GroupMemberService.check_addition

        async def check_then_pause(
            service: GroupMemberService, principal: Principal, group_id: GroupId, user_id: UserId
        ) -> MemberAddition:
            addition = await original(service, principal, group_id, user_id)
            if not self._held:
                self._held = True
                self.reached.set()
                await self._resume.wait()
            return addition

        monkeypatch.setattr(GroupMemberService, "check_addition", check_then_pause)

    def resume(self) -> None:
        self._resume.set()


async def _readers_link(
    accounts: AccountsModule, name: str, *, uses: int = 5
) -> tuple[User, Project, GroupId, User, IssuedJoinLink]:
    administrator = await set_up_administrator(accounts)
    project = await create_project(accounts, administrator, name)
    readers = await project_group(accounts, administrator, project.id, SystemGroup.READERS)
    bea = await invite_and_accept(accounts, administrator, "bea.reader")
    issued = await accounts.join_links.make(
        principal_of(administrator),
        project.id,
        JoinLinkTerms(group_id=readers, lifetime=timedelta(hours=1), maximum_uses=uses),
    )
    return administrator, project, readers, bea, issued


async def _uses(accounts: AccountsModule, administrator: User, project: Project) -> int:
    (listed,) = await accounts.join_links.list_links(principal_of(administrator), project.id)
    return listed.link.uses


async def _members(
    accounts: AccountsModule, viewer: User, project: Project, group: GroupId
) -> frozenset[UserId]:
    view = await accounts.access_lists.project_list(principal_of(viewer), project.id)
    (listed,) = (entry for entry in view.access.groups if entry.group.id == group)
    return listed.members


async def _join_while(
    accounts: AccountsModule,
    monkeypatch: pytest.MonkeyPatch,
    joiner: User,
    issued: IssuedJoinLink,
    meanwhile: Callable[[], Awaitable[object]],
) -> asyncio.Task[object]:
    """Start a join, hold it after its use is reserved and its addition checked, do
    `meanwhile`, then let it go on."""
    paused = _PausedCheck(monkeypatch)
    joining: asyncio.Task[object] = asyncio.create_task(
        accounts.join_links.join(principal_of(joiner), issued.secret, HERE)
    )
    await asyncio.wait_for(paused.reached.wait(), timeout=10)
    await meanwhile()
    paused.resume()
    await asyncio.wait((joining,), timeout=10)
    return joining


async def test_a_link_revoked_while_a_join_is_checked_admits_nobody(
    accounts: AccountsModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    administrator, project, readers, bea, issued = await _readers_link(accounts, "Fictional pleas")

    joining = await _join_while(
        accounts,
        monkeypatch,
        bea,
        issued,
        lambda: accounts.join_links.revoke(principal_of(administrator), issued.listed.link.id),
    )

    with pytest.raises(IllegalStateTransitionError) as refused:
        joining.result()
    assert refused.value.details["state"] == JoinLinkState.REVOKED.value
    assert bea.id not in await _members(accounts, administrator, project, readers)
    assert await _uses(accounts, administrator, project) == 0


async def test_a_link_expiring_while_a_join_is_checked_admits_nobody(
    accounts: AccountsModule, monkeypatch: pytest.MonkeyPatch, clock: ControlledClock
) -> None:
    administrator, project, readers, bea, issued = await _readers_link(
        accounts, "Fictional assizes"
    )

    async def expire() -> None:
        clock.advance(timedelta(hours=1))

    joining = await _join_while(accounts, monkeypatch, bea, issued, expire)

    with pytest.raises(IllegalStateTransitionError) as refused:
        joining.result()
    assert refused.value.details["state"] == JoinLinkState.EXPIRED.value
    assert bea.id not in await _members(accounts, administrator, project, readers)


async def test_a_person_put_in_by_hand_meanwhile_gives_the_links_use_back(
    accounts: AccountsModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The membership was definitely not written by the link: someone else wrote it first."""
    administrator, project, readers, bea, issued = await _readers_link(
        accounts, "Fictional eyres", uses=1
    )

    joining = await _join_while(
        accounts,
        monkeypatch,
        bea,
        issued,
        lambda: accounts.group_members.add_member(principal_of(administrator), readers, bea.id),
    )

    with pytest.raises(DmwError) as refused:
        joining.result()
    assert refused.value.code is ErrorCode.RESOURCE_ALREADY_EXISTS
    assert await _uses(accounts, administrator, project) == 0
    assert await accounts.join_links.preview(issued.secret, HERE) is not JoinLinkState.USED_UP


async def test_a_membership_write_with_an_unknown_outcome_keeps_the_use_spent(
    accounts: AccountsModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A write that fails may have reached the database: giving the use back could admit one
    person more than the link allows."""
    administrator, project, _, bea, issued = await _readers_link(accounts, "Fictional sessions")

    async def lost_on_the_way(_repository: GroupMemberRepository, _member: GroupMember) -> bool:
        raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "Fictional lost connection.")

    monkeypatch.setattr(GroupMemberRepository, "insert", lost_on_the_way)

    with pytest.raises(DmwError) as failed:
        await accounts.join_links.join(principal_of(bea), issued.secret, HERE)

    assert failed.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
    assert await _uses(accounts, administrator, project) == 1


async def test_a_history_write_failing_after_the_membership_keeps_the_use_spent(
    accounts: AccountsModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    administrator, project, readers, bea, issued = await _readers_link(
        accounts, "Fictional hundreds"
    )
    original = PermissionHistoryService.group_recorded

    async def failing_for_the_addition(
        service: PermissionHistoryService,
        project_id: ProjectId | None,
        change: PermissionChange,
        record: GroupChangeRecord,
        *,
        actor: UserId,
        user_id: UserId | None = None,
    ) -> None:
        if change is PermissionChange.GROUP_MEMBER_ADDED:
            raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "Fictional lost connection.")
        await original(service, project_id, change, record, actor=actor, user_id=user_id)

    monkeypatch.setattr(PermissionHistoryService, "group_recorded", failing_for_the_addition)

    with pytest.raises(DmwError):
        await accounts.join_links.join(principal_of(bea), issued.secret, HERE)

    monkeypatch.undo()
    assert bea.id in await _members(accounts, administrator, project, readers)
    assert await _uses(accounts, administrator, project) == 1
