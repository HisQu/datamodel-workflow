"""The installation's settings (accounts.md ST-1): what members may do beyond their project
roles, and the rules a new project starts with. As GitHub and GitLab do it, the
installation sets defaults and limits, and each project chooses within them (F10).

Each change records the whole set afterwards, with the settings it changed and why. The
configuration file only seeds the first record, at the first start.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final, Self

from dmw.accounts.domain.preferences import PreferredReasoningLevel
from dmw.accounts.domain.project_settings import ProjectSettings

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.accounts.domain.identifiers import GroupId
    from dmw.kernel.config import AccountsSettings
    from dmw.kernel.ids import UserId


class InstallationSettingName(StrEnum):
    MEMBERS_CREATE_PROJECTS = "members_create_projects"
    MEMBER_PROJECT_LIMIT = "member_project_limit"
    CREATOR_CURATES = "creator_curates"
    NEW_PROJECTS = "new_projects"
    SERVER_KEY_GROUPS = "server_key_groups"
    DELETED_PROJECT_RESTORE_DAYS = "deleted_project_restore_days"
    NEW_ACCOUNT_GROUPS = "new_account_groups"
    ACCESS_REQUESTS = "access_requests"
    REASONING_LEVELS = "reasoning_levels"
    ACCOUNT_LIMIT = "account_limit"


DEFAULT_DELETED_PROJECT_RESTORE_DAYS: Final = 30
"""The restore period at the first start, and in records made before the setting existed.
Google Drive's bin and GitHub's organisations keep deleted things for 30 and 90 days."""
DELETED_PROJECT_RESTORE_DAYS_RANGE: Final = range(1, 366)
"""At least a day, so a deletion is never purged at once; at most a year."""
DEFAULT_ACCOUNT_LIMIT: Final = 200
"""Accounts the installation holds before it creates no more (Johannes, 15 Dec 2026: "if we
hit 200 users ... we can have fail safes to not overflow the server"). Built provisionally."""


@dataclass(frozen=True, slots=True, kw_only=True)
class InstallationSettings:
    members_create_projects: bool
    member_project_limit: int | None
    """How many projects one member may create; None: no limit. Administrators have none."""
    creator_curates: bool
    """Whoever creates a project curates every item kind in it (ADR-0028-D7)."""
    new_projects: ProjectSettings
    """The rules a new project starts with."""
    server_key_groups: frozenset[GroupId]
    """Dead (permissions revision 3, slice 4 of 2 Nov): the installation groups account
    administrators approved for the server's paid API keys (Q-SK-1) before only key managers
    gave them (GS-4). Still written, copied forward unchanged by every change of the
    settings; nothing decides by it. Stopping the writes changes the store format:
    Johannes's call."""
    deleted_project_restore_days: int = DEFAULT_DELETED_PROJECT_RESTORE_DAYS
    """How many days an administrator can restore a deleted project before it may be purged
    (F121, built provisionally). Within `DELETED_PROJECT_RESTORE_DAYS_RANGE`."""
    new_account_groups: frozenset[GroupId] = frozenset()
    """The installation groups every new account joins when it first becomes active, as
    Keycloak's and Atlassian's default groups (Johannes, 30 Oct: "new users to be put in a
    default group"; F133, built provisionally). Existing accounts keep their groups (PP-D3).
    None at the first start, and in records made before the setting existed."""
    access_requests: bool = True
    """People may ask for a permission they lack where they meet the refusal (GS-8; Johannes,
    1 Nov: "one unified way … turned on/off as a feature by just switching a single boolean").
    On at the first start and in records made before the setting existed (PV3-5). Off,
    refusals still say what is missing and who decides."""
    reasoning_levels: tuple[PreferredReasoningLevel, ...] | None = None
    """The level each agent's turns run with when neither the Run nor the person chose one
    (Johannes, 3 Nov 16:51: "high for anthropic models and xhigh for openAI"), one per agent;
    module C applies it only where the agent offers it. Administrators change it. `None`
    only in records made before the setting existed, which read as the configuration
    file's (`InstalledSettings`)."""
    account_limit: int | None = DEFAULT_ACCOUNT_LIMIT
    """How many accounts the installation holds before sign-ups and invitations create no
    more (`AccountCapacity`); None: no limit. Existing accounts are never affected.
    The default at the first start and in records made before the setting existed."""

    @classmethod
    def from_configuration(cls, settings: AccountsSettings) -> Self:
        """The first start's settings, from `[accounts.member_permissions]`,
        `[accounts.project_defaults]` and `[accounts.reasoning_levels]`."""
        permissions = settings.member_permissions
        return cls(
            members_create_projects=permissions.create_projects,
            member_project_limit=permissions.project_limit,
            creator_curates=permissions.creator_curates,
            new_projects=ProjectSettings.from_defaults(settings.project_defaults),
            # Groups are records, which the first start has none of.
            server_key_groups=frozenset(),
            reasoning_levels=tuple(
                PreferredReasoningLevel(agent_id=agent_id, effort_id=effort_id)
                for agent_id, effort_id in sorted(settings.reasoning_levels.items())
            ),
        )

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
