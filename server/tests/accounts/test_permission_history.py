"""Which permissions existed when (Q-67): the pure fold, and the history the services
record against MongoDB."""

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
)
from dmw.accounts.domain.permission_history import permissions_at
from dmw.kernel.ids import ItemId, ProjectId, UserId
from tests.accounts.signup_support import signup_accounts
from tests.accounts.support import (
    TEST_CURATABLE_ITEM_KINDS,
    create_project,
    invite_and_accept,
    principal_of,
    set_up_administrator,
)

if TYPE_CHECKING:
    from pathlib import Path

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

    assert permissions_at(project, events, at(-1)).roles == {}
    assert permissions_at(project, events, at(5)).roles == {bo: ProjectRole.READER}
    during = permissions_at(project, events, at(25))
    assert during.roles == {bo: ProjectRole.CONTRIBUTOR}
    assert during.curators_of(QUESTIONS, question) == {bo}
    assert permissions_at(project, events, at(30)).curators_of(QUESTIONS, question) == set()
    assert permissions_at(project, events, at(45)).roles == {}
    # Events of other projects never count.
    assert permissions_at(ProjectId.generate(), events, at(25)).roles == {}


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_services_record_every_grant_and_revocation(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with signup_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        admin = principal_of(administrator)
        project = await create_project(accounts, administrator, "Fictional Charters")
        bo = await invite_and_accept(accounts, administrator, "bo.curator", project=project)
        clock.advance(timedelta(minutes=1))
        assignment = await accounts.curators.assign(
            admin, project.id, bo.id, CurationScope(item_kind=QUESTIONS, item_id=None)
        )
        clock.advance(timedelta(minutes=1))
        curated_at = clock.now()
        clock.advance(timedelta(minutes=1))
        await accounts.members.change_role(admin, project.id, bo.id, ProjectRole.READER)
        await accounts.curators.remove(admin, project.id, assignment.id)
        clock.advance(timedelta(minutes=1))
        await accounts.members.remove(admin, project.id, bo.id)

        history = await accounts.permission_history.history(admin, project.id, limit=50)
        creator_curations = [(PermissionChange.CURATION_GRANTED, administrator.id)] * len(
            TEST_CURATABLE_ITEM_KINDS
        )
        assert [(event.change, event.user_id) for event in history] == [
            (PermissionChange.MEMBERSHIP_GRANTED, administrator.id),
            (PermissionChange.PROJECT_SETTINGS_CHANGED, None),  # first rules, from defaults
            *creator_curations,  # the creator curates every kind (creator_curates)
            (PermissionChange.MEMBERSHIP_GRANTED, bo.id),
            (PermissionChange.CURATION_GRANTED, bo.id),
            (PermissionChange.PROJECT_ROLE_CHANGED, bo.id),
            (PermissionChange.CURATION_REVOKED, bo.id),
            (PermissionChange.MEMBERSHIP_REVOKED, bo.id),
        ]
        assert history[2 + len(creator_curations)].actor == administrator.id  # the inviter
        assert all(not event.reconstructed for event in history)

        then = await accounts.permission_history.permissions_at(admin, project.id, curated_at)
        assert then.roles[bo.id] is ProjectRole.CONTRIBUTOR
        assert then.curators_of(QUESTIONS, ItemId.generate()) == {bo.id, administrator.id}
        now = await accounts.permission_history.permissions_at(admin, project.id, clock.now())
        assert bo.id not in now.roles
        assert now.curators_of(QUESTIONS, ItemId.generate()) == {administrator.id}
