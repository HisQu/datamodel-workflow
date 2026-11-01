"""Who manages whom and who may give what (permissions revision 3, GS-3 and GS-4; accepted by
Johannes on 1 Nov 2026): the order decides management only, nobody manages their own highest
group but a project's Administrators theirs, a child sits right below its parent, and a change
may give only what its actor may give. Pure: no database. Fictional names only."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from dmw.accounts.domain.group_management import (
    check_reorder,
    may_manage_group,
    may_manage_person,
    scope_list,
    ungivable,
)
from dmw.accounts.domain.groups import Group, GroupName
from dmw.accounts.domain.identifiers import GroupId
from dmw.accounts.domain.permission_sets import (
    INSTALLATION_PERMISSIONS,
    Grant,
    Override,
    Permission,
    SystemGroup,
    grants_of,
)
from dmw.accounts.domain.permission_state import (
    GroupInclusion,
    GroupOrder,
    GroupPermissions,
    PermissionState,
)
from dmw.accounts.domain.values import ItemKindName
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId, UserId

AT = datetime(2026, 11, 1, tzinfo=UTC)
ACTOR = UserId.generate()
TOOL = ItemKindName("tool")


class _Scope:
    """Builds one state: groups with their sets, members and orders."""

    def __init__(self) -> None:
        self.state = PermissionState(
            groups={}, permissions={}, members={}, inclusions={}, orders={}
        )

    def group(
        self,
        name: str,
        *grants: Permission,
        project: ProjectId | None = None,
        parent: GroupId | None = None,
        system: SystemGroup | None = None,
        people: tuple[UserId, ...] = (),
    ) -> GroupId:
        group = Group(
            id=GroupId.generate(),
            name=GroupName(name),
            project_id=project,
            parent_id=parent,
            created_by=ACTOR,
            created_at=AT,
        )
        self.state = self.state.with_group(
            group,
            GroupPermissions(
                group_id=group.id,
                project_id=project,
                system=system,
                grants=grants_of(*grants),
                changed_by=ACTOR,
                changed_at=AT,
            ),
        ).with_members(group.id, people)
        return group.id

    def order(self, project: ProjectId | None, *group_ids: GroupId) -> None:
        self.state = self.state.with_order(
            GroupOrder(project_id=project, group_ids=group_ids, revision=1)
        )


def _project_with_ranks() -> tuple[_Scope, ProjectId, dict[str, GroupId], dict[str, UserId]]:
    project = ProjectId.generate()
    people = {name: UserId.generate() for name in ("ada", "lea", "rob", "tim")}
    scope = _Scope()
    groups = {
        "administrators": scope.group(
            "Administrators",
            Permission.VIEW,
            Permission.MANAGE_PEOPLE,
            project=project,
            system=SystemGroup.PROJECT_ADMINISTRATORS,
            people=(people["ada"],),
        ),
        "leads": scope.group(
            "Leads",
            Permission.VIEW,
            Permission.MANAGE_PEOPLE,
            project=project,
            people=(people["lea"],),
        ),
        "reviewers": scope.group(
            "Reviewers", Permission.VIEW, project=project, people=(people["rob"],)
        ),
        "readers": scope.group(
            "Readers", Permission.VIEW, project=project, people=(people["tim"],)
        ),
    }
    scope.order(project, *groups.values())
    return scope, project, groups, people


def test_a_manager_manages_only_the_groups_below_their_highest() -> None:
    scope, project, groups, people = _project_with_ranks()

    def manages(group: str) -> bool:
        return may_manage_group(
            scope.state, groups[group], project_id=project, actor=people["lea"], administrator=False
        )

    assert (manages("administrators"), manages("leads")) == (False, False)
    assert (manages("reviewers"), manages("readers")) == (True, True)


def test_a_projects_administrators_manage_their_own_group() -> None:
    scope, project, groups, people = _project_with_ranks()

    assert may_manage_group(
        scope.state,
        groups["administrators"],
        project_id=project,
        actor=people["ada"],
        administrator=False,
    )


def test_the_installations_administrators_manage_every_group() -> None:
    scope, project, groups, _ = _project_with_ranks()

    assert may_manage_group(
        scope.state, groups["administrators"], project_id=project, actor=ACTOR, administrator=True
    )


def test_taking_someone_out_needs_their_highest_group_below_ones_own() -> None:
    scope, project, _, people = _project_with_ranks()

    def may(actor: str, target: str) -> bool:
        return may_manage_person(
            scope.state,
            people[target],
            project_id=project,
            actor=people[actor],
            administrator=False,
        )

    assert may("lea", "rob")
    assert not may("lea", "ada")
    assert not may("rob", "lea")


def test_the_installation_list_pins_its_ends_and_keeps_children_below_parents() -> None:
    scope = _Scope()
    everyone = scope.group("Everyone", system=SystemGroup.EVERYONE)
    historians = scope.group("Historians")
    administrators = scope.group("Administrators", system=SystemGroup.ADMINISTRATORS)
    students = scope.group("Students", parent=historians)
    editors = scope.group("Editors")
    scope.order(None, everyone, students, editors, historians, administrators)

    assert scope_list(scope.state, None) == (
        administrators,
        editors,
        historians,
        students,
        everyone,
    )


def test_a_reorder_moves_only_groups_below_ones_highest() -> None:
    scope, project, _, people = _project_with_ranks()
    order = scope_list(scope.state, project)
    swapped_below = (*order[:2], order[3], order[2])
    lea_above_administrators = (order[1], order[0], *order[2:])

    assert (
        check_reorder(scope.state, project, swapped_below, actor=people["lea"], administrator=False)
        == swapped_below
    )
    with pytest.raises(DmwError):
        check_reorder(
            scope.state, project, lea_above_administrators, actor=people["lea"], administrator=False
        )


def test_a_reorder_keeps_a_child_right_below_its_parent() -> None:
    scope = _Scope()
    historians = scope.group("Historians")
    students = scope.group("Students", parent=historians)
    editors = scope.group("Editors")
    scope.order(None, historians, students, editors)

    with pytest.raises(DmwError):
        check_reorder(
            scope.state, None, (historians, editors, students), actor=ACTOR, administrator=True
        )


def test_putting_someone_in_a_group_gives_only_what_the_actor_may_give() -> None:
    scope, project, _, people = _project_with_ranks()
    releasers = scope.group("Releasers", Permission.VIEW, Permission.RELEASE, project=project)
    newcomer = UserId.generate()

    after = scope.state.with_member(releasers, newcomer)

    missing = ungivable(scope.state, after, (newcomer,), actor=people["lea"], administrator=False)
    assert {scoped.grant for scoped in missing} == {Grant(Permission.RELEASE)}
    assert not ungivable(scope.state, after, (newcomer,), actor=ACTOR, administrator=True)


def test_curate_goes_with_managing_the_group() -> None:
    scope, project, _, people = _project_with_ranks()
    curators = scope.group("Curators", project=project)
    scope.state = scope.state.with_grants(curators, frozenset({Grant(Permission.CURATE, TOOL)}))
    reader = people["tim"]

    after = scope.state.with_member(curators, reader)

    assert not ungivable(scope.state, after, (reader,), actor=people["lea"], administrator=False)


def test_only_holders_of_manage_server_keys_switch_the_servers_keys_on() -> None:
    scope, project, _, people = _project_with_ranks()
    agents = scope.group("Agents", Permission.VIEW, project=project, people=(people["tim"],))
    scope.group("Budget", Permission.MANAGE_SERVER_KEYS, people=(people["rob"],))
    keys_on = scope.state.with_grants(agents, grants_of(Permission.VIEW, Permission.SERVER_KEYS))

    def may(actor: str) -> bool:
        return not ungivable(
            scope.state, keys_on, (people["tim"],), actor=people[actor], administrator=False
        )

    assert (may("lea"), may("rob")) == (False, True)


def test_a_group_with_the_servers_keys_takes_members_its_managers_choose() -> None:
    """Johannes, 28 Oct: "users that were added in the project settings to a group of people
    who are allowed to use paid server tokens"."""
    scope, project, _, people = _project_with_ranks()
    agents = scope.group("Agents", Permission.VIEW, Permission.SERVER_KEYS, project=project)
    joined = scope.state.with_member(agents, people["tim"])

    missing = ungivable(
        scope.state,
        joined,
        (people["tim"],),
        actor=people["lea"],
        administrator=False,
        joining=True,
    )

    assert not missing


