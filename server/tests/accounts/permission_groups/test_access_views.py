"""What a scope's list says of each person (permissions revision 3, R3-3; the critique's C11):
the listed groups that reach them and, where one reaches them through a group inside it, the
path down to their own group, so the list can say "via Students". Pure. Fictional names."""

from __future__ import annotations

from dmw.accounts.domain.access_views import (
    AccountStanding,
    Viewer,
    access_list,
    person_group_changes,
)
from dmw.accounts.domain.group_management import KeptMember
from dmw.accounts.domain.permission_sets import Permission, SystemGroup
from dmw.accounts.domain.permission_state import GroupInclusion
from dmw.kernel.ids import ProjectId, UserId
from tests.accounts.permission_groups.state_builder import ACTOR, AT, ScopeBuilder


def standing(*people: UserId, joinable: tuple[UserId, ...] | None = None) -> AccountStanding:
    """Every one of `people` active and joinable unless said otherwise; no installation account."""
    return AccountStanding(
        active=frozenset(people),
        joinable=frozenset(people if joinable is None else joinable),
        installation=None,
    )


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
        standing=standing(sam, hana),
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
        standing=standing(*accounts),
    )
    as_administrator = access_list(
        state,
        project,
        Viewer(user_id=ACTOR, administrator=True, may_manage=True, may_manage_accounts=True),
        accounts=accounts,
        standing=standing(*accounts),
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


def test_a_member_the_route_keeps_is_never_listed_as_removable() -> None:
    """Taking someone out is refused whoever asks for the installation's own account and for
    the last active member of a project's Administrators (`GroupMemberService.remove_member`,
    GS-3; F12). Lea is the project's only active administrator, Ivo beside her can't sign in;
    the installation's account is among the readers. With Ida active beside Lea, both may go."""
    project = ProjectId.generate()
    lea, ivo, ida, sam, dmw = (UserId.generate() for _ in range(5))
    scope = ScopeBuilder()
    administrators = scope.group(
        "Administrators",
        Permission.VIEW,
        Permission.MANAGE_PEOPLE,
        project=project,
        system=SystemGroup.PROJECT_ADMINISTRATORS,
        people=(lea, ivo),
    )
    readers = scope.group("Readers", Permission.VIEW, project=project, people=(sam, dmw))
    scope.order(project, administrators, readers)
    viewer = Viewer(user_id=ACTOR, administrator=True, may_manage=True, may_manage_accounts=True)
    accounts = (lea, ivo, ida, sam, dmw)
    without_ida = AccountStanding(
        active=frozenset({lea, sam}), joinable=frozenset({lea, sam}), installation=dmw
    )

    alone = access_list(scope.state, project, viewer, accounts=accounts, standing=without_ida)
    with_ida = access_list(
        scope.state.with_members(administrators, (lea, ivo, ida)),
        project,
        viewer,
        accounts=accounts,
        standing=AccountStanding(
            active=frozenset({lea, ida, sam}), joinable=frozenset(), installation=dmw
        ),
    )

    removable = {group.group.id: group.removable_members for group in alone.groups}
    assert removable == {administrators: {ivo}, readers: {sam}}
    assert {group.group.id: group.removable_members for group in with_ida.groups}[
        administrators
    ] == {lea, ivo, ida}


def test_a_person_is_offered_the_groups_the_member_routes_would_put_them_into() -> None:
    """The card's offers for one person follow `add_member`: the group's members are the
    viewer's to change; putting this person in gives them nothing the viewer may not give
    (GS-4, `ungivable` with joining), so Rita, who makes releases already, may join Releasers
    and Pia may not; a project's group takes only accounts that may join projects, an
    installation group any account; and a group that reaches them already isn't offered.
    Taking them out follows `remove_member`; a member kept whoever asks is named with why."""
    project = ProjectId.generate()
    lea, pia, rita, ivo = (UserId.generate() for _ in range(4))
    scope = ScopeBuilder()
    administrators = scope.group(
        "Administrators",
        Permission.VIEW,
        Permission.RELEASE,
        Permission.MANAGE_PEOPLE,
        project=project,
        system=SystemGroup.PROJECT_ADMINISTRATORS,
        people=(lea,),
    )
    leads = scope.group(
        "Leads", Permission.VIEW, Permission.MANAGE_PEOPLE, project=project, people=(lea,)
    )
    releasers = scope.group("Releasers", Permission.VIEW, Permission.RELEASE, project=project)
    publishers = scope.group(
        "Publishers", Permission.VIEW, Permission.RELEASE, project=project, people=(rita,)
    )
    readers = scope.group("Readers", Permission.VIEW, project=project, people=(pia,))
    register = scope.group("Fictional register", Permission.VIEW)
    scope.order(project, administrators, leads, releasers, publishers, readers, register)
    state = scope.state.with_inclusion(
        GroupInclusion(
            project_id=project, group_id=register, overrides={}, included_by=ACTOR, included_at=AT
        )
    ).with_members(administrators, ())
    people = standing(lea, pia, rita, joinable=(lea, pia, rita))
    lead = Viewer(user_id=lea, administrator=False, may_manage=True, may_manage_accounts=False)
    administrator = Viewer(
        user_id=ACTOR, administrator=True, may_manage=True, may_manage_accounts=True
    )

    for_pia = person_group_changes(state, project, pia, lead, people)
    for_rita = person_group_changes(state, project, rita, lead, people)
    for_ivo = person_group_changes(state, project, ivo, administrator, people)
    lea_alone = person_group_changes(
        scope.state, project, lea, administrator, standing(lea, pia, rita)
    )

    assert for_pia.addable == ()
    assert for_pia.removable == (readers,)
    assert for_rita.addable == (releasers, readers)
    assert for_rita.removable == (publishers,)
    assert for_ivo.addable == (register,)
    assert lea_alone.kept == {administrators: KeptMember.LAST_PROJECT_ADMINISTRATOR}
    assert lea_alone.removable == (leads,)
