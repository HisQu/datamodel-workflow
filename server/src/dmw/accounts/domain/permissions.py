"""Who may do what: one pure permission function over typed values (FR-ACCESS-3).

`can(principal, action, resource, project_access, member_permissions)` reads no database
and no clock.
`AccessControl` in the service layer looks up `project_access` and calls it. Each action
applies to exactly one kind of resource; asking about any other kind is a defect and
raises, so a wrong question never quietly yields an answer.

Account administrators manage every project's members and curators and read every
project, but propose, comment and review only where their membership and curator
assignments allow it, like everyone else. Members take installation actions only where
the installation's `MemberPermissions` grant them (J-1).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.accounts.domain.project_lifecycle import ProjectState
from dmw.accounts.domain.projects import ProjectRole
from dmw.accounts.domain.users import AccountRole
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.projects import CurationScope
    from dmw.accounts.domain.values import ItemKindName
    from dmw.kernel.ids import ItemId, ProjectId, UserId


class Action(StrEnum):
    CREATE_PROJECT = "create_project"
    MANAGE_ACCOUNTS = "manage_accounts"
    """Invite to the installation, invite administrators, list, disable and enable users."""
    READ_PROJECT = "read_project"
    COMMENT = "comment"
    PROPOSE_CHANGE = "propose_change"
    MANAGE_MEMBERS = "manage_members"
    """Add, remove and change members; invite into the project; revoke those invitations."""
    MANAGE_CURATORS = "manage_curators"
    MANAGE_PROJECT_SETTINGS = "manage_project_settings"
    """Change the project's rules, with a reason (accounts.md ST-1)."""
    MANAGE_INSTALLATION = "manage_installation"
    """Change the installation's settings, with a reason (ST-1). Administrators only."""
    REPORT_PROBLEM = "report_problem"
    """Report a problem with DMW: an issue on the installation's DMW project, which nobody
    else may open (F13, W-08). Every signed-in person may; built provisionally, awaiting
    acceptance."""
    REVIEW_CHANGE = "review_change"
    """Merge, send back or scrap a change to an item (FR-VERSION-3)."""
    READ_REPOSITORY = "read_repository"
    """Clone and fetch the project's repositories from DMW's Git host (ADR-0022, built
    provisionally, awaiting acceptance)."""
    PUSH_REPOSITORY = "push_repository"
    """Push branches to them; the push policy of module B then decides which refs move."""
    MAKE_RELEASE = "make_release"
    """Release the project's accepted results as its dataset's next version (F17, built
    provisionally, awaiting acceptance). The project's rule `release_roles` names the roles
    that may; by default only project administrators."""
    KEEP_PROJECT_MEMORY = "keep_project_memory"
    """Keep a memory in the project's shared scope (memory.md MEM-2; ADR-0031 D5, built
    provisionally, awaiting acceptance). The project's rule `memory_keep_roles` names the
    roles that may; by default every member, as `comment` allowed before."""
    EDIT_PROJECT_MEMORY = "edit_project_memory"
    """Edit, retire, restore and delete any project memory, not only one's own (rule
    `memory_edit_roles`; by default project administrators, built provisionally)."""
    APPROVE_PROJECT_MEMORY = "approve_project_memory"
    """Confirm or discard a proposed project memory (rule `memory_approve_roles`; by default
    the roles that may propose changes, as `propose_change` allowed before; built
    provisionally)."""
    MANAGE_SERVER_KEYS = "manage_server_keys"
    """Add, budget and revoke server keys, and see their use (ADR-0023, built
    provisionally). Account administrators only."""
    USE_SERVER_KEYS = "use_server_keys"
    """Run one's agent turns in the project on the server's paid API keys (MA-C4; Johannes,
    2026-10-28): members of a group the project's rule `server_key_groups` names that
    account administrators approved (Q-SK-1). Built provisionally, awaiting acceptance of
    ADR-0023."""
    DELETE_PROJECT = "delete_project"
    """Delete the project, which an administrator can restore until it is purged (F121):
    account administrators and the project's own administrators, as Johannes said on
    29 Oct ("for admins", "(and owners of the project)"). Never the installation's own
    project."""
    MANAGE_DELETED_PROJECTS = "manage_deleted_projects"
    """See the deleted projects, restore them, and purge them once their restore period is
    over (F121, built provisionally). Account administrators only."""