def test_what_someone_holds_already_is_no_new_grant() -> None:
    scope, project, _, people = _project_with_ranks()
    second = scope.group("Second readers", Permission.VIEW, project=project)
    reader = people["tim"]

    after = scope.state.with_member(second, reader)

    assert not ungivable(scope.state, after, (reader,), actor=people["rob"], administrator=False)


def test_an_included_groups_off_here_takes_its_grant_away_in_that_project_only() -> None:
    scope = _Scope()
    historian = UserId.generate()
    historians = scope.group("Historians", Permission.VIEW, Permission.PROPOSE, people=(historian,))
    here, elsewhere = ProjectId.generate(), ProjectId.generate()
    off_here: dict[Grant, Override] = {Grant(Permission.PROPOSE): Override.OFF}
    for project, overrides in ((here, off_here), (elsewhere, {})):
        scope.state = scope.state.with_inclusion(
            GroupInclusion(
                project_id=project,
                group_id=historians,
                overrides=overrides,
                included_by=ACTOR,
                included_at=AT,
            )
        )

    def proposes(project: ProjectId) -> bool:
        return bool(
            scope.state.project_holdings(historian, project).holders(Grant(Permission.PROPOSE))
        )

    assert (proposes(here), proposes(elsewhere)) == (False, True)


