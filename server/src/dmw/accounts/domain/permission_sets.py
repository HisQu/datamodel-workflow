"""What a group may do: permissions, grants and presets (permissions revision 3, accepted by
Johannes on 1 Nov 2026; accounts.md "Groups as permission sets").

A group holds a set of **grants**. A grant is a `Permission`; Curate is granted per item
kind. A person may do whatever any of their groups allows (the union); the order of groups
decides only who manages whom, never what anyone may do, so nothing needs resolving.

Every project permission counts only for people who may also view the project, as reviewing
needed a project role before (Q-29): a group may curate or run agents on the server's keys
without giving access by itself.

Each `Action` of the one permission check belongs to exactly one permission, except
`report_problem`, which every signed-in person may take (`PERMISSION_ACTIONS`).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Final, Self, override

from dmw.accounts.domain.permissions import Action
from dmw.accounts.domain.projects import ProjectRole
from dmw.accounts.domain.values import ItemKindName, invalid_value

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping


class Permission(StrEnum):
    """The fourteen permissions, in five categories (permissions revision 3, R3-2)."""

    VIEW = "view"
    """View, comment and clone."""
    SEE_OTHERS_RUNS = "see_others_runs"
    """See the Runs others started, host and wrote in; without it, only one's own. Every
    starter group holds it, Curators too, as they review others' work (PRV-141)."""
    PROPOSE = "propose"
    """Propose changes and push."""
    CURATE = "curate"
    """Merge, send back or scrap changes; granted per item kind."""
    RELEASE = "release"
    """Make and publish releases."""
    SERVER_KEYS = "server_keys"
    """Run agents on the server's API keys."""
    MANAGE_PEOPLE = "manage_people"
    """Manage people and groups below one's highest group."""
    CHANGE_RULES = "change_rules"
    """Change the project's rules."""
    DELETE_PROJECT = "delete_project"
    CREATE_PROJECTS = "create_projects"
    MANAGE_ACCOUNTS = "manage_accounts"
    """Manage accounts and groups below one's highest group."""
    MANAGE_SERVER_KEYS = "manage_server_keys"
    """Manage server keys and budgets."""
    CHANGE_INSTALLATION = "change_installation"
    """Change the installation's settings."""
    RESTORE_PROJECTS = "restore_projects"
    """Restore and purge deleted projects."""


PROJECT_PERMISSIONS: Final = frozenset(
    {
        Permission.VIEW,
        Permission.SEE_OTHERS_RUNS,
        Permission.PROPOSE,
        Permission.CURATE,
        Permission.RELEASE,
        Permission.SERVER_KEYS,
        Permission.MANAGE_PEOPLE,
        Permission.CHANGE_RULES,
        Permission.DELETE_PROJECT,
    }
)
INSTALLATION_PERMISSIONS: Final = frozenset(set(Permission) - PROJECT_PERMISSIONS)

PERMISSION_ACTIONS: Final[Mapping[Permission, frozenset[Action]]] = MappingProxyType(
    {
        Permission.VIEW: frozenset({Action.READ_PROJECT, Action.COMMENT, Action.READ_REPOSITORY}),
        Permission.SEE_OTHERS_RUNS: frozenset({Action.READ_OTHERS_RUNS}),
        Permission.PROPOSE: frozenset({Action.PROPOSE_CHANGE, Action.PUSH_REPOSITORY}),
        Permission.CURATE: frozenset({Action.REVIEW_CHANGE}),
        Permission.RELEASE: frozenset({Action.MAKE_RELEASE}),
        Permission.SERVER_KEYS: frozenset({Action.USE_SERVER_KEYS}),
        Permission.MANAGE_PEOPLE: frozenset({Action.MANAGE_MEMBERS, Action.MANAGE_CURATORS}),
        Permission.CHANGE_RULES: frozenset({Action.MANAGE_PROJECT_SETTINGS}),
        Permission.DELETE_PROJECT: frozenset({Action.DELETE_PROJECT}),
        Permission.CREATE_PROJECTS: frozenset({Action.CREATE_PROJECT}),
        Permission.MANAGE_ACCOUNTS: frozenset({Action.MANAGE_ACCOUNTS}),
        Permission.MANAGE_SERVER_KEYS: frozenset({Action.MANAGE_SERVER_KEYS}),
        Permission.CHANGE_INSTALLATION: frozenset({Action.MANAGE_INSTALLATION}),
        Permission.RESTORE_PROJECTS: frozenset({Action.MANAGE_DELETED_PROJECTS}),
    }
)
"""The actions each permission lets its holder take."""

PERMISSION_OF_ACTION: Final[Mapping[Action, Permission]] = MappingProxyType(
    {action: permission for permission, actions in PERMISSION_ACTIONS.items() for action in actions}
)
"""The one permission an action needs; `report_problem` needs none."""


@dataclass(frozen=True, slots=True)
class Grant:
    """One thing a group lets its people do: a permission, and for Curate the item kind."""

    permission: Permission
    kind: ItemKindName | None = None

    def __post_init__(self) -> None:
        if (self.permission is Permission.CURATE) is (self.kind is None):
            raise invalid_value(
                field="grants",
                rule="curate_kind",
                message="Curate is granted for one item kind; no other permission names one.",
            )

    @classmethod
    def parse(cls, text: str) -> Self:
        """The stored form: `view`, or `curate:<kind>`."""
        name, _, kind = text.partition(":")
        try:
            permission = Permission(name)
        except ValueError as error:
            raise invalid_value(
                field="grants", rule="permission", message=f"No permission is named {name!r}."
            ) from error
        return cls(permission, ItemKindName(kind) if kind else None)

    @override
    def __str__(self) -> str:
        return self.permission.value if self.kind is None else f"curate:{self.kind.name}"


