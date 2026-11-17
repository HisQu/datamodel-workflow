"""What each rules record of a project changed, for its history (accounts.md ST-1; walk 4 of 17
Nov: the history named a changed rule but not its value). Each record holds the whole set of
rules afterwards, so the rules before it are the record before it; the groups those rules name
read by the names the project's group events recorded at that time. Nothing new is stored."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from dmw.accounts.domain.identifiers import GroupId, PermissionEventId
    from dmw.accounts.domain.permission_history import PermissionEvent
    from dmw.accounts.domain.project_settings import ProjectSettings


@dataclass(frozen=True, slots=True, kw_only=True)
class RuleRecordChange:
    """One rules record's change: the rules before it, and the names of the groups named."""

    before: ProjectSettings | None
    """The rules in force before the record; None for the project's first record."""
    group_names: Mapping[GroupId, str]
    """The groups the rules before and after name, by their names at the record's time, where
    the project's own history recorded one: never a group of another project."""


def named_groups(settings: ProjectSettings) -> frozenset[GroupId]:
    """The groups a project's rules name: today only the group new members join."""
    return frozenset(() if settings.new_member_group is None else (settings.new_member_group,))


def rule_record_changes(
    events: Iterable[PermissionEvent],
) -> dict[PermissionEventId, RuleRecordChange]:
    """Each rules record of one project's events, in recorded order, with what it changed."""
    names_then: dict[GroupId, str] = {}
    before: ProjectSettings | None = None
    changes: dict[PermissionEventId, RuleRecordChange] = {}
    for event in events:
        group = event.group or event.group_curation or event.group_change
        if group is not None:
            names_then[group.group_id] = group.group_name
        if event.settings is None:
            continue
        after = event.settings.settings
        named = named_groups(after) | (frozenset() if before is None else named_groups(before))
        changes[event.id] = RuleRecordChange(
            before=before,
            group_names={
                group_id: names_then[group_id] for group_id in named if group_id in names_then
            },
        )
        before = after
    return changes
