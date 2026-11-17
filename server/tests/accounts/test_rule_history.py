"""What each rules record of a project changed, for its history (accounts.md ST-1; walk 4 of
17 Nov: the history named a changed rule but not its value): the pure fold over one project's
events, which stores nothing new."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from dmw.accounts import GroupId, PermissionChange, PermissionEvent, PermissionEventId
from dmw.accounts.domain.permission_history import GroupChangeRecord
from dmw.accounts.domain.project_settings import ProjectSettings, ProjectSettingsChange
from dmw.accounts.domain.rule_history import rule_record_changes
from dmw.kernel.ids import ProjectId
from tests.support import settings_with_local_configuration

if TYPE_CHECKING:
    from pathlib import Path

START = datetime(2026, 11, 17, 9, 0, tzinfo=UTC)
PROJECT = ProjectId.generate()


def _at(minutes: int) -> datetime:
    return START + timedelta(minutes=minutes)


def _group_event(
    change: PermissionChange, group: GroupId, name: str, minutes: int
) -> PermissionEvent:
    return PermissionEvent(
        id=PermissionEventId.generate(),
        project_id=PROJECT,
        change=change,
        user_id=None,
        membership=None,
        curation=None,
        settings=None,
        group_change=GroupChangeRecord(group_id=group, group_name=name),
        actor=None,
        at=_at(minutes),
        reconstructed=False,
    )


def _rules_event(settings: ProjectSettings, minutes: int) -> PermissionEvent:
    return PermissionEvent(
        id=PermissionEventId.generate(),
        project_id=PROJECT,
        change=PermissionChange.PROJECT_SETTINGS_CHANGED,
        user_id=None,
        membership=None,
        curation=None,
        settings=ProjectSettingsChange(
            settings=settings, changed=frozenset(), reason="" if minutes == 1 else "Fictional."
        ),
        actor=None,
        at=_at(minutes),
        reconstructed=False,
    )


def test_a_record_reads_the_rules_before_it_and_its_groups_by_their_names_then(
    tmp_path: Path,
) -> None:
    """The rules before a record are the record before it, none for the project's first. A
    group the rules name reads by the name the project's own group events gave it by the
    record's time, not today's; a group no event of the project names stays unnamed, so a
    value never shows a group of another project."""
    defaults = ProjectSettings.from_defaults(
        settings_with_local_configuration(tmp_path, "").accounts.project_defaults
    )
    seminar = GroupId.generate()
    elsewhere = GroupId.generate()
    to_seminar = replace(defaults, new_member_group=seminar)
    to_elsewhere = replace(defaults, new_member_group=elsewhere)
    first = _rules_event(defaults, 1)
    chose_seminar = _rules_event(to_seminar, 3)
    chose_elsewhere = _rules_event(to_elsewhere, 5)

    changes = rule_record_changes(
        [
            _group_event(PermissionChange.GROUP_MADE, seminar, "Seminar", 0),
            first,
            _group_event(PermissionChange.GROUP_CHANGED, seminar, "Seminar 2025", 2),
            chose_seminar,
            _group_event(PermissionChange.GROUP_CHANGED, seminar, "Seminar 2026", 4),
            chose_elsewhere,
        ]
    )

    assert changes[first.id].before is None
    assert changes[first.id].group_names == {}
    assert changes[chose_seminar.id].before == defaults
    assert changes[chose_seminar.id].group_names == {seminar: "Seminar 2025"}
    assert changes[chose_elsewhere.id].before == to_seminar
    assert changes[chose_elsewhere.id].group_names == {seminar: "Seminar 2026"}
    assert set(changes) == {first.id, chose_seminar.id, chose_elsewhere.id}
