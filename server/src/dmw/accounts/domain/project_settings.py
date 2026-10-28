"""A project's rules (accounts.md ST-1): who joins with which role, who may merge their own
change (ADR-0028), whether personal skills reach shared Threads (J-2), whether the
project publishes its releases to the installation's ResearchSpace (F5, knowledge-data.md
K-13; module D applies it), which roles may make releases (F17), which roles may keep, edit
and approve the project's memories (ADR-0031 D5), and, for a library, which projects may
pin it (JD-2).

Each change records the whole set of rules as it stands afterwards, with the rules it
changed and why. The rules in force are the newest record up to a time, so the permission
history answers what held at any time. A new project's first record copies the
installation's defaults (ST-1); later changes to those defaults leave it alone.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Self

from dmw.accounts.domain.permissions import Action
from dmw.accounts.domain.projects import ProjectRole
from dmw.kernel.config import ChangeKind, SelfMerge

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from datetime import datetime

    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.permission_history import PermissionEvent
    from dmw.kernel.config import ProjectDefaultSettings
    from dmw.kernel.ids import ProjectId


class ProjectRuleName(StrEnum):
    NEW_MEMBER_ROLE = "new_member_role"
    MERGE_RULES = "merge_rules"
    PERSONAL_SKILLS_IN_SHARED_THREADS = "personal_skills_in_shared_threads"
    PUBLISH_TO_RESEARCHSPACE = "publish_to_researchspace"
    PINNING_PROJECTS = "pinning_projects"
    RELEASE_ROLES = "release_roles"
    MEMORY_KEEP_ROLES = "memory_keep_roles"
    MEMORY_EDIT_ROLES = "memory_edit_roles"
    MEMORY_APPROVE_ROLES = "memory_approve_roles"
    SERVER_KEY_GROUPS = "server_key_groups"
    INSTALLATION_MERGES_SYSTEM_CHANGES = "installation_merges_system_changes"


@dataclass(frozen=True, slots=True, kw_only=True)
class MergeRule:
    """One kind of change: whether an author's own coverage counts, by their project role."""

    contributor: SelfMerge
    project_administrator: SelfMerge


