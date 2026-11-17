"""What each rules record of a project changed, for its history (accounts.md ST-1; walk 4 of
17 Nov: the history named a changed rule but not its value): the pure fold, and the read for a
page of the history, which stores nothing new and reads no more than the page needs."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import GroupId, PermissionChange, PermissionEvent, PermissionEventId
from dmw.accounts.domain.project_settings import ProjectSettings, ProjectSettingsChange
from dmw.accounts.domain.rule_history import RecordedGroupName, rule_record_changes
from dmw.accounts.services.permission_history import page_rule_changes
from dmw.kernel.ids import ProjectId
from tests.support import settings_with_local_configuration

if TYPE_CHECKING:
    from collections.abc import Collection
    from pathlib import Path

START = datetime(2026, 11, 17, 9, 0, tzinfo=UTC)
PROJECT = ProjectId.generate()


def _defaults(tmp_path: Path) -> ProjectSettings:
    return ProjectSettings.from_defaults(
        settings_with_local_configuration(tmp_path, "").accounts.project_defaults
    )


def _event(minutes: int) -> PermissionEvent:
    """An event of the project, recorded after those made before it (its ID is a UUIDv7)."""
    return PermissionEvent(
        id=PermissionEventId.generate(),
        project_id=PROJECT,
        change=PermissionChange.GROUP_CHANGED,
        user_id=None,
        membership=None,
        curation=None,
        settings=None,
        actor=None,
        at=START + timedelta(minutes=minutes),
        reconstructed=False,
    )


def _rules(settings: ProjectSettings, minutes: int) -> PermissionEvent:
    change = ProjectSettingsChange(settings=settings, changed=frozenset(), reason="Fictional.")
    return replace(
        _event(minutes), change=PermissionChange.PROJECT_SETTINGS_CHANGED, settings=change
    )


def _named(event: PermissionEvent, group: GroupId, name: str) -> RecordedGroupName:
    return RecordedGroupName(event_id=event.id, group_id=group, name=name)


def test_a_group_keeps_the_last_name_recorded_when_a_later_event_records_none(
    tmp_path: Path,
) -> None:
    """Sol's round of 17 Nov, P1: Seminar is chosen for new members, then removed; revoking
    its outstanding join link records no name; then Contributors is chosen. The record that
    left Seminar still names it "Seminar", the last name recorded, never a blank."""
    defaults = _defaults(tmp_path)
    seminar, contributors = GroupId.generate(), GroupId.generate()
    made = _event(0)
    chose_seminar = _rules(replace(defaults, new_member_group=seminar), 1)
    removed = _event(2)
    revoked = _event(3)
    chose_contributors = _rules(replace(defaults, new_member_group=contributors), 4)

    changes = rule_record_changes(
        [chose_seminar, chose_contributors],
        before_first=defaults,
        names=[
            _named(made, seminar, "Seminar"),
            _named(removed, seminar, "Seminar"),
            _named(revoked, seminar, ""),
        ],
    )

    assert changes[chose_contributors.id].group_names == {seminar: "Seminar"}


def test_a_record_reads_the_rules_before_it_and_its_groups_by_their_names_then(
    tmp_path: Path,
) -> None:
    """The rules before a record are the record before it, none for the project's first. A
    group the rules name reads by the name recorded by the record's time, not today's; a group
    no event of the project names stays unnamed, so a value never shows another project's."""
    defaults = _defaults(tmp_path)
    seminar, elsewhere = GroupId.generate(), GroupId.generate()
    to_seminar = replace(defaults, new_member_group=seminar)
    made, first = _event(0), _rules(defaults, 1)
    renamed, chose_seminar = _event(2), _rules(to_seminar, 3)
    renamed_again, chose_elsewhere = (
        _event(4),
        _rules(replace(defaults, new_member_group=elsewhere), 5),
    )

    changes = rule_record_changes(
        [first, chose_seminar, chose_elsewhere],
        before_first=None,
        names=[
            _named(made, seminar, "Seminar"),
            _named(renamed, seminar, "Seminar 2025"),
            _named(renamed_again, seminar, "Seminar 2026"),
        ],
    )

    assert (changes[first.id].before, changes[first.id].group_names) == (None, {})
    assert changes[chose_seminar.id].before == defaults
    assert changes[chose_seminar.id].group_names == {seminar: "Seminar 2025"}
    assert changes[chose_elsewhere.id].before == to_seminar
    assert changes[chose_elsewhere.id].group_names == {seminar: "Seminar 2026"}


@dataclass
class _History:
    """The two reads of the history, answering as the store would, and what was asked."""

    previous: PermissionEvent | None
    names: list[RecordedGroupName]
    asked: list[tuple[str, ProjectId, object]] = field(default_factory=list)

    async def settings_record_before(
        self, project_id: ProjectId, before: PermissionEventId
    ) -> PermissionEvent | None:
        self.asked.append(("before", project_id, before))
        return self.previous

    async def recorded_group_names(
        self, project_id: ProjectId, group_ids: Collection[GroupId], *, through: PermissionEventId
    ) -> list[RecordedGroupName]:
        self.asked.append(("names", project_id, (frozenset(group_ids), through)))
        return self.names


@pytest.mark.asyncio
async def test_a_page_reads_its_first_records_predecessor_and_its_groups_names_only(
    tmp_path: Path,
) -> None:
    """Sol's round of 17 Nov, P2: a bounded history request read the whole history. A page
    asks for the rules record before its first and for the names of the groups its rules
    name, up to its last; a page without a rules record asks for nothing."""
    defaults = _defaults(tmp_path)
    seminar = GroupId.generate()
    previous, made = _rules(defaults, 0), _event(1)
    chose_seminar = _rules(replace(defaults, new_member_group=seminar), 2)
    left_alone = _rules(defaults, 3)
    history = _History(previous=previous, names=[_named(made, seminar, "Seminar")])

    changes = await page_rule_changes(history, PROJECT, [made, chose_seminar, left_alone])

    assert history.asked == [
        ("before", PROJECT, chose_seminar.id),
        ("names", PROJECT, (frozenset({seminar}), left_alone.id)),
    ]
    assert changes[chose_seminar.id].before == defaults
    assert changes[left_alone.id].group_names == {seminar: "Seminar"}

    quiet = _History(previous=None, names=[])
    assert await page_rule_changes(quiet, PROJECT, [made, _event(4)]) == {}
    assert quiet.asked == []