def test_installation_permissions_are_held_through_installation_groups_only() -> None:
    scope = _Scope()
    project = ProjectId.generate()
    person = UserId.generate()
    scope.group("Creators", Permission.CREATE_PROJECTS, people=(person,))
    scope.group("Project helpers", Permission.VIEW, project=project, people=(person,))

    held = {
        holding_grant
        for holding in scope.state.installation_holdings(person)
        for holding_grant in holding.grants
    }

    assert held == grants_of(Permission.CREATE_PROJECTS)
    assert held <= grants_of(*INSTALLATION_PERMISSIONS)


def test_a_past_curator_may_view_through_everyone() -> None:
    from datetime import UTC, datetime  # noqa: PLC0415 - this test's own clock

    from dmw.accounts.domain.permission_history import ProjectPermissions  # noqa: PLC0415
    from dmw.kernel.ids import ItemId  # noqa: PLC0415

    curator = UserId.generate()
    then = ProjectPermissions(
        project_id=ProjectId.generate(),
        at=datetime(2026, 11, 1, tzinfo=UTC),
        held={curator: frozenset({Grant(Permission.CURATE, TOOL)})},
        curations=(),
        everyone=grants_of(Permission.VIEW),
    )

    assert then.curators_of(TOOL, ItemId.generate()) == {curator}


def test_a_past_item_curator_in_no_group_may_view_through_everyone() -> None:
    from datetime import UTC, datetime  # noqa: PLC0415 - this test's own clock

    from dmw.accounts.domain.identifiers import CuratorAssignmentId  # noqa: PLC0415
    from dmw.accounts.domain.permission_history import (  # noqa: PLC0415
        HeldCuration,
        ProjectPermissions,
    )
    from dmw.accounts.domain.projects import CurationScope  # noqa: PLC0415
    from dmw.kernel.ids import ItemId  # noqa: PLC0415

    curator, item = UserId.generate(), ItemId.generate()
    then = ProjectPermissions(
        project_id=ProjectId.generate(),
        at=datetime(2026, 11, 1, tzinfo=UTC),
        held={},
        curations=(
            HeldCuration(
                assignment_id=CuratorAssignmentId.generate(),
                user_id=curator,
                scope=CurationScope(TOOL, item),
            ),
        ),
        everyone=grants_of(Permission.VIEW),
    )

    assert then.curators_of(TOOL, item) == {curator}
