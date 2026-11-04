"""`AccessListService`: what the access screens read (permissions revision 3, R3-3; accepted by
Johannes on 1 Nov 2026): a project's or the installation's ordered list of groups, its people,
and one person's access panel, whose answers are the permission check's own (`assess`).

Anyone who may read a project sees its list and its people (GR-4); the installation's list is
for those who manage accounts. What the viewer may manage or give is marked, so screens offer
only that; the writes check it again (`PermissionGroupService`).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.accounts.domain.access_views import Viewer, access_list, panel_grants, person_panel
from dmw.accounts.domain.permission_sets import PERMISSION_ACTIONS, STARTER_GROUP_NAMES
from dmw.accounts.domain.permissions import (
    Action,
    InstallationResource,
    ItemResource,
    Principal,
    ProjectResource,
)
from dmw.accounts.domain.users import AccountRole, AccountState
from dmw.accounts.services.permission_groups.starter import STARTER_GROUPS, starter_presets
from dmw.accounts.services.shared_lookups import existing_project, existing_user
from dmw.kernel.ids import ItemId

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from dmw.accounts.domain.access_views import AccessList, PersonPanel
    from dmw.accounts.domain.assessment import AccessDecision
    from dmw.accounts.domain.groups import Group
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.permission_sets import Grant, GrantSet, SystemGroup
    from dmw.accounts.domain.users import User
    from dmw.accounts.domain.values import ItemKindName
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.permission_reader import PermissionReader
    from dmw.kernel.ids import ProjectId, UserId


@dataclass(frozen=True, slots=True, kw_only=True)
class AccessListView:
    access: AccessList
    groups: Mapping[GroupId, Group]
    """Every group the list names: listed, includable, and the groups inside them."""
    people: Mapping[UserId, User]
    item_kinds: tuple[ItemKindName, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class PersonPanelView:
    panel: PersonPanel
    user: User
    groups: Mapping[GroupId, Group]
    managers: tuple[User, ...]
    """The active people in the panel's manager groups, which rank above the person's own: who
    may change their access here (C12)."""


@dataclass(frozen=True, slots=True, kw_only=True)
class StarterGroupView:
    system: SystemGroup
    name: str
    grants: GrantSet


@final
class AccessListService:
    __slots__ = ("_access", "_curatable_kinds", "_reader", "_storage")

    def __init__(
        self,
        *,
        storage: AccountRecords,
        reader: PermissionReader,
        access: AccessControl,
        curatable_kinds: frozenset[ItemKindName],
    ) -> None:
        self._storage = storage
        self._reader = reader
        self._access = access
        self._curatable_kinds = curatable_kinds

    async def project_list(self, principal: Principal, project_id: ProjectId) -> AccessListView:
        """The project's groups, first on top, and its people. Needs `read_project`."""
        resource = ProjectResource(project_id)
        await self._access.require(principal, Action.READ_PROJECT, resource)
        await existing_project(self._storage.projects, project_id)
        may_manage = await self._access.can(principal, Action.MANAGE_MEMBERS, resource)
        may_manage_accounts = await self._access.can(
            principal, Action.MANAGE_ACCOUNTS, InstallationResource()
        )
        return await self._view(
            principal, project_id, may_manage=may_manage, may_manage_accounts=may_manage_accounts
        )

    def starter_groups(self) -> tuple[StarterGroupView, ...]:
        """The groups every new project starts with and what each allows (GS-5), in their
        order: what "New projects start with" shows. The same for everyone signed in."""
        presets = starter_presets(self._curatable_kinds)
        return tuple(
            StarterGroupView(
                system=system, name=STARTER_GROUP_NAMES[system], grants=presets[system]
            )
            for system in STARTER_GROUPS
        )

    async def installation_list(self, principal: Principal) -> AccessListView:
        """The installation's groups, Administrators on top and Everyone last."""
        await self._access.require(principal, Action.MANAGE_ACCOUNTS, InstallationResource())
        return await self._view(principal, None, may_manage=True, may_manage_accounts=True)

    async def person_panel(
        self, principal: Principal, project_id: ProjectId, user_id: UserId
    ) -> PersonPanelView:
        """Every project permission of one person, with the groups and paths that give it or
        would (R3-2). Needs `read_project`."""
        await self._access.require(principal, Action.READ_PROJECT, ProjectResource(project_id))
        await existing_project(self._storage.projects, project_id)
        user = await existing_user(self._storage.users, user_id)
        subject = Principal(user_id=user.id, account_role=user.account_role)
        grants = panel_grants(self._curatable_kinds)
        answers = await self._access.decide_in_project(
            subject,
            project_id,
            [(_asked_action(grant), _asked_resource(project_id, grant)) for grant in grants],
        )
        decisions: dict[Grant, AccessDecision] = dict(zip(grants, answers, strict=True))
        state = await self._reader.whole(item_curations_in=project_id)
        panel = person_panel(state, project_id, user.id, decisions)
        reached = {person for group in panel.managers for person in state.people_in(group)}
        return PersonPanelView(
            panel=panel,
            user=user,
            groups=state.groups,
            managers=tuple(
                account
                for account in await self._storage.users.list_joinable()
                if account.id in reached
            ),
        )

    async def reviewers(
        self, principal: Principal, project_id: ProjectId, item_kind: ItemKindName, item_id: ItemId
    ) -> list[User]:
        """Who may review changes to the item now, as the permission check answers it for each
        active person the project's list reaches: for "ask someone" (R3-2's "Who can review
        this?"). Needs `read_project`."""
        resource = ProjectResource(project_id)
        await self._access.require(principal, Action.READ_PROJECT, resource)
        await existing_project(self._storage.projects, project_id)
        item = ItemResource(project_id=project_id, item_kind=item_kind, item_id=item_id)
        view = await self._view(principal, project_id, may_manage=False, may_manage_accounts=False)
        reached = {person.user_id for person in view.access.people}
        return [
            user
            for user in sorted(view.people.values(), key=lambda user: str(user.display_name))
            if user.id in reached
            and user.state is AccountState.ACTIVE
            and await self._access.can(
                Principal(user_id=user.id, account_role=user.account_role),
                Action.REVIEW_CHANGE,
                item,
            )
        ]

    async def _view(
        self,
        principal: Principal,
        project_id: ProjectId | None,
        *,
        may_manage: bool,
        may_manage_accounts: bool,
    ) -> AccessListView:
        state = await self._reader.whole(item_curations_in=project_id)
        installation = await self._storage.users.find_installation()
        accounts = [
            *await self._storage.users.list_all(),
            *([installation] if installation else []),
        ]
        # The installation's own account is in its project's groups too, and lists say so.
        users = {user.id: user for user in accounts}
        viewer = Viewer(
            user_id=principal.user_id,
            administrator=principal.account_role is AccountRole.ADMINISTRATOR,
            may_manage=may_manage,
            may_manage_accounts=may_manage_accounts,
        )
        listed = access_list(state, project_id, viewer, accounts=users)
        named = _named_people(listed)
        return AccessListView(
            access=listed,
            groups=state.groups,
            people={user_id: users[user_id] for user_id in named if user_id in users},
            item_kinds=tuple(sorted(self._curatable_kinds, key=str)),
        )


def _named_people(listed: AccessList) -> Iterable[UserId]:
    for group in listed.groups:
        yield from group.members
        yield from group.people
    for person in listed.people:
        yield person.user_id


def _asked_action(grant: Grant) -> Action:
    """One action of the permission: every action of a permission is decided alike."""
    return min(PERMISSION_ACTIONS[grant.permission], key=lambda action: action.value)


def _asked_resource(project_id: ProjectId, grant: Grant) -> ProjectResource | ItemResource:
    """Curate is asked about an item of its kind that nobody curates on their own, so the
    answer is the kind's."""
    if grant.kind is not None:
        return ItemResource(project_id=project_id, item_kind=grant.kind, item_id=ItemId.generate())
    return ProjectResource(project_id)
