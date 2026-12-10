"""Which permissions existed when (Q-67): the pure fold over the role events from before
groups as permission sets, and the group history the services record against MongoDB."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import (
    CurationGrant,
    CurationScope,
    CuratorAssignmentId,
    ItemKindName,
    MembershipGrant,
    PermissionChange,
    PermissionEvent,
    PermissionEventId,
    ProjectRole,
    SystemGroup,
)
from dmw.accounts.domain.permission_history import permissions_at
from dmw.accounts.domain.permission_sets import Grant, Permission, grants_of
from dmw.kernel.ids import ItemId, ProjectId, UserId
from tests.accounts.signup_support import signup_accounts
from tests.accounts.support import (
    create_project,
    invite_and_accept,
    principal_of,
    project_group,
    set_up_administrator,
)

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.accounts import GroupId
    from tests.accounts.support import ControlledClock

START = datetime(2026, 10, 19, 9, 0, tzinfo=UTC)
QUESTIONS = ItemKindName("competency_question")


def _event(
    project: ProjectId,
    change: PermissionChange,
    user: UserId,
    minutes: int,
    *,
    role: ProjectRole | None = None,
    curation: CurationGrant | None = None,
) -> PermissionEvent:
    return PermissionEvent(
        id=PermissionEventId.generate(),
        project_id=project,
        change=change,
        user_id=user,
        membership=MembershipGrant(role=role) if role is not None else None,
        curation=curation,
        settings=None,
        actor=user,
        at=START + timedelta(minutes=minutes),
        reconstructed=False,
    )


def test_the_fold_answers_who_held_what_at_each_time() -> None:
    """A role held is its starter group's grants, a kind-wide curation Curate for that kind
    (GS-10's mapping). Every role sees others' Runs, as everyone did before that permission."""
    project = ProjectId.generate()
    bo = UserId.generate()
    question = ItemId.generate()
    curation = CurationGrant(
        assignment_id=CuratorAssignmentId.generate(),
        scope=CurationScope(item_kind=QUESTIONS, item_id=None),
    )
    events = [
        _event(project, PermissionChange.MEMBERSHIP_GRANTED, bo, 0, role=ProjectRole.READER),
        _event(
            project, PermissionChange.PROJECT_ROLE_CHANGED, bo, 10, role=ProjectRole.CONTRIBUTOR
        ),
        _event(project, PermissionChange.CURATION_GRANTED, bo, 20, curation=curation),
        _event(project, PermissionChange.CURATION_REVOKED, bo, 30, curation=curation),
        _event(project, PermissionChange.MEMBERSHIP_REVOKED, bo, 40),
    ]

    def at(minutes: int) -> datetime:
        return START + timedelta(minutes=minutes)

    assert permissions_at(project, events, at(-1)).held == {}
    seeing = grants_of(Permission.VIEW, Permission.SEE_OTHERS_RUNS)
    assert permissions_at(project, events, at(5)).held == {bo: seeing}
    during = permissions_at(project, events, at(25))
    assert during.held == {
        bo: seeing | grants_of(Permission.PROPOSE) | {Grant(Permission.CURATE, QUESTIONS)}
    }
    assert during.curators_of(QUESTIONS, question) == {bo}
    assert permissions_at(project, events, at(30)).curators_of(QUESTIONS, question) == set()
    assert permissions_at(project, events, at(45)).held == {}
    # Events of other projects never count.
    assert permissions_at(ProjectId.generate(), events, at(25)).held == {}


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_services_record_everyone_put_into_a_group_and_taken_out(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with signup_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        admin = principal_of(administrator)
        project = await create_project(accounts, administrator, "Fictional Charters")

        async def group(system: SystemGroup) -> GroupId:
            return await project_group(accounts, administrator, project.id, system)

        curators, contributors, readers = [
            await group(system)
            for system in (SystemGroup.CURATORS, SystemGroup.CONTRIBUTORS, SystemGroup.READERS)
        ]
        bo = await invite_and_accept(accounts, administrator, "bo.curator", project=project)
        clock.advance(timedelta(minutes=1))
        await accounts.group_members.add_member(admin, curators, bo.id)
        clock.advance(timedelta(minutes=1))
        curated_at = clock.now()
        clock.advance(timedelta(minutes=1))
        # From contributor to reader, then out of Curators, then out of the project.
        await accounts.group_members.remove_member(admin, contributors, bo.id)
        await accounts.group_members.add_member(admin, readers, bo.id)
        await accounts.group_members.remove_member(admin, curators, bo.id)
        clock.advance(timedelta(minutes=1))
        await accounts.group_members.remove_member(admin, readers, bo.id)

        history = await accounts.permission_history.history(admin, project.id, limit=50)
        added, removed = PermissionChange.GROUP_MEMBER_ADDED, PermissionChange.GROUP_MEMBER_REMOVED
        assert [(event.change, event.user_id) for event in history] == [
            *[(PermissionChange.GROUP_MADE, None)] * 4,  # the starter groups
            (added, administrator.id),  # the creator into Administrators
            (added, administrator.id),  # and Curators (creator_curates)
            (PermissionChange.PROJECT_SETTINGS_CHANGED, None),  # first rules, from defaults
            (added, bo.id),  # accepting the invitation: Contributors
            (added, bo.id),
            (removed, bo.id),
            (added, bo.id),
            (removed, bo.id),
            (removed, bo.id),
        ]
        assert history[7].actor == administrator.id  # the inviter
        assert all(not event.reconstructed for event in history)

        then = await accounts.permission_history.permissions_at(admin, project.id, curated_at)
        assert then.held[bo.id] >= grants_of(Permission.VIEW, Permission.PROPOSE) | {
            Grant(Permission.CURATE, QUESTIONS)
        }
        assert then.curators_of(QUESTIONS, ItemId.generate()) == {bo.id, administrator.id}
        now = await accounts.permission_history.permissions_at(admin, project.id, clock.now())
        assert bo.id not in now.held
        assert now.curators_of(QUESTIONS, ItemId.generate()) == {administrator.id}
