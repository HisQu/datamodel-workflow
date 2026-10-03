"""Pure project administration, installation ceilings and revision contracts."""

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Self

from pydantic import BaseModel, Field, model_validator

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.context import ActorRef, StableId
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.text_references import ReferenceId, TextSha256
from datamodel_workflow.corpus.config import CorpusPolicy

from .config import ProjectConfig
from .permissions import Permission, ProjectRole, effective_permissions

ProjectActor = ActorRef


class ProjectAccessDenied(RuntimeError):
    code = "project.access_denied"


class ProjectConflict(RuntimeError):
    def __init__(
        self, message: str, *, code: str = "project.revision_conflict"
    ) -> None:
        super().__init__(message)
        self.code = code


class ProjectAdministrationPolicy(FrozenModel):
    max_members: int = Field(default=500, ge=1, le=100_000)


class ProjectMember(FrozenModel):
    user_id: ReferenceId
    role: ProjectRole
    permissions: tuple[Permission, ...] | None = None

    @model_validator(mode="after")
    def coherent_permissions(self) -> Self:
        effective_permissions(self)
        return self


class ProjectState(FrozenModel):
    config: ProjectConfig
    members: tuple[ProjectMember, ...]

    @model_validator(mode="after")
    def coherent_members(self) -> Self:
        if len({member.user_id for member in self.members}) != len(self.members):
            raise InvalidRequest(
                "Members must be unique", code="project.members.duplicate"
            )
        if not any(member.role == ProjectRole.ADMIN for member in self.members):
            raise InvalidRequest(
                "A project requires an administrator", code="project.members.last_admin"
            )
        if self.config.corpus_policy != derive_corpus_policy(self.config, self.members):
            raise InvalidRequest(
                "Corpus grants must derive from members",
                code="project.members.grants_mismatch",
            )
        return self


class ProjectRevision(FrozenModel):
    project_id: StableId
    revision: int = Field(ge=1)
    state: ProjectState
    parent_sha256: TextSha256 | None = None
    sha256: TextSha256
    operation_id: ReferenceId
    request_sha256: TextSha256
    actor_id: ReferenceId
    reason: str = Field(min_length=1, max_length=2000)
    created_at: datetime

    @model_validator(mode="after")
    def coherent_identity(self) -> Self:
        if self.project_id != self.state.config.project_id:
            raise ValueError("Revision project identity must match its state")
        if (self.revision == 1) != (self.parent_sha256 is None):
            raise ValueError("Only the first revision has no parent")
        if self.created_at.tzinfo is None or self.created_at.utcoffset() is None:
            raise ValueError("Revision timestamp must include a timezone")
        if self.sha256 != revision_sha256(self):
            raise ValueError("Revision hash does not match its canonical payload")
        return self


def revision_sha256(revision: ProjectRevision | Mapping[str, Any]) -> str:
    payload = (
        revision.model_dump(mode="json")
        if isinstance(revision, ProjectRevision)
        else dict(revision)
    )
    payload.pop("sha256", None)
    return json_sha256(payload)


def derive_corpus_policy(
    config: ProjectConfig, members: tuple[ProjectMember, ...]
) -> CorpusPolicy:
    reads = tuple(
        sorted(
            member.user_id
            for member in members
            if Permission.CORPUS_READ in effective_permissions(member)
        )
    )
    edits = tuple(
        sorted(
            member.user_id
            for member in members
            if Permission.CORPUS_EDIT in effective_permissions(member)
        )
    )
    return config.corpus_policy.model_copy(
        update={"read_user_ids": reads, "edit_user_ids": edits}
    )


def state_with_members(
    config: ProjectConfig, members: tuple[ProjectMember, ...]
) -> ProjectState:
    policy = derive_corpus_policy(config, members)
    return ProjectState(
        config=config.model_copy(update={"corpus_policy": policy}), members=members
    )


