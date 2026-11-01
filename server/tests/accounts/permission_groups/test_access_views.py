"""What a scope's list says of each person (permissions revision 3, R3-3; the critique's C11):
the listed groups that reach them and, where one reaches them through a group inside it, the
path down to their own group, so the list can say "via Students". Pure. Fictional names."""

from __future__ import annotations

from dmw.accounts.domain.access_views import Viewer, access_list
from dmw.accounts.domain.permission_sets import Permission
from dmw.accounts.domain.permission_state import GroupInclusion
from dmw.kernel.ids import ProjectId, UserId
from tests.accounts.permission_groups.state_builder import ACTOR, AT, ScopeBuilder


def test_a_listed_group_names_the_inner_group_that_reaches_someone() -> None:
    """Historians, an installation group, is included in the project; Sam is in Students,
    inside Historians, and Hana in Historians itself. Sam's path runs Historians → Students;
    Hana, reached directly, has none."""
    project = ProjectId.generate()
    sam, hana = UserId.generate(), UserId.generate()
    scope = ScopeBuilder()
    historians = scope.group("Historians", Permission.VIEW, people=(hana,))
    students = scope.group("Students", parent=historians, people=(sam,))
    readers = scope.group("Readers", Permission.VIEW, project=project)
    scope.order(project, readers)
    state = scope.state.with_inclusion(
        GroupInclusion(
            project_id=project,
            group_id=historians,
            overrides={},
            included_by=ACTOR,
            included_at=AT,
        )
    )

    listed = access_list(
        state,
        project,
        Viewer(user_id=ACTOR, administrator=True, may_manage=True),
        accounts=(sam, hana),
    )

    people = {person.user_id: person for person in listed.people}
    assert people[sam].group_ids == (historians,)
    assert people[sam].paths == ((historians, students),)
    assert people[hana].paths == ()
