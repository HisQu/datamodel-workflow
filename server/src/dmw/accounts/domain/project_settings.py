"""A project's rules (accounts.md ST-1): which group new members join, who may merge their own
change (ADR-0028), whether personal skills reach shared Threads (J-2), whether the
project publishes its releases to the installation's ResearchSpace (F5, knowledge-data.md
K-13; module D applies it), which roles may make releases (F17), and, for a library, which
projects may pin it (JD-2), and above how many documents a batch needs a pilot (R10).
Memories are no project's to rule: each is its owner's alone (J-01 (a)).

Each change records the whole set of rules as it stands afterwards, with the rules it
changed and why. The rules in force are the newest record up to a time, so the permission
history answers what held at any time. A new project's first record copies the
installation's defaults (ST-1); later changes to those defaults leave it alone.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING, Final, Self

from dmw.accounts.domain.projects import ProjectRole
from dmw.kernel.config import ROUTINE_CHANGE_KINDS, ChangeKind, SelfMerge

if TYPE_CHECKING:
    from collections.abc import Container, Iterable, Mapping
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
    SERVER_KEY_GROUPS = "server_key_groups"
    INSTALLATION_MERGES_SYSTEM_CHANGES = "installation_merges_system_changes"
    NEW_MEMBER_GROUP = "new_member_group"
    LARGE_BATCH_PILOT_ABOVE = "large_batch_pilot_above"


LARGE_BATCH_PILOT_ABOVE_WHEN_ON: Final = 5
"""The value the rule `large_batch_pilot_above` takes when a project switches it on: the
behaviour every project had before it was a rule (R10)."""


@dataclass(frozen=True, slots=True, kw_only=True)
class MergeRule:
    """One kind of change: whether an author's own coverage counts, by their project role."""

    contributor: SelfMerge
    project_administrator: SelfMerge