def granted_permissions(
    state: ProjectState | None,
    installed: ProjectConfig,
    actor: ProjectActor,
) -> frozenset[Permission]:
    """Resolve this actor's current project grants, including site activation."""
    if actor.permission_level >= 2:
        return frozenset(Permission)
    if state is not None:
        member = next(
            (item for item in state.members if item.user_id == actor.user_id), None
        )
        grants = effective_permissions(member) if member is not None else frozenset()
    else:
        policy = installed.corpus_policy
        selected = set()
        if policy.allows_read(actor.user_id):
            selected.update(
                {
                    Permission.CORPUS_READ,
                    Permission.WORKFLOW_RUN,
                    Permission.RESULT_REVIEW,
                    Permission.RESULT_ACCEPT,
                    Permission.ONTOLOGY_PUBLISH,
                }
            )
        if policy.allows_edit(actor.user_id):
            selected.add(Permission.CORPUS_EDIT)
        grants = frozenset(selected)
    return grants if actor.permission_level >= 1 else grants & {Permission.CORPUS_READ}


def require_permission(
    state: ProjectState | None,
    installed: ProjectConfig,
    actor: ProjectActor,
    permission: Permission,
) -> None:
    if permission in granted_permissions(state, installed, actor):
        return
    if actor.permission_level < 1 and permission != Permission.CORPUS_READ:
        raise ProjectAccessDenied("Site activation is required for project tasks")
    raise ProjectAccessDenied("Project permission is required")


def seed_project_state(
    installed: ProjectConfig,
    accounts: Sequence[Mapping[str, Any]],
    actor: ProjectActor,
    policy: ProjectAdministrationPolicy = ProjectAdministrationPolicy(),
) -> ProjectState:
    require_permission(None, installed, actor, Permission.PROJECT_MANAGE)
    members: dict[str, ProjectMember] = {}
    for account in accounts:
        user_id, level = account["id"], account["permission_level"]
        if level >= 2:
            role = ProjectRole.ADMIN
        elif level >= 1 and installed.corpus_policy.allows_read(user_id):
            role = ProjectRole.CURATOR
        elif installed.corpus_policy.allows_read(user_id):
            role = ProjectRole.READER
        else:
            continue
        member = ProjectMember(user_id=user_id, role=role)
        if role == ProjectRole.CURATOR and not installed.corpus_policy.allows_edit(
            user_id
        ):
            member = ProjectMember(
                user_id=user_id,
                role=role,
                permissions=tuple(
                    permission
                    for permission in Permission
                    if permission in effective_permissions(member)
                    and permission != Permission.CORPUS_EDIT
                ),
            )
        members[user_id] = member
    members[actor.user_id] = ProjectMember(
        user_id=actor.user_id, role=ProjectRole.ADMIN
    )
    if len(members) > policy.max_members:
        raise InvalidRequest(
            "Project member limit exceeded", code="project.members.limit"
        )
    return state_with_members(installed, tuple(members[key] for key in sorted(members)))


def _bounded(candidate: BaseModel, ceiling: BaseModel, code: str) -> None:
    for name, value in candidate.model_dump().items():
        maximum = getattr(ceiling, name)
        if maximum is not None and (value is None or value > maximum):
            raise InvalidRequest(
                "Requested resource limit exceeds installation", code=code
            )


def validate_configuration(
    current: ProjectConfig, installed: ProjectConfig, candidate: ProjectConfig
) -> None:
    _require_identity_and_managed_grants(current, installed, candidate)
    _require_installed_resource_ceilings(installed, candidate)
    _require_installed_capabilities(installed, candidate)


def _require_identity_and_managed_grants(
    current: ProjectConfig, installed: ProjectConfig, candidate: ProjectConfig
) -> None:
    def identity(config: ProjectConfig) -> tuple[str, str, str]:
        return (config.project_id, config.corpus_id, config.corpus_adapter)

    if identity(candidate) != identity(installed) or identity(candidate) != identity(
        current
    ):
        raise InvalidRequest(
            "Project identity cannot change", code="project.config.identity"
        )
    if (
        candidate.corpus_policy.read_user_ids,
        candidate.corpus_policy.edit_user_ids,
    ) != (current.corpus_policy.read_user_ids, current.corpus_policy.edit_user_ids):
        raise InvalidRequest(
            "Change corpus grants through project members",
            code="project.config.grants_managed",
        )