type GrantSet = frozenset[Grant]


def grants_of(*permissions: Permission) -> GrantSet:
    """Grants of permissions that name no item kind."""
    return frozenset(Grant(permission) for permission in permissions)


def curating(kinds: Iterable[ItemKindName]) -> GrantSet:
    """Curate for each of these item kinds."""
    return frozenset(Grant(Permission.CURATE, kind) for kind in kinds)


class SystemGroup(StrEnum):
    """Groups DMW makes and keeps: the installation's two, and each project's starter groups
    (the former roles, R3-2). Other groups are people's own."""

    ADMINISTRATORS = "administrators"
    """The installation's administrators (the former account role): pinned on top."""
    EVERYONE = "everyone"
    """Every active account, without membership records: pinned last."""
    PROJECT_ADMINISTRATORS = "project_administrators"
    CURATORS = "curators"
    CONTRIBUTORS = "contributors"
    READERS = "readers"


STARTER_GROUP_NAMES: Final[Mapping[SystemGroup, str]] = MappingProxyType(
    {
        SystemGroup.ADMINISTRATORS: "Administrators",
        SystemGroup.EVERYONE: "Everyone",
        SystemGroup.PROJECT_ADMINISTRATORS: "Administrators",
        SystemGroup.CURATORS: "Curators",
        SystemGroup.CONTRIBUTORS: "Contributors",
        SystemGroup.READERS: "Readers",
    }
)
"""The names DMW gives its groups; people may rename them."""

ROLE_PRESETS: Final[Mapping[ProjectRole, GrantSet]] = MappingProxyType(
    {
        ProjectRole.READER: grants_of(Permission.VIEW, Permission.SEE_OTHERS_RUNS),
        ProjectRole.CONTRIBUTOR: grants_of(
            Permission.VIEW, Permission.SEE_OTHERS_RUNS, Permission.PROPOSE
        ),
        ProjectRole.PROJECT_ADMINISTRATOR: grants_of(
            Permission.VIEW,
            Permission.SEE_OTHERS_RUNS,
            Permission.PROPOSE,
            Permission.MANAGE_PEOPLE,
            Permission.CHANGE_RULES,
            Permission.DELETE_PROJECT,
        ),
    }
)
"""What each former project role allowed (`PROJECT_ROLE_ACTIONS`), as grants. The roles nest,
so a person's union of presets equals their strongest role's. Every role saw every Run, so
each holds See others' Runs."""

STARTER_GROUP_OF_ROLE: Final[Mapping[ProjectRole, SystemGroup]] = MappingProxyType(
    {
        ProjectRole.READER: SystemGroup.READERS,
        ProjectRole.CONTRIBUTOR: SystemGroup.CONTRIBUTORS,
        ProjectRole.PROJECT_ADMINISTRATOR: SystemGroup.PROJECT_ADMINISTRATORS,
    }
)

PROJECT_GROUP_GRANTS: Final = grants_of(Permission.VIEW)
"""What every group of a project gives there whatever its own set says, so whoever is put into
one opens the project (#334, PRV-173). An installation group it includes gives only what its
inclusion says."""

PROJECT_GROUP_GRANTS_MARK: Final = "project_groups_view_2026_12_21"
"""Its mark in the permission migrations: when this installation first ran with it, from which
the permission history applies it (Q-67)."""

FIXED_PROJECT_ADMINISTRATOR_GRANTS: Final = ROLE_PRESETS[ProjectRole.PROJECT_ADMINISTRATOR]
"""What a project's Administrators group always holds, so nobody locks a project; Releases
stays switchable."""

ADMINISTRATOR_ACTIONS_IN_EVERY_PROJECT: Final = frozenset(
    {
        Action.READ_PROJECT,
        Action.READ_OTHERS_RUNS,
        Action.READ_REPOSITORY,
        Action.MANAGE_MEMBERS,
        Action.MANAGE_CURATORS,
        Action.MANAGE_PROJECT_SETTINGS,
        Action.DELETE_PROJECT,
    }
)
"""What the installation's Administrators may do in every project without being in it, as
account administrators could (`ADMINISTRATOR_PROJECT_ACTIONS`): no content work (Q-29)."""

ADMINISTRATOR_ACTIONS_IN_THE_CORE: Final = frozenset(
    {Action.READ_PROJECT, Action.READ_OTHERS_RUNS, Action.READ_REPOSITORY}
)
"""What they may do in DMW's own project, which only DMW's updates change (ADR-0037 D5)."""


class Override(StrEnum):
    """What a project does with one grant of an installation group it includes (PD-3 (b),
    accepted 1 Nov 2026): switch it on there, or off there. Without an override the grant is
    as the installation sets it."""

    ON = "on"
    OFF = "off"


def granted_here(base: GrantSet, overrides: Mapping[Grant, Override]) -> GrantSet:
    """What an included installation group gives in one project: its own grants, less those
    switched off there, plus those switched on there. It changes only that group's part; a
    person's other groups still add theirs."""
    switched_on = frozenset(
        grant for grant, override in overrides.items() if override is Override.ON
    )
    return (
        frozenset(grant for grant in base if overrides.get(grant) is not Override.OFF) | switched_on
    )


def project_grants(grants: GrantSet) -> GrantSet:
    return frozenset(grant for grant in grants if grant.permission in PROJECT_PERMISSIONS)


def installation_grants(grants: GrantSet) -> GrantSet:
    return frozenset(grant for grant in grants if grant.permission in INSTALLATION_PERMISSIONS)
