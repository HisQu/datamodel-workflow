"""What the one permission check is asked about (FR-ACCESS-3): actions, the resources they
apply to, and the principal who asks. Each action applies to exactly one kind of resource;
asking about any other kind is a defect and raises, so a wrong question never quietly yields
an answer. `assess` (`assessment.py`) decides; `AccessControl` reads what it needs.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.accounts.domain.users import AccountRole
    from dmw.accounts.domain.values import ItemKindName
    from dmw.kernel.ids import ItemId, ProjectId, UserId


class Action(StrEnum):
    CREATE_PROJECT = "create_project"
    MANAGE_ACCOUNTS = "manage_accounts"
    """Invite to the installation, invite administrators, list, disable and enable users."""
    READ_PROJECT = "read_project"
    READ_OTHERS_RUNS = "read_others_runs"
    """Read the project's Runs that one neither started, hosts nor wrote in; without it, a
    reader sees only their own (built provisionally, awaiting acceptance)."""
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


ACTION_RESOURCE_KINDS: Final[Mapping[Action, ResourceKind]] = MappingProxyType(
    {
        Action.CREATE_PROJECT: ResourceKind.INSTALLATION,
        Action.MANAGE_ACCOUNTS: ResourceKind.INSTALLATION,
        Action.READ_PROJECT: ResourceKind.PROJECT,
        Action.READ_OTHERS_RUNS: ResourceKind.PROJECT,
        Action.COMMENT: ResourceKind.PROJECT,
        Action.PROPOSE_CHANGE: ResourceKind.PROJECT,
        Action.MANAGE_MEMBERS: ResourceKind.PROJECT,
        Action.MANAGE_CURATORS: ResourceKind.PROJECT,
        Action.MANAGE_PROJECT_SETTINGS: ResourceKind.PROJECT,
        Action.READ_REPOSITORY: ResourceKind.PROJECT,
        Action.PUSH_REPOSITORY: ResourceKind.PROJECT,
        Action.MAKE_RELEASE: ResourceKind.PROJECT,
        Action.USE_SERVER_KEYS: ResourceKind.PROJECT,
        Action.REVIEW_CHANGE: ResourceKind.ITEM,
        Action.MANAGE_SERVER_KEYS: ResourceKind.INSTALLATION,
        Action.MANAGE_INSTALLATION: ResourceKind.INSTALLATION,
        Action.REPORT_PROBLEM: ResourceKind.INSTALLATION,
        Action.DELETE_PROJECT: ResourceKind.PROJECT,
        Action.MANAGE_DELETED_PROJECTS: ResourceKind.INSTALLATION,
    }
)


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
