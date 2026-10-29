"""Projects, their members with roles, and who curates which kind of item."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from dmw.accounts.domain.project_lifecycle import ProjectState

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.accounts.domain.identifiers import CuratorAssignmentId
    from dmw.accounts.domain.project_lifecycle import ProjectDeletion, ProjectTransition
    from dmw.accounts.domain.users import User
    from dmw.accounts.domain.values import ItemKindName, ProjectName
    from dmw.kernel.ids import ItemId, ProjectId, UserId


class ProjectRole(StrEnum):
    READER = "reader"
    CONTRIBUTOR = "contributor"
    PROJECT_ADMINISTRATOR = "project_administrator"


@dataclass(frozen=True, slots=True, kw_only=True)
class Project:
    id: ProjectId
    name: ProjectName
    created_by: UserId
    created_at: datetime
    installation_owned: bool = False
    """The installation's own project, "DMW", which holds the DMW library every project
    pins (ADR-0037 D5). At most one project is."""
    starts_with_dmw_library: bool = True
    """Whether its creator asked for it to start pinning the DMW library (ADR-0037 D2); a
    seed asks for an empty project, for its own bindings. Kept, so a start that ends before
    the library has loaded still starts it at the next."""
    state: ProjectState = ProjectState.ACTIVE
    """Moved only by `PROJECT_STATE_MACHINE` (F121)."""
    deletion: ProjectDeletion | None = None
    """Set while the project is deleted, being purged or purged; a restore clears it."""
    transitions: tuple[ProjectTransition, ...] = ()
    """Every lifecycle move so far, oldest first; a restore keeps them."""

    @property
    def deletable(self) -> bool:
        """The installation's own project "DMW" is never deleted (F121, F62)."""
        return not self.installation_owned


@dataclass(frozen=True, slots=True, kw_only=True)
class Membership:
    """A user's place in a project. It has no status: it exists or it does not."""

    project_id: ProjectId
    user_id: UserId
    role: ProjectRole
    added_by: UserId
    added_at: datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectMember:
    """A membership with the user it belongs to, for member lists."""

    user: User
    role: ProjectRole
    last_project_administrator: bool
    """The project's only project administrator: they can neither leave nor take another
    role until someone else is one (`is_last_project_administrator`)."""


def is_last_project_administrator(role: ProjectRole, project_administrators: int) -> bool:
    """A member with `role` is the last one, of `project_administrators`, holding the role.
    Every project keeps a project administrator, so this member may not leave or step down."""
    return role is ProjectRole.PROJECT_ADMINISTRATOR and project_administrators <= 1


@dataclass(frozen=True, slots=True)
class CurationScope:
    """What a curator reviews: every item of a kind (`item_id` None), or one item."""

    item_kind: ItemKindName
    item_id: ItemId | None

    def covers(self, item_kind: ItemKindName, item_id: ItemId) -> bool:
        """Scopes add up: a kind-wide scope covers every item of the kind (Q-29)."""
        return self.item_kind == item_kind and (self.item_id is None or self.item_id == item_id)


@dataclass(frozen=True, slots=True, kw_only=True)
class CuratorAssignment:
    id: CuratorAssignmentId
    project_id: ProjectId
    user_id: UserId
    scope: CurationScope
    assigned_by: UserId
    assigned_at: datetime
