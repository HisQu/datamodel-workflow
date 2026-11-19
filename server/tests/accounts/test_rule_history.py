"""What each rules record of a project changed, for its history (accounts.md ST-1; walk 4 of
17 Nov: the history named a changed rule but not its value): the rules before each record, and
the read for a page of the history, which stores nothing new and reads no more than the page
needs. The names' own query is proven against MongoDB (test_record_contract.py)."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import GroupId, PermissionChange, PermissionEvent, PermissionEventId
from dmw.accounts.domain.permission_history import GroupChangeRecord
from dmw.accounts.domain.project_settings import ProjectSettings, ProjectSettingsChange
from dmw.accounts.domain.rule_history import rules_before_each
from dmw.accounts.services.permission_history import page_rule_facts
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


def _removal(group: GroupId, minutes: int) -> PermissionEvent:
    removed = GroupChangeRecord(group_id=group, group_name="Fictional group")
    return replace(_event(minutes), change=PermissionChange.GROUP_REMOVED, group_change=removed)


def test_each_record_reads_the_rules_the_record_before_it_set(tmp_path: Path) -> None:
    """The rules before a record are the record before it; the first's are those in force
    before the page, none for the project's first."""
    defaults = _defaults(tmp_path)
    to_seminar = replace(defaults, new_member_group=GroupId.generate())
    first, chose_seminar, between = _rules(defaults, 1), _rules(to_seminar, 2), _event(3)

    assert rules_before_each([first, chose_seminar, between], None) == {
        first.id: None,
        chose_seminar.id: defaults,
    }
    assert rules_before_each([chose_seminar], defaults) == {chose_seminar.id: defaults}


@dataclass
class _History:
    """The reads of the history, answering as the store would, and what was asked."""

    previous: PermissionEvent | None
    names: dict[tuple[GroupId, PermissionEventId], str]
    removed: dict[GroupId, PermissionEventId] = field(default_factory=dict)
    asked: list[tuple[str, ProjectId | None, object]] = field(default_factory=list)

    async def settings_record_before(
        self, project_id: ProjectId, before: PermissionEventId
    ) -> PermissionEvent | None:
        self.asked.append(("before", project_id, before))
        return self.previous

    async def group_name_at(
        self, project_id: ProjectId, group_id: GroupId, *, through: PermissionEventId
    ) -> str | None:
        self.asked.append(("name", project_id, (group_id, through)))
        return self.names.get((group_id, through))

    async def removals(
        self, project_id: ProjectId | None, group_ids: Collection[GroupId]
    ) -> dict[GroupId, PermissionEventId]:
        self.asked.append(("removals", project_id, frozenset(group_ids)))
        return {group: event for group, event in self.removed.items() if group in group_ids}


@pytest.mark.asyncio
async def test_a_page_reads_one_record_before_it_and_each_records_groups_by_their_names_then(
    tmp_path: Path,
) -> None:
    """Sol's rounds of 17 Nov, P2: a bounded history request read the whole history, then every
    earlier event of the named groups. A page asks for the rules record before its first and,
    once, for the removals of the groups its rules name; for each rules record, the name of each
    group its rules before and after name, as of that record; a group no event named stays
    unnamed. A page without a rules record asks nothing."""
    defaults = _defaults(tmp_path)
    seminar, elsewhere = GroupId.generate(), GroupId.generate()
    previous, made = _rules(defaults, 0), _event(1)
    chose_seminar = _rules(replace(defaults, new_member_group=seminar), 2)
    chose_elsewhere = _rules(replace(defaults, new_member_group=elsewhere), 3)
    history = _History(
        previous=previous,
        names={
            (seminar, chose_seminar.id): "Seminar",
            (seminar, chose_elsewhere.id): "Seminar 2026",
        },
    )

    facts = await page_rule_facts(history, PROJECT, [made, chose_seminar, chose_elsewhere])
    changes = facts.changes

    assert history.asked[:2] == [
        ("before", PROJECT, made.id),
        ("removals", PROJECT, frozenset({seminar, elsewhere})),
    ]
    assert sorted(history.asked[2:], key=str) == sorted(
        [
            ("name", PROJECT, (seminar, chose_seminar.id)),
            ("name", PROJECT, (seminar, chose_elsewhere.id)),
            ("name", PROJECT, (elsewhere, chose_elsewhere.id)),
        ],
        key=str,
    )
    assert changes[chose_seminar.id].before == defaults
    assert changes[chose_seminar.id].group_names == {seminar: "Seminar"}
    assert changes[chose_elsewhere.id].group_names == {seminar: "Seminar 2026"}

    quiet = _History(previous=None, names={})
    nothing = await page_rule_facts(quiet, PROJECT, [made, _event(4)])
    assert (nothing.changes, nothing.new_member_group_removals) == ({}, frozenset())
    assert quiet.asked == []


@pytest.mark.asyncio
async def test_a_removed_new_member_group_reads_as_readers_from_its_removal_on(
    tmp_path: Path,
) -> None:
    """Walk 6 of 17 Nov; the orchestrator, 18 Nov: a new-member group that no longer exists
    means Readers, derived from the records alone. Its removal is marked as the one new members
    join Readers from, and the next change starts from Readers; another group's removal is not
    marked. The rules record naming the group may lie before the page, as in a project whose
    group was removed before the deploy: the records alone decide, nothing is stored."""
    defaults = _defaults(tmp_path)
    seminar, other, elsewhere = GroupId.generate(), GroupId.generate(), GroupId.generate()
    chose_seminar = _rules(replace(defaults, new_member_group=seminar), 1)
    removed_other, removed_seminar = _removal(other, 2), _removal(seminar, 3)
    chose_elsewhere = _rules(replace(defaults, new_member_group=elsewhere), 4)
    # A rename recorded after the removal is the group's newest name by the next record; it
    # does not bring the group back (Sol, 18 Nov).
    history = _History(
        previous=chose_seminar,
        names={(seminar, chose_elsewhere.id): "Seminar renamed late"},
        removed={seminar: removed_seminar.id},
    )

    page = [removed_other, removed_seminar, chose_elsewhere]
    facts = await page_rule_facts(history, PROJECT, page)

    assert facts.new_member_group_removals == {removed_seminar.id}
    change = facts.changes[chose_elsewhere.id]
    assert change.before is not None
    assert change.before.new_member_group is None
    assert change.after.new_member_group == elsewhere
