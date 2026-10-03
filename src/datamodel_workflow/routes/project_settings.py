"""Typed HTTP administration of the single installed project."""

from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Annotated, Any
import json
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, field_validator
from pydantic_core import PydanticCustomError
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.http_transport.errors import domain_errors
from datamodel_workflow.projects.administration import ProjectMember, ProjectRevision
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.projects.permissions import (
    Permission,
    ProjectRole,
    ROLE_PERMISSIONS,
)
from datamodel_workflow.projects.service import ProjectCommand, ProjectService


class SettingsMutation(ProjectCommand):
    config: ProjectConfig

    @field_validator("config", mode="before")
    @classmethod
    def parse_config(cls, value: Any) -> ProjectConfig:
        return (
            value
            if isinstance(value, ProjectConfig)
            else ProjectConfig.model_validate_json(json.dumps(value))
        )


class MemberMutation(ProjectCommand):
    member: ProjectMember

    @field_validator("member", mode="before")
    @classmethod
    def parse_member(cls, value: Any) -> ProjectMember:
        try:
            return (
                value
                if isinstance(value, ProjectMember)
                else ProjectMember.model_validate_json(json.dumps(value))
            )
        except InvalidRequest as error:
            raise PydanticCustomError(error.code, error.public_message) from None


class ProjectSettingsView(BaseModel):
    project_id: str
    revision: int
    sha256: str | None
    config: ProjectConfig


class RevisionView(BaseModel):
    revision: int
    sha256: str
    parent_sha256: str | None
    operation_id: str
    actor_id: str
    reason: str
    created_at: datetime


class MembersView(BaseModel):
    revision: int
    members: tuple[ProjectMember, ...]


class AccountView(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    username: str
    activated: bool


class RoleView(BaseModel):
    role: ProjectRole
    permissions: tuple[Permission, ...]


class PermissionsView(BaseModel):
    permissions: tuple[Permission, ...]
    roles: tuple[RoleView, ...]
    granted_permissions: tuple[Permission, ...]


def revision_view(revision: ProjectRevision) -> RevisionView:
    return RevisionView.model_validate(
        {key: getattr(revision, key) for key in RevisionView.model_fields}
    )


def settings_view(
    service: ProjectService, project_id: str, revision: ProjectRevision | None
) -> ProjectSettingsView:
    return ProjectSettingsView(
        project_id=project_id,
        revision=revision.revision if revision else 0,
        sha256=revision.sha256 if revision else None,
        config=revision.state.config if revision else service.check_project(project_id),
    )


def create_project_settings_router(
    *,
    service_factory: Callable[[], Awaitable[ProjectService]],
    authenticated: Callable[..., Any],
) -> APIRouter:
    router = APIRouter(
        prefix="/api/projects/{project_id}", tags=["Project administration"]
    )
    User = Annotated[dict[str, Any], Depends(authenticated)]

    def actor_id(user: dict[str, Any]) -> str:
        return str(user["_id"])

    @router.get("/settings", response_model=ProjectSettingsView)
    async def get_settings(project_id: str, user: User) -> ProjectSettingsView:
        with domain_errors():
            service = await service_factory()
            return settings_view(
                service, project_id, await service.read(project_id, actor_id(user))
            )

    @router.put("/settings", response_model=ProjectSettingsView)
    async def put_settings(
        project_id: str, body: SettingsMutation, user: User
    ) -> ProjectSettingsView:
        with domain_errors():
            service = await service_factory()
            revision = await service.mutate(
                project_id,
                actor_id(user),
                ProjectCommand.model_validate(
                    body.model_dump(include=set(ProjectCommand.model_fields))
                ),
                "configuration",
                body.config,
            )
            return settings_view(service, project_id, revision)

    @router.get("/settings/history", response_model=tuple[RevisionView, ...])
    async def history(
        project_id: str,
        user: User,
        after: int = Query(0, ge=0),
        limit: int = Query(50, ge=1, le=100),
    ) -> tuple[RevisionView, ...]:
        with domain_errors():
            service = await service_factory()
            return tuple(
                revision_view(item)
                for item in await service.history(
                    project_id, actor_id(user), after, limit
                )
            )

    @router.get("/members", response_model=MembersView)
    async def members(project_id: str, user: User) -> MembersView:
        with domain_errors():
            service = await service_factory()
            revision = await service.read(
                project_id, actor_id(user), Permission.PROJECT_MANAGE
            )
            return MembersView(
                revision=revision.revision if revision else 0,
                members=revision.state.members if revision else (),
            )

    @router.get("/members/candidates", response_model=tuple[AccountView, ...])
    async def candidates(
        project_id: str,
        user: User,
        after: str = Query("", max_length=200),
        limit: int = Query(50, ge=1, le=100),
        q: str = Query("", max_length=120),
    ) -> tuple[AccountView, ...]:
        with domain_errors():
            service = await service_factory()
            return tuple(
                AccountView.model_validate(item)
                for item in await service.candidates(
                    project_id, actor_id(user), after, limit, q
                )
            )

    @router.put("/members/{user_id}", response_model=ProjectSettingsView)
    async def put_member(
        project_id: str, user_id: str, body: MemberMutation, user: User
    ) -> ProjectSettingsView:
        with domain_errors():
            if user_id != body.member.user_id:
                raise InvalidRequest(
                    "Member identity must match path", code="project.members.identity"
                )
            service = await service_factory()
            revision = await service.mutate(
                project_id,
                actor_id(user),
                ProjectCommand.model_validate(
                    body.model_dump(include=set(ProjectCommand.model_fields))
                ),
                "member",
                body.member,
            )
            return settings_view(service, project_id, revision)

    @router.delete("/members/{user_id}", response_model=ProjectSettingsView)
    async def delete_member(
        project_id: str, user_id: str, body: ProjectCommand, user: User
    ) -> ProjectSettingsView:
        with domain_errors():
            service = await service_factory()
            revision = await service.mutate(
                project_id, actor_id(user), body, "remove", user_id
            )
            return settings_view(service, project_id, revision)

    @router.get("/permissions", response_model=PermissionsView)
    async def permissions(project_id: str, user: User) -> PermissionsView:
        with domain_errors():
            service = await service_factory()
            grants = await service.granted_permissions(project_id, actor_id(user))
            return PermissionsView(
                permissions=tuple(Permission),
                granted_permissions=grants,
                roles=tuple(
                    RoleView(
                        role=role,
                        permissions=tuple(
                            permission
                            for permission in Permission
                            if permission in grants
                        ),
                    )
                    for role, grants in ROLE_PERMISSIONS.items()
                ),
            )

    return router
