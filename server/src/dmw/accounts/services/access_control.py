"""`AccessControl`: every permission check of DMW (FR-ACCESS-3), answered by `assess` over
groups as permission sets (permissions revision 3, accepted by Johannes on 1 Nov 2026).

It reads what one question needs (`PermissionReader.for_person`), the project's state and
whether it is DMW's own, and asks the pure `assess`. A deleted project is gone for everyone
(F121): `require` answers it as not found.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.assessment import ProjectFacts, Subject, assess
from dmw.accounts.domain.groups import GroupCurationReference
from dmw.accounts.domain.permission_sets import Grant, Permission
from dmw.accounts.domain.permissions import (
    ACTION_RESOURCE_KINDS,
    Action,
    ItemResource,
    ProjectResource,
    project_id_of,
    resource_kind_of,
)
from dmw.accounts.domain.project_lifecycle import ProjectState
from dmw.accounts.domain.users import AccountRole
from dmw.accounts.services.shared_lookups import ResourceKindName, not_found
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.accounts.domain.assessment import AccessDecision
    from dmw.accounts.domain.groups import CoveringGrant
    from dmw.accounts.domain.permission_state import PermissionState
    from dmw.accounts.domain.permissions import Principal, Resource
    from dmw.accounts.persistence.ports.identity import UserRecords
    from dmw.accounts.persistence.ports.projects import CuratorAssignmentRecords, ProjectRecords
    from dmw.accounts.services.permission_reader import PermissionReader
    from dmw.kernel.ids import ProjectId, UserId


@final
class AccessControl:
    __slots__ = ("_curator_assignments", "_installation", "_projects", "_reader", "_users")

    def __init__(
        self,
        reader: PermissionReader,
        *,
        projects: ProjectRecords,
        users: UserRecords,
        curator_assignments: CuratorAssignmentRecords,
    ) -> None:
        self._reader = reader
        self._projects = projects
        self._users = users
        self._curator_assignments = curator_assignments
        self._installation: UserId | None = None

    async def decide(
        self, principal: Principal, action: Action, resource: Resource
    ) -> AccessDecision:
        """Whether the principal may take the action, and why (GS-6)."""
        (decision,) = await self._decisions(principal, (action,), resource)
        return decision

    async def can(self, principal: Principal, action: Action, resource: Resource) -> bool:
        return (await self.decide(principal, action, resource)).allowed

    async def require(self, principal: Principal, action: Action, resource: Resource) -> None:
        """Return if permitted; otherwise raise `PERMISSION_DENIED`, or `RESOURCE_NOT_FOUND`
        for a deleted project, which is gone for everyone (F121)."""
        project_id = project_id_of(resource)
        if project_id is not None:
            project = await self._projects.find_by_id(project_id)
            if project is not None and project.state is not ProjectState.ACTIVE:
                raise not_found(ResourceKindName.PROJECT, "This project was deleted.")
        if not (await self.decide(principal, action, resource)).allowed:
            raise DmwError(
                ErrorCode.PERMISSION_DENIED,
                f"You may not {action.value.replace('_', ' ')} here.",
                details={
                    "action": action.value,
                    "resource_kind": resource_kind_of(resource).value,
                },
            )

    async def permitted_actions(
        self, principal: Principal, resource: Resource
    ) -> frozenset[Action]:
        """Every action that applies to the resource's kind and that the principal may take."""
        kind = resource_kind_of(resource)
        actions = tuple(action for action, of in ACTION_RESOURCE_KINDS.items() if of is kind)
        decisions = await self._decisions(principal, actions, resource)
        return frozenset(decision.action for decision in decisions if decision.allowed)

    async def covering_grants(
        self, principal: Principal, item: ItemResource
    ) -> tuple[CoveringGrant, ...]:
        """What lets the principal review `item` now: the groups that let them curate its kind,
        and their own curation of the item (F133); empty if they may not. A review decision
        stores these, so it keeps saying what its reviewer held when deciding (Q-67)."""
        state = await self._state(principal, item)
        (decision,) = await self._assessed(
            principal, ((Action.REVIEW_CHANGE, item),), item.project_id, state
        )
        if not decision.allowed:
            return ()
        holdings = state.project_holdings(principal.user_id, item.project_id)
        groups = holdings.holders(Grant(Permission.CURATE, item.item_kind))
        assignments = await self._curator_assignments.list_for(
            item.project_id, user_id=principal.user_id
        )
        return (
            *(
                assignment.id
                for assignment in assignments
                if assignment.scope.item_id is not None
                and assignment.scope.covers(item.item_kind, item.item_id)
            ),
            *(
                GroupCurationReference(group_id=group_id, item_kind=item.item_kind)
                for group_id in groups
            ),
        )

    async def decide_in_project(
        self,
        principal: Principal,
        project_id: ProjectId,
        questions: Sequence[tuple[Action, ProjectResource | ItemResource]],
    ) -> tuple[AccessDecision, ...]:
        """Many questions about one project over one read, as the access panel asks them."""
        state = await self._reader.for_person(
            principal.user_id,
            administrator=principal.account_role is AccountRole.ADMINISTRATOR,
            project_id=project_id,
            with_item_curations=True,
        )
        return await self._assessed(principal, questions, project_id, state)

    async def _decisions(
        self, principal: Principal, actions: tuple[Action, ...], resource: Resource
    ) -> tuple[AccessDecision, ...]:
        questions = tuple((action, resource) for action in actions)
        state = await self._state(principal, resource)
        return await self._assessed(principal, questions, project_id_of(resource), state)

    async def _state(self, principal: Principal, resource: Resource) -> PermissionState:
        return await self._reader.for_person(
            principal.user_id,
            administrator=principal.account_role is AccountRole.ADMINISTRATOR,
            project_id=project_id_of(resource),
            with_item_curations=isinstance(resource, ItemResource),
        )

    async def _assessed(
        self,
        principal: Principal,
        questions: Sequence[tuple[Action, Resource]],
        project_id: ProjectId | None,
        state: PermissionState,
    ) -> tuple[AccessDecision, ...]:
        """`assess` for questions that all concern `project_id`, or the installation."""
        subject = Subject(
            user_id=principal.user_id,
            administrator=principal.account_role is AccountRole.ADMINISTRATOR,
            installation=principal.user_id == await self._installation_account(),
        )
        installation_holdings = state.installation_holdings(principal.user_id)
        facts = None
        holdings = None
        if project_id is not None:
            project = await self._projects.find_by_id(project_id)
            # A project without a record answers as before: the use case says it doesn't exist.
            facts = ProjectFacts(
                project_id=project_id,
                state=ProjectState.ACTIVE if project is None else project.state,
                installation_owned=project is not None and project.installation_owned,
            )
            holdings = state.project_holdings(principal.user_id, project_id)
        return tuple(
            assess(
                subject,
                action,
                resource,
                project=facts,
                project_holdings=holdings,
                installation_holdings=installation_holdings,
            )
            for action, resource in questions
        )

    async def _installation_account(self) -> UserId | None:
        """The installation's account never changes once it exists, so it is read until then."""
        if self._installation is None:
            installation = await self._users.find_installation()
            if installation is not None:
                self._installation = installation.id
        return self._installation
