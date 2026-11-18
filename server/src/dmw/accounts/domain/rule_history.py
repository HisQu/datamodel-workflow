"""What each rules record of a project changed, for its history (accounts.md ST-1; walk 4 of 17
Nov: the history named a changed rule but not its value). Each record holds the whole set of
rules afterwards, so the rules before it are the record before it; the groups those rules name
read by the last name the project's events recorded for them by then. Nothing new is stored.

A rule may keep naming a group removed since; it acts as the stated rule says (GS-7a): a
new-member group that no longer exists means Readers. The history derives that from the
group's own removal record, never from a second write (the orchestrator, 18 Nov)."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from dmw.accounts.domain.identifiers import GroupId, PermissionEventId
    from dmw.accounts.domain.permission_history import PermissionEvent
    from dmw.accounts.domain.project_settings import ProjectSettings


@dataclass(frozen=True, slots=True, kw_only=True)
class RecordedGroup:
    """What a project's events recorded of a group by some record: its last name, and whether
    that last record was its removal (nothing names a removed group after it)."""

    name: str
    removed: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class RuleRecordChange:
    """One rules record's change, the rules before and after it as they acted at its time."""

    before: ProjectSettings | None
    """The rules in force before the record; None for the project's first record."""
    after: ProjectSettings
    group_names: Mapping[GroupId, str]
    """The groups the rules before and after name, by the last name the project's own events
    recorded for them by the record's time, where one did: never a group of another project."""


@dataclass(frozen=True, slots=True, kw_only=True)
class PageRuleFacts:
    """What a page of the history says about the project's rules."""

    changes: Mapping[PermissionEventId, RuleRecordChange]
    """Each rules record's change."""
    new_member_group_removals: frozenset[PermissionEventId]
    """The removals of the group new members joined then: from then on they join Readers."""


def named_groups(settings: ProjectSettings) -> frozenset[GroupId]:
    """The groups a project's rules name: today only the group new members join."""
    return frozenset(() if settings.new_member_group is None else (settings.new_member_group,))


def acting(settings: ProjectSettings, removed: Collection[GroupId]) -> ProjectSettings:
    """The rules as they act once `removed` are gone: a new-member group that no longer exists
    means Readers."""
    if settings.new_member_group in removed:
        return replace(settings, new_member_group=None)
    return settings


def rules_before_each(
    records: Sequence[PermissionEvent], before_first: ProjectSettings | None
) -> dict[PermissionEventId, ProjectSettings | None]:
    """The rules in force before each of `records`, one project's rules records, consecutive and
    in recorded order: `before_first` for the first (None if it is the project's first), then
    the rules the record before it set."""
    befores: dict[PermissionEventId, ProjectSettings | None] = {}
    before = before_first
    for record in records:
        if record.settings is None:
            continue
        befores[record.id] = before
        before = record.settings.settings
    return befores
