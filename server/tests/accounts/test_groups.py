"""Permission groups, pure (GR-2; permissions revision 3, GS-1): nesting and whom a group
reaches. Fictional groups only."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Final

import pytest

from dmw.accounts import Group, GroupId, GroupName
from dmw.accounts.domain.groups import check_parent
from dmw.accounts.domain.permission_state import PermissionState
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
    junior = UserId.generate()
    editor = UserId.generate()
    state = PermissionState(
        groups=GROUPS,
        permissions={},
        members={JUNIORS.id: frozenset({junior}), EDITORS.id: frozenset({editor})},
        inclusions={},
        orders={},
    )

    assert state.groups_reaching(junior) == {JUNIORS.id, EDITORS.id, STAFF.id}
    assert state.groups_reaching(editor) == {EDITORS.id, STAFF.id}
    assert state.people_in(EDITORS.id) == {junior, editor}
    assert state.people_in(JUNIORS.id) == {junior}


def test_a_group_cannot_sit_inside_itself_or_its_inner_groups() -> None:
    with pytest.raises(DmwError):
        check_parent(STAFF, JUNIORS, GROUPS)
    with pytest.raises(DmwError):
        check_parent(STAFF, STAFF, GROUPS)
    check_parent(JUNIORS, STAFF, GROUPS)


def test_project_groups_nest_in_nothing() -> None:
    own = group("Reviewers", project_id=PROJECT)
    with pytest.raises(DmwError):
        check_parent(own, STAFF, GROUPS)
