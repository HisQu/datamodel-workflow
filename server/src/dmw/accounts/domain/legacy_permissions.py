"""The permission check before groups as permission sets (permissions revision 3): roles,
the release rule and the server-key rule. Kept only for the migration's proof, which asks it
and the new `assess` every question before the start-up migration writes anything
(`PermissionMigration`). Remove it, with `services/legacy/`, once every installation has
applied `permission_groups_r3`.

`can(principal, action, resource, project_access, member_permissions)` reads no database
and no clock.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.accounts.domain.permissions import (
    ACTION_RESOURCE_KINDS,
    Action,
    InstallationResource,
    ItemResource,
    ProjectResource,
    ResourceKind,
    project_id_of,
    resource_kind_of,
)
from dmw.accounts.domain.project_lifecycle import ProjectState
from dmw.accounts.domain.projects import ProjectRole
from dmw.accounts.domain.users import AccountRole
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.permissions import Principal, Resource
    from dmw.accounts.domain.projects import CurationScope
    from dmw.kernel.ids import ProjectId, UserId


@dataclass(frozen=True, slots=True, kw_only=True)
class MemberPermissions:
    """The installation actions every member may take (J-1), from the installation
    settings (ST-1). Administrators may take them all."""

    create_projects: bool

    def installation_actions(self) -> frozenset[Action]:
        return frozenset(
            {Action.REPORT_PROBLEM, *((Action.CREATE_PROJECT,) if self.create_projects else ())}
        )


@dataclass(frozen=True, slots=True)
class ProjectAccess:
    """What a principal holds in one project: a role if a member, and curation scopes; and,
    for an action the project's rules govern, the roles those rules name."""

    project_id: ProjectId
    user_id: UserId
    role: ProjectRole | None
    curation_scopes: frozenset[CurationScope]
    rule_roles: Mapping[Action, frozenset[ProjectRole]] | None = None
    """For each action the project's rules govern (`RULED_ACTIONS`), the roles its rule
    names; read only for those actions."""
    group_ids: frozenset[GroupId] = frozenset()
    """The principal's groups and the groups around them; read only with `rule_groups`."""
    rule_groups: Mapping[Action, frozenset[GroupId]] | None = None
    """For each action a project's rule gives to groups (`GROUP_RULED_ACTIONS`), the groups
    it names; read only for those actions."""
    release_only: bool = False
    """The project is the installation's core "DMW" and the principal is not the
    installation: its content changes only through software releases, so account
    administrators may only read it, and nobody else may open it (ADR-0037 D5, decided by
    Johannes 2026-10-27; Amendment 2's D5, F62, built provisionally, awaiting acceptance).
    Its items stay readable through every project that pins it (JD-2)."""
    project_state: ProjectState = ProjectState.ACTIVE
    """Anything but active grants nobody anything in the project (F121)."""
    deletable: bool = True
    """False for the installation's own project, which nobody deletes (F121)."""


_READER_ACTIONS: Final = frozenset({Action.READ_PROJECT, Action.COMMENT, Action.READ_REPOSITORY})
_CONTRIBUTOR_ACTIONS: Final = _READER_ACTIONS | {Action.PROPOSE_CHANGE, Action.PUSH_REPOSITORY}
PROJECT_ROLE_ACTIONS: Final[Mapping[ProjectRole, frozenset[Action]]] = MappingProxyType(
    {
        ProjectRole.READER: _READER_ACTIONS,
        ProjectRole.CONTRIBUTOR: _CONTRIBUTOR_ACTIONS,
        ProjectRole.PROJECT_ADMINISTRATOR: _CONTRIBUTOR_ACTIONS
        | {
            Action.MANAGE_MEMBERS,
            Action.MANAGE_CURATORS,
            Action.MANAGE_PROJECT_SETTINGS,
            Action.DELETE_PROJECT,
        },
    }
)
"""Project actions by project role. Reviewing is not a role: it needs a curation scope.
The ruled actions are not in the table: the project's rules name their roles."""

RULED_ACTIONS: Final = frozenset({Action.MAKE_RELEASE})
"""Project actions whose roles one of the project's rules names (F17)."""

GROUP_RULED_ACTIONS: Final = frozenset({Action.USE_SERVER_KEYS})
"""Project actions one of the project's rules gives to named groups: a member of the project
takes them only through such a group, whatever their role (MA-C4)."""

ADMINISTRATOR_PROJECT_ACTIONS: Final = frozenset(
    {
        Action.READ_PROJECT,
        Action.READ_REPOSITORY,
        Action.MANAGE_MEMBERS,
        Action.MANAGE_CURATORS,
        Action.MANAGE_PROJECT_SETTINGS,
        Action.DELETE_PROJECT,
    }
)
"""Project actions an account administrator may take in every project."""

