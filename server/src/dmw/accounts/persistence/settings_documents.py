"""How a project's rules and the installation's settings are stored in the permission
history (accounts.md ST-1): one record per change, holding the whole set afterwards."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Final, Self

from pydantic import Field

from dmw.accounts.domain.identifiers import GroupId
from dmw.accounts.domain.installation_settings import (
    DEFAULT_ACCOUNT_LIMIT,
    DEFAULT_DELETED_PROJECT_RESTORE_DAYS,
    InstallationSettingName,
    InstallationSettings,
)
from dmw.accounts.domain.preferences import PreferredReasoningLevel
from dmw.accounts.domain.project_settings import MergeRule, ProjectSettings
from dmw.accounts.domain.projects import ProjectRole
from dmw.kernel.config import ChangeKind, SelfMerge
from dmw.kernel.ids import ProjectId
from dmw.kernel.persistence.stored_documents import StoredDocument

INSTALLATION_SETTINGS_CHANGED: Final = "installation_settings_changed"


class RetiredProjectRuleName(StrEnum):
    """Rules records name that no longer exist: memories are no project's to rule, each is
    its owner's alone (J-01 (a), 29 Oct). The append-only history keeps them; they are read
    and dropped, never written."""

    MEMORY_KEEP_ROLES = "memory_keep_roles"
    MEMORY_EDIT_ROLES = "memory_edit_roles"
    MEMORY_APPROVE_ROLES = "memory_approve_roles"


class ReasoningLevelDocument(StoredDocument):
    """One agent's level among the installation's, kept whole in each record."""

    agent_id: str
    effort_id: str

    @classmethod
    def of(cls, level: PreferredReasoningLevel) -> Self:
        return cls(agent_id=level.agent_id, effort_id=level.effort_id)

    def domain(self) -> PreferredReasoningLevel:
        return PreferredReasoningLevel(agent_id=self.agent_id, effort_id=self.effort_id)


class MergeRuleDocument(StoredDocument):
    contributor: SelfMerge
    project_administrator: SelfMerge


class ProjectSettingsDocument(StoredDocument):
    new_member_role: ProjectRole
    merge_rules: dict[ChangeKind, MergeRuleDocument]
    personal_skills_in_shared_threads: bool
    publish_to_researchspace: bool = False
    """Absent from records made before the rule existed: off."""
    pinning_projects: list[uuid.UUID] | None = None
    """Absent from records made before the rule existed: off, every project may pin."""
    release_roles: list[ProjectRole] = Field(
        default_factory=lambda: [ProjectRole.PROJECT_ADMINISTRATOR]
    )
    """Absent from records made before the rule existed: project administrators (F17)."""
    # Retired (J-01 (a), `RetiredProjectRuleName`): records from ADR-0031 D5 until 29 Oct
    # hold them; they are read and ignored, never written.
    memory_keep_roles: list[ProjectRole] | None = Field(default=None, exclude=True)
    memory_edit_roles: list[ProjectRole] | None = Field(default=None, exclude=True)
    memory_approve_roles: list[ProjectRole] | None = Field(default=None, exclude=True)
    server_key_groups: list[uuid.UUID] = Field(default_factory=list)
    """Absent from records made before the rule existed: no group (MA-C4)."""
    installation_merges_system_changes: bool = True
    """Absent from records made before the rule existed: on, as the installation merged then
    (MA-C1)."""
    new_member_group: uuid.UUID | None = None
    """Absent from records made before the rule existed (17 Nov): None, the project's Readers."""
    large_batch_pilot_above: int | None = Field(
        default=None, exclude_if=lambda above: above is None
    )
    """Absent while off, and from records made before the rule existed: off. Left out when off,
    so such a record stays readable by an older server (rollback)."""

    @classmethod
    def of(cls, settings: ProjectSettings) -> Self:
        return cls(
            new_member_role=settings.new_member_role,
            merge_rules={
                kind: MergeRuleDocument(
                    contributor=rule.contributor, project_administrator=rule.project_administrator
                )
                for kind, rule in settings.merge_rules.items()
            },
            personal_skills_in_shared_threads=settings.personal_skills_in_shared_threads,
            publish_to_researchspace=settings.publish_to_researchspace,
            pinning_projects=None
            if settings.pinning_projects is None
            else sorted(project.value for project in settings.pinning_projects),
            release_roles=sorted(settings.release_roles),
            server_key_groups=sorted(group.value for group in settings.server_key_groups),
            installation_merges_system_changes=settings.installation_merges_system_changes,
            new_member_group=None
            if settings.new_member_group is None
            else settings.new_member_group.value,
            large_batch_pilot_above=settings.large_batch_pilot_above,
        )

    def domain(self) -> ProjectSettings:
        return ProjectSettings(
            new_member_role=self.new_member_role,
            merge_rules={
                kind: MergeRule(
                    contributor=rule.contributor, project_administrator=rule.project_administrator
                )
                for kind, rule in self.merge_rules.items()
            },
            personal_skills_in_shared_threads=self.personal_skills_in_shared_threads,
            publish_to_researchspace=self.publish_to_researchspace,
            pinning_projects=None
            if self.pinning_projects is None
            else frozenset(ProjectId(project) for project in self.pinning_projects),
            release_roles=frozenset(self.release_roles),
            server_key_groups=frozenset(GroupId(group) for group in self.server_key_groups),
            installation_merges_system_changes=self.installation_merges_system_changes,
            new_member_group=None
            if self.new_member_group is None
            else GroupId(self.new_member_group),
            large_batch_pilot_above=self.large_batch_pilot_above,
        )


