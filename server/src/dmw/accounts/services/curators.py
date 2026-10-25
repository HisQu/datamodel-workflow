"""Curator assignments: who reviews which kind of item, or which item (FR-ACCESS-3)."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.identifiers import CuratorAssignmentId
from dmw.accounts.domain.permissions import Action, ProjectResource
from dmw.accounts.domain.projects import CuratorAssignment
from dmw.accounts.services.shared_lookups import (
    ResourceKindName,
    already_exists,
    existing_project,
    not_found,
)
from dmw.kernel.persistence.documents import InsertOutcome

if TYPE_CHECKING:
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.domain.projects import CurationScope
    from dmw.accounts.persistence.storage import AccountsStorage
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.kernel.ids import ProjectId, UserId


@final
class CuratorService:
    __slots__ = ("_access", "_clock", "_history", "_storage")

    def __init__(
        self,
        *,
        storage: AccountsStorage,
        access: AccessControl,
        clock: Clock,
        history: PermissionHistoryService,
    ) -> None:
        self._storage = storage
        self._access = access
        self._clock = clock
        self._history = history

    async def list_assignments(
        self, principal: Principal, project_id: ProjectId
    ) -> list[CuratorAssignment]:
        await self._access.require(principal, Action.READ_PROJECT, ProjectResource(project_id))
        await existing_project(self._storage.projects, project_id)
        return await self._storage.curator_assignments.list_for(project_id)

    async def kind_curators(self, project_id: ProjectId) -> dict[str, frozenset[UserId]]:
        """Each item kind's kind-wide curators, by kind name. For derived data the content
        module builds (the process graph, process-governance.md PG-2), which names curators
        by user ID only; whoever reads that graph has passed `read_project` there."""
        curators: dict[str, set[UserId]] = {}
        for assignment in await self._storage.curator_assignments.list_for(project_id):
            if assignment.scope.item_id is None:
                curators.setdefault(str(assignment.scope.item_kind), set()).add(assignment.user_id)
        return {kind: frozenset(users) for kind, users in curators.items()}

    async def assign(
        self, principal: Principal, project_id: ProjectId, user_id: UserId, scope: CurationScope
    ) -> CuratorAssignment:
        """Make a project member a curator of `scope`."""
        await self._access.require(principal, Action.MANAGE_CURATORS, ProjectResource(project_id))
        await existing_project(self._storage.projects, project_id)
        if await self._storage.memberships.find(project_id, user_id) is None:
            raise not_found(
                ResourceKindName.MEMBERSHIP, "Only members of the project can be its curators."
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
        if (
            await self._storage.curator_assignments.insert(assignment)
            is InsertOutcome.DUPLICATE_KEY
        ):
            raise already_exists(
                ResourceKindName.CURATOR_ASSIGNMENT, "This member curates this scope already."
            )
        await self._history.curation_granted(assignment, actor=actor)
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