def _require_installed_resource_ceilings(
    installed: ProjectConfig, candidate: ProjectConfig
) -> None:
    for name in ("max_characters", "max_sections"):
        if getattr(candidate.corpus_policy, name) > getattr(
            installed.corpus_policy, name
        ):
            raise InvalidRequest(
                "Corpus limit exceeds installation", code="project.config.corpus_limit"
            )
    for scope in ("project", "thread", "batch"):
        maximum, value = (
            getattr(installed.usage_limits, scope),
            getattr(candidate.usage_limits, scope),
        )
        if maximum is not None:
            if value is None:
                raise InvalidRequest(
                    "Installed usage bounds cannot be removed",
                    code="project.config.usage_limit",
                )
            _bounded(value, maximum, "project.config.usage_limit")
    _bounded(
        candidate.corpus_imports.limits,
        installed.corpus_imports.limits,
        "project.config.import_limit",
    )
    _bounded(
        candidate.corpus_imports.scans,
        installed.corpus_imports.scans,
        "project.config.import_limit",
    )


def _require_installed_capabilities(
    installed: ProjectConfig, candidate: ProjectConfig
) -> None:
    if candidate.corpus_imports.enabled and not installed.corpus_imports.enabled:
        raise InvalidRequest(
            "Imports are disabled by installation",
            code="project.config.import_disabled",
        )
    for connection in candidate.corpus_imports.connections:
        if connection not in installed.corpus_imports.connections:
            raise InvalidRequest(
                "Import connection is not installed",
                code="project.config.import_connection",
            )
    if not set(candidate.connection_policy.allowed_routes).issubset(
        installed.connection_policy.allowed_routes
    ):
        raise InvalidRequest(
            "Connection route is not installed", code="project.config.connection_route"
        )
    for name in ("store_check", "researchspace"):
        choice = getattr(candidate, name)
        if choice is not None and choice != getattr(installed, name):
            raise InvalidRequest(
                "Endpoint choice is not installed", code="project.config.endpoint"
            )
    if candidate.datamodel_source.repository != installed.datamodel_source.repository:
        raise InvalidRequest(
            "Datamodel repository is not installed", code="project.config.repository"
        )


def update_configuration(
    state: ProjectState,
    installed: ProjectConfig,
    actor: ProjectActor,
    candidate: ProjectConfig,
) -> ProjectState:
    require_permission(state, installed, actor, Permission.PROJECT_MANAGE)
    validate_configuration(state.config, installed, candidate)
    return ProjectState(config=candidate, members=state.members)


def update_member(
    state: ProjectState,
    installed: ProjectConfig,
    actor: ProjectActor,
    member: ProjectMember,
    policy: ProjectAdministrationPolicy = ProjectAdministrationPolicy(),
) -> ProjectState:
    require_permission(state, installed, actor, Permission.PROJECT_MANAGE)
    members = {item.user_id: item for item in state.members}
    members[member.user_id] = member
    if len(members) > policy.max_members:
        raise InvalidRequest(
            "Project member limit exceeded", code="project.members.limit"
        )
    return state_with_members(
        state.config, tuple(members[key] for key in sorted(members))
    )


def remove_member(
    state: ProjectState, installed: ProjectConfig, actor: ProjectActor, user_id: str
) -> ProjectState:
    require_permission(state, installed, actor, Permission.PROJECT_MANAGE)
    if not any(member.user_id == user_id for member in state.members):
        raise InvalidRequest(
            "Project member does not exist", code="project.members.not_found"
        )
    return state_with_members(
        state.config,
        tuple(member for member in state.members if member.user_id != user_id),
    )
