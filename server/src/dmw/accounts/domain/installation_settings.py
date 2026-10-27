"""The installation's settings (accounts.md ST-1): what members may do beyond their project
roles, and the rules a new project starts with. As GitHub and GitLab do it, the
installation sets defaults and limits, and each project chooses within them (F10).

Each change records the whole set afterwards, with the settings it changed and why. The
configuration file only seeds the first record, at the first start.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Self

from dmw.accounts.domain.permissions import MemberPermissions
from dmw.accounts.domain.project_settings import ProjectSettings

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.config import AccountsSettings
    from dmw.kernel.ids import ProjectId, UserId


class InstallationSettingName(StrEnum):
    MEMBERS_CREATE_PROJECTS = "members_create_projects"
    MEMBER_PROJECT_LIMIT = "member_project_limit"
    CREATOR_CURATES = "creator_curates"
    NEW_PROJECTS = "new_projects"
    NEW_PROJECT_LIBRARIES = "new_project_libraries"


@dataclass(frozen=True, slots=True, kw_only=True)
class InstallationSettings:
    members_create_projects: bool
    member_project_limit: int | None
    """How many projects one member may create; None: no limit. Administrators have none."""
    creator_curates: bool
    """Whoever creates a project curates every item kind in it (ADR-0028-D7)."""
    new_projects: ProjectSettings
    """The rules a new project starts with."""
    new_project_libraries: frozenset[ProjectId] = frozenset()
    """The libraries every new project pins at its creation, at their latest version, so
    their Workflows run on its first click (F16, ADR-0021). Built provisionally
    2026-10-27, awaiting acceptance."""
    new_project_libraries_admitted_by: UserId | None = None
    """The administrator who last changed `new_project_libraries`: each new project's pins
    are admitted as theirs (JD-2). Set by the service, never by a request."""

    @classmethod
    def from_configuration(cls, settings: AccountsSettings) -> Self:
        """The first start's settings, from `[accounts.member_permissions]` and
        `[accounts.project_defaults]`."""
        permissions = settings.member_permissions
        return cls(
            members_create_projects=permissions.create_projects,
            member_project_limit=permissions.project_limit,
            creator_curates=permissions.creator_curates,
            new_projects=ProjectSettings.from_defaults(settings.project_defaults),
        )

    def member_permissions(self) -> MemberPermissions:
        return MemberPermissions(create_projects=self.members_create_projects)

    def changed_settings(self, other: InstallationSettings) -> frozenset[InstallationSettingName]:
        """The settings in which `other` differs from these."""
        return frozenset(
            name
            for name in InstallationSettingName
            if getattr(self, name.value) != getattr(other, name.value)
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class InstallationSettingsRecord:
    """One record of the installation's settings: the whole set afterwards, what changed
    and why. The first start's record has no actor and no reason."""

    settings: InstallationSettings
    changed: frozenset[InstallationSettingName]
    reason: str
    actor: UserId | None
    at: datetime
