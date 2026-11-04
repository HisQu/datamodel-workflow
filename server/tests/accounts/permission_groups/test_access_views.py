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
        Viewer(user_id=ACTOR, administrator=True, may_manage=True, may_manage_accounts=True),
        accounts=(sam, hana),
    )

    people = {person.user_id: person for person in listed.people}
    assert people[sam].group_ids == (historians,)
    assert people[sam].paths == ((historians, students),)
    assert people[hana].paths == ()


def test_an_included_installation_groups_members_change_by_the_installations_rule() -> None:
    """Who is in a group changes by the group's own scope, as the member routes check it
    (`GroupMemberService`): an installation group's members by the installation's manage
    permission and list, in a project's list too. Lea leads the project and manages its people
    but not the installation's accounts: she may switch Register here (`manageable`), not change
    who is in it. An administrator may. A project group's members follow the project's rule.
    Johannes, 4 Nov: "why can't i add people to the RG group?"."""
    project = ProjectId.generate()
    lea, hana, sam = UserId.generate(), UserId.generate(), UserId.generate()
    scope = ScopeBuilder()
    register = scope.group("Fictional register", Permission.VIEW, people=(hana,))
    leads = scope.group("Leads", Permission.MANAGE_PEOPLE, project=project, people=(lea,))
    readers = scope.group("Readers", Permission.VIEW, project=project, people=(sam,))
    scope.order(project, leads, register, readers)
    state = scope.state.with_inclusion(
        GroupInclusion(
            project_id=project, group_id=register, overrides={}, included_by=ACTOR, included_at=AT
        )
    )
    accounts = (lea, hana, sam)

    as_lead = access_list(
        state,
        project,
        Viewer(user_id=lea, administrator=False, may_manage=True, may_manage_accounts=False),
        accounts=accounts,
    )
    as_administrator = access_list(
        state,
        project,
        Viewer(user_id=ACTOR, administrator=True, may_manage=True, may_manage_accounts=True),
        accounts=accounts,
    )

    lead_sees = {group.group.id: group for group in as_lead.groups}
    assert lead_sees[register].manageable
    assert not lead_sees[register].members_manageable
    assert lead_sees[register].removable_members == frozenset()
    assert lead_sees[readers].members_manageable
    assert lead_sees[readers].removable_members == {sam}
    assert not lead_sees[leads].members_manageable
    administrator_sees = {group.group.id: group for group in as_administrator.groups}
    assert administrator_sees[register].members_manageable
    assert administrator_sees[register].removable_members == {hana}
