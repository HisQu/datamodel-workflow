"""What each rules record of a project changed, for its history (accounts.md ST-1; walk 4 of 17
Nov: the history named a changed rule but not its value). Each record holds the whole set of
rules afterwards, so the rules before it are the record before it; the groups those rules name
read by the names the project's group events recorded at that time. Nothing new is stored."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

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


@dataclass(frozen=True, slots=True, kw_only=True)
class RecordedGroupName:
    """A group's name as one of the project's events recorded it; empty where that event
    recorded none, as a join link revoked once its group is gone."""

    event_id: PermissionEventId
    group_id: GroupId
    name: str


def named_groups(settings: ProjectSettings) -> frozenset[GroupId]:
    """The groups a project's rules name: today only the group new members join."""
    return frozenset(() if settings.new_member_group is None else (settings.new_member_group,))


def groups_named_by(
    records: Iterable[PermissionEvent], before_first: ProjectSettings | None
) -> frozenset[GroupId]:
    """The groups the rules of `records`, and those in force before them, name."""
    named = set() if before_first is None else set(named_groups(before_first))
    for record in records:
        if record.settings is not None:
            named |= named_groups(record.settings.settings)
    return frozenset(named)


def rule_record_changes(
    records: Sequence[PermissionEvent],
    *,
    before_first: ProjectSettings | None,
    names: Iterable[RecordedGroupName],
) -> dict[PermissionEventId, RuleRecordChange]:
    """What each of `records` changed: one project's rules records, consecutive and in recorded
    order. `before_first` holds the rules in force before the first of them (None if it is the
    project's first); `names` are the names the project's events recorded for the groups these
    rules name, in recorded order, up to the last record. A name stays a group's name until a
    later event records another: an event that records none leaves it (Sol, 17 Nov)."""
    pending = iter(names)
    upcoming = next(pending, None)
    names_then: dict[GroupId, str] = {}
    before = before_first
    changes: dict[PermissionEventId, RuleRecordChange] = {}
    for record in records:
        if record.settings is None:
            continue
        while upcoming is not None and upcoming.event_id.value < record.id.value:
            if upcoming.name != "":
                names_then[upcoming.group_id] = upcoming.name
            upcoming = next(pending, None)
        after = record.settings.settings
        named = named_groups(after) | (frozenset() if before is None else named_groups(before))
        changes[record.id] = RuleRecordChange(
            before=before,
            group_names={
                group_id: names_then[group_id] for group_id in named if group_id in names_then
            },
        )
        before = after
    return changes
