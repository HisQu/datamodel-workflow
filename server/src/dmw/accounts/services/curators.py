"""Item curators: one person who reviews changes to one item (FR-ACCESS-3), and who curates
each kind. Curating a whole kind is a group's grant (permissions revision 3); kind-wide
assignments made before stay stored and decide nothing."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.identifiers import CuratorAssignmentId
from dmw.accounts.domain.permission_sets import Grant, Permission
from dmw.accounts.domain.permissions import Action, ProjectResource
from dmw.accounts.domain.projects import CuratorAssignment
from dmw.accounts.domain.values import invalid_value
from dmw.accounts.services.shared_lookups import (
    ResourceKindName,
    already_exists,
    existing_project,
    not_found,
)
from dmw.kernel.events import ProjectAccessChanged

if TYPE_CHECKING:
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.domain.projects import CurationScope
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.accounts.services.permission_reader import PermissionReader
    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import ProjectId, UserId


@final
class CuratorService:
    __slots__ = ("_access", "_clock", "_events", "_history", "_reader", "_storage")

    def __init__(  # noqa: PLR0913 - the module's services, by keyword
        self,
        *,
        storage: AccountRecords,
        access: AccessControl,
        clock: Clock,
        history: PermissionHistoryService,
        reader: PermissionReader,
        events: EventBus,
    ) -> None:
        self._events = events
        self._reader = reader
        self._storage = storage
        self._access = access
        self._clock = clock
        self._history = history

    async def list_assignments(
        self, principal: Principal, project_id: ProjectId
    ) -> list[CuratorAssignment]:
        await self._access.require(principal, Action.READ_PROJECT, ProjectResource(project_id))
        await existing_project(self._storage.projects, project_id)
        assignments = await self._storage.curator_assignments.list_for(project_id)
        return [assignment for assignment in assignments if assignment.scope.item_id is not None]

    async def kind_curators(self, project_id: ProjectId) -> dict[str, frozenset[UserId]]:
        """Each item kind's curators, by kind name: everyone a group lets curate it and view
        the project, as the permission check counts them. For derived data the content module
        builds (the process graph, process-governance.md PG-2), which names curators by user ID
        only; whoever reads that graph has passed `read_project`."""
        return {
            str(kind): users
            for kind, users in (await self._reader.kind_curators(project_id)).items()
            if users
        }

    async def assign(
        self, principal: Principal, project_id: ProjectId, user_id: UserId, scope: CurationScope
    ) -> CuratorAssignment:
        """Make someone who may view the project the curator of one item. A whole kind is
        curated through a group."""
        await self._access.require(principal, Action.MANAGE_CURATORS, ProjectResource(project_id))
        await existing_project(self._storage.projects, project_id)
        if scope.item_id is None:
            raise invalid_value(
                field="scope",
                rule="item_curator",
                message="A whole kind is curated through a group, such as Curators.",
            )
        if user_id not in await self._reader.holders_in(project_id, Grant(Permission.VIEW)):
            raise not_found(
                ResourceKindName.MEMBERSHIP, "Only people who may view the project can curate."
            )
        return await self.grant(project_id, user_id, scope, actor=principal.user_id)

    async def grant(
        self, project_id: ProjectId, user_id: UserId, scope: CurationScope, *, actor: UserId
    ) -> CuratorAssignment:
        """Store the assignment and its history event, without checks: for callers that
        checked that `actor` may and that `user_id` is a member."""
        assignment = CuratorAssignment(
            id=CuratorAssignmentId.generate(),
            project_id=project_id,
            user_id=user_id,
            scope=scope,
            assigned_by=actor,
            assigned_at=self._clock.now(),
        )
        if not await self._storage.curator_assignments.insert(assignment):
            raise already_exists(
                ResourceKindName.CURATOR_ASSIGNMENT, "This member curates this scope already."
            )
        await self._history.curation_granted(assignment, actor=actor)
        await self._access_changed(project_id, user_id)
        return assignment

    async def remove(
        self, principal: Principal, project_id: ProjectId, assignment_id: CuratorAssignmentId
    ) -> None:
        await self._access.require(principal, Action.MANAGE_CURATORS, ProjectResource(project_id))
        assignments = await self._storage.curator_assignments.list_for(project_id)
        assignment = next((item for item in assignments if item.id == assignment_id), None)
        if assignment is None or not await self._storage.curator_assignments.delete(
            project_id, assignment_id
        ):
            raise not_found(
                ResourceKindName.CURATOR_ASSIGNMENT, "The project has no such curator assignment."
            )
        await self._history.curation_revoked(assignment, actor=principal.user_id)
        await self._access_changed(project_id, assignment.user_id)

    async def _access_changed(self, project_id: ProjectId, user_id: UserId) -> None:
        """Curating one item is what someone may do there (SOT-01c)."""
        await self._events.publish(
            ProjectAccessChanged(
                user_ids=frozenset({user_id}),
                project_ids=frozenset({project_id}),
                at=self._clock.now(),
            )
        )