@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectSettings:
    """The rules of one project at one time."""

    new_member_role: ProjectRole
    """Retired (permissions revision 3, GS-7): the role invitations preselected before they
    carried groups. Kept as stored; nobody changes it."""
    merge_rules: Mapping[ChangeKind, MergeRule]
    """One rule per kind of change (ADR-0028-D3)."""
    personal_skills_in_shared_threads: bool
    publish_to_researchspace: bool
    """Releases may go to the installation's ResearchSpace, with the project's own pages."""
    pinning_projects: frozenset[ProjectId] | None
    """If this project is a library, the projects that may pin it (JD-2); `None`, the
    default: every project, by whoever can read the library."""
    release_roles: frozenset[ProjectRole]
    """Dead (permissions revision 3, slice 4 of 2 Nov): the roles that could make releases
    before groups did (F17). Still written, copied forward unchanged (`with_retired_from`);
    nothing decides by it. Stopping the writes changes the store format: Johannes's call."""
    server_key_groups: frozenset[GroupId]
    """Dead (permissions revision 3, slice 4 of 2 Nov): the groups that ran agent turns here
    on the server's keys before a group's own grant did (MA-C4). Still written, copied
    forward unchanged (`with_retired_from`); nothing decides by it. Stopping the writes
    changes the store format: Johannes's call."""
    installation_merges_system_changes: bool
    """The installation merges the system change it proposes here, such as a move to a new
    DMW process ontology release, without a second curator (MA-C1; Johannes, 2026-10-28:
    "accepted as default and configurable in permissions"). Off: the change stays open for
    the project's curators, and the project waits for it. Built provisionally."""
    new_member_group: GroupId | None = None
    """The group a new join link and Add people start at (Johannes, 17 Nov: "join links being
    reader by default makese sense b4 any adjustments"): one of the project's own groups;
    None, the project's Readers, until the project chooses another (accounts.md GS-7a)."""
    large_batch_pilot_above: int | None = None
    """Above this many plannable documents, a batch plan runs only at a released content
    version and after a pilot (R10). None, the default: off, a member starts any batch alone
    (frictionless; the orchestrator, 20 Dec, wave 1 item 1)."""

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
            # Groups are records, which the first start has none of.
            server_key_groups=frozenset(),
            installation_merges_system_changes=defaults.installation_merges_system_changes,
            # Its Readers: a new project's groups are made after its first rules.
            new_member_group=None,
        )

    def first_record_names(self) -> frozenset[ProjectRuleName]:
        """The rules a project's first record names: all, but `large_batch_pilot_above` only
        when on, so that a project that never switched it on keeps records an older release can
        read (rollback, as `InstallationSettingsDocument.reasoning_levels`)."""
        if self.large_batch_pilot_above is None:
            return frozenset(ProjectRuleName) - {ProjectRuleName.LARGE_BATCH_PILOT_ABOVE}
        return frozenset(ProjectRuleName)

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

    def with_retired_from(self, current: ProjectSettings) -> ProjectSettings:
        """These rules with the retired ones as `current` holds them: groups decide releases
        and the server's keys now (permissions revision 3), so nobody changes those rules.
        The dead values are still written with every record (see the fields)."""
        return replace(
            self,
            new_member_role=current.new_member_role,
            release_roles=current.release_roles,
            server_key_groups=current.server_key_groups,
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectSettingsChange:
    """What a `project_settings_changed` event says: the rules afterwards, which of them
    changed, and why. A project's first record names every rule and has no reason."""

    settings: ProjectSettings
    changed: frozenset[ProjectRuleName]
    reason: str


def new_members_join(settings: ProjectSettings, removed: Container[GroupId]) -> ProjectSettings:
    """The rules as they act (GS-7a), the one policy for every reader: new members join the
    rule's group while it exists, else Readers (None). `removed`: the groups removed by then; a
    group's removal is final, whatever its history records for it later (Sol, 18 Nov)."""
    if settings.new_member_group in removed:
        return replace(settings, new_member_group=None)
    return settings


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


def author_coverage_counts(value: SelfMerge, *, member_count: int, other_curator: bool) -> bool:
    """Whether an author's own coverage counts under one value of the merge rules
    (ADR-0028-D3): `member_count` people in the project, `other_curator` whether someone
    besides the author curates the item."""
    match value:
        case SelfMerge.ALLOWED:
            return True
        case SelfMerge.NEVER:
            return False
        case SelfMerge.ONLY_WHEN_ALONE:
            return member_count <= 1
        case SelfMerge.ONLY_WITHOUT_OTHER_CURATOR:
            return not other_curator


def item_needs_second_reviewer(
    settings: ProjectSettings,
    kind: ChangeKind,
    *,
    administrator: bool,
    member_count: int,
    other_curator: bool,
) -> bool:
    """Whether one author's own curator coverage of an item whose change is of class `kind`
    does not count (ADR-0028-D1, D3; reviews.md R-2): that class's row, in the author's
    column, project administrator or contributor; `other_curator`, whether someone besides
    the author curates the item. A routine class never restricts a curator: the `process`
    row decides only work an author covers without curating it (`own_work_counts`). This keeps
    the live behaviour of 25 Nov (ADR-0028 amendment, F-A test 53f5e1e42); the reading of D3
    against the amendment awaits Johannes."""
    if kind in ROUTINE_CHANGE_KINDS:
        return False
    value = _column(settings.merge_rules[kind], administrator=administrator)
    return not author_coverage_counts(value, member_count=member_count, other_curator=other_curator)


def _column(rule: MergeRule, *, administrator: bool) -> SelfMerge:
    """The row's value in the author's column (ADR-0028-D3)."""
    return rule.project_administrator if administrator else rule.contributor


def own_work_counts(  # noqa: PLR0913 - the rules, the class, and the facts of the author
    settings: ProjectSettings,
    kind: ChangeKind,
    *,
    administrator: bool,
    member_count: int,
    other_curator: bool,
    protected: bool,
) -> bool:
    """Whether an author covers their own change of class `kind` to one item without curating
    it (ADR-0028 amendments of 25 Nov and 14 Dec; Johannes, 14 Dec 13:18: "the people in the
    project are trusted"): the row of that class in the author's column says so, the `process`
    row for a routine class, and nobody else curates that item by an item-specific assignment
    (`protected`), the explicit way a project keeps a shared item for its curator."""
    row = ChangeKind.PROCESS if kind in ROUTINE_CHANGE_KINDS else kind
    value = _column(settings.merge_rules[row], administrator=administrator)
    return not protected and author_coverage_counts(
        value, member_count=member_count, other_curator=other_curator
    )
