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
        )


class InstallationSettingsDocument(StoredDocument):
    members_create_projects: bool
    member_project_limit: int | None
    creator_curates: bool
    new_projects: ProjectSettingsDocument

    @classmethod
    def of(cls, settings: InstallationSettings) -> Self:
        return cls(
            members_create_projects=settings.members_create_projects,
            member_project_limit=settings.member_project_limit,
            creator_curates=settings.creator_curates,
            new_projects=ProjectSettingsDocument.of(settings.new_projects),
        )

    def domain(self) -> InstallationSettings:
        return InstallationSettings(
            members_create_projects=self.members_create_projects,
            member_project_limit=self.member_project_limit,
            creator_curates=self.creator_curates,
            new_projects=self.new_projects.domain(),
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
