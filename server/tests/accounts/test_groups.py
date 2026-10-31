"""Permission groups, pure (F18, built provisionally): nesting, reach, the strongest
role and what reaches a person. Fictional groups only."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Final

import pytest

from dmw.accounts import Group, GroupId, GroupName, ProjectRole
from dmw.accounts.domain.groups import (
    GroupGrant,
    GroupMember,
    check_grantable,
    check_parent,
    strongest_role,
    with_enclosing_groups,
    with_inner_groups,
)
from dmw.accounts.domain.project_access import project_holdings
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId, UserId

CREATOR: Final = UserId.generate()
PROJECT: Final = ProjectId.generate()
AT: Final = datetime(2026, 10, 27, tzinfo=UTC)


def group(name: str, *, parent: Group | None = None, project_id: ProjectId | None = None) -> Group:
    return Group(
        id=GroupId.generate(),
        name=GroupName(name),
        project_id=project_id,
        parent_id=None if parent is None else parent.id,
        created_by=CREATOR,
        created_at=AT,
    )


STAFF: Final = group("Staff")
EDITORS: Final = group("Editors", parent=STAFF)
JUNIORS: Final = group("Junior editors", parent=EDITORS)
GROUPS: Final = {item.id: item for item in (STAFF, EDITORS, JUNIORS)}


def test_a_member_of_a_group_is_a_member_of_the_groups_around_it() -> None:
    assert with_enclosing_groups([JUNIORS.id], GROUPS) == {JUNIORS.id, EDITORS.id, STAFF.id}
    assert with_inner_groups([EDITORS.id], GROUPS) == {EDITORS.id, JUNIORS.id}


def test_a_person_holds_the_strongest_role_given() -> None:
    assert (
        strongest_role([ProjectRole.READER, None, ProjectRole.CONTRIBUTOR])
        is ProjectRole.CONTRIBUTOR
    )
    assert strongest_role([None]) is None


def test_a_group_cannot_sit_inside_itself_or_its_inner_groups() -> None:
    with pytest.raises(DmwError):
        check_parent(STAFF, JUNIORS, GROUPS)
    with pytest.raises(DmwError):
        check_parent(STAFF, STAFF, GROUPS)
    check_parent(JUNIORS, STAFF, GROUPS)


def test_project_groups_nest_in_nothing_and_serve_their_own_project() -> None:
    own = group("Reviewers", project_id=PROJECT)
    with pytest.raises(DmwError):
        check_parent(own, STAFF, GROUPS)
    check_grantable(own, PROJECT)
    with pytest.raises(DmwError):
        check_grantable(own, ProjectId.generate())
    check_grantable(STAFF, ProjectId.generate())


def test_a_role_reaching_a_person_twice_shows_its_group_once() -> None:
    """F133: the people list names each group a role comes through once, also for someone in
    the group and in a group inside it."""
    reader = UserId.generate()
    holdings = project_holdings(
        memberships=(),
        grants=[
            GroupGrant(
                project_id=PROJECT,
                group_id=STAFF.id,
                role=ProjectRole.CONTRIBUTOR,
                granted_by=CREATOR,
                granted_at=AT,
            )
        ],
        curations=(),
        groups=GROUPS,
        group_members=[
            GroupMember(group_id=group_id, user_id=reader, added_by=CREATOR, added_at=AT)
            for group_id in (STAFF.id, JUNIORS.id)
        ],
        assignments=(),
    )
    assert [
        (holding.user_id, holding.role, [source.group for source in holding.sources])
        for holding in holdings
    ] == [(reader, ProjectRole.CONTRIBUTOR, [STAFF])]
