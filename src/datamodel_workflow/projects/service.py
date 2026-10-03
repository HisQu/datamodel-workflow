"""Application service for installed project configuration and membership."""

import json
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import ResourceNotFound
from .administration import (
    ProjectActor,
    ProjectAdministrationPolicy,
    ProjectConflict,
    ProjectRevision,
    ProjectState,
    remove_member,
    require_permission,
    granted_permissions,
    revision_sha256,
    seed_project_state,
    update_configuration,
    update_member,
    ProjectMember,
)
from .config import ProjectConfig
from .permissions import Permission
from .ports import ProjectAccounts, ProjectStore


class ProjectCommand(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    expected_revision: int = Field(ge=0)
    operation_id: str = Field(min_length=1, max_length=200)
    reason: str = Field(min_length=1, max_length=2000)

    @field_validator("reason")
    @classmethod
    def meaningful_reason(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("A reason is required")
        return value


class ProjectService:
    def __init__(
        self,
        store: ProjectStore,
        accounts: ProjectAccounts,
        installed: Callable[[], ProjectConfig],
        policy: ProjectAdministrationPolicy = ProjectAdministrationPolicy(),
    ) -> None:
        self.store, self.accounts, self.installed, self.policy = (
            store,
            accounts,
            installed,
            policy,
        )

    def check_project(self, project_id: str) -> ProjectConfig:
        installed = self.installed()
        if project_id != installed.project_id:
            raise ResourceNotFound("Project is not installed")
        return installed

    async def read(
        self,
        project_id: str,
        actor_id: str,
        permission: Permission = Permission.CORPUS_READ,
    ) -> ProjectRevision | None:
        installed = self.check_project(project_id)
        actor = await self.accounts.actor(actor_id)
        current = await self.store.current(project_id)
        require_permission(
            current.state if current else None, installed, actor, permission
        )
        return current

    async def history(
        self, project_id: str, actor_id: str, after: int = 0, limit: int = 50
    ) -> tuple[ProjectRevision, ...]:
        await self.read(project_id, actor_id, Permission.PROJECT_MANAGE)
        return await self.store.history(project_id, after, limit)

    async def granted_permissions(
        self, project_id: str, actor_id: str
    ) -> tuple[Permission, ...]:
        installed = self.check_project(project_id)
        actor = await self.accounts.actor(actor_id)
        current = await self.store.current(project_id)
        state = current.state if current else None
        require_permission(state, installed, actor, Permission.CORPUS_READ)
        grants = granted_permissions(state, installed, actor)
        return tuple(permission for permission in Permission if permission in grants)

    async def candidates(
        self,
        project_id: str,
        actor_id: str,
        after: str = "",
        limit: int = 50,
        query: str = "",
    ) -> tuple[dict[str, object], ...]:
        await self.read(project_id, actor_id, Permission.PROJECT_MANAGE)
        return await self.accounts.candidates(after, limit, query)

    async def mutate(
        self,
        project_id: str,
        actor_id: str,
        command: ProjectCommand,
        action: Literal["configuration", "member", "remove"],
        value: ProjectConfig | ProjectMember | str,
    ) -> ProjectRevision:
        installed = self.check_project(project_id)
        actor = await self.accounts.actor(actor_id)
        current = await self.store.current(project_id)
        require_permission(
            current.state if current else None,
            installed,
            actor,
            Permission.PROJECT_MANAGE,
        )
        request_hash = json_sha256(
            {
                "project_id": project_id,
                "actor_id": actor_id,
                "command": command.model_dump(mode="json"),
                "action": action,
                "value": value.model_dump(mode="json")
                if isinstance(value, BaseModel)
                else value,
            }
        )
        prior = await self.store.operation(project_id, command.operation_id)
        if prior is not None:
            if prior.request_sha256 != request_hash:
                raise ProjectConflict(
                    "Operation ID already identifies another request",
                    code="project.operation_conflict",
                )
            return prior
        if command.expected_revision != (current.revision if current else 0):
            raise ProjectConflict("Project revision changed; refresh and retry")
        state = (
            current.state
            if current
            else seed_project_state(
                installed,
                await self.accounts.seed(installed, self.policy.max_members + 1),
                actor,
                self.policy,
            )
        )
        state = await self.next_state(
            state, installed, actor, action, value, current is None
        )
        payload: dict[str, Any] = {
            "project_id": project_id,
            "revision": command.expected_revision + 1,
            "state": state.model_dump(mode="json"),
            "parent_sha256": current.sha256 if current else None,
            "operation_id": command.operation_id,
            "request_sha256": request_hash,
            "actor_id": actor_id,
            "reason": command.reason,
            "created_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        }
        payload["sha256"] = revision_sha256(payload)
        revision = ProjectRevision.model_validate_json(json.dumps(payload))
        try:
            await self.store.save(revision, command.expected_revision)
        except ProjectConflict:
            replay = await self.store.operation(project_id, command.operation_id)
            if replay is not None and replay.request_sha256 == request_hash:
                return replay
            raise
        return revision

    async def next_state(
        self,
        state: ProjectState,
        installed: ProjectConfig,
        actor: ProjectActor,
        action: Literal["configuration", "member", "remove"],
        value: ProjectConfig | ProjectMember | str,
        bootstrap: bool,
    ) -> ProjectState:
        if action == "configuration" and isinstance(value, ProjectConfig):
            if bootstrap:
                from .administration import validate_configuration, state_with_members

                validate_configuration(installed, installed, value)
                value = state_with_members(value, state.members).config
            return update_configuration(state, installed, actor, value)
        if action == "member" and isinstance(value, ProjectMember):
            await self.accounts.actor(value.user_id)
            return update_member(state, installed, actor, value, self.policy)
        if action == "remove" and isinstance(value, str):
            return remove_member(state, installed, actor, value)
        raise TypeError("Project action and payload type do not match")
