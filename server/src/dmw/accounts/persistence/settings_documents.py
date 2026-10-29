"""How a project's rules and the installation's settings are stored in the permission
history (accounts.md ST-1): one record per change, holding the whole set afterwards."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Final, Self

from pydantic import Field

from dmw.accounts.domain.identifiers import GroupId
from dmw.accounts.domain.installation_settings import (
    DEFAULT_DELETED_PROJECT_RESTORE_DAYS,
    InstallationSettingName,
    InstallationSettings,
)
from dmw.accounts.domain.project_settings import MergeRule, ProjectSettings
from dmw.accounts.domain.projects import ProjectRole
from dmw.kernel.config import ChangeKind, SelfMerge
from dmw.kernel.ids import ProjectId
from dmw.kernel.persistence.stored_documents import StoredDocument

INSTALLATION_SETTINGS_CHANGED: Final = "installation_settings_changed"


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
    memory_keep_roles: list[ProjectRole] = Field(default_factory=lambda: list(ProjectRole))
    """Absent from records made before the rule existed: every member, as `comment` allowed."""
    memory_edit_roles: list[ProjectRole] = Field(
        default_factory=lambda: [ProjectRole.PROJECT_ADMINISTRATOR]
    )
    """Absent from older records: project administrators, as before."""
    memory_approve_roles: list[ProjectRole] = Field(
        default_factory=lambda: [ProjectRole.CONTRIBUTOR, ProjectRole.PROJECT_ADMINISTRATOR]
    )
    """Absent from older records: the roles with `propose_change`, as before."""
    server_key_groups: list[uuid.UUID] = Field(default_factory=list)
    """Absent from records made before the rule existed: no group (MA-C4)."""
    installation_merges_system_changes: bool = True
    """Absent from records made before the rule existed: on, as the installation merged then
    (MA-C1)."""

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
            memory_keep_roles=sorted(settings.memory_keep_roles),
            memory_edit_roles=sorted(settings.memory_edit_roles),
            memory_approve_roles=sorted(settings.memory_approve_roles),
            server_key_groups=sorted(group.value for group in settings.server_key_groups),
            installation_merges_system_changes=settings.installation_merges_system_changes,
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
            memory_keep_roles=frozenset(self.memory_keep_roles),
            memory_edit_roles=frozenset(self.memory_edit_roles),
            memory_approve_roles=frozenset(self.memory_approve_roles),
            server_key_groups=frozenset(GroupId(group) for group in self.server_key_groups),
            installation_merges_system_changes=self.installation_merges_system_changes,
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
        )

    def domain(self) -> InstallationSettings:
        return InstallationSettings(
            members_create_projects=self.members_create_projects,
            member_project_limit=self.member_project_limit,
            creator_curates=self.creator_curates,
            new_projects=self.new_projects.domain(),
            server_key_groups=frozenset(GroupId(group) for group in self.server_key_groups),
            deleted_project_restore_days=self.deleted_project_restore_days,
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