RELEASE_ONLY_ACTIONS: Final = frozenset({Action.READ_PROJECT, Action.READ_REPOSITORY})
"""What account administrators may do in the installation's core, which only releases
change; other people may do nothing there (F62)."""


def can(
    principal: Principal,
    action: Action,
    resource: Resource,
    project_access: ProjectAccess | None,
    member_permissions: MemberPermissions | None,
) -> bool:
    """Whether `principal` may take `action` on `resource`.

    `project_access` is the principal's access in the resource's project, and None
    exactly when the resource belongs to no project. `member_permissions` are the
    installation's (ST-1), given exactly when the resource is the installation.
    """
    _check_question(principal, action, resource, project_access, member_permissions)
    if project_access is not None:
        if project_access.project_state is not ProjectState.ACTIVE:
            return False
        if action is Action.DELETE_PROJECT and not project_access.deletable:
            return False
        if project_access.release_only:
            return (
                principal.account_role is AccountRole.ADMINISTRATOR
                and action in RELEASE_ONLY_ACTIONS
            )
    return _granted(principal, action, resource, project_access, member_permissions)


def _granted(
    principal: Principal,
    action: Action,
    resource: Resource,
    project_access: ProjectAccess | None,
    member_permissions: MemberPermissions | None,
) -> bool:
    """`can` by role, rule and curation scope, for a question `_check_question` passed."""
    is_administrator = principal.account_role is AccountRole.ADMINISTRATOR
    match resource:
        case InstallationResource():
            return is_administrator or (
                member_permissions is not None
                and action in member_permissions.installation_actions()
            )
        case ProjectResource():
            if is_administrator and action in ADMINISTRATOR_PROJECT_ACTIONS:
                return True
            return project_access is not None and _member_granted(project_access, action)
        case ItemResource(item_kind=item_kind, item_id=item_id):
            return (
                project_access is not None
                and project_access.role is not None
                and any(
                    scope.covers(item_kind, item_id) for scope in project_access.curation_scopes
                )
            )


def _member_granted(project_access: ProjectAccess, action: Action) -> bool:
    """A project action for a member, by their role, a rule's roles or a rule's groups."""
    role = project_access.role
    if role is None:
        return False
    if action in GROUP_RULED_ACTIONS:
        return not project_access.group_ids.isdisjoint(_rule_groups(project_access, action))
    if action in RULED_ACTIONS:
        return role in _rule_roles(project_access, action)
    return action in PROJECT_ROLE_ACTIONS[role]


def permitted_actions(
    principal: Principal,
    resource: Resource,
    project_access: ProjectAccess | None,
    member_permissions: MemberPermissions | None,
) -> frozenset[Action]:
    """Every action that applies to `resource`'s kind and that `principal` may take."""
    kind = resource_kind_of(resource)
    return frozenset(
        action
        for action, action_kind in ACTION_RESOURCE_KINDS.items()
        if action_kind is kind
        and can(principal, action, resource, project_access, member_permissions)
    )


def _check_question(
    principal: Principal,
    action: Action,
    resource: Resource,
    project_access: ProjectAccess | None,
    member_permissions: MemberPermissions | None,
) -> None:
    expected_kind = ACTION_RESOURCE_KINDS[action]
    actual_kind = resource_kind_of(resource)
    if actual_kind is not expected_kind:
        raise _defect(
            reason=f"Action '{action}' applies to a {expected_kind}, not a {actual_kind}."
        )
    if (member_permissions is None) is (actual_kind is ResourceKind.INSTALLATION):
        raise _defect(reason="Member permissions are given exactly for the installation.")
    project_id = project_id_of(resource)
    if project_id is None:
        if project_access is not None:
            raise _defect(reason="Project access was given for a resource outside any project.")
        return
    if project_access is None:
        raise _defect(reason="A project resource needs the principal's project access.")
    if project_access.project_id != project_id or project_access.user_id != principal.user_id:
        raise _defect(reason="The project access belongs to another project or user.")


def _rule_roles(project_access: ProjectAccess | None, action: Action) -> frozenset[ProjectRole]:
    roles = (
        project_access.rule_roles.get(action)
        if project_access is not None and project_access.rule_roles is not None
        else None
    )
    if roles is None:
        raise _defect(reason=f"'{action.value}' needs the roles of the project's rule for it.")
    return roles


def _rule_groups(project_access: ProjectAccess, action: Action) -> frozenset[GroupId]:
    groups = project_access.rule_groups.get(action) if project_access.rule_groups else None
    if groups is None:
        raise _defect(reason=f"'{action.value}' needs the groups of the project's rule for it.")
    return groups


def _defect(*, reason: str) -> DmwError:
    return DmwError(ErrorCode.INTERNAL_ERROR, f"Permission check misused: {reason}")