_STRICTNESS = (
    SelfMerge.ALLOWED,
    SelfMerge.ONLY_WITHOUT_OTHER_CURATOR,
    SelfMerge.ONLY_WHEN_ALONE,
    SelfMerge.NEVER,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectSettings:
    """The rules of one project at one time."""

    new_member_role: ProjectRole
    """Preselected when someone is added or invited; the inviter may choose another."""
    merge_rules: Mapping[ChangeKind, MergeRule]
    """One rule per kind of change (ADR-0028-D3)."""
    personal_skills_in_shared_threads: bool
    publish_to_researchspace: bool
    """Releases may go to the installation's ResearchSpace, with the project's own pages."""
    pinning_projects: frozenset[ProjectId] | None
    """If this project is a library, the projects that may pin it (JD-2); `None`, the
    default: every project, by whoever can read the library."""
    release_roles: frozenset[ProjectRole]
    """The roles that may make releases (F17, built provisionally, awaiting acceptance);
    the shipped default is project administrators only."""
    memory_keep_roles: frozenset[ProjectRole]
    """The roles that may keep project memories (ADR-0031 D5, built provisionally); the
    shipped default is every member."""
    memory_edit_roles: frozenset[ProjectRole]
    """The roles that may edit any project memory; its owner always may. Shipped default:
    project administrators."""
    memory_approve_roles: frozenset[ProjectRole]
    """The roles that may confirm or discard proposed project memories. Shipped default:
    contributors and project administrators."""
    server_key_groups: frozenset[GroupId]
    """The groups whose members run their agent turns here on the server's paid API keys
    (MA-C4; Johannes, 2026-10-28). Everyone else runs on their own PC's connector. Only
    groups the installation approved (`InstallationSettings.server_key_groups`, Q-SK-1)
    may be named, and only those count; none by default. Built provisionally, awaiting
    acceptance of ADR-0023."""
    installation_merges_system_changes: bool
    """The installation merges the system change it proposes here, such as a move to a new
    DMW process ontology release, without a second curator (MA-C1; Johannes, 2026-10-28:
    "accepted as default and configurable in permissions"). Off: the change stays open for
    the project's curators, and the project waits for it. Built provisionally."""

    @classmethod
    def from_defaults(cls, defaults: ProjectDefaultSettings) -> Self:
        return cls(
            new_member_role=ProjectRole(defaults.new_member_role),
            merge_rules={
                kind: MergeRule(
                    contributor=rule.contributor,
                    project_administrator=rule.project_administrator,
                )
                for kind, rule in defaults.merge_rules.items()
            },
            personal_skills_in_shared_threads=defaults.personal_skills_in_shared_threads,
            publish_to_researchspace=defaults.publish_to_researchspace,
            # Off by default (JD-2); a list names projects, which the first start has none of.
            pinning_projects=None,
            release_roles=frozenset(ProjectRole(role) for role in defaults.release_roles),
            memory_keep_roles=frozenset(ProjectRole(role) for role in defaults.memory_keep_roles),
            memory_edit_roles=frozenset(ProjectRole(role) for role in defaults.memory_edit_roles),
            memory_approve_roles=frozenset(
                ProjectRole(role) for role in defaults.memory_approve_roles
            ),
            # Groups are records, which the first start has none of.
            server_key_groups=frozenset(),
            installation_merges_system_changes=defaults.installation_merges_system_changes,
        )

    def rule_roles(self) -> Mapping[Action, frozenset[ProjectRole]]:
        """The roles each ruled action's rule names (`permissions.RULED_ACTIONS`)."""
        return MappingProxyType(
            {
                Action.MAKE_RELEASE: self.release_roles,
                Action.KEEP_PROJECT_MEMORY: self.memory_keep_roles,
                Action.EDIT_PROJECT_MEMORY: self.memory_edit_roles,
                Action.APPROVE_PROJECT_MEMORY: self.memory_approve_roles,
            }
        )

    def rule_groups(
        self, approved_server_key_groups: frozenset[GroupId]
    ) -> Mapping[Action, frozenset[GroupId]]:
        """The groups each group-ruled action's rule names (`permissions.GROUP_RULED_ACTIONS`),
        as far as the installation approved them: a withdrawn approval counts at once."""
        return MappingProxyType(
            {Action.USE_SERVER_KEYS: self.server_key_groups & approved_server_key_groups}
        )

    def admits_pins_from(self, project_id: ProjectId) -> bool:
        """Whether, as a library, this project may be pinned into `project_id` (JD-2)."""
        return self.pinning_projects is None or project_id in self.pinning_projects

    def changed_rules(self, other: ProjectSettings) -> frozenset[ProjectRuleName]:
        """The rules in which `other` differs from these."""
        return frozenset(
            name
            for name in ProjectRuleName
            if getattr(self, name.value) != getattr(other, name.value)
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectSettingsChange:
    """What a `project_settings_changed` event says: the rules afterwards, which of them
    changed, and why. A project's first record names every rule and has no reason."""

    settings: ProjectSettings
    changed: frozenset[ProjectRuleName]
    reason: str


def project_settings_at(
    project_id: ProjectId,
    events: Iterable[PermissionEvent],
    at: datetime,
) -> ProjectSettings | None:
    """The newest recorded rules of the project up to and including `at`, from events in
    recorded order; None before its first record."""
    settings = None
    for event in events:
        if event.project_id == project_id and event.at <= at and event.settings is not None:
            settings = event.settings.settings
    return settings


def executable_items_need_second_reviewer(settings: ProjectSettings, *, member_count: int) -> bool:
    """Whether an author's own coverage of executable items does not count (reviews.md R-2).

    Until the review step classifies every change (ADR-0026 slice 2), only the `executable`
    row is applied, and to every author alike: its stricter value of the two roles, with
    `only_without_other_curator` read as `only_when_alone`, which needs no per-item lookup.
    """
    rule = settings.merge_rules[ChangeKind.EXECUTABLE]
    strictest = max(rule.contributor, rule.project_administrator, key=_STRICTNESS.index)
    if strictest is SelfMerge.ALLOWED:
        return False
    if strictest is SelfMerge.NEVER:
        return True
    return member_count > 1
