"""Project task permissions and fixed role presets; no runtime access."""

from enum import StrEnum
from typing import Protocol

from datamodel_workflow.core.errors import InvalidRequest


class Permission(StrEnum):
    CORPUS_READ = "corpus.read"
    CORPUS_EDIT = "corpus.edit"
    WORKFLOW_RUN = "workflow.run"
    RESULT_REVIEW = "result.review"
    RESULT_ACCEPT = "result.accept"
    ONTOLOGY_PUBLISH = "ontology.publish"
    PROJECT_MANAGE = "project.manage"


class ProjectRole(StrEnum):
    READER = "reader"
    RESEARCHER = "researcher"
    REVIEWER = "reviewer"
    CURATOR = "curator"
    ADMIN = "admin"


ROLE_PERMISSIONS: dict[ProjectRole, frozenset[Permission]] = {
    ProjectRole.READER: frozenset({Permission.CORPUS_READ}),
    ProjectRole.RESEARCHER: frozenset(
        {Permission.CORPUS_READ, Permission.CORPUS_EDIT, Permission.WORKFLOW_RUN}
    ),
    ProjectRole.REVIEWER: frozenset({Permission.CORPUS_READ, Permission.RESULT_REVIEW}),
    ProjectRole.CURATOR: frozenset(
        {
            Permission.CORPUS_READ,
            Permission.CORPUS_EDIT,
            Permission.WORKFLOW_RUN,
            Permission.RESULT_REVIEW,
            Permission.RESULT_ACCEPT,
            Permission.ONTOLOGY_PUBLISH,
        }
    ),
    ProjectRole.ADMIN: frozenset(Permission),
}


def resolve_permissions(
    role: ProjectRole, overrides: tuple[Permission, ...] | None
) -> frozenset[Permission]:
    if role == ProjectRole.ADMIN:
        if overrides is not None:
            raise InvalidRequest(
                "Administrator permissions cannot be overridden",
                code="project.members.admin_permissions",
            )
        return frozenset(Permission)
    permissions = ROLE_PERMISSIONS[role] if overrides is None else frozenset(overrides)
    if overrides is not None and len(permissions) != len(overrides):
        raise InvalidRequest(
            "Permissions must be unique", code="project.members.permissions_duplicate"
        )
    if Permission.PROJECT_MANAGE in permissions:
        raise InvalidRequest(
            "Only project administrators can manage projects",
            code="project.members.manage_requires_admin",
        )
    if permissions and Permission.CORPUS_READ not in permissions:
        raise InvalidRequest(
            "Task permissions require corpus read access",
            code="project.members.read_required",
        )
    return permissions


class MemberPermissions(Protocol):
    @property
    def role(self) -> ProjectRole: ...

    @property
    def permissions(self) -> tuple[Permission, ...] | None: ...


def effective_permissions(member: MemberPermissions) -> frozenset[Permission]:
    return resolve_permissions(member.role, member.permissions)
