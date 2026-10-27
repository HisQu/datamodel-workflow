"""How a project's rules and the installation's settings are stored in the permission
history (accounts.md ST-1): one record per change, holding the whole set afterwards."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Final, Self

from pydantic import Field

from dmw.accounts.domain.installation_settings import InstallationSettingName, InstallationSettings
from dmw.accounts.domain.project_settings import MergeRule, ProjectSettings
from dmw.accounts.domain.projects import ProjectRole
from dmw.kernel.config import ChangeKind, SelfMerge
from dmw.kernel.ids import ProjectId, UserId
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
        )


class InstallationSettingsDocument(StoredDocument):
    members_create_projects: bool
    member_project_limit: int | None
    creator_curates: bool
    new_projects: ProjectSettingsDocument
    # Records older than the setting have none.
    new_project_libraries: list[uuid.UUID] = Field(default_factory=list)
    new_project_libraries_admitted_by: uuid.UUID | None = None

    @classmethod
    def of(cls, settings: InstallationSettings) -> Self:
        admitted_by = settings.new_project_libraries_admitted_by
        return cls(
            members_create_projects=settings.members_create_projects,
            member_project_limit=settings.member_project_limit,
            creator_curates=settings.creator_curates,
            new_projects=ProjectSettingsDocument.of(settings.new_projects),
            new_project_libraries=sorted(
                library.value for library in settings.new_project_libraries
            ),
            new_project_libraries_admitted_by=None if admitted_by is None else admitted_by.value,
        )

    def domain(self) -> InstallationSettings:
        admitted_by = self.new_project_libraries_admitted_by
        return InstallationSettings(
            members_create_projects=self.members_create_projects,
            member_project_limit=self.member_project_limit,
            creator_curates=self.creator_curates,
            new_projects=self.new_projects.domain(),
            new_project_libraries=frozenset(
                ProjectId(library) for library in self.new_project_libraries
            ),
            new_project_libraries_admitted_by=None if admitted_by is None else UserId(admitted_by),
        )


class InstallationSettingsEvent(StoredDocument):
    """An installation settings record in the same append-only history. `actor` is None
    for the first start's record, seeded from the configuration file."""

    id: uuid.UUID = Field(alias="_id")
    actor: uuid.UUID | None
    at: datetime
    settings: InstallationSettingsDocument
    changed: list[InstallationSettingName]
    reason: str
    change: str = INSTALLATION_SETTINGS_CHANGED
