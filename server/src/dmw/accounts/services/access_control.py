"""`AccessControl`: every permission check of DMW (FR-ACCESS-3), answered by `assess` over
groups as permission sets (permissions revision 3, accepted by Johannes on 1 Nov 2026).

It reads what one question needs (`PermissionReader.for_person`), the project's state and
whether it is DMW's own, and asks the pure `assess`. A deleted project is gone for everyone
(F121): `require` answers it as not found. A refusal for a missing permission carries what
would open it (`AccessRemedies`, GS-8).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.access_remedies import Person, served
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
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue

    from dmw.accounts.domain.access_remedies import AccessAction
    from dmw.accounts.domain.assessment import AccessDecision
    from dmw.accounts.domain.groups import CoveringGrant
    from dmw.accounts.domain.permission_state import PermissionState
    from dmw.accounts.domain.permissions import Principal, Resource
    from dmw.accounts.persistence.ports.identity import UserRecords
    from dmw.accounts.persistence.ports.projects import CuratorAssignmentRecords, ProjectRecords
    from dmw.accounts.services.access_requests.remedies import AccessRemedies
    from dmw.accounts.services.permission_reader import PermissionReader
    from dmw.kernel.action_decisions import AccessRemedy
    from dmw.kernel.ids import ProjectId, UserId


@final
class AccessControl:
    __slots__ = (
        "_curator_assignments",
        "_installation",
        "_projects",
        "_reader",
        "_remedies",
        "_users",
    )

    def __init__(
        self,
        reader: PermissionReader,
        *,
        projects: ProjectRecords,
        users: UserRecords,
        curator_assignments: CuratorAssignmentRecords,
        remedies: AccessRemedies,
    ) -> None:
        self._reader = reader
        self._projects = projects
        self._users = users
        self._curator_assignments = curator_assignments
        self._remedies = remedies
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
        """Return if permitted; otherwise raise `PERMISSION_DENIED` with the refusal, its
        concern and what would open it, or `RESOURCE_NOT_FOUND` for a deleted project, which
        is gone for everyone (F121)."""
        project_id = project_id_of(resource)
        if project_id is not None:
            project = await self._projects.find_by_id(project_id)
            if project is not None and project.state is not ProjectState.ACTIVE:
                raise not_found(ResourceKindName.PROJECT, "This project was deleted.")
        details = await self.refusal_details(principal, action, resource)
        if details is not None:
            raise DmwError(
                ErrorCode.PERMISSION_DENIED,
                f"You may not {action.value.replace('_', ' ')} here.",
                details=details,
            )

    async def refusal_details(
        self, principal: Principal, action: Action, resource: Resource
    ) -> dict[str, JsonValue] | None:
        """None if permitted; otherwise what every refusal carries: the action, the refusal,
        its concern and what would open it (GS-8). A use case with its own error code raises
        these with it."""
        decision = await self.decide(principal, action, resource)
        if decision.allowed:
            return None
        (refused,) = await self._served(principal, (decision,), resource)
        return {
            "action": action.value,
            "resource_kind": resource_kind_of(resource).value,
            "refusal": str(refused.refusal),
            "concern": str(refused.concern),
            "remedy": None if refused.remedy is None else refused.remedy.model_dump(),
        }

    async def served_decisions(
        self,
        principal: Principal,
        resource: Resource,
        actions: Sequence[Action] | None = None,
    ) -> list[AccessAction]:
        """The actions, by default every one that applies to the resource's kind, as the web
        offers them (SOT-02): allowed, or refused with why and what would open it."""
        asked = _actions_of(resource) if actions is None else tuple(actions)
        decisions = await self._decisions(principal, asked, resource)
        return await self._served(principal, decisions, resource)

    async def people_remedies(
        self, project_id: ProjectId, refused: Mapping[Principal, Sequence[Action]]
    ) -> dict[UserId, dict[Action, AccessRemedy]]:
        """What would open each person's refused project actions, over one read of the
        state: for the viewer sections module C sends many followers at once. Each remedy is
        for the grant `assess` says is missing, as the REST read serves it."""
        state = await self._reader.whole()
        resource = ProjectResource(project_id)
        missing: dict[Principal, dict[Action, Grant]] = {}
        for principal, actions in refused.items():
            decisions = await self._assessed(
                principal, [(action, resource) for action in actions], project_id, state
            )
            missing[principal] = {
                decision.action: decision.refusal.missing
                for decision in decisions
                if decision.refusal is not None and decision.refusal.missing is not None
            }
        named = await self._remedies.named(
            (
                Person(
                    user_id=principal.user_id,
                    administrator=principal.account_role is AccountRole.ADMINISTRATOR,
                )
                for principal in missing
            ),
            {grant for grants in missing.values() for grant in grants.values()},
            project=await self.project_facts(project_id),
        )
        return {
            principal.user_id: {
                action: named[principal.user_id][grant] for action, grant in grants.items()
            }
            for principal, grants in missing.items()
            if principal.user_id in named
        }

    async def permitted_actions(
        self, principal: Principal, resource: Resource
    ) -> frozenset[Action]:
        """Every action that applies to the resource's kind and that the principal may take."""
        decisions = await self._decisions(principal, _actions_of(resource), resource)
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

    async def _served(
        self, principal: Principal, decisions: Sequence[AccessDecision], resource: Resource
    ) -> list[AccessAction]:
        """The decisions with their remedies, named only to someone who may read the project
        (R3-5)."""
        missing = {
            decision.refusal.missing
            for decision in decisions
            if decision.refusal is not None and decision.refusal.missing is not None
        }
        remedies: dict[Grant, AccessRemedy] = {}
        if missing:
            project_id = project_id_of(resource)
            facts = None if project_id is None else await self.project_facts(project_id)
            person = Person(
                user_id=principal.user_id,
                administrator=principal.account_role is AccountRole.ADMINISTRATOR,
            )
            named = await self._remedies.named((person,), missing, project=facts)
            remedies = named.get(principal.user_id, {})
        return [
            served(
                decision,
                None
                if decision.refusal is None or decision.refusal.missing is None
                else remedies[decision.refusal.missing],
            )
            for decision in decisions
        ]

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
            facts = await self.project_facts(project_id)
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

    async def project_givers(self, project_id: ProjectId, *, viewer: UserId) -> list[str]:
        """Who besides `viewer` may add a newcomer to one of the project's groups, by name."""
        return await self._remedies.givers(await self.project_facts(project_id), viewer=viewer)

    async def project_facts(self, project_id: ProjectId) -> ProjectFacts:
        """The project's state and whether it is DMW's own, as `assess` takes them."""
        project = await self._projects.find_by_id(project_id)
        # A project without a record answers as before: the use case says it doesn't exist.
        return ProjectFacts(
            project_id=project_id,
            state=ProjectState.ACTIVE if project is None else project.state,
            installation_owned=project is not None and project.installation_owned,
        )

    async def _installation_account(self) -> UserId | None:
        """The installation's account never changes once it exists, so it is read until then."""
        if self._installation is None:
            installation = await self._users.find_installation()
            if installation is not None:
                self._installation = installation.id
        return self._installation


def _actions_of(resource: Resource) -> tuple[Action, ...]:
    """The actions that apply to the resource's kind."""
    kind = resource_kind_of(resource)
    return tuple(action for action, of in ACTION_RESOURCE_KINDS.items() if of is kind)