class ResourceKind(StrEnum):
    INSTALLATION = "installation"
    PROJECT = "project"
    ITEM = "item"


@dataclass(frozen=True, slots=True)
class InstallationResource:
    """The DMW installation as a whole."""


@dataclass(frozen=True, slots=True)
class ProjectResource:
    project_id: ProjectId


@dataclass(frozen=True, slots=True)
class ItemResource:
    """A versioned item in a project, named by its kind and ID (owned by module B)."""

    project_id: ProjectId
    item_kind: ItemKindName
    item_id: ItemId


type Resource = InstallationResource | ProjectResource | ItemResource


@dataclass(frozen=True, slots=True)
class Principal:
    """An authenticated, active user."""

    user_id: UserId
    account_role: AccountRole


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


ACTION_RESOURCE_KINDS: Final[Mapping[Action, ResourceKind]] = MappingProxyType(
    {
        Action.CREATE_PROJECT: ResourceKind.INSTALLATION,
        Action.MANAGE_ACCOUNTS: ResourceKind.INSTALLATION,
        Action.READ_PROJECT: ResourceKind.PROJECT,
        Action.COMMENT: ResourceKind.PROJECT,
        Action.PROPOSE_CHANGE: ResourceKind.PROJECT,
        Action.MANAGE_MEMBERS: ResourceKind.PROJECT,
        Action.MANAGE_CURATORS: ResourceKind.PROJECT,
        Action.MANAGE_PROJECT_SETTINGS: ResourceKind.PROJECT,
        Action.READ_REPOSITORY: ResourceKind.PROJECT,
        Action.PUSH_REPOSITORY: ResourceKind.PROJECT,
        Action.MAKE_RELEASE: ResourceKind.PROJECT,
        Action.KEEP_PROJECT_MEMORY: ResourceKind.PROJECT,
        Action.EDIT_PROJECT_MEMORY: ResourceKind.PROJECT,
        Action.APPROVE_PROJECT_MEMORY: ResourceKind.PROJECT,
        Action.USE_SERVER_KEYS: ResourceKind.PROJECT,
        Action.REVIEW_CHANGE: ResourceKind.ITEM,
        Action.MANAGE_SERVER_KEYS: ResourceKind.INSTALLATION,
        Action.MANAGE_INSTALLATION: ResourceKind.INSTALLATION,
        Action.REPORT_PROBLEM: ResourceKind.INSTALLATION,
        Action.DELETE_PROJECT: ResourceKind.PROJECT,
        Action.MANAGE_DELETED_PROJECTS: ResourceKind.INSTALLATION,
    }
)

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

RULED_ACTIONS: Final = frozenset(
    {
        Action.MAKE_RELEASE,
        Action.KEEP_PROJECT_MEMORY,
        Action.EDIT_PROJECT_MEMORY,
        Action.APPROVE_PROJECT_MEMORY,
    }
)
"""Project actions whose roles one of the project's rules names (F17; ADR-0031 D5)."""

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


def resource_kind_of(resource: Resource) -> ResourceKind:
    match resource:
        case InstallationResource():
            return ResourceKind.INSTALLATION
        case ProjectResource():
            return ResourceKind.PROJECT
        case ItemResource():
            return ResourceKind.ITEM


def project_id_of(resource: Resource) -> ProjectId | None:
    match resource:
        case InstallationResource():
            return None
        case ProjectResource(project_id=project_id) | ItemResource(project_id=project_id):
            return project_id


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