class InstallationSettingsDocument(StoredDocument):
    members_create_projects: bool
    member_project_limit: int | None
    creator_curates: bool
    new_projects: ProjectSettingsDocument
    server_key_groups: list[uuid.UUID] = Field(default_factory=list)
    """Absent from records made before the setting existed: no group approved (Q-SK-1)."""
    deleted_project_restore_days: int = DEFAULT_DELETED_PROJECT_RESTORE_DAYS
    """Absent from records made before the setting existed: the default period (F121)."""
    new_account_groups: list[uuid.UUID] = Field(default_factory=list)
    """Absent from records made before the setting existed: no group (F133)."""
    access_requests: bool = True
    """Absent from records made before the setting existed: on (GS-8, PV3-5)."""
    reasoning_levels: list[ReasoningLevelDocument] | None = Field(
        default=None, exclude_if=lambda levels: levels is None
    )
    """Absent until an administrator changes the levels, and from records made before the
    setting existed: `None`, read as the configuration file's levels (`InstalledSettings`).
    Left out when absent, so such a record stays readable by an older server (rollback)."""
    account_limit: int | None = Field(
        default=DEFAULT_ACCOUNT_LIMIT, exclude_if=lambda limit: limit == DEFAULT_ACCOUNT_LIMIT
    )
    """Absent from records made before the setting existed, and left out while it holds the
    default, so such a record stays readable by an older server (rollback)."""
    # Retired (ADR-0037 D2): the libraries new projects pinned before the DMW library was
    # built in. Records from then hold them; they are read and ignored, never written.
    new_project_libraries: list[uuid.UUID] = Field(default_factory=list)
    new_project_libraries_admitted_by: uuid.UUID | None = None

    @classmethod
    def of(cls, settings: InstallationSettings) -> Self:
        return cls(
            members_create_projects=settings.members_create_projects,
            member_project_limit=settings.member_project_limit,
            creator_curates=settings.creator_curates,
            new_projects=ProjectSettingsDocument.of(settings.new_projects),
            server_key_groups=sorted(group.value for group in settings.server_key_groups),
            deleted_project_restore_days=settings.deleted_project_restore_days,
            new_account_groups=sorted(group.value for group in settings.new_account_groups),
            access_requests=settings.access_requests,
            account_limit=settings.account_limit,
            reasoning_levels=None
            if settings.reasoning_levels is None
            else [ReasoningLevelDocument.of(level) for level in settings.reasoning_levels],
        )

    def domain(self) -> InstallationSettings:
        return InstallationSettings(
            members_create_projects=self.members_create_projects,
            member_project_limit=self.member_project_limit,
            creator_curates=self.creator_curates,
            new_projects=self.new_projects.domain(),
            server_key_groups=frozenset(GroupId(group) for group in self.server_key_groups),
            deleted_project_restore_days=self.deleted_project_restore_days,
            new_account_groups=frozenset(GroupId(group) for group in self.new_account_groups),
            access_requests=self.access_requests,
            account_limit=self.account_limit,
            reasoning_levels=None
            if self.reasoning_levels is None
            else tuple(level.domain() for level in self.reasoning_levels),
        )


class InstallationSettingsEvent(StoredDocument):
    """An installation settings record in the same append-only history. `actor` is None
    for the first start's record, seeded from the configuration file."""

    id: uuid.UUID = Field(alias="_id")
    actor: uuid.UUID | None
    at: datetime
    settings: InstallationSettingsDocument
    changed: list[str]
    """Names of `InstallationSettingName`; older records may name a retired setting."""
    reason: str
    change: str = INSTALLATION_SETTINGS_CHANGED

    def changed_settings(self) -> frozenset[InstallationSettingName]:
        """The settings this record changed that still exist; a retired one reads as none."""
        known = {name.value for name in InstallationSettingName}
        return frozenset(InstallationSettingName(name) for name in self.changed if name in known)
