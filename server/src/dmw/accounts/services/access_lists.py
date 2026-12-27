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

from dmw.accounts.domain.access_views import access_list, panel_grants, person_panel
from dmw.accounts.domain.group_management import KEPT_ACTIVE_GROUPS, active_person, scope_list
from dmw.accounts.domain.member_changes import AccountStanding, Viewer
from dmw.accounts.domain.permission_sets import (
    PERMISSION_ACTIONS,
    PROJECT_GROUP_GRANTS,
    STARTER_GROUP_NAMES,
)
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
    from dmw.accounts.domain.permission_state import PermissionState
    from dmw.accounts.domain.permissions import Resource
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
    may_curate_items: bool
    """They can be made the curator of single items here, as assigning checks."""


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
        viewer = await self._viewer(principal, may_manage=may_manage)
        return await self._view(project_id, viewer)

    def starter_groups(self) -> tuple[StarterGroupView, ...]:
        """The groups every new project starts with and what each allows (GS-5), in their
        order: what "New projects start with" shows, View included as every project group gives
        it (PRV-173). The same for everyone signed in."""
        presets = starter_presets(self._curatable_kinds)
        return tuple(
            StarterGroupView(
                system=system,
                name=STARTER_GROUP_NAMES[system],
                grants=presets[system] | PROJECT_GROUP_GRANTS,
            )
            for system in STARTER_GROUPS
        )

    async def installation_list(self, principal: Principal) -> AccessListView:
        """The installation's groups, Administrators on top and Everyone last."""
        await self._access.require(principal, Action.MANAGE_ACCOUNTS, InstallationResource())
        return await self._view(None, await self._viewer(principal, may_manage=True))

    async def person_panel(
        self, principal: Principal, project_id: ProjectId, user_id: UserId
    ) -> PersonPanelView:
        """Every project permission of one person, with the groups and paths that give it or
        would (R3-2), and what the viewer may change of their groups. Needs `read_project`."""
        resource = ProjectResource(project_id)
        await self._access.require(principal, Action.READ_PROJECT, resource)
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
        viewer = await self._viewer(
            principal, may_manage=await self._access.can(principal, Action.MANAGE_MEMBERS, resource)
        )
        panel = person_panel(
            state,
            project_id,
            user.id,
            decisions,
            viewer=viewer,
            standing=await self._standing(state, scope_list(state, project_id)),
            joinable=await self._storage.users.find_joinable(user.id) is not None,
        )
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
            may_curate_items=await self._reader.may_curate_items(project_id, user.id, state=state),
        )

    async def reviewers(
        self, principal: Principal, project_id: ProjectId, item_kind: ItemKindName, item_id: ItemId
    ) -> list[User]:
        """Who may review changes to the item now: for "ask someone" (R3-2's "Who can review
        this?"). Needs `read_project`."""
        item = ItemResource(project_id=project_id, item_kind=item_kind, item_id=item_id)
        return await self.people_who_may(principal, project_id, Action.REVIEW_CHANGE, item)

    async def people_who_may(
        self, principal: Principal, project_id: ProjectId, action: Action, resource: Resource
    ) -> list[User]:
        """Who may take `action` on `resource` now, as the permission check answers it for each
        active person the project's list reaches, by name. Needs `read_project`."""
        await self._access.require(principal, Action.READ_PROJECT, ProjectResource(project_id))
        await existing_project(self._storage.projects, project_id)
        view = await self._view(project_id, await self._viewer(principal, may_manage=False))
        reached = {person.user_id for person in view.access.people}
        return [
            user
            for user in sorted(view.people.values(), key=lambda user: str(user.display_name))
            if user.id in reached
            and user.state is AccountState.ACTIVE
            and await self._access.can(
                Principal(user_id=user.id, account_role=user.account_role), action, resource
            )
        ]

    async def _viewer(self, principal: Principal, *, may_manage: bool) -> Viewer:
        """Who reads, with the scope's manage permission and the installation's."""
        return Viewer(
            user_id=principal.user_id,
            administrator=principal.account_role is AccountRole.ADMINISTRATOR,
            may_manage=may_manage,
            may_manage_accounts=await self._access.can(
                principal, Action.MANAGE_ACCOUNTS, InstallationResource()
            ),
        )

    async def _standing(self, state: PermissionState, groups: Iterable[GroupId]) -> AccountStanding:
        """What taking people out of `groups` reads of their accounts (`kept_member`)."""
        installation = await self._storage.users.find_installation()
        kept = {
            user_id
            for group_id in groups
            if (record := state.permissions.get(group_id)) is not None
            and record.system in KEPT_ACTIVE_GROUPS
            for user_id in state.members.get(group_id, frozenset())
        }
        users = await self._storage.users.find_by_ids(kept)
        return AccountStanding(
            active=frozenset(user.id for user in users.values() if active_person(user)),
            installation=installation.id if installation is not None else None,
        )

    async def _view(self, project_id: ProjectId | None, viewer: Viewer) -> AccessListView:
        state = await self._reader.whole(item_curations_in=project_id)
        installation = await self._storage.users.find_installation()
        accounts = [
            *await self._storage.users.list_all(),
            *([installation] if installation else []),
        ]
        # The installation's own account is in its project's groups too, and lists say so.
        users = {user.id: user for user in accounts}
        standing = AccountStanding(
            active=frozenset(user.id for user in accounts if active_person(user)),
            installation=installation.id if installation is not None else None,
        )
        listed = access_list(state, project_id, viewer, accounts=users, standing=standing)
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
